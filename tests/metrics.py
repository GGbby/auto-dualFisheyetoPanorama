"""轉換結果的量化分數。"""
import cv2
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity

from tests.thresholds import SEAM_BAND_PX


def psnr(result, reference):
    return float(peak_signal_noise_ratio(reference, result, data_range=255))


def ssim(result, reference):
    return float(structural_similarity(reference, result, channel_axis=2, data_range=255))


def seam_step(result, weight_left):
    """接縫(左右權重各半)兩側帶狀區的平均亮度差。"""
    side = (weight_left >= 0.5).astype(np.uint8)
    inside = cv2.distanceTransform(side, cv2.DIST_L2, 3)
    outside = cv2.distanceTransform(1 - side, cv2.DIST_L2, 3)
    gray = cv2.cvtColor(result, cv2.COLOR_BGR2GRAY).astype(float)
    a = gray[(side == 1) & (inside <= SEAM_BAND_PX)]
    b = gray[(side == 0) & (outside <= SEAM_BAND_PX)]
    return float(abs(a.mean() - b.mean()))
