<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-en-dark.png">
    <img src="docs/images/cover-en-light.png" width="100%" alt="Dual Fisheye. Turn any dual-fisheye camera into 360 photos.">
  </picture>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776ab?logo=python&amp;logoColor=white" alt="Python 3.11 or later">
  <a href="https://opencv.org"><img src="https://img.shields.io/badge/OpenCV-5c3ee8?logo=opencv&amp;logoColor=white" alt="OpenCV"></a>
  <a href="https://www.gradio.app"><img src="https://img.shields.io/badge/Gradio-web%20UI-f97316?logo=gradio&amp;logoColor=white" alt="Web interface with Gradio"></a>
  <a href="https://pannellum.org"><img src="https://img.shields.io/badge/Pannellum-360%20viewer-0a7ea4" alt="360 viewer with Pannellum"></a>
  <br>
  <a href="https://code.claude.com/docs"><img src="https://img.shields.io/badge/Claude-builds-d97757?logo=claude&amp;logoColor=white" alt="Claude builds"></a>
  <a href="https://antigravity.google/docs/cli"><img src="https://img.shields.io/badge/Gemini-checks-4285f4?logo=googlegemini&amp;logoColor=white" alt="Gemini checks"></a>
</p>

<p align="center">
  <a href="README.zh-TW.md" title="切換到繁體中文">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/images/language-en-dark.svg">
      <img src="docs/images/language-en-light.svg" width="220" height="40" alt="English. Switch to 繁體中文">
    </picture>
  </a>
</p>

Turn photos from a dual-fisheye camera into 360 panoramas, including discontinued, unsupported or home-made devices. Calibrate each camera once, then reuse its profile. No Hugin or ExifTool needed.

| From the camera | Panorama |
|:---:|:---:|
| ![Two fisheye circles side by side](docs/images/parking-before.jpg) | ![The same scene as an equirectangular panorama](docs/images/parking-after.jpg) |
| ![Dual-fisheye frame of a restaurant](docs/images/restaurant-before.jpg) | ![360 panorama of the restaurant](docs/images/restaurant-after.jpg) |

