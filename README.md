# dual-fisheye-calibrator

[English](README_en.md) | 中文

以校正為核心的雙魚眼 → 360 全景工具,給已停產、沒有官方支援或自製的雙鏡頭設備用。
每台設備校正一次得到 `profile.json`,之後用它轉換照片。不需要安裝 Hugin 或 ExifTool。

這是舊版(Hugin 固定範本 + 資料夾監控)的改寫版;舊版仍在 git 歷史裡(commit `235e74e`)。

## 安裝

需要 Python 3.11 以上。

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

Windows:把下面指令裡的 `.venv/bin/python` 換成 `.venv\Scripts\python`(`pip` 同理)。

## 網頁介面

    .venv/bin/python -m web          # 開 http://127.0.0.1:7860

- **照片**:上傳左右併排的雙魚眼照片 → 自動校正 → 在 360 檢視器裡拖曳預覽;
  用滑桿調視角和鏡頭參數,最後下載全景圖(含 360 metadata)和 profile。`samples/` 裡有範例照片。
- **模擬**:沒有設備也能試。拉滑桿設定鏡頭參數,程式產生雙魚眼圖並盲校正,列出和真值的誤差。

手機要連進來:`--host 0.0.0.0`,再用電腦的區網 IP 開。這樣同網路的人都能開,沒有密碼。

## 模擬器

    .venv/bin/python -m sim --all-cases                          # 6 個案例輸出到 cases/out/
    .venv/bin/python -m sim --params cases/case1_ideal.json --out /tmp/demo --scene checker
    .venv/bin/python -m sim --params cases/case1_ideal.json --out /tmp/demo --pano my_pano.jpg

每個案例輸出 `left.png`、`right.png`、`panorama.png`(正確答案)、`truth.json`。
座標與模型見 [docs/conventions.md](docs/conventions.md)。

## 校正

    .venv/bin/python -m calib --pair cases/out/case1_ideal/left.png cases/out/case1_ideal/right.png --out profile.json
    .venv/bin/python -m calib --side-by-side dual.jpg --out profile.json   # 左右併排的單張圖

影像圓會自動偵測:圓外是純黑時用精確的輪廓法;有暗灰鏡筒反光時改找亮度落差(較不準)。
偵測不對時可手動指定:`--circle-left CX CY R --circle-right CX CY R`(左右各自影像的像素座標)。

同一台設備可重複給多組 `--pair` 或 `--side-by-side`。格式見 [docs/profile-format.md](docs/profile-format.md)。

已知限制:

- 兩鏡頭都要大於 180°,重疊區要有不重複的紋理;內建的 `checker` 棋盤格場景無法用來校正。
- 不估計鏡頭間距。有視差時,FOV 會偏向「讓校正場景距離的物體接得上」的值。

## 轉換

    .venv/bin/python -m convert --profile profile.json --pair left.png right.png --out pano.jpg
    .venv/bin/python -m convert --profile profile.json --side-by-side dual.jpg --out pano.jpg

`.jpg` 會帶 360 metadata(XMP GPano),`.png` 不帶。`--width` 指定寬度,
`--yaw/--pitch/--roll` 調整左鏡頭在全景中的朝向(預設在正中央)。
兩邊曝光差會自動以左鏡頭為準補正;暈影不補正。

## 驗證迴圈

    .venv/bin/python -m verify              # 6 個案例,分數表輸出到 cases/out/scores.md
    .venv/bin/python -m verify --seed 21    # 換一組合成場景

任何一項不及格時結束碼為 1。這些分數只代表合成資料。
真實照片只用少數公開樣本和 `samples/` 目測過,沒有正確答案可比對;鏡頭模型固定為等距投影,近物有視差殘影。

## 測試

    python3 -m unittest

## 使用的開源專案

OpenCV、NumPy、SciPy、scikit-image、Pillow、[Gradio](https://github.com/gradio-app/gradio)、
[Pannellum](https://github.com/mpetroff/pannellum)(MIT,已附在 `web/vendor/pannellum/`)。
