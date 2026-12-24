"""偵測魚眼影像圓。"""
import warnings

import cv2
import numpy as np
from scipy.optimize import least_squares
from skimage.measure import CircleModel, ransac

BLACK_LEVEL = 6
# 鏡筒反光時的邊緣搜尋(半徑以影像短邊為單位)
RIM_RANGE = (0.40, 0.58)
RIM_DROPS = (8, 16, 24)  # 8 px 內至少變暗多少;不同設備邊緣軟硬不同,逐一嘗試
# 貼合容許誤差:影像短邊的 1.2%,最多 10 px(真實鏡頭邊緣是柔的)
RIM_TOLERANCE = 0.012
RIM_TOLERANCE_MAX_PX = 10.0
# 圓外必須是暗的鏡筒:比較邊緣內外兩圈(距離以短邊為單位)的亮度中位數
RIM_INSIDE_BAND = (-0.06, -0.03)
RIM_OUTSIDE_BAND = (0.02, 0.05)
RIM_OUTSIDE_MAX = 80
RIM_MIN_CONTRAST = 20
RIM_MIN_INLIERS = 0.35
RIM_MIN_SIZE = 256     # 影像太小時容許誤差相對過大,無法和方形區分
RIM_MIN_COVERAGE = 0.75
RIM_ANGLES = 720
RIM_SECTORS = 36


def _black_background(image, name):
    """影像圓外是純黑時的偵測(較準)。"""
    if image is None or image.size == 0:
        raise ValueError(f"{name}:空影像")
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"{name}:需要 3 通道彩色影像")
    gray = cv2.medianBlur(image.max(axis=2), 3)
    mask = (gray > BLACK_LEVEL).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise ValueError(f"{name}:整張是黑的,找不到圓形影像區")
    contour = max(contours, key=cv2.contourArea)
    points = contour.reshape(-1, 2).astype(float)
    height, width = gray.shape
    border = ((points[:, 0] <= 0) | (points[:, 1] <= 0)
              | (points[:, 0] >= width - 1) | (points[:, 1] >= height - 1))
    points = points[~border]
    if len(points) < 100:
        raise ValueError(f"{name}:找不到圓形影像區(沒有黑色外圍或影像區太小)")

    (x0, y0), r0 = cv2.minEnclosingCircle(contour)

    def residual(p):
        return np.hypot(points[:, 0] - p[0], points[:, 1] - p[1]) - p[2]

    cx, cy, radius = least_squares(residual, [x0, y0, r0], loss="soft_l1").x
    on_circle = np.mean(np.abs(residual((cx, cy, radius))) < 2.0)
    fill = cv2.contourArea(contour) / (np.pi * radius ** 2)
    if on_circle < 0.9 or not 0.95 <= fill <= 1.05:
        raise ValueError(f"{name}:影像區不是圓形(邊緣吻合 {on_circle:.0%},面積比 {fill:.2f})")
    return float(cx), float(cy), float(radius)


def _rim(image):
    """圓外有暗灰鏡筒時:每個角度由外往內找第一個明顯亮度落差,再用 RANSAC 配圓。

    找不到夠完整的圓回傳 None。
    """
    gray = cv2.GaussianBlur(image.max(axis=2).astype(np.float32), (0, 0), 1.5)
    height, width = gray.shape
    cx, cy = (width - 1) / 2, (height - 1) / 2
    angles = np.linspace(0, 2 * np.pi, RIM_ANGLES, endpoint=False)
    radii = np.arange(*(min(height, width) * np.array(RIM_RANGE)))
    if min(height, width) < RIM_MIN_SIZE:
        return None
    xs = (cx + np.outer(np.cos(angles), radii)).astype(np.float32)
    ys = (cy + np.outer(np.sin(angles), radii)).astype(np.float32)
    profile = cv2.remap(gray, xs, ys, cv2.INTER_LINEAR, borderValue=-1)
    drop = profile[:, :-8] - profile[:, 8:]
    drop[(profile[:, :-8] < 0) | (profile[:, 8:] < 0)] = 0
    # 挑貼合點最多的結果
    fits = [_fit_rim(gray, drop, level, radii, angles, (cx, cy)) for level in RIM_DROPS]
    fits = [fit for fit in fits if fit is not None]
    return max(fits)[1] if fits else None


