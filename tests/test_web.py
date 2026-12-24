import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tests.test_calib import calibrated
from web import app, logic


class LogicTest(unittest.TestCase):
    def test_zero_adjust_keeps_profile(self):
        profile = calibrated("case1_ideal")[1]
        same = logic.adjust_profile(profile)
        self.assertEqual(same["lenses"], profile["lenses"])
        np.testing.assert_allclose(same["rotation_right_to_left"],
                                   profile["rotation_right_to_left"], atol=1e-12)

    def test_adjust_changes_only_copy(self):
        profile = calibrated("case1_ideal")[1]
        before = profile["lenses"]["right"]["fov_deg"]
        changed = logic.adjust_profile(profile, fov_right=2.0, roll=3.0, left_x=5.0)
        self.assertEqual(profile["lenses"]["right"]["fov_deg"], before)
        self.assertAlmostEqual(changed["lenses"]["right"]["fov_deg"], before + 2.0)
        self.assertAlmostEqual(changed["lenses"]["left"]["center_px"][0],
                               profile["lenses"]["left"]["center_px"][0] + 5.0)
        self.assertNotAlmostEqual(changed["rotation_right_to_left"][0][1],
                                  profile["rotation_right_to_left"][0][1], places=3)

    def test_adjust_rejects_fov_below_180(self):
        with self.assertRaises(ValueError):
            logic.adjust_profile(calibrated("case1_ideal")[1], fov_left=-20)

    def test_read_pairs(self):
        with self.assertRaises(ValueError):
            logic.read_pairs([])
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "壞檔.jpg"
            bad.write_bytes(b"not an image")
            with self.assertRaises(ValueError):
                logic.read_pairs([str(bad)])
            good = Path(folder) / "照片.png"
            good.write_bytes(cv2.imencode(".png", np.zeros((10, 20, 3), np.uint8))[1].tobytes())
            left, right = logic.read_pairs([str(good)])[0]
            self.assertEqual(left.shape, right.shape)

    def test_viewer_is_self_contained(self):
        page = logic.viewer_html(np.zeros((64, 128, 3), np.uint8))
        self.assertIn("<iframe", page)
        self.assertIn("data:image/jpeg;base64,", page)
        self.assertNotIn("<script src=", page)

    def test_simulate(self):
        side_by_side, profile, panorama, table = logic.simulate(logic.sim_params(fov_right=195))
        self.assertEqual(side_by_side.shape, (1440, 2880, 3))
        self.assertEqual(panorama.shape, (1024, 2048, 3))
        self.assertAlmostEqual(profile["lenses"]["right"]["fov_deg"], 195, delta=0.5)
        self.assertIn("右 FOV", table)


class AppTest(unittest.TestCase):
    def test_build(self):
        self.assertIsNotNone(app.build())


if __name__ == "__main__":
    unittest.main()
