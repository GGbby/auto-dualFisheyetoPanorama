"""校正只看魚眼圖;轉換結果和模擬器的輸入全景比較。

只從影像無法得知整組裝置的絕對朝向,所以把模擬器輸入的左鏡頭 yaw/pitch/roll
交給 convert 對齊座標。其他參數一律來自校正出的 profile。
"""
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from calib.__main__ import split_side_by_side
from calib.solve import calibrate
from convert.__main__ import main as convert_main
from convert.output import save_panorama
from convert.stitch import convert, default_width
from sim.params import load
from sim.render import render
from tests.metrics import psnr, seam_step, ssim
from tests.test_calib import CASES, calibrated, scene
from tests.thresholds import CONVERSION, EASY_CASES, HARD_CASES, SEAM_MAX_MEAN_DIFF


@lru_cache(maxsize=None)
def rendered(name):
    return render(scene(), load(CASES / f"{name}.json"))


def stitched(name):
    lens = load(CASES / f"{name}.json")["lenses"]["left"]
    images = rendered(name)
    return convert(images["left"], images["right"], calibrated(name)[1], scene().shape[1],
                   lens["yaw_deg"], lens["pitch_deg"], lens["roll_deg"])


class QualityTest(unittest.TestCase):
    def check(self, names, limits):
        for name in names:
            with self.subTest(name):
                image, info = stitched(name)
                self.assertEqual(image.shape, scene().shape)
                self.assertGreaterEqual(psnr(image, scene()), limits["psnr_db"])
                self.assertGreaterEqual(ssim(image, scene()), limits["ssim"])
                self.assertLessEqual(seam_step(image, info["weight_left"]), SEAM_MAX_MEAN_DIFF)

    def test_easy_cases(self):
        self.check(EASY_CASES, CONVERSION["easy"])

    def test_hard_cases(self):
        self.check(HARD_CASES, CONVERSION["hard"])

    def test_exposure_compensation(self):
        # 模擬器右鏡頭曝光為左鏡頭的 0.85 倍
        self.assertAlmostEqual(stitched("case5_noise_exposure")[1]["right_gain"], 1 / 0.85,
                               delta=0.02)
        self.assertAlmostEqual(stitched("case1_ideal")[1]["right_gain"], 1.0, delta=0.01)

    def test_seam_metric_detects_step(self):
        flat = np.full((100, 200, 3), 100, np.uint8)
        flat[:, 100:] = 120
        weight = np.zeros((100, 200))
        weight[:, :100] = 1
        self.assertAlmostEqual(seam_step(flat, weight), 20, delta=0.01)

    def test_reproducible(self):
        np.testing.assert_array_equal(stitched("case1_ideal")[0], stitched("case1_ideal")[0])


class MultiInputTest(unittest.TestCase):
    def test_multiple_pairs(self):
        images = rendered("case1_ideal")
        pair = (images["left"], images["right"])
        profile = calibrate([pair, pair])
        self.assertEqual(profile["diagnostics"]["pairs"], 2)
        for lens in profile["lenses"].values():
            self.assertAlmostEqual(lens["fov_deg"], 190, delta=0.5)

    def test_split_side_by_side(self):
        image = np.arange(24, dtype=np.uint8).reshape(2, 4, 3)
        left, right = split_side_by_side(image)
        np.testing.assert_array_equal(left, image[:, :2])
        np.testing.assert_array_equal(right, image[:, 2:])
        with self.assertRaises(ValueError):
            split_side_by_side(np.zeros((2, 3, 3), np.uint8))


class OutputTest(unittest.TestCase):
    def test_xmp(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "p.jpg"
            self.assertTrue(save_panorama(scene(), path))
            data = path.read_bytes()
            self.assertIn(b'GPano:ProjectionType="equirectangular"', data)
            self.assertIn(b'GPano:FullPanoWidthPixels="2048"', data)
            with Image.open(path) as image:
                self.assertEqual(image.size, (2048, 1024))
            self.assertFalse(save_panorama(scene(), Path(tmp) / "p.png"))
            with self.assertRaises(ValueError):
                save_panorama(scene(), Path(tmp) / "p.bmp")

    def test_command_line(self):
        from calib.profile import save_profile
        images = rendered("case1_ideal")
        profile = calibrated("case1_ideal")[1]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            save_profile(profile, tmp / "p.json")
            save_panorama(np.hstack([images["left"], images["right"]]), tmp / "dual.png")
            convert_main(["--profile", str(tmp / "p.json"), "--side-by-side",
                          str(tmp / "dual.png"), "--out", str(tmp / "out.jpg")])
            with Image.open(tmp / "out.jpg") as image:
                self.assertEqual(image.width, 2 * image.height)
                self.assertEqual(image.width, default_width(profile))


class ErrorTest(unittest.TestCase):
    def test_bad_inputs(self):
        images = rendered("case1_ideal")
        profile = calibrated("case1_ideal")[1]
        left, right = images["left"], images["right"]
        for bad, message in ((None, "空影像"), (np.zeros((0, 0, 3), np.uint8), "空影像"),
                             (left[:100, :100], "大小")):
            with self.assertRaisesRegex(ValueError, message):
                convert(bad, right, profile)
        with self.assertRaisesRegex(ValueError, "寬度"):
            convert(left, right, profile, 101)
        broken = {k: v for k, v in profile.items() if k != "lenses"}
        with self.assertRaisesRegex(ValueError, "lenses"):
            convert(left, right, broken)


if __name__ == "__main__":
    unittest.main()
