"""由一或多對雙魚眼圖求 profile。左鏡頭是旋轉參考。"""
import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from calib.circle import locate_circle
from calib.matching import dense_overlap, match_overlap, ray_residual
from calib.profile import build_profile
from common.geometry import LENS_NAMES, focal_px, lens_rotation

FOV_GUESSES_DEG = (190.0, 205.0, 220.0)
MIN_INLIERS = 40
GATES_DEG = (8.0, 3.0)  # 第一輪寬,第二輪用新模型收窄
# 圓心先驗的標準差:依圓的來源決定可信度
CENTER_PRIOR_PX = {"black": 0.5, "rim": 4.0, "manual": 4.0}
MATCH_SIGMA_PX = 0.7
NO_OVERLAP = ("兩鏡頭的重疊區對不起來。請確認每顆鏡頭的 FOV 大於 180°、左右順序正確,"
              "且重疊區有足夠紋理")


def _lenses(x, base_rotation):
    f_left, f_right, lx, ly, rx, ry = x[:6]
    rotation = Rotation.from_rotvec(x[6:9]).as_matrix() @ base_rotation
    return (f_left, lx, ly, np.eye(3)), (f_right, rx, ry, rotation)


def _fit(left, right, x, base_rotation, centers, prior_sigma):
    """穩健最佳化,逐步剔除離群配對。"""
    keep = np.ones(len(left), bool)
    for limit in (8.0, 3.0, 1.5, 1.5):
        def residual(p):
            matches = ray_residual(left[keep], right[keep], _lenses(p, base_rotation))
            prior = (p[2:6] - centers) / prior_sigma
            return np.concatenate([matches.ravel() / MATCH_SIGMA_PX, prior])

        x = least_squares(residual, x, loss="soft_l1", x_scale=[1, 1, 1, 1, 1, 1, .01, .01, .01]).x
        errors = np.linalg.norm(ray_residual(left, right, _lenses(x, base_rotation)), axis=1)
        keep = errors < limit
        if keep.sum() < MIN_INLIERS:
            raise ValueError(f"{NO_OVERLAP}(可用配對只有 {int(keep.sum())} 組)")
    return x, keep, float(np.sqrt(np.mean(errors[keep] ** 2)))


def calibrate(pairs, circles=None):
    """pairs: [(left_bgr, right_bgr), ...],同一台設備。回傳 profile dict。

    circles 可手動指定 [(cx, cy, r) 左, (cx, cy, r) 右],省略時自動偵測。
    """
    if not pairs:
        raise ValueError("至少需要一組雙魚眼影像")
    if circles is None:
        found = [[locate_circle(image, f"第 {i + 1} 組 {name}")
                  for name, image in zip(LENS_NAMES, pair)] for i, pair in enumerate(pairs)]
        methods = {method for pair in found for _, method in pair}
        source = "rim" if "rim" in methods else "black"
        circles = np.median(np.array([[circle for circle, _ in pair] for pair in found]), axis=0)
    else:
        source = "manual"
        circles = np.array(circles, float)
        if circles.shape != (2, 3) or not np.isfinite(circles).all() or (circles[:, 2] <= 8).any():
            raise ValueError("circles 必須是左右各一組 (cx, cy, r),且 r 大於 8")
        if any(image is None or image.size == 0 or image.ndim != 3 or image.shape[2] != 3
               for pair in pairs for image in pair):
            raise ValueError("空影像或不是彩色影像")
    prior_sigma = CENTER_PRIOR_PX[source]
    shapes = {image.shape[:2] for pair in pairs for image in pair}
    if len(shapes) != 1:
        raise ValueError(f"所有影像大小必須相同,得到 {sorted(shapes)}")
    radii = circles[:, 2]
    centers = circles[:, :2].ravel()
    grays = [[cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) for image in pair] for pair in pairs]
    nominal = lens_rotation("right", 0, 0, 0)

    def matches(lenses, gate):
        found = [match_overlap(pair, lenses, radii, gate) for pair in grays]
        return tuple(np.concatenate(side) for side in zip(*found))

    best, failure = None, NO_OVERLAP
    for guess in FOV_GUESSES_DEG:
        x = np.array([focal_px(radii[0], guess), focal_px(radii[1], guess), *centers, 0, 0, 0])
        try:
            # 用第一輪結果重新展開再比對一次
            for gate in GATES_DEG:
                left, right = matches(_lenses(x, nominal), gate)
                if len(left) < MIN_INLIERS:
                    raise ValueError(f"{NO_OVERLAP}(配對只有 {len(left)} 組)")
                x, keep, rms = _fit(left, right, x, nominal, centers, prior_sigma)
        except ValueError as error:
            failure = str(error)
            continue
        if best is None or keep.sum() > best[1]:
            best = (x, int(keep.sum()), rms)
        if keep.sum() >= 4 * MIN_INLIERS:
            break
    if best is None:
        raise ValueError(failure)

    x, inliers, rms = best
    # 精修:SIFT 定出初值後,改用稠密配對
    for _ in range(2):
        found = [dense_overlap(pair, _lenses(x, nominal), radii) for pair in grays]
        left, right = (np.concatenate(side) for side in zip(*found))
        if len(left) < MIN_INLIERS:
            break
        try:
            x, keep, rms = _fit(left, right, x, nominal, centers, prior_sigma)
        except ValueError:
            break  # 精修配對不可用時保留前一步結果
        inliers = int(keep.sum())
    lenses = _lenses(x, nominal)
    fovs = [float(np.degrees(2 * radius / lens[0])) for radius, lens in zip(radii, lenses)]
    if min(fovs) <= 180:
        raise ValueError(f"估計的 FOV 為 {fovs[0]:.1f}° / {fovs[1]:.1f}°,不大於 180°,沒有重疊區可校正")
    height, width = shapes.pop()
    return build_profile(
        (width, height),
        {name: {"center_px": [float(lens[1]), float(lens[2])], "radius_px": float(radius),
                "fov_deg": fov}
         for name, lens, radius, fov in zip(LENS_NAMES, lenses, radii, fovs)},
        lenses[1][3],
        {"pairs": len(pairs), "inlier_matches": inliers, "rms_px": rms, "circle_source": source},
    )
