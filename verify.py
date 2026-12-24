"""python -m verify:對 cases/ 全部案例跑「模擬 → 校正 → 轉換」並評分。

任何一項不及格時結束碼為 1。門檻一律來自 tests/thresholds.py。
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from calib.solve import calibrate
from common.geometry import LENS_NAMES
from convert.stitch import convert
from sim.params import load
from sim.render import render
from sim.scene import make_scene
from sim.truth import build_truth
from tests.metrics import psnr, seam_step, ssim
from tests.thresholds import (CALIBRATION, CONVERSION, EASY_CASES, HARD_CASES,
                              SEAM_MAX_MEAN_DIFF)

ROOT = Path(__file__).resolve().parent
# (分數鍵, 欄名, 小數位, 越大越好)
COLUMNS = (("fov_deg", "FOV 誤差°", 3, False), ("center_px", "圓心誤差 px", 3, False),
           ("rotation_deg", "旋轉誤差°", 3, False), ("psnr_db", "PSNR dB", 2, True),
           ("ssim", "SSIM", 4, True), ("seam", "接縫差", 2, False))


def evaluate(params, pano):
    """校正只拿到兩張魚眼圖;真值只用來評分和對齊絕對朝向。"""
    truth = build_truth(params)
    images = render(pano, params)
    profile = calibrate([(images["left"], images["right"])])
    left = params["lenses"]["left"]
    result, info = convert(images["left"], images["right"], profile, pano.shape[1],
                           left["yaw_deg"], left["pitch_deg"], left["roll_deg"])
    pairs = [(profile["lenses"][n], truth["lenses"][n]) for n in LENS_NAMES]
    delta = (np.array(profile["rotation_right_to_left"])
             @ np.array(truth["rotation_right_relative_to_left"]).T)
    return {
        "fov_deg": max(abs(got["fov_deg"] - want["fov_deg"]) for got, want in pairs),
        "center_px": max(float(np.linalg.norm(np.subtract(got["center_px"], want["center_px"])))
                         for got, want in pairs),
        "rotation_deg": float(np.degrees(Rotation.from_matrix(delta).magnitude())),
        "psnr_db": psnr(result, pano),
        "ssim": ssim(result, pano),
        "seam": seam_step(result, info["weight_left"]),
    }


def limits_for(name):
    group = {**{n: "easy" for n in EASY_CASES}, **{n: "hard" for n in HARD_CASES}}.get(name)
    if group is None:
        raise ValueError(f"tests/thresholds.py 沒有案例 {name} 的門檻")
    return {**CALIBRATION[group], **CONVERSION[group], "seam": SEAM_MAX_MEAN_DIFF}


def failures(scores, limits):
    """回傳不及格的分數鍵。NaN 一律算不及格。"""
    return [key for key, _, _, higher in COLUMNS
            if not (scores[key] >= limits[key] if higher else scores[key] <= limits[key])]


def table(results):
    """results: {案例: 分數 dict 或錯誤訊息字串}。回傳 (markdown, 是否全部及格)。"""
    lines = ["| 案例 | " + " | ".join(c[1] for c in COLUMNS) + " | 結果 |",
             "|---" * (len(COLUMNS) + 2) + "|"]
    passed = bool(results)
    for name, scores in results.items():
        limits = limits_for(name)
        if isinstance(scores, str):
            passed = False
            lines.append(f"| {name} | " + "– | " * len(COLUMNS) + f"不及格:{scores} |")
            continue
        bad = failures(scores, limits)
        passed = passed and not bad
        cells = [f"{scores[key]:.{digits}f} ({'≥' if higher else '≤'}{limits[key]:g})"
                 for key, _, digits, higher in COLUMNS]
        verdict = "及格" if not bad else "不及格:" + "、".join(
            label for key, label, _, _ in COLUMNS if key in bad)
        lines.append(f"| {name} | " + " | ".join(cells) + f" | {verdict} |")
    return "\n".join(lines) + "\n", passed


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m verify")
    parser.add_argument("--seed", type=int, default=0, help="合成場景的種子")
    parser.add_argument("--out", default=str(ROOT / "cases" / "out" / "scores.md"))
    args = parser.parse_args(argv)
    pano = make_scene(seed=args.seed)
    results = {}
    for name in EASY_CASES + HARD_CASES:
        try:
            results[name] = evaluate(load(ROOT / "cases" / f"{name}.json"), pano)
        except (ValueError, OSError) as error:
            results[name] = str(error)
        print(f"完成:{name}", file=sys.stderr)
    report, passed = table(results)
    report = f"場景種子 {args.seed};括號內是門檻。\n\n{report}\n總結:{'通過' if passed else '不通過'}\n"
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(report, encoding="utf-8")
    print(report)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
