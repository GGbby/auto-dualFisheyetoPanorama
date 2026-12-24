"""python -m sim --params P.json --out DIR [--pano IMG | --scene features|checker]"""
import argparse
import json
import sys
from pathlib import Path

import cv2

from sim.params import load
from sim.render import render
from sim.scene import load_panorama, make_scene
from sim.truth import build_truth


def write_case(pano, params, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    images = render(pano, params)
    for name, image in {**images, "panorama": pano}.items():
        if not cv2.imwrite(str(out / f"{name}.png"), image):
            raise OSError(f"寫入失敗:{out / name}.png")
    (out / "truth.json").write_text(json.dumps(build_truth(params), indent=2), encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m sim")
    parser.add_argument("--params", help="相機參數 JSON")
    parser.add_argument("--out", help="輸出資料夾")
    parser.add_argument("--all-cases", action="store_true", help="產生 cases/ 全部案例到 cases/out/")
    parser.add_argument("--pano", help="自備 2:1 全景圖")
    parser.add_argument("--scene", choices=("features", "checker"), default="features")
    args = parser.parse_args(argv)
    if not args.all_cases and not (args.params and args.out):
        parser.error("需要 --all-cases,或同時給 --params 和 --out")
    root = Path(__file__).resolve().parent.parent / "cases"
    jobs = ([(p, root / "out" / p.stem) for p in sorted(root.glob("*.json"))]
            if args.all_cases else [(args.params, args.out)])
    try:
        pano = load_panorama(args.pano) if args.pano else make_scene(kind=args.scene)
        for params_path, out in jobs:
            write_case(pano, load(params_path), out)
            print(f"完成:{out}")
    except (ValueError, OSError) as error:
        sys.exit(f"錯誤:{error}")


if __name__ == "__main__":
    main()
