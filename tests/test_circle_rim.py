"""圓外有暗灰鏡筒(真實鏡頭常見)時的圓偵測與手動指定。期望值是畫圖時的參數。"""
import unittest

import cv2
import numpy as np

from calib.circle import locate_circle
from calib.solve import calibrate
from tests.test_calib import scene
from tests.test_convert import rendered

SIZE = 800


def barrel_image(cx, cy, radius):
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    r = np.hypot(x - cx, y - cy)
    rng = np.random.default_rng(0)
    inside = cv2.GaussianBlur(rng.uniform(60, 250, (SIZE, SIZE)).astype(np.float32), (0, 0), 4)
    gray = np.where(r <= radius, inside, 30.0).astype(np.float32)
    gray = cv2.GaussianBlur(gray, (0, 0), 3)
    return np.repeat(np.rint(gray).astype(np.uint8)[..., None], 3, axis=2)


class RimTest(unittest.TestCase):
    def test_gray_surround(self):
        circle, method = locate_circle(barrel_image(410, 385, 390))
        self.assertEqual(method, "rim")
        np.testing.assert_allclose(circle, (410, 385, 390), atol=4)

    def test_circle_larger_than_frame(self):
        circle, method = locate_circle(barrel_image(402, 396, 422))
        self.assertEqual(method, "rim")
        np.testing.assert_allclose(circle, (402, 396, 422), atol=4)

    def test_black_surround_keeps_precise_method(self):
        self.assertEqual(locate_circle(rendered("case1_ideal")["left"])[1], "black")

    def test_squares_still_rejected(self):
        for low, high in ((50, 350), (20, 380)):
            square = np.zeros((400, 400, 3), np.uint8)
            square[low:high, low:high] = 128
            with self.subTest(low), self.assertRaisesRegex(ValueError, "圓形"):
                locate_circle(square)

    def test_squares_of_many_sizes_rejected(self):
        for size in (100, 200, 256, 300, 400, 800, 1520):
            for fraction in np.arange(0.38, 0.50, 0.01):
                half, mid = int(size * fraction), size // 2
                square = np.zeros((size, size, 3), np.uint8)
                square[mid - half:mid + half, mid - half:mid + half] = 255
                with self.subTest(size=size, fraction=round(float(fraction), 2)), \
                        self.assertRaises(ValueError):
                    locate_circle(square)

    def test_full_frame_texture_rejected(self):
        noise = np.random.default_rng(0).integers(0, 256, (800, 1200, 3), dtype=np.uint8)
        for image in (noise, scene()[:800, :1200]):
            with self.assertRaisesRegex(ValueError, "圓形"):
                locate_circle(image)


class ManualCircleTest(unittest.TestCase):
    def test_manual(self):
        images = rendered("case1_ideal")
        pair = [(images["left"], images["right"])]
        profile = calibrate(pair, [(719.5, 719.5, 680)] * 2)
        self.assertEqual(profile["diagnostics"]["circle_source"], "manual")
        for lens in profile["lenses"].values():
            self.assertAlmostEqual(lens["fov_deg"], 190, delta=0.5)

    def test_bad_manual(self):
        images = rendered("case1_ideal")
        pair = [(images["left"], images["right"])]
        for bad in ([(1, 2, 3)], [(719.5, 719.5, 0)] * 2, [(float("nan"), 1, 680)] * 2):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "circles"):
                calibrate(pair, bad)


if __name__ == "__main__":
    unittest.main()
