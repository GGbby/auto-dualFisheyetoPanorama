"""python -m web:啟動本機網頁介面。"""
import argparse
import os
import tempfile
from functools import wraps
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import cv2
import gradio as gr

from calib.profile import load_profile, save_profile
from calib.solve import calibrate
from convert.output import save_panorama
from web import logic

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
# (標籤, 最小, 最大, 間距),順序同 logic.adjust_profile 的參數
ADJUST = (("左 FOV", -10, 10, 0.1), ("右 FOV", -10, 10, 0.1), ("右鏡頭 yaw", -10, 10, 0.1),
          ("右鏡頭 pitch", -10, 10, 0.1), ("右鏡頭 roll", -10, 10, 0.1),
          ("左圓心 x", -30, 30, 0.5), ("左圓心 y", -30, 30, 0.5),
          ("右圓心 x", -30, 30, 0.5), ("右圓心 y", -30, 30, 0.5))


def _friendly(function):
    """把可預期的錯誤顯示在頁面上。"""
    @wraps(function)
    def wrapper(*args):
        try:
            return function(*args)
        except (ValueError, OSError) as error:
            raise gr.Error(str(error)) from error
    return wrapper


def _rgb(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def _outputs(name):
    return str(Path(tempfile.mkdtemp(prefix="dualfisheye-")) / name)


def _view(panorama):
    return _rgb(panorama), logic.viewer_html(panorama)


@_friendly
def run_calibration(files):
    pairs = logic.read_pairs(files)
    profile = calibrate(pairs)
    path = _outputs("profile.json")
    save_profile(profile, path)
    image, viewer = _view(logic.stitch(*pairs[0], profile))
    return (profile, files[0], logic.profile_summary(profile), path, image, viewer,
            *[0.0] * (len(ADJUST) + 3))


@_friendly
def import_profile(profile_file, files):
    if not profile_file:
        raise ValueError("請先選擇 profile.json")
    profile = load_profile(profile_file)
    pairs = logic.read_pairs(files)
    image, viewer = _view(logic.stitch(*pairs[0], profile))
    return (profile, files[0], logic.profile_summary(profile), profile_file, image, viewer,
            *[0.0] * (len(ADJUST) + 3))


def _current(profile, photo, view, adjust):
    if profile is None or photo is None:
        raise ValueError("請先在上面校正,或匯入 profile")
    (left, right), = logic.read_pairs([photo])
    return left, right, logic.adjust_profile(profile, *adjust), view


@_friendly
def update_preview(profile, photo, *values):
    left, right, adjusted, view = _current(profile, photo, values[:3], values[3:])
    return _view(logic.stitch(left, right, adjusted, *view))


@_friendly
def export(profile, photo, *values):
    left, right, adjusted, view = _current(profile, photo, values[:3], values[3:])
    panorama_path, profile_path = _outputs("panorama.jpg"), _outputs("profile.json")
    save_panorama(logic.stitch(left, right, adjusted, *view, width=None), panorama_path)
    save_profile(adjusted, profile_path)
    return [panorama_path, profile_path]


@_friendly
def run_simulation(*values):
    side_by_side, _, panorama, table = logic.simulate(logic.sim_params(*values))
    return (_rgb(side_by_side), table, *_view(panorama))


def build():
    with gr.Blocks(title="雙魚眼校正與全景轉換") as demo:
        gr.Markdown("# 雙魚眼校正 → 360 全景")
        with gr.Tab("照片"):
            profile = gr.State(None)
            photo = gr.State(None)
            files = gr.File(label="左右併排的雙魚眼照片(同一台相機可多張)",
                            file_count="multiple", file_types=["image"])
            samples = sorted(str(p) for p in SAMPLES.glob("*.jpg"))
            if samples:
                gr.Examples([[samples]], [files], label="範例照片")
            start = gr.Button("自動校正", variant="primary")
            with gr.Accordion("已經有 profile.json:直接套用,不重新校正", open=False):
                saved = gr.File(label="profile.json", file_types=[".json"])
                apply = gr.Button("套用")
            summary = gr.Markdown()
            profile_file = gr.File(label="校正出的 profile", interactive=False)
            viewer = gr.HTML()
            flat = gr.Image(label="平面全景", interactive=False)
            gr.Markdown("### 手動微調(放開滑桿後更新,只影響第一張照片的預覽)")
            with gr.Row():
                view = [gr.Slider(-180, 180, 0, step=1, label=f"視角 {axis}")
                        for axis in ("yaw", "pitch", "roll")]
            with gr.Accordion("接縫對不齊時:調鏡頭參數", open=False):
                adjust = [gr.Slider(low, high, 0, step=step, label=label)
                          for label, low, high, step in ADJUST]
            save = gr.Button("輸出全解析度全景(含 360 metadata)與微調後的 profile")
            downloads = gr.File(label="下載", file_count="multiple", interactive=False)

            loaded = [profile, photo, summary, profile_file, flat, viewer, *view, *adjust]
            start.click(run_calibration, [files], loaded)
            apply.click(import_profile, [saved, files], loaded)
            sliders = [profile, photo, *view, *adjust]
            for slider in [*view, *adjust]:
                slider.release(update_preview, sliders, [flat, viewer])
            save.click(export, sliders, [downloads])

        with gr.Tab("模擬"):
            gr.Markdown("沒有設備也能試:用合成場景產生雙魚眼圖,再讓程式盲校正,和真值比較。"
                        "約需半分鐘到一分鐘。")
            with gr.Row():
                fov_left = gr.Slider(185, 210, 190, step=1, label="左 FOV")
                fov_right = gr.Slider(185, 210, 190, step=1, label="右 FOV")
                roll_right = gr.Slider(-5, 5, 0, step=0.5, label="右鏡頭 roll")
                offset = gr.Slider(0, 20, 0, step=1, label="圓心偏移 px")
            with gr.Row():
                gain = gr.Slider(0.7, 1.3, 1, step=0.05, label="右鏡頭曝光倍率")
                noise = gr.Slider(0, 5, 0, step=0.5, label="雜訊")
                baseline = gr.Slider(0, 3, 0, step=0.5, label="鏡頭間距 cm")
            inputs = [fov_left, fov_right, roll_right, offset, gain, noise, baseline]
            run = gr.Button("模擬並校正", variant="primary")
            fisheye = gr.Image(label="模擬出的雙魚眼圖", interactive=False)
            table = gr.Markdown()
            sim_viewer = gr.HTML()
            sim_flat = gr.Image(label="平面全景", interactive=False)
            run.click(run_simulation, inputs, [fisheye, table, sim_flat, sim_viewer])
    return demo


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m web")
    parser.add_argument("--host", default="127.0.0.1",
                        help="預設只有本機能開;0.0.0.0 讓同網路的裝置也能開(沒有密碼)")
    parser.add_argument("--port", type=int, default=7860)
    args = parser.parse_args(argv)
    build().queue(default_concurrency_limit=1).launch(
        server_name=args.host, server_port=args.port, share=False,
        allowed_paths=[str(SAMPLES)] if SAMPLES.is_dir() else None)


if __name__ == "__main__":
    main()
