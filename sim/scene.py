"""合成全景:在 3D 方向上產生紋理,所以左右邊界與兩極都連續。"""
import cv2
import numpy as np

from common.geometry import equirect_to_rays


def _value_noise(points, rng, cells):
    """3D value noise,points 在 [-1,1]^3。"""
    grid = rng.random((cells + 2,) * 3).astype(np.float32)
    scaled = (points + 1) / 2 * cells
    base = np.floor(scaled).astype(np.int32)
    frac = scaled - base
    frac = frac * frac * (3 - 2 * frac)
    out = 0.0
    for corner in np.ndindex(2, 2, 2):
        index = base + corner
        weight = np.prod(np.where(corner, frac, 1 - frac), axis=-1)
        out = out + weight * grid[index[..., 0], index[..., 1], index[..., 2]]
    return out


def make_scene(height=1024, seed=0, kind="features"):
    """回傳 H x 2H BGR uint8。kind: features 或 checker。"""
    if kind not in ("features", "checker"):
        raise ValueError(f"未知的場景類型:{kind}")
    width = 2 * height
    rng = np.random.default_rng(seed)
    # 2x 超取樣抗鋸齒
    u, v = np.meshgrid(np.arange(2 * width), np.arange(2 * height))
    rays = equirect_to_rays(u, v, 2 * width, 2 * height)
    if kind == "checker":
        lon = np.arctan2(rays[..., 0], rays[..., 2])
        lat = np.arcsin(np.clip(-rays[..., 1], -1, 1))
        step = np.radians(10)
        cells = np.floor((lon + np.pi) / step) + np.floor((lat + np.pi / 2) / step)
        gray = np.where(cells.astype(int) % 2 == 0, 210.0, 45.0)
        image = np.repeat(gray[..., None], 3, axis=2)
    else:
        image = np.stack(
            [40 + 90 * _value_noise(rays, rng, 12) + 60 * _value_noise(rays, rng, 40)
             for _ in range(3)], axis=-1)
        # 隨機圓點提供清楚的角點
        centers = rng.normal(size=(1500, 3))
        centers /= np.linalg.norm(centers, axis=1, keepdims=True)
        radii = np.radians(rng.uniform(0.6, 2.5, len(centers)))
        colors = rng.uniform(0, 255, (len(centers), 3))
        flat_rays = rays.reshape(-1, 3).astype(np.float32)
        flat = image.reshape(-1, 3)
        rows = 2 * height
        for center, radius, color in zip(centers, radii, colors):
            # 只檢查圓點緯度範圍內的列
            lat = np.arcsin(-center[1])
            top = max(int((np.pi / 2 - lat - radius) / np.pi * rows) - 1, 0)
            bottom = min(int((np.pi / 2 - lat + radius) / np.pi * rows) + 2, rows)
            band = slice(top * 2 * width, bottom * 2 * width)
            inside = flat_rays[band] @ center.astype(np.float32) > np.cos(radius)
            flat[band][inside] = color
    image = cv2.resize(image.astype(np.float32), (width, height), interpolation=cv2.INTER_AREA)
    return np.clip(np.rint(image), 0, 255).astype(np.uint8)


def load_panorama(path):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"讀不到影像:{path}")
    if image.shape[1] != 2 * image.shape[0]:
        raise ValueError(f"全景長寬比必須是 2:1,得到 {image.shape[1]}x{image.shape[0]}")
    return image