def _fit_rim(gray, drop, level, radii, angles, start):
    """用一個落差門檻配圓,回傳 (貼合點數, 圓) 或 None。"""
    cx, cy = start
    height, width = gray.shape
    tolerance = min(RIM_TOLERANCE * min(height, width), RIM_TOLERANCE_MAX_PX)
    points = []
    for angle, row in zip(angles, drop):
        hits = np.nonzero(row > level)[0]
        if not len(hits):
            continue
        i = hits[-1]
        while i > 0 and row[i - 1] > row[i]:
            i -= 1
        radius = radii[i] + 4
        points.append((cx + radius * np.cos(angle), cy + radius * np.sin(angle)))
    if len(points) < RIM_ANGLES / 2:
        return None
    with warnings.catch_warnings():
        # scikit-image 內部呼叫了 SciPy 即將移除的函式
        warnings.simplefilter("ignore", DeprecationWarning)
        model, inliers = ransac(np.array(points), CircleModel, min_samples=3,
                                residual_threshold=tolerance, max_trials=1000, rng=0)
    if model is None or inliers.sum() < RIM_ANGLES * RIM_MIN_INLIERS:
        return None
    (x, y), radius = model.center, model.radius
    # 貼合的點要分布在大部分圓周,否則只是碰巧對上幾段弧(例如方形)
    dx, dy = (np.array(points)[inliers] - (x, y)).T
    sectors = np.unique(((np.arctan2(dy, dx) + np.pi) / (2 * np.pi) * RIM_SECTORS).astype(int)
                        % RIM_SECTORS)
    # 圓可能比畫面大(上下左右被裁掉),只要求畫面內看得到的部分
    around = (np.arange(RIM_SECTORS) + 0.5) / RIM_SECTORS * 2 * np.pi - np.pi
    px, py = x + radius * np.cos(around), y + radius * np.sin(around)
    visible = np.nonzero((px >= 0) & (px <= width - 1) & (py >= 0) & (py <= height - 1))[0]
    covered = len(np.intersect1d(sectors, visible))
    if len(visible) < RIM_SECTORS / 2 or covered < len(visible) * RIM_MIN_COVERAGE:
        return None
    inside = _band_median(gray, (x, y), radius, RIM_INSIDE_BAND)
    outside = _band_median(gray, (x, y), radius, RIM_OUTSIDE_BAND)
    if (inside is None or outside is None or outside > RIM_OUTSIDE_MAX
            or inside - outside < RIM_MIN_CONTRAST):
        return None
    return int(inliers.sum()), (float(x), float(y), float(radius))


def _band_median(gray, center, radius, band):
    """圓周外一圈環帶在畫面內像素的亮度中位數;完全在畫面外回傳 None。"""
    height, width = gray.shape
    short = min(height, width)
    y, x = np.ogrid[0:height, 0:width]
    offset = (np.hypot(x - center[0], y - center[1]) - radius) / short
    values = gray[(offset >= band[0]) & (offset <= band[1])]
    return float(np.median(values)) if values.size else None


def locate_circle(image, name="影像"):
    """回傳 ((cx, cy, radius), 方法);方法是 "black" 或 "rim"。"""
    try:
        return _black_background(image, name), "black"
    except ValueError:
        if image is None or image.size == 0 or image.ndim != 3 or image.shape[2] != 3:
            raise
        circle = _rim(image)
        if circle is None:
            raise
        return circle, "rim"


def detect_circle(image, name="影像"):
    """回傳 (cx, cy, radius);不是圓形影像區就丟 ValueError。"""
    return locate_circle(image, name)[0]
