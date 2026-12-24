import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

import verify
from calib.solve import calibrate
from tests.test_convert import rendered
from tests.thresholds import EASY_CASES, HARD_CASES

GOOD = {"fov_deg": 0.1, "center_px": 0.1, "rotation_deg": 0.1, "psnr_db": 40, "ssim": 0.99,
        "seam": 1}


class VerifyTest(unittest.TestCase):
    def test_full_loop(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "scores.md"
            with self.assertRaises(SystemExit) as stop, \
                    contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                verify.main(["--out", str(out)])
            report = out.read_text(encoding="utf-8")
            self.assertEqual(stop.exception.code, 0, report)
            for name in EASY_CASES + HARD_CASES:
                self.assertIn(f"| {name} |", report)
            self.assertIn("總結:通過", report)

    def test_failure_is_reported(self):
        for key, value in (("fov_deg", 0.6), ("psnr_db", 29), ("seam", 7),
                           ("ssim", float("nan"))):
            with self.subTest(key):
                report, passed = verify.table({"case1_ideal": {**GOOD, key: value}})
                self.assertFalse(passed)
                self.assertIn("不及格", report)
        self.assertFalse(verify.table({"case1_ideal": "校正失敗"})[1])
        self.assertFalse(verify.table({})[1])
        with self.assertRaises(ValueError):
            verify.table({"case9": GOOD})


class RefinementFallbackTest(unittest.TestCase):
    def test_bad_dense_matches_keep_initial_fit(self):
        images = rendered("case1_ideal")
        rng = np.random.default_rng(0)
        junk = lambda *args: (rng.uniform(100, 1300, (500, 2)), rng.uniform(100, 1300, (500, 2)))
        with mock.patch("calib.solve.dense_overlap", junk):
            profile = calibrate([(images["left"], images["right"])])
        for lens in profile["lenses"].values():
            self.assertAlmostEqual(lens["fov_deg"], 190, delta=0.5)


if __name__ == "__main__":
    unittest.main()
