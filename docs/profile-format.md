# Profile 格式(版本 1)

校正輸出的 JSON,一台設備一份。讀取與檢查在 `calib/profile.py`;缺欄位或值不合理會丟 `ValueError`。

```json
{
  "format": "dual-fisheye-profile",
  "version": 1,
  "model": "equidistant",
  "image_size": [1440, 1440],
  "lenses": {
    "left":  {"center_px": [719.5, 719.5], "radius_px": 679.9, "fov_deg": 190.0},
    "right": {"center_px": [719.5, 719.5], "radius_px": 679.9, "fov_deg": 190.0}
  },
  "rotation_right_to_left": [[-1, 0, 0], [0, 1, 0], [0, 0, -1]],
  "diagnostics": {"pairs": 1, "inlier_matches": 100, "rms_px": 0.2, "circle_source": "black"}
}
```

| 欄位 | 說明 |
|---|---|
| `diagnostics.circle_source` | `black`(純黑外圍)、`rim`(鏡筒反光)或 `manual` |
| `image_size` | 單一鏡頭影像 `[寬, 高]`(像素) |
| `center_px` | 影像圓心,像素整數座標代表像素中心 |
| `radius_px` | 影像圓半徑,對應 θ = FOV/2 |
| `fov_deg` | 視角,必須大於 180 且小於 360 |
| `rotation_right_to_left` | 右相機方向轉到左相機座標的旋轉矩陣:`d_left = M · d_right` |
| `diagnostics` | 僅供參考:影像組數、採用的配對數、配對殘差 RMS |

座標軸與投影見 [conventions.md](conventions.md)。右鏡頭背對左鏡頭時,`M` 接近 `Ry(180°)`。
不含整組裝置的絕對朝向(無法只從影像得知)。
