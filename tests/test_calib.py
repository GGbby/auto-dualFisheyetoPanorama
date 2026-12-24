"""真值只來自模擬器的輸入參數(sim.truth),不取自校正輸出。"""
import copy
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from calib.circle import detect_circle
from calib.profile import load_profile, save_profile, validate_profile
from calib.solve import calibrate
from sim.params import load
from sim.render import render
from sim.scene import make_scene
from sim.truth import build_truth
from tests.thresholds import CALIBRATION, EASY_CASES, HARD_CASES

CASES = Path(__file__).resolve().parent.parent / "cases"


@lru_cache(maxsize=None)
def scene():
    return make_scene()


@lru_cache(maxsize=None)
def calibrated(name):
    params = load(CASES / f"{name}.json")
    images = render(scene(), params)
    return build_truth(params), calibrate([(images["left"], images["right"])])


class AccuracyTest(unittest.TestCase):
    def check(self, names, limits):
        for name in names:
            with self.subTest(name):
                truth, profile = calibrated(name)
                for side in ("left", "right"):
                    got, want = profile["lenses"][side], truth["lenses"][side]
                    self.assertLessEqual(abs(got["fov_deg"] - want["fov_deg"]), limits["fov_deg"])
                    self.assertLessEqual(
                        np.linalg.norm(np.subtract(got["center_px"], want["center_px"])),
                        limits["center_px"])
                delta = (np.array(profile["rotation_right_to_left"])
                         @ np.array(truth["rotation_right_relative_to_left"]).T)
                angle = np.degrees(Rotation.from_matrix(delta).magnitude())
                self.assertLessEqual(angle, limits["rotation_deg"])

    def test_easy_cases(self):
        self.check(EASY_CASES, CALIBRATION["easy"])

    def test_hard_cases(self):
        self.check(HARD_CASES, CALIBRATION["hard"])

    def test_reproducible(self):
        images = render(scene(), load(CASES / "case5_noise_exposure.json"))
        pair = [(images["left"], images["right"])]
        self.assertEqual(calibrate(pair), calibrate(pair))


def disc(size=401, radius=180):
    image = np.zeros((size, size, 3), np.uint8)
    y, x = np.mgrid[0:size, 0:size]
    image[np.hypot(x - 200, y - 200) <= radius] = 128
    return image


class ErrorTest(unittest.TestCase):
    def test_empty(self):
        for bad in (None, np.zeros((0, 0, 3), np.uint8), np.zeros((64, 64, 3), np.uint8)):
            with self.assertRaisesRegex(ValueError, "空影像|黑"):
                detect_circle(bad)
        with self.assertRaises(ValueError):
            calibrate([])

    def test_not_circular(self):
        square = np.zeros((400, 400, 3), np.uint8)
        square[50:350, 50:350] = 128
        full = np.full((400, 400, 3), 128, np.uint8)
        for bad in (square, full):
            with self.assertRaisesRegex(ValueError, "圓形"):
                detect_circle(bad)

    def test_fov_not_over_180(self):
        for fov in (170, 180):
            params = load(CASES / "case1_ideal.json")
            for lens in params["lenses"].values():
                lens["fov_deg"] = fov
            images = render(scene(), params)
            with self.subTest(fov), self.assertRaisesRegex(ValueError, "180"):
                calibrate([(images["left"], images["right"])])

    def test_no_texture(self):
        with self.assertRaisesRegex(ValueError, "紋理"):
            calibrate([(disc(), disc())])


class ProfileTest(unittest.TestCase):
    def test_round_trip(self):
        profile = calibrated("case1_ideal")[1]
        with tempfile.TemporaryDirectory() as tmp:
            save_profile(profile, Path(tmp) / "p.json")
            self.assertEqual(load_profile(Path(tmp) / "p.json"), profile)

    def test_missing_and_bad_fields(self):
        profile = calibrated("case1_ideal")[1]
        for path in (("lenses",), ("rotation_right_to_left",), ("lenses", "right", "fov_deg")):
            broken = copy.deepcopy(profile)
            target = broken
            for key in path[:-1]:
                target = target[key]
            del target[path[-1]]
            with self.subTest(path), self.assertRaisesRegex(ValueError, path[-1]):
                validate_profile(broken)
        for key, value in (("image_size", [0, 0]), ("image_size", [True, True])):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, key):
                validate_profile({**profile, key: value})
        broken = copy.deepcopy(profile)
        broken["lenses"]["left"]["fov_deg"] = 180
        with self.assertRaises(ValueError):
            validate_profile(broken)


if __name__ == "__main__":
    unittest.main()
