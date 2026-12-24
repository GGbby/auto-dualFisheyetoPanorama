import copy
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from sim.__main__ import write_case
from sim.params import load, validate
from sim.render import render
from sim.scene import load_panorama, make_scene
from tests.thresholds import EASY_CASES, HARD_CASES

CASES = Path(__file__).resolve().parent.parent / "cases"


def small_params(**top):
    params = load(CASES / "case1_ideal.json")
    params["image_size"] = 201
    for lens in params["lenses"].values():
        lens["radius_px"] = 95  # 每度 1 px
    params.update(top)
    return params


def color_panorama():
    """四個經度象限各一色(BGR)。"""
    pano = np.zeros((180, 360, 3), np.uint8)
    pano[:, 135:225] = (0, 0, 255)    # 前:紅
    pano[:, 225:315] = (0, 255, 0)    # 右:綠
    pano[:, 45:135] = (255, 0, 0)     # 左:藍
    pano[:, 315:] = pano[:, :45] = (255, 255, 255)  # 後:白
    return pano


class RenderTest(unittest.TestCase):
    def assert_pixel(self, image, u, v, color):
        np.testing.assert_allclose(image[v, u].astype(int), color, atol=1)

    def test_directions(self):
        out = render(color_panorama(), small_params())
        left, right = out["left"], out["right"]
        self.assert_pixel(left, 100, 100, (0, 0, 255))
        self.assert_pixel(left, 170, 100, (0, 255, 0))      # 右側 70 度
        self.assert_pixel(left, 30, 100, (255, 0, 0))
        self.assert_pixel(right, 100, 100, (255, 255, 255))
        self.assert_pixel(right, 170, 100, (255, 0, 0))     # 後鏡頭的右方是世界左方
        self.assert_pixel(right, 30, 100, (0, 255, 0))

    def test_outside_circle_black(self):
        left = render(color_panorama(), small_params())["left"]
        self.assertEqual(int(left[0, 0].sum()), 0)
        self.assertEqual(int(left[100, 198].sum()), 0)
        self.assertGreater(int(left[100, 193].sum()), 0)

    def test_center_offset(self):
        params = small_params()
        params["lenses"]["left"].update(center_offset_px=[4, -3], radius_px=90)
        left = render(color_panorama(), params)["left"]
        rows, cols = np.nonzero(left.sum(axis=2) > 300)
        self.assertAlmostEqual((cols.min() + cols.max()) / 2, 104, delta=1)
        self.assertAlmostEqual((rows.min() + rows.max()) / 2, 97, delta=1)

    def test_exposure_and_vignetting(self):
        params = small_params()
        params["lenses"]["left"].update(exposure_gain=0.5, vignetting=0.4)
        left = render(color_panorama(), params)["left"]
        self.assertAlmostEqual(int(left[100, 100, 2]), 128, delta=1)
        # θ = 47.5 度為半個 FOV:255 * (1 - 0.4 * 0.25) * 0.5
        self.assertAlmostEqual(int(left[53, 100, 2]), 115, delta=2)

    def test_parallax_shift(self):
        # 距離 3 m、基線 0.6 m,左鏡頭在 z=+0.3。全景 λ=45 度的點是 (2.121, 0, 2.121),
        # 從鏡頭看的 θ = atan2(2.121, 1.821) = 49.35 度,即中心右方 49.35 px。
        pano = np.zeros((180, 360, 3), np.uint8)
        pano[:, :225] = 255  # λ < 45 度為白
        edge = lambda img: int(np.argmax(img[100, 100:, 0] < 128))
        self.assertAlmostEqual(edge(render(pano, small_params())["left"]), 45, delta=1)
        self.assertAlmostEqual(edge(render(pano, small_params(baseline_m=0.6))["left"]), 49.35,
                               delta=1)

    def test_noise_reproducible(self):
        pano = color_panorama()
        a = render(pano, small_params(noise_sigma=3.0, seed=7))
        b = render(pano, small_params(noise_sigma=3.0, seed=7))
        c = render(pano, small_params(noise_sigma=3.0, seed=8))
        np.testing.assert_array_equal(a["left"], b["left"])
        self.assertFalse(np.array_equal(a["left"], c["left"]))

    def test_scene_reproducible(self):
        for kind in ("features", "checker"):
            a, b = make_scene(64, 3, kind), make_scene(64, 3, kind)
            self.assertEqual(a.shape, (64, 128, 3))
            np.testing.assert_array_equal(a, b)
            self.assertGreater(a.std(), 20)


class CaseTest(unittest.TestCase):
    def test_all_cases_valid(self):
        for name in EASY_CASES + HARD_CASES:
            with self.subTest(name):
                load(CASES / f"{name}.json")

    def test_case_features(self):
        """每個案例必須真的具備使用者要求的特徵,其他欄位維持理想值。"""
        ideal = dict(fov_deg=190, center_offset_px=[0, 0], radius_px=680, yaw_deg=0,
                     pitch_deg=0, roll_deg=0, exposure_gain=1.0, vignetting=0.0)
        expected = {
            "case1_ideal": ({}, {}, {}),
            "case2_center_offset": ({"center_offset_px": [12, -8]},
                                    {"center_offset_px": [-10, 14]}, {}),
            "case3_different_fov": ({"fov_deg": 185}, {"fov_deg": 195}, {}),
            "case4_roll": ({"roll_deg": 1.5}, {"roll_deg": 2.0}, {}),
            "case5_noise_exposure": ({}, {"exposure_gain": 0.85}, {"noise_sigma": 3.0}),
            "case6_parallax": ({}, {}, {"baseline_m": 0.03}),
        }
        for name, (left, right, top) in expected.items():
            with self.subTest(name):
                params = load(CASES / f"{name}.json")
                self.assertEqual(params["lenses"]["left"], {**ideal, **left})
                self.assertEqual(params["lenses"]["right"], {**ideal, **right})
                self.assertEqual(params["noise_sigma"], top.get("noise_sigma", 0))
                self.assertEqual(params["baseline_m"], top.get("baseline_m", 0))
                self.assertGreaterEqual(params["scene_distance_m"], 3)

    def test_writes_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_case(color_panorama(), small_params(), tmp)
            truth = json.loads((Path(tmp) / "truth.json").read_text(encoding="utf-8"))
            self.assertEqual(truth["lenses"]["left"]["center_px"], [100, 100])
            self.assertAlmostEqual(truth["lenses"]["right"]["focal_px"], 180 / np.pi)
            for name in ("left", "right", "panorama"):
                self.assertTrue((Path(tmp) / f"{name}.png").is_file())


class ErrorTest(unittest.TestCase):
    def test_missing_field(self):
        params = small_params()
        del params["lenses"]["right"]["fov_deg"]
        with self.assertRaisesRegex(ValueError, "fov_deg"):
            validate(params)

    def test_bad_values(self):
        for key, value in (("fov_deg", 0), ("radius_px", 500), ("center_offset_px", [1])):
            params = copy.deepcopy(small_params())
            params["lenses"]["left"][key] = value
            with self.subTest(key), self.assertRaises(ValueError):
                validate(params)

    def test_bad_panorama(self):
        with self.assertRaisesRegex(ValueError, "2:1"):
            render(np.zeros((10, 10, 3), np.uint8), small_params())
        for bad in (None, np.zeros((0, 0, 3), np.uint8), np.zeros((10, 20, 4), np.uint8)):
            with self.assertRaises(ValueError):
                render(bad, small_params())
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(ValueError, "讀不到"):
            load_panorama(Path(tmp) / "missing.png")


if __name__ == "__main__":
    unittest.main()
