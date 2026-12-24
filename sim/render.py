"""由 equirect 全景與相機參數產生左右魚眼圖。"""
import cv2
import numpy as np

from common.geometry import (LENS_NAMES, fisheye_to_rays, focal_px, lens_rotation,
                             rays_to_equirect)
from sim.params import lens_center, validate

SUPERSAMPLE = 2


def _sample(pano, u, v):
    """雙線性取樣,經度方向循環。"""
    height, width = pano.shape[:2]
    padded = cv2.copyMakeBorder(pano, 0, 0, 1, 1, cv2.BORDER_WRAP)
    return cv2.remap(padded, (np.mod(u, width) + 1).astype(np.float32),
                     np.clip(v, 0, height - 1).astype(np.float32), cv2.INTER_LINEAR)


def render_lens(pano, params, name):
    size = params["image_size"]
    lens = params["lenses"][name]
    cx, cy = lens_center(lens, size)
    f = focal_px(lens["radius_px"], lens["fov_deg"])
    half_fov = np.radians(lens["fov_deg"] / 2)

    sub = (np.arange(size * SUPERSAMPLE) + 0.5) / SUPERSAMPLE - 0.5
    u, v = np.meshgrid(sub, sub)
    rays, theta = fisheye_to_rays(u, v, f, cx, cy)
    rays = rays @ lens_rotation(name, lens["yaw_deg"], lens["pitch_deg"], lens["roll_deg"]).T

    baseline = params["baseline_m"]
    if baseline:
        origin = np.array([0.0, 0.0, baseline / 2 if name == "left" else -baseline / 2])
        along = rays @ origin
        t = -along + np.sqrt(along ** 2 + params["scene_distance_m"] ** 2 - origin @ origin)
        rays = origin + t[..., None] * rays

    height, width = pano.shape[:2]
    map_u, map_v = rays_to_equirect(rays, width, height)
    image = _sample(pano, map_u, map_v).astype(np.float32)
    shade = 1 - lens["vignetting"] * np.minimum(theta / half_fov, 1) ** 2
    image *= (shade * (theta <= half_fov)).astype(np.float32)[..., None]
    image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
    image *= lens["exposure_gain"]

    if params["noise_sigma"]:
        rng = np.random.default_rng([params["seed"], LENS_NAMES.index(name)])
        noise = rng.normal(0, params["noise_sigma"], image.shape)
        # 影像圓外保持全黑
        ys, xs = np.mgrid[0:size, 0:size]
        image += noise * (np.hypot(xs - cx, ys - cy) <= lens["radius_px"])[..., None]
    return np.clip(np.rint(image), 0, 255).astype(np.uint8)


def render(pano, params):
    validate(params)
    if (pano is None or pano.ndim != 3 or pano.shape[2] != 3 or pano.size == 0
            or pano.shape[1] != 2 * pano.shape[0]):
        raise ValueError("全景必須是 2:1 的彩色影像")
    return {name: render_lens(pano, params, name) for name in LENS_NAMES}
