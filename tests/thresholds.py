"""驗收門檻(照使用者原文)。未經使用者同意不得放寬。"""
EASY_CASES = ("case1_ideal", "case2_center_offset", "case3_different_fov", "case4_roll")
HARD_CASES = ("case5_noise_exposure", "case6_parallax")

CALIBRATION = {
    "easy": {"fov_deg": 0.5, "center_px": 2.0, "rotation_deg": 0.3},
    "hard": {"fov_deg": 1.5, "center_px": 4.0, "rotation_deg": 1.0},
}
CONVERSION = {
    "easy": {"psnr_db": 30.0, "ssim": 0.95},
    "hard": {"psnr_db": 25.0, "ssim": 0.90},
}
SEAM_BAND_PX = 5
SEAM_MAX_MEAN_DIFF = 6.0
