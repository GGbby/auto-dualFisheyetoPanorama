"""真值只由模擬器輸入參數推得。"""
from common.geometry import LENS_NAMES, focal_px, lens_rotation
from sim.params import lens_center


def build_truth(params):
    lenses, rotations = {}, {}
    for name in LENS_NAMES:
        lens = params["lenses"][name]
        rotations[name] = lens_rotation(name, lens["yaw_deg"], lens["pitch_deg"], lens["roll_deg"])
        lenses[name] = {
            "fov_deg": lens["fov_deg"],
            "center_px": list(lens_center(lens, params["image_size"])),
            "radius_px": lens["radius_px"],
            "focal_px": float(focal_px(lens["radius_px"], lens["fov_deg"])),
            "rotation_cam_to_rig": rotations[name].tolist(),
        }
    return {
        "params": params,
        "lenses": lenses,
        "rotation_right_relative_to_left": (rotations["left"].T @ rotations["right"]).tolist(),
    }
