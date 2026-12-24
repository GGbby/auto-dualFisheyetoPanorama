"""profile 讀寫,格式見 docs/profile-format.md。"""
import json
import math

import numpy as np

FORMAT = "dual-fisheye-profile"
VERSION = 1
TOP_FIELDS = ("format", "version", "model", "image_size", "lenses",
              "rotation_right_to_left", "diagnostics")
LENS_FIELDS = ("center_px", "radius_px", "fov_deg")


def build_profile(image_size, lenses, rotation, diagnostics):
    return validate_profile({
        "format": FORMAT, "version": VERSION, "model": "equidistant",
        "image_size": [int(v) for v in image_size], "lenses": lenses,
        "rotation_right_to_left": np.asarray(rotation).tolist(), "diagnostics": diagnostics,
    })


def _require(mapping, fields, where):
    if not isinstance(mapping, dict):
        raise ValueError(f"{where} 必須是 JSON 物件")
    missing = [k for k in fields if k not in mapping]
    if missing:
        raise ValueError(f"{where} 缺少欄位:{', '.join(missing)}")


def _numbers(value, count, where):
    values = value if count > 1 else [value]
    if (not isinstance(values, list) or len(values) != count
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in values)):
        raise ValueError(f"{where} 必須是 {count} 個有限數值")


def validate_profile(profile):
    _require(profile, TOP_FIELDS, "profile")
    if profile["format"] != FORMAT or profile["version"] != VERSION:
        raise ValueError(f"不支援的 profile:{profile['format']!r} 版本 {profile['version']!r}")
    if profile["model"] != "equidistant":
        raise ValueError(f"不支援的鏡頭模型:{profile['model']!r}")
    _numbers(profile["image_size"], 2, "image_size")
    if not all(isinstance(v, int) and v > 0 for v in profile["image_size"]):
        raise ValueError("image_size 必須是正整數")
    _require(profile["lenses"], ("left", "right"), "lenses")
    for name in ("left", "right"):
        lens = profile["lenses"][name]
        _require(lens, LENS_FIELDS, f"lenses.{name}")
        _numbers(lens["center_px"], 2, f"{name}.center_px")
        _numbers(lens["radius_px"], 1, f"{name}.radius_px")
        _numbers(lens["fov_deg"], 1, f"{name}.fov_deg")
        if lens["radius_px"] <= 0 or not 180 < lens["fov_deg"] < 360:
            raise ValueError(f"{name}:radius_px 要大於 0,fov_deg 要在 180 到 360 之間")
    rows = profile["rotation_right_to_left"]
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("rotation_right_to_left 必須是 3x3 矩陣")
    for row in rows:
        _numbers(row, 3, "rotation_right_to_left 的列")
    matrix = np.array(rows)
    if not np.allclose(matrix @ matrix.T, np.eye(3), atol=1e-6) or np.linalg.det(matrix) < 0:
        raise ValueError("rotation_right_to_left 不是旋轉矩陣")
    return profile


def save_profile(profile, path):
    validate_profile(profile)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(profile, handle, indent=2)


def load_profile(path):
    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path} 不是合法的 JSON:{error}") from error
    return validate_profile(data)
