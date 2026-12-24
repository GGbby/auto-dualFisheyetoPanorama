"""網頁介面的運算部分,不依賴 Gradio。"""
import base64
import copy
import html
import json
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from calib.__main__ import split_side_by_side
from calib.profile import validate_profile
from calib.solve import calibrate
from common.geometry import LENS_NAMES
from convert.stitch import convert
from sim.params import validate
from sim.render import render
from sim.scene import make_scene
from sim.truth import build_truth

VENDOR = Path(__file__).resolve().parent / "vendor" / "pannellum"
PREVIEW_WIDTH = 2048
SIM_SIZE = 1440
SIM_RADIUS = 680
SIM_DISTANCE_M = 3.0


def read_image(path):
    """讀檔。用 imdecode,Windows 上的中文路徑也能讀。"""
    try:
        data = np.fromfile(path, np.uint8)
    except OSError as error:
        raise ValueError(f"讀不到影像:{Path(path).name}") from error
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise ValueError(f"讀不到影像:{Path(path).name}")
    return image


def read_pairs(paths):
    """每個檔案是一張左右併排的雙魚眼照片。"""
    if not paths:
        raise ValueError("請先上傳左右併排的雙魚眼照片")
    return [split_side_by_side(read_image(path)) for path in paths]


def adjust_profile(profile, fov_left=0.0, fov_right=0.0, yaw=0.0, pitch=0.0, roll=0.0,
                   left_x=0.0, left_y=0.0, right_x=0.0, right_y=0.0):
    """在校正結果上加手動微調量,回傳新的 profile。

    yaw/pitch/roll 是右鏡頭相對左鏡頭的額外旋轉(左相機座標)。
    """
    result = copy.deepcopy(validate_profile(profile))
    for name, fov, dx, dy in (("left", fov_left, left_x, left_y),
                              ("right", fov_right, right_x, right_y)):
        lens = result["lenses"][name]
        lens["fov_deg"] += float(fov)
        lens["center_px"] = [lens["center_px"][0] + float(dx), lens["center_px"][1] + float(dy)]
    delta = Rotation.from_euler("YXZ", [yaw, pitch, roll], degrees=True).as_matrix()
    result["rotation_right_to_left"] = (delta @ np.array(result["rotation_right_to_left"])).tolist()
    return validate_profile(result)


def profile_summary(profile):
    info = profile["diagnostics"]
    lines = ["| 鏡頭 | FOV° | 圓心 x | 圓心 y | 半徑 |", "|---|---|---|---|---|"]
    for name, label in zip(LENS_NAMES, ("左", "右")):
        lens = profile["lenses"][name]
        lines.append(f"| {label} | {lens['fov_deg']:.2f} | {lens['center_px'][0]:.1f} | "
                     f"{lens['center_px'][1]:.1f} | {lens['radius_px']:.1f} |")
    if "inlier_matches" in info:
        lines.append(f"\n配對 {info['inlier_matches']} 組,誤差 {info['rms_px']:.2f} px")
    return "\n".join(lines)


def stitch(left, right, profile, yaw=0.0, pitch=0.0, roll=0.0, width=PREVIEW_WIDTH):
    return convert(left, right, profile, width, yaw, pitch, roll)[0]


@lru_cache(maxsize=1)
def _viewer_assets():
    return tuple((VENDOR / name).read_text(encoding="utf-8")
                 for name in ("pannellum.js", "pannellum.css"))


def viewer_html(panorama, height=480):
    """可拖曳的 360 檢視器,全部內嵌,不連外部網站。"""
    if panorama.shape[1] > 4096:  # 超過部分顯示卡的貼圖上限
        panorama = cv2.resize(panorama, (4096, 2048), interpolation=cv2.INTER_AREA)
    ok, data = cv2.imencode(".jpg", panorama, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise ValueError("全景圖編碼失敗")
    config = json.dumps({"type": "equirectangular", "autoLoad": True,
                         "panorama": "data:image/jpeg;base64," + base64.b64encode(data).decode()})
    script, style = _viewer_assets()
    page = (f"<!doctype html><meta charset='utf-8'><style>{style}"
            "html,body,#v{margin:0;width:100%;height:100%}</style>"
            f"<div id='v'></div><script>{script}</script>"
            f"<script>pannellum.viewer('v',{config})</script>")
    return (f'<iframe title="360 預覽" style="width:100%;height:{int(height)}px;border:0" '
            f'allowfullscreen srcdoc="{html.escape(page, quote=True)}"></iframe>')


def sim_params(fov_left=190.0, fov_right=190.0, roll_right=0.0, offset=0.0, gain_right=1.0,
               noise=0.0, baseline_cm=0.0):
    lenses = {}
    for name, fov, roll, sign, gain in (("left", fov_left, 0.0, 1, 1.0),
                                        ("right", fov_right, roll_right, -1, gain_right)):
        lenses[name] = {"fov_deg": float(fov), "center_offset_px": [sign * float(offset)] * 2,
                        "radius_px": SIM_RADIUS - abs(float(offset)), "yaw_deg": 0.0,
                        "pitch_deg": 0.0, "roll_deg": float(roll),
                        "exposure_gain": float(gain), "vignetting": 0.0}
    return validate({"version": 1, "image_size": SIM_SIZE, "lenses": lenses,
                     "baseline_m": float(baseline_cm) / 100, "scene_distance_m": SIM_DISTANCE_M,
                     "noise_sigma": float(noise), "seed": 1})


@lru_cache(maxsize=1)
def _scene():
    return make_scene()


def simulate(params):
    """模擬 → 校正 → 轉換。回傳 (左右併排圖, profile, 全景, 誤差表)。校正看不到真值。"""
    images = render(_scene(), params)
    profile = calibrate([(images["left"], images["right"])])
    truth = build_truth(params)
    lines = ["| 參數 | 真值 | 校正結果 | 誤差 |", "|---|---|---|---|"]
    for name, label in zip(LENS_NAMES, ("左", "右")):
        want, got = truth["lenses"][name], profile["lenses"][name]
        lines.append(f"| {label} FOV° | {want['fov_deg']:.2f} | {got['fov_deg']:.2f} | "
                     f"{abs(got['fov_deg'] - want['fov_deg']):.2f} |")
        distance = np.linalg.norm(np.subtract(got["center_px"], want["center_px"]))
        lines.append(f"| {label}圓心 px | {want['center_px'][0]:.1f}, {want['center_px'][1]:.1f} | "
                     f"{got['center_px'][0]:.1f}, {got['center_px'][1]:.1f} | {distance:.2f} |")
    delta = (np.array(profile["rotation_right_to_left"])
             @ np.array(truth["rotation_right_relative_to_left"]).T)
    angle = np.degrees(Rotation.from_matrix(delta).magnitude())
    lines.append(f"| 右鏡頭相對旋轉° | – | – | {angle:.3f} |")
    panorama = stitch(images["left"], images["right"], profile)
    side_by_side = np.hstack([images["left"], images["right"]])
    return side_by_side, profile, panorama, "\n".join(lines)