<sub>Public Samsung Gear 360 samples (MIT license), calibrated and stitched by this tool, faces blurred: parking lot from [drNoob13/fisheyeStitcher](https://github.com/drNoob13/fisheyeStitcher) (© 2018-2020 Tuan Phan Minh Ho), restaurant from [cynricfu/dual-fisheye-video-stitching](https://github.com/cynricfu/dual-fisheye-video-stitching) (© 2018 Cynric Fu). [License texts](docs/images/LICENSES.md).</sub>

## Contents

<table>
  <tr>
    <td width="300" valign="top">
      <img src="docs/icons/package-open.svg" width="26" height="26" alt=""><br>
      <a href="#install"><b>Install</b></a><br>
      <sub>Python and one command</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/play.svg" width="26" height="26" alt=""><br>
      <a href="#web-interface"><b>Web interface</b></a><br>
      <sub>Calibrate, preview and tune in the browser</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/terminal.svg" width="26" height="26" alt=""><br>
      <a href="#command-line"><b>Command line</b></a><br>
      <sub>Calibrate and convert from a terminal</sub>
    </td>
  </tr>
  <tr>
    <td width="300" valign="top">
      <img src="docs/icons/route.svg" width="26" height="26" alt=""><br>
      <a href="#how-it-works"><b>How it works</b></a><br>
      <sub>Four steps from circles to panorama</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/chart-column.svg" width="26" height="26" alt=""><br>
      <a href="#accuracy"><b>Accuracy</b></a><br>
      <sub>Scores on six simulated cameras</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/scissors.svg" width="26" height="26" alt=""><br>
      <a href="#limits"><b>Limits</b></a><br>
      <sub>What it cannot do yet</sub>
    </td>
  </tr>
</table>

<a id="install"></a>

## <img src="docs/icons/package-open.svg" width="24" height="24" align="absmiddle" alt=""> Install

You need Python 3.11 or later and Git.

```bash
git clone --depth=20 https://github.com/GGbby/auto-dualFisheyetoPanorama.git
cd auto-dualFisheyetoPanorama
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On Windows use `.venv\Scripts\python` and `.venv\Scripts\pip`. So far it has only been tested on Linux.

<a id="web-interface"></a>

## <img src="docs/icons/play.svg" width="24" height="24" align="absmiddle" alt=""> Web interface

```bash
.venv/bin/python -m web
```

Open <http://127.0.0.1:7860>. The page is in Chinese.

![The web page: calibration results above a draggable 360 preview](docs/images/web.jpg)

| Tab | What you can do |
|---|---|
| **Photos (照片)** | Upload side-by-side dual-fisheye photos, calibrate, drag the 360 preview, fine-tune with sliders, download the panorama (with 360 metadata) and the profile. Sample photos are in `samples/` |
| **Simulation (模擬)** | No camera needed: set up a virtual one, calibrate it blind and compare with the true values |

To open it from your phone, add `--host 0.0.0.0` and visit the computer's LAN address. There is no password, so anyone on the same network can open it too.

<a id="command-line"></a>

## <img src="docs/icons/terminal.svg" width="24" height="24" align="absmiddle" alt=""> Command line

```bash
.venv/bin/python -m calib --side-by-side photo.jpg --out profile.json
.venv/bin/python -m convert --profile profile.json --side-by-side photo.jpg --out pano.jpg
```

Several photos from the same camera make calibration steadier: repeat `--side-by-side`. Use `--pair LEFT RIGHT` for two separate files. If the image circles are not detected, give them with `--circle-left CX CY R --circle-right CX CY R`.

<a id="how-it-works"></a>

## <img src="docs/icons/route.svg" width="24" height="24" align="absmiddle" alt=""> How it works

| Step | What happens |
|---|---|
| 1. Find the circles | Locates both image circles, even with a dim reflection around the lens |
| 2. Match the overlap | Matches features where the two lenses see the same thing |
| 3. Solve | Finds each lens's field of view and centre, and the rotation between them; saved as `profile.json` |
| 4. Stitch | Maps both images onto one panorama, evens out exposure and blends the seam |

Details: [coordinates and lens model](docs/conventions.md), [profile format](docs/profile-format.md) (both in Chinese).

<a id="accuracy"></a>

## <img src="docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt=""> Accuracy

Measured on simulated cameras, where the true values are known.

| Case | FOV error | Centre error | Rotation error | PSNR | SSIM |
|---|---|---|---|---|---|
| Ideal | 0.10° | 0.04 px | 0.01° | 38.1 dB | 0.990 |
| Off-centre circles | 0.10° | 0.04 px | 0.01° | 38.1 dB | 0.990 |
| Different FOVs | 0.05° | 0.01 px | 0.00° | 39.2 dB | 0.991 |
| Rolled lens | 0.05° | 0.01 px | 0.00° | 39.2 dB | 0.992 |
| Noise and exposure | 0.05° | 0.08 px | 0.02° | 36.2 dB | 0.922 |
| Parallax | 0.69° | 0.03 px | 0.01° | 35.7 dB | 0.985 |

Reproduce with `.venv/bin/python -m verify`. Run the tests with `.venv/bin/python -m unittest`.

<a id="limits"></a>

## <img src="docs/icons/scissors.svg" width="24" height="24" align="absmiddle" alt=""> Limits

- The scores above are synthetic. Real photos have only been judged by eye.
- Equidistant fisheye lens model only.
- Both lenses must cover more than 180°, and the overlap needs non-repeating texture.
- Nearby objects ghost at the seam because the lenses sit apart (parallax).
- Photos only; no video yet.
- No license chosen yet. Until then, no permission to reuse this code is given.

<a id="earlier-version"></a>

## <img src="docs/icons/info.svg" width="24" height="24" align="absmiddle" alt=""> Earlier version

This replaces a script built on a fixed Hugin template and folder watching. It is still in the git history at commit `235e74e`.

---

Built with [OpenCV](https://opencv.org), [NumPy](https://numpy.org), [SciPy](https://scipy.org), [scikit-image](https://scikit-image.org), [Pillow](https://python-pillow.org), [Gradio](https://github.com/gradio-app/gradio) and [Pannellum](https://github.com/mpetroff/pannellum) (MIT, [bundled](web/vendor/pannellum/COPYING)). Icons by [Lucide](https://lucide.dev) ([license](docs/icons/LICENSE)).
