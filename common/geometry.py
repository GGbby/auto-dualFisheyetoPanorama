"""座標約定見 docs/conventions.md。"""
import numpy as np
from scipy.spatial.transform import Rotation

LENS_NAMES = ("left", "right")
_NOMINAL_YAW_DEG = {"left": 0.0, "right": 180.0}


def lens_rotation(name, yaw_deg, pitch_deg, roll_deg):
    """相機到 rig 的 3x3 旋轉矩陣。"""
    nominal = Rotation.from_euler("Y", _NOMINAL_YAW_DEG[name], degrees=True)
    local = Rotation.from_euler("YXZ", [yaw_deg, pitch_deg, roll_deg], degrees=True)
    return (nominal * local).as_matrix()


def focal_px(radius_px, fov_deg):
    return radius_px / np.radians(fov_deg / 2.0)


def rays_to_fisheye(rays, f, cx, cy):
    """相機座標方向 (...,3) 轉成 u, v, θ。"""
    x, y, z = rays[..., 0], rays[..., 1], rays[..., 2]
    theta = np.arctan2(np.hypot(x, y), z)
    psi = np.arctan2(y, x)
    return cx + f * theta * np.cos(psi), cy + f * theta * np.sin(psi), theta


def fisheye_to_rays(u, v, f, cx, cy):
    """像素轉成相機座標單位方向與 θ。"""
    dx, dy = np.asarray(u, float) - cx, np.asarray(v, float) - cy
    theta = np.hypot(dx, dy) / f
    psi = np.arctan2(dy, dx)
    s = np.sin(theta)
    return np.stack([s * np.cos(psi), s * np.sin(psi), np.cos(theta)], axis=-1), theta


def equirect_to_rays(u, v, width, height):
    lon = (np.asarray(u, float) + 0.5) / width * 2 * np.pi - np.pi
    lat = np.pi / 2 - (np.asarray(v, float) + 0.5) / height * np.pi
    return np.stack([np.cos(lat) * np.sin(lon), -np.sin(lat), np.cos(lat) * np.cos(lon)], axis=-1)


def rays_to_equirect(rays, width, height):
    x, y, z = rays[..., 0], rays[..., 1], rays[..., 2]
    lon = np.arctan2(x, z)
    lat = np.arctan2(-y, np.hypot(x, z))
    return (lon + np.pi) / (2 * np.pi) * width - 0.5, (np.pi / 2 - lat) / np.pi * height - 0.5
