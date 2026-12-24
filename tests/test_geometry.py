"""期望值由 docs/conventions.md 手算,不取自程式輸出。"""
import unittest

import numpy as np

from common.geometry import (equirect_to_rays, fisheye_to_rays, focal_px, lens_rotation,
                             rays_to_equirect, rays_to_fisheye)

X, Y, Z = np.eye(3)


class GeometryTest(unittest.TestCase):
    def close(self, actual, expected, places=1e-9):
        np.testing.assert_allclose(actual, expected, atol=places)

    def test_equidistant_projection(self):
        f = focal_px(475, 190)  # 475 px / 95 度 = 每度 5 px
        self.close(f, 5 * 180 / np.pi)
        u, v, _ = rays_to_fisheye(np.array([Z, X, Y]), f, 100, 200)
        self.close(u, [100, 550, 100])
        self.close(v, [200, 200, 650])

    def test_beyond_90_degrees(self):
        t = np.radians(95)
        u, v, theta = rays_to_fisheye(np.array([-np.sin(t), 0, np.cos(t)]), focal_px(475, 190), 0, 0)
        self.close([u, v], [-475, 0])
        self.close(theta, t)

    def test_fisheye_inverse(self):
        rays, theta = fisheye_to_rays(550, 200, focal_px(475, 190), 100, 200)
        self.close(rays, X)
        self.close(theta, np.pi / 2)

    def test_equirect_axes(self):
        # 像素邊界座標:中心是 (W/2-0.5, H/2-0.5)
        self.close(equirect_to_rays(179.5, 89.5, 360, 180), Z)
        self.close(equirect_to_rays(269.5, 89.5, 360, 180), X)
        self.close(equirect_to_rays(179.5, -0.5, 360, 180), -Y)
        self.close(rays_to_equirect(X, 360, 180), [269.5, 89.5])

    def test_rotation_signs(self):
        self.close(lens_rotation("left", 90, 0, 0) @ Z, X)
        self.close(lens_rotation("left", 0, 90, 0) @ Z, -Y)
        self.close(lens_rotation("left", 0, 0, 90) @ X, Y)
        self.close(lens_rotation("right", 0, 0, 0) @ Z, -Z)
        self.close(lens_rotation("right", 0, 0, 0) @ X, -X)

    def test_rotation_order(self):
        # 先 yaw 90 度,再繞轉過的 x 軸抬高 90 度:光軸朝上
        self.close(lens_rotation("left", 90, 90, 0) @ Z, -Y)
        self.close(lens_rotation("left", 90, 90, 0) @ X, -Z)


if __name__ == "__main__":
    unittest.main()
