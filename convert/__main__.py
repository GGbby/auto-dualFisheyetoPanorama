"""python -m convert --profile P.json (--pair L R | --side-by-side IMG) --out pano.jpg"""
import argparse
import sys

from calib.__main__ import _read, split_side_by_side
from calib.profile import load_profile
from convert.output import save_panorama
from convert.stitch import convert


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m convert")
    parser.add_argument("--profile", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pair", nargs=2, metavar=("LEFT", "RIGHT"))
    source.add_argument("--side-by-side", metavar="IMAGE")
    parser.add_argument("--out", required=True, help=".jpg(含 360 metadata)或 .png")
    parser.add_argument("--width", type=int, help="全景寬度(高度為一半)")
    for name in ("yaw", "pitch", "roll"):
        parser.add_argument(f"--{name}", type=float, default=0.0)
    args = parser.parse_args(argv)
    try:
        left, right = ([_read(p) for p in args.pair] if args.pair
                       else split_side_by_side(_read(args.side_by_side)))
        image, info = convert(left, right, load_profile(args.profile), args.width,
                              args.yaw, args.pitch, args.roll)
        tagged = save_panorama(image, args.out)
    except (ValueError, OSError) as error:
        sys.exit(f"錯誤:{error}")
    print(f"{image.shape[1]}x{image.shape[0]},右鏡頭曝光倍率 {info['right_gain']:.3f},"
          f"{'含' if tagged else '不含'} 360 metadata → {args.out}")


if __name__ == "__main__":
    main()
