"""python -m calib --pair L R [--pair L R ...] 或 --side-by-side IMG,--out profile.json"""
import argparse
import sys

import cv2

from calib.profile import save_profile
from calib.solve import calibrate


def _read(path):
    image = cv2.imread(path, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"讀不到影像:{path}")
    return image


def split_side_by_side(image):
    half = image.shape[1] // 2
    if image.shape[1] % 2 or half == 0:
        raise ValueError("左右併排影像的寬度必須是偶數")
    return image[:, :half], image[:, half:]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m calib")
    parser.add_argument("--pair", nargs=2, action="append", default=[], metavar=("LEFT", "RIGHT"))
    parser.add_argument("--side-by-side", action="append", default=[], metavar="IMAGE")
    parser.add_argument("--out", required=True)
    for side in ("left", "right"):
        parser.add_argument(f"--circle-{side}", nargs=3, type=float, metavar=("CX", "CY", "R"),
                            help="手動指定影像圓(左右要一起給)")
    args = parser.parse_args(argv)
    try:
        pairs = [(_read(a), _read(b)) for a, b in args.pair]
        pairs += [split_side_by_side(_read(path)) for path in args.side_by_side]
        circles = [args.circle_left, args.circle_right]
        if any(circles) and not all(circles):
            raise ValueError("--circle-left 和 --circle-right 要一起給")
        profile = calibrate(pairs, circles if all(circles) else None)
        save_profile(profile, args.out)
    except (ValueError, OSError) as error:
        sys.exit(f"錯誤:{error}")
    for name, lens in profile["lenses"].items():
        print(f"{name}: FOV {lens['fov_deg']:.2f}°,圓心 ({lens['center_px'][0]:.1f}, "
              f"{lens['center_px'][1]:.1f}),半徑 {lens['radius_px']:.1f}")
    print(f"配對 {profile['diagnostics']['inlier_matches']} 組,"
          f"誤差 {profile['diagnostics']['rms_px']:.2f} px → {args.out}")


if __name__ == "__main__":
    main()
