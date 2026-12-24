English | [中文](README.md)

# Dual-fisheye calibrator

Calibrate a dual-fisheye camera once, then turn its photos into 360 equirectangular panoramas.
Meant for discontinued, unsupported or home-made devices. No Hugin or ExifTool needed.

This replaces the earlier Hugin-template version, which is still in the git history (commit `235e74e`).

## Install (Python 3.11+)

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

On Windows use `.venv\\Scripts\\python` instead of `.venv/bin/python`.

## Web interface

    .venv/bin/python -m web          # open http://127.0.0.1:7860

The page is in Chinese. The first tab calibrates side-by-side dual-fisheye photos, shows a 360 preview
with manual sliders and exports the result (sample photos in `samples/`). The second tab simulates a
camera, calibrates it blind and compares the result with the true values.

## Command line

    .venv/bin/python -m calib --side-by-side photo.jpg --out profile.json
    .venv/bin/python -m convert --profile profile.json --side-by-side photo.jpg --out pano.jpg

## Limits

Equidistant lens model only; both lenses must cover more than 180 degrees; nearby objects ghost
because of parallax. Accuracy figures come from synthetic data.
