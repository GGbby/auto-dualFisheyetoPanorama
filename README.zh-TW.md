<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-zh-dark.png">
    <img src="docs/images/cover-zh-light.png" width="100%" alt="Dual Fisheye。讓任何雙魚眼相機拍出 360 全景。">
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
  <a href="README.md" title="Switch to English">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/images/language-zh-dark.svg">
      <img src="docs/images/language-zh-light.svg" width="220" height="40" alt="繁體中文。切換到 English">
    </picture>
  </a>
</p>

把雙魚眼相機的照片轉成 360 全景,已停產、沒有官方支援或自製的設備也可以用。每台相機校正一次,之後直接套用它的設定檔。不需要 Hugin 或 ExifTool。

| 相機拍出來的 | 全景圖 |
|:---:|:---:|
| ![左右併排的兩個魚眼圓形影像](docs/images/parking-before.jpg) | ![同一場景的 360 全景圖](docs/images/parking-after.jpg) |
| ![餐廳的雙魚眼影像](docs/images/restaurant-before.jpg) | ![餐廳的 360 全景圖](docs/images/restaurant-after.jpg) |

<sub>範例影像來自 Samsung Gear 360 的公開樣本(MIT 授權),由本工具自動校正和拼接,人臉已模糊:停車場取自 [drNoob13/fisheyeStitcher](https://github.com/drNoob13/fisheyeStitcher)(© 2018-2020 Tuan Phan Minh Ho),餐廳取自 [cynricfu/dual-fisheye-video-stitching](https://github.com/cynricfu/dual-fisheye-video-stitching)(© 2018 Cynric Fu)。[授權全文](docs/images/LICENSES.md)。</sub>

## 目錄

<table>
  <tr>
    <td width="300" valign="top">
      <img src="docs/icons/package-open.svg" width="26" height="26" alt=""><br>
      <a href="#install"><b>安裝</b></a><br>
      <sub>Python 加一個指令</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/play.svg" width="26" height="26" alt=""><br>
      <a href="#web-interface"><b>網頁介面</b></a><br>
      <sub>在瀏覽器裡校正、預覽、微調</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/terminal.svg" width="26" height="26" alt=""><br>
      <a href="#command-line"><b>命令列</b></a><br>
      <sub>在終端機校正和轉換</sub>
    </td>
  </tr>
  <tr>
    <td width="300" valign="top">
      <img src="docs/icons/route.svg" width="26" height="26" alt=""><br>
      <a href="#how-it-works"><b>運作方式</b></a><br>
      <sub>從影像圓到全景的四步</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/chart-column.svg" width="26" height="26" alt=""><br>
      <a href="#accuracy"><b>準確度</b></a><br>
      <sub>六台模擬相機的分數</sub>
    </td>
    <td width="300" valign="top">
      <img src="docs/icons/scissors.svg" width="26" height="26" alt=""><br>
      <a href="#limits"><b>限制</b></a><br>
      <sub>目前做不到的事</sub>
    </td>
  </tr>
</table>

<a id="install"></a>

## <img src="docs/icons/package-open.svg" width="24" height="24" align="absmiddle" alt=""> 安裝

需要 Python 3.11 以上和 Git。

```bash
git clone --depth=20 https://github.com/GGbby/auto-dualFisheyetoPanorama.git
cd auto-dualFisheyetoPanorama
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Windows 請改用 `.venv\Scripts\python` 和 `.venv\Scripts\pip`。目前只在 Linux 上測過。

<a id="web-interface"></a>

## <img src="docs/icons/play.svg" width="24" height="24" align="absmiddle" alt=""> 網頁介面

```bash
.venv/bin/python -m web
```

開啟 <http://127.0.0.1:7860>。

![網頁畫面:校正結果和可拖曳的 360 預覽](docs/images/web.jpg)

| 分頁 | 可以做什麼 |
|---|---|
| **照片** | 上傳左右併排的雙魚眼照片、自動校正、拖曳 360 預覽、用滑桿微調,下載全景圖(含 360 metadata)和 profile。`samples/` 裡有範例照片 |
| **模擬** | 沒有相機也能試:設定一台虛擬相機,讓程式盲校正,再和真值比較 |

想用手機開:加上 `--host 0.0.0.0`,再連到電腦的區網位址。沒有密碼,同網路的人都能開。

<a id="command-line"></a>

## <img src="docs/icons/terminal.svg" width="24" height="24" align="absmiddle" alt=""> 命令列

```bash
.venv/bin/python -m calib --side-by-side photo.jpg --out profile.json
.venv/bin/python -m convert --profile profile.json --side-by-side photo.jpg --out pano.jpg
```

同一台相機多給幾張照片,校正會比較穩:重複寫 `--side-by-side`。左右是兩個檔案時用 `--pair 左 右`。偵測不到影像圓時,用 `--circle-left CX CY R --circle-right CX CY R` 手動指定。

<a id="how-it-works"></a>

## <img src="docs/icons/route.svg" width="24" height="24" align="absmiddle" alt=""> 運作方式

| 步驟 | 做什麼 |
|---|---|
| 1. 找影像圓 | 找出左右兩個圓,鏡頭外圈有暗淡反光也能找 |
| 2. 比對重疊區 | 在兩顆鏡頭都拍到的地方配對特徵 |
| 3. 求解 | 算出每顆鏡頭的視角和圓心、兩鏡頭的相對旋轉,存成 `profile.json` |
| 4. 拼接 | 把兩張圖投影到同一張全景,拉平曝光並羽化接縫 |

細節見[座標與鏡頭模型](docs/conventions.md)、[profile 格式](docs/profile-format.md)。

<a id="accuracy"></a>

## <img src="docs/icons/chart-column.svg" width="24" height="24" align="absmiddle" alt=""> 準確度

在模擬相機上量的,因為只有模擬才知道正確答案。

| 案例 | FOV 誤差 | 圓心誤差 | 旋轉誤差 | PSNR | SSIM |
|---|---|---|---|---|---|
| 理想 | 0.10° | 0.04 px | 0.01° | 38.1 dB | 0.990 |
| 圓心偏移 | 0.10° | 0.04 px | 0.01° | 38.1 dB | 0.990 |
| FOV 不同 | 0.05° | 0.01 px | 0.00° | 39.2 dB | 0.991 |
| 鏡頭歪轉 | 0.05° | 0.01 px | 0.00° | 39.2 dB | 0.992 |
| 雜訊與曝光差 | 0.05° | 0.08 px | 0.02° | 36.2 dB | 0.922 |
| 視差 | 0.69° | 0.03 px | 0.01° | 35.7 dB | 0.985 |

用 `.venv/bin/python -m verify` 重現。測試:`.venv/bin/python -m unittest`。

<a id="limits"></a>

## <img src="docs/icons/scissors.svg" width="24" height="24" align="absmiddle" alt=""> 限制

- 上面的分數來自合成資料。真實照片只用眼睛看過。
- 鏡頭模型只支援等距投影。
- 兩顆鏡頭都要大於 180°,重疊區要有不重複的紋理。
- 兩鏡頭有間距(視差),近的東西在接縫會有殘影。
- 目前只處理照片,還沒有影片。
- 還沒選授權條款;在那之前,不開放他人重用這份程式碼。

<a id="earlier-version"></a>

## <img src="docs/icons/info.svg" width="24" height="24" align="absmiddle" alt=""> 舊版

這個版本取代了原本用固定 Hugin 範本加資料夾監控的腳本。舊版仍在 git 歷史裡(commit `235e74e`)。

---

使用 [OpenCV](https://opencv.org)、[NumPy](https://numpy.org)、[SciPy](https://scipy.org)、[scikit-image](https://scikit-image.org)、[Pillow](https://python-pillow.org)、[Gradio](https://github.com/gradio-app/gradio) 和 [Pannellum](https://github.com/mpetroff/pannellum)(MIT,[隨附授權](web/vendor/pannellum/COPYING))。圖示來自 [Lucide](https://lucide.dev)([授權](docs/icons/LICENSE))。
