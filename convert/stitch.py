"""套用 profile,把雙魚眼圖轉成 equirect 全景。"""
import cv2
import numpy as np

from calib.profile import validate_profile
from common.geometry import (LENS_NAMES, equirect_to_rays, focal_px, lens_rotation,
                             rays_to_fisheye)

EDGE_MARGIN_DEG = 0.5


def _check_image(image, name, size):
    if image is None or image.size == 0:
        raise ValueError(f"{name}:空影像")
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"{name}:需要 3 通道彩色影像")
    if [image.shape[1], image.shape[0]] != list(size):
        raise ValueError(f"{name}:大小 {image.shape[1]}x{image.shape[0]} 與 profile 的 "
                         f"{size[0]}x{size[1]} 不同")


def default_width(profile):
    """讓全景中心的解析度約等於魚眼圖。"""
    lens = profile["lenses"]["left"]
    return int(round(np.pi * focal_px(lens["radius_px"], lens["fov_deg"]))) * 2


def convert(left, right, profile, width=None, yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0):
    """回傳 (全景, info)。yaw/pitch/roll 是左鏡頭在輸出全景中的朝向。

    info:weight_left(左鏡頭混合權重)、right_gain(右鏡頭曝光補正倍率)。
    """
    validate_profile(profile)
    images = dict(zip(LENS_NAMES, (left, right)))
    for name, image in images.items():
        _check_image(image, name, profile["image_size"])
    width = default_width(profile) if width is None else width
    if not isinstance(width, int) or width < 4 or width % 2 or width > 16384:
        raise ValueError(f"全景寬度必須是 4 到 16384 的偶數,得到 {width!r}")
    height = width // 2

    u, v = np.meshgrid(np.arange(width), np.arange(height))
    # 轉到左相機座標:d_left = Rᵀ · d_out
    rays = equirect_to_rays(u, v, width, height) @ lens_rotation("left", yaw_deg, pitch_deg,
                                                                  roll_deg)
    right_to_left = np.array(profile["rotation_right_to_left"])
    lens_rays = {"left": rays, "right": rays @ right_to_left}

    overlap_deg = (sum(profile["lenses"][n]["fov_deg"] for n in LENS_NAMES) - 360) / 2
    margin = min(EDGE_MARGIN_DEG, overlap_deg / 4)
    samples, weights = {}, {}
    for name in LENS_NAMES:
        lens = profile["lenses"][name]
        map_u, map_v, theta = rays_to_fisheye(
            lens_rays[name], focal_px(lens["radius_px"], lens["fov_deg"]), *lens["center_px"])
        samples[name] = cv2.remap(images[name], map_u.astype(np.float32),
                                  map_v.astype(np.float32), cv2.INTER_CUBIC).astype(np.float32)
        weights[name] = np.maximum(lens["fov_deg"] / 2 - margin - np.degrees(theta), 0)

    total = weights["left"] + weights["right"]
    if not np.all(total > 0):
        raise ValueError("profile 的兩鏡頭涵蓋不到整個球面,請重新校正")

    # 曝光補正:在重疊區把右鏡頭對齊左鏡頭
    gray_l, gray_r = samples["left"].mean(axis=2), samples["right"].mean(axis=2)
    usable = ((weights["left"] > 0) & (weights["right"] > 0)
              & (gray_l > 10) & (gray_l < 245) & (gray_r > 10) & (gray_r < 245))
    gain = float(gray_l[usable].sum() / gray_r[usable].sum()) if usable.sum() > 100 else 1.0

    weight_left = (weights["left"] / total).astype(np.float32)
    blend = (samples["left"] * weight_left[..., None]
             + samples["right"] * gain * (1 - weight_left)[..., None])
    image = np.clip(np.rint(blend), 0, 255).astype(np.uint8)
    return image, {"weight_left": weight_left, "right_gain": gain}
