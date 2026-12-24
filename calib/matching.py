"""把兩鏡頭的重疊區展成長條(赤道在重疊圈上,變形很小),做 SIFT 比對。"""
import cv2
import numpy as np

from common.geometry import fisheye_to_rays, rays_to_fisheye

PX_PER_DEG = 8
POLAR_RANGE_DEG = (70, 110)
PAD = 64
RATIO = 0.85
DENOISE_SIGMA = 0.3
FLOW_STEP = 4
FLOW_MARGIN = 15
FLOW_MAX_PX = 8


def _strip_rays(x, y):
    """長條像素轉成左相機座標方向:x 是繞 z 軸方位角,y 是與 +z 的夾角。"""
    azimuth = np.radians((x + 0.5) / PX_PER_DEG)
    polar = np.radians(POLAR_RANGE_DEG[0] + (y + 0.5) / PX_PER_DEG)
    return np.stack([np.sin(polar) * np.cos(azimuth), np.sin(polar) * np.sin(azimuth),
                     np.cos(polar)], axis=-1)


def _to_fisheye(rays, lens):
    """lens: (f, cx, cy, R_cam_to_left)。"""
    f, cx, cy, rotation = lens
    u, v, _ = rays_to_fisheye(rays @ rotation, f, cx, cy)
    return u, v


def _strip(gray, lens, radius):
    """回傳 (長條影像, 有效遮罩),左右各多繞 PAD 像素。"""
    width = 360 * PX_PER_DEG
    height = (POLAR_RANGE_DEG[1] - POLAR_RANGE_DEG[0]) * PX_PER_DEG
    x, y = np.meshgrid(np.arange(-PAD, width + PAD), np.arange(height))
    u, v = _to_fisheye(_strip_rays(x, y), lens)
    strip = cv2.remap(gray, u.astype(np.float32), v.astype(np.float32), cv2.INTER_CUBIC)
    strip = cv2.GaussianBlur(strip, (0, 0), DENOISE_SIGMA)
    mask = (np.hypot(u - lens[1], v - lens[2]) < radius - 4).astype(np.uint8) * 255
    return strip, mask


def _features(gray, lens, radius):
    width = 360 * PX_PER_DEG
    strip, mask = _strip(gray, lens, radius)
    sift = cv2.SIFT_create(contrastThreshold=0.005)
    keypoints, descriptors = sift.detectAndCompute(strip, mask)
    if descriptors is None or not keypoints:
        return np.empty((0, 2)), np.empty((0, 128), np.float32)
    points = np.array([k.pt for k in keypoints]) - [PAD, 0]
    keep = (points[:, 0] >= 0) & (points[:, 0] < width)
    return points[keep], descriptors[keep]


def match_overlap(grays, lenses, radii, gate_deg):
    """回傳 (左像素 Nx2, 右像素 Nx2)。只在目前模型預期位置的 gate_deg 內找配對。"""
    (pl, dl), (pr, dr) = (_features(g, l, r) for g, l, r in zip(grays, lenses, radii))
    empty = np.empty((0, 2)), np.empty((0, 2))
    if not len(pl) or not len(pr):
        return empty
    near = (_strip_rays(*pl.T) @ _strip_rays(*pr.T).T > np.cos(np.radians(gate_deg)))
    near = near.astype(np.uint8)
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    back = {m[0].queryIdx: m[0].trainIdx for m in matcher.knnMatch(dr, dl, k=1, mask=near.T) if m}
    pairs = []
    for candidates in matcher.knnMatch(dl, dr, k=2, mask=near):
        if not candidates:
            continue
        best = candidates[0]
        distinct = len(candidates) < 2 or best.distance < RATIO * candidates[1].distance
        if distinct and back.get(best.trainIdx) == best.queryIdx:
            pairs.append((best.queryIdx, best.trainIdx))
    if not pairs:
        return empty
    left, right = (np.array(side) for side in zip(*pairs))
    return tuple(np.stack(_to_fisheye(_strip_rays(*p.T), lens), axis=1)
                 for p, lens in ((pl[left], lenses[0]), (pr[right], lenses[1])))


def dense_overlap(grays, lenses, radii):
    """用目前模型展開後的殘餘位移做稠密配對(LK 光流),回傳格式同 match_overlap。"""
    (left, ml), (right, mr) = (_strip(g, l, r) for g, l, r in zip(grays, lenses, radii))
    valid = cv2.erode(ml & mr, np.ones((FLOW_MARGIN, FLOW_MARGIN), np.uint8))
    if not valid.any():
        return np.empty((0, 2)), np.empty((0, 2))
    # 先拉平兩邊曝光差,光流假設亮度一致
    gain = left[valid > 0].mean() / max(right[valid > 0].mean(), 1.0)
    right = np.clip(right * gain, 0, 255).astype(np.uint8)
    height, width = left.shape
    y, x = np.mgrid[0:height:FLOW_STEP, PAD:width - PAD:FLOW_STEP]
    inside = valid[y, x] > 0
    start = np.stack([x[inside], y[inside]], axis=1).astype(np.float32)
    if not len(start):
        return np.empty((0, 2)), np.empty((0, 2))
    options = {"winSize": (FLOW_MARGIN, FLOW_MARGIN), "maxLevel": 2,
               "criteria": (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
               "minEigThreshold": 1e-3}
    end, found, _ = cv2.calcOpticalFlowPyrLK(left, right, start, None, **options)
    back, found_back, _ = cv2.calcOpticalFlowPyrLK(right, left, end, None, **options)
    keep = ((found[:, 0] == 1) & (found_back[:, 0] == 1)
            & (np.linalg.norm(back - start, axis=1) < 0.2)
            & (np.linalg.norm(end - start, axis=1) < FLOW_MAX_PX))
    return tuple(np.stack(_to_fisheye(_strip_rays(*(p[keep] - [PAD, 0]).T), lens), axis=1)
                 for p, lens in ((start, lenses[0]), (end, lenses[1])))


def ray_residual(left_px, right_px, lenses):
    """同一場景點在兩鏡頭推得的方向差,換算成像素。"""
    rays = []
    for points, (f, cx, cy, rotation) in zip((left_px, right_px), lenses):
        cam, _ = fisheye_to_rays(points[:, 0], points[:, 1], f, cx, cy)
        rays.append(cam @ rotation.T)
    return (rays[0] - rays[1]) * (lenses[0][0] + lenses[1][0]) / 2
