"""相機參數 JSON 的讀取與檢查。"""
import json
import math

LENS_FIELDS = ("fov_deg", "center_offset_px", "radius_px", "yaw_deg", "pitch_deg", "roll_deg",
               "exposure_gain", "vignetting")
TOP_FIELDS = ("version", "image_size", "lenses", "baseline_m", "scene_distance_m",
              "noise_sigma", "seed")


def _require(mapping, fields, where):
    if not isinstance(mapping, dict):
        raise ValueError(f"{where} 必須是 JSON 物件")
    missing = [k for k in fields if k not in mapping]
    if missing:
        raise ValueError(f"{where} 缺少欄位:{', '.join(missing)}")


def _number(value, name, low=-math.inf, high=math.inf):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    if not ok or not low <= value <= high:
        raise ValueError(f"{name} 必須是 {low} 到 {high} 之間的數值,得到 {value!r}")


def validate(params):
    _require(params, TOP_FIELDS, "參數檔")
    if params["version"] != 1:
        raise ValueError(f"不支援的參數版本:{params['version']!r}")
    size = params["image_size"]
    if not isinstance(size, int) or not 64 <= size <= 8192:
        raise ValueError(f"image_size 必須是 64 到 8192 的整數,得到 {size!r}")
    if not isinstance(params["seed"], int) or params["seed"] < 0:
        raise ValueError("seed 必須是非負整數")
    _number(params["baseline_m"], "baseline_m", 0)
    _number(params["scene_distance_m"], "scene_distance_m", 0.01)
    if params["scene_distance_m"] <= params["baseline_m"] / 2:
        raise ValueError("scene_distance_m 必須大於 baseline_m 的一半")
    _number(params["noise_sigma"], "noise_sigma", 0, 255)
    _require(params["lenses"], ("left", "right"), "lenses")
    for name in ("left", "right"):
        lens = params["lenses"][name]
        _require(lens, LENS_FIELDS, f"lenses.{name}")
        _number(lens["fov_deg"], f"{name}.fov_deg", 1, 359)
        _number(lens["radius_px"], f"{name}.radius_px", 8)
        for key in ("yaw_deg", "pitch_deg", "roll_deg"):
            _number(lens[key], f"{name}.{key}", -180, 180)
        _number(lens["exposure_gain"], f"{name}.exposure_gain", 0.01, 100)
        _number(lens["vignetting"], f"{name}.vignetting", 0, 1)
        offset = lens["center_offset_px"]
        if not isinstance(offset, list) or len(offset) != 2:
            raise ValueError(f"{name}.center_offset_px 必須是 [dx, dy]")
        for value in offset:
            _number(value, f"{name}.center_offset_px")
            if abs(value) + lens["radius_px"] > (size - 1) / 2:
                raise ValueError(f"{name} 的影像圓超出 {size}x{size} 影像")
    return params


def load(path):
    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path} 不是合法的 JSON:{error}") from error
    return validate(data)


def lens_center(lens, size):
    return ((size - 1) / 2 + lens["center_offset_px"][0],
            (size - 1) / 2 + lens["center_offset_px"][1])
