# FV-1 FX Adv

10HP Eurorack stereo multi-effect module built around the Spin Semiconductor FV-1 DSP, with an RP2350 controller, a 2.0″ ST7789 display and a 16 MB effect-program library.

基於 Hagiwo「FV‑1 DSP multi‑effect」（2021）重新設計的 10HP 立體聲 FV‑1 多效果模組。

> [!WARNING]
> **狀態：設計階段，尚未實作。**
> 目前只完成了線路圖、PCB 和打樣檔，**還沒有打樣、焊接，也沒有實機測試**。
> 檔案裡任何部分都可能有錯，請不要直接拿去下單生產。
> 實作完成後，會在下方「測試報告」和「實機相片」兩節補上結果。

## 規格（設計值）

| 項目 | 內容 |
|---|---|
| 尺寸 | 10HP（50.5 × 128.5 mm 面板） |
| PCB | 前板 48.6 × 108 mm、主板 47 × 108 mm，皆為雙層板；面板本身也做成 PCB |
| 音訊 | 立體聲輸入與輸出，±12V 類比電路（TL074／TL072） |
| DSP | FV‑1（SOIC‑28），程式由 RP2350 以 PIO 模擬 I²C EEPROM 提供 |
| 控制器 | RP2350B 模組（RP2350B‑MINI‑A），16 MB flash 程式庫 |
| 顯示 | 2.0″ ST7789 240×320 SPI 模組（36 × 63.2 mm PCB，8‑pin） |
| 操作 | 編碼器 SELECT、BANK 鍵、DRY/WET、POT1–3、CV1–3、PROG CV、TRIG |
| USB | 面板上的 USB‑C：更新韌體（UF2），也能以隨身碟模式拖放效果程式 |
| 電源 | +12V 約 125 mA、−12V 約 10 mA（估算） |

## 資料夾

```
kicad/   KiCad 10 專案（FV1_Front、FV1_Main、FV1_Panel）、自訂符號與封裝、3D 模型
kicad/tools/  產生線路圖、擺件、佈線前後處理、面板、BOM/CPL、iBOM 與 3D 模型的 Python 腳本
fab/     JLCPCB 打樣檔：Gerber＋鑽孔壓縮檔、BOM、CPL（前板、主板、面板）
docs/    設計研究文件 index.html、線路圖與組裝圖 PDF、互動式 BOM、PCB 與組合渲染圖
```

設計研究與每次改版的決策記錄都在 [`docs/index.html`](docs/index.html)。

## 第三方 3D 模型（未收錄）

以下兩個 STEP 檔來自廠商或第三方網站，無法確定能否轉散布，所以沒有放進 repo。少了它們，KiCad 的 3D 檢視會缺這兩個零件，但不影響線路圖、PCB 和打樣檔。

- `kicad/3d/RP2350B-MINI-A.step`：從 Spotpear 的 RP2350B‑MINI wiki 下載
- `kicad/3d/GMT020-02_2.0in_ST7789_240x320.step`：已不使用的舊顯示模組，可忽略

其他 3D 模型（插孔、RV09 電位器、EC11 編碼器、USB‑C、2.0″ 顯示模組）是依 datasheet 尺寸自行建模的，由 `kicad/tools/` 裡的腳本產生。

## 測試報告

尚未實作。打樣並組裝完成後，會在這裡補上：

- 電源電流（±12V）實測
- 音訊路徑：增益、雜訊、削波位置
- FV‑1 以 RP2350 模擬 EEPROM 載入程式的時序
- 顯示器、編碼器、CV 輸入的功能檢查
- 已知問題與修改清單

## 實機相片

尚未實作。組裝完成後補上。

## 致謝與來源

- 原始設計：Hagiwo「FV‑1 DSP multi‑effect」（note.com/solder_state，2021‑09‑28）
- FV‑1 腳位與建議線路：Spin Semiconductor SPN1001 datasheet
- 本 repo 是依上述資料重新設計的版本，線路與 PCB 都經過大幅修改，和原作者無關，也未經其認可。

## 授權

Copyright Wayne Chen 2026.

本專案的硬體設計（線路圖、PCB、面板、打樣檔、3D 模型與產生它們的腳本）以 **CERN Open Hardware Licence Version 2 – Strongly Reciprocal（CERN‑OHL‑S‑2.0）** 授權，全文見 [`LICENSE`](LICENSE)。

You may redistribute and modify this source and make products using it under the terms of the CERN-OHL-S v2 (https://ohwr.org/cern_ohl_s_v2.txt).

This source is distributed WITHOUT ANY EXPRESS OR IMPLIED WARRANTY, INCLUDING OF MERCHANTABILITY, SATISFACTORY QUALITY AND FITNESS FOR A PARTICULAR PURPOSE. Please see the CERN-OHL-S v2 for applicable conditions.

Source location: https://github.com/waynechen16/fv1-fx-adv

散布或販售依本設計製作的硬體時，須依授權條款提供修改後的完整原始設計檔，並保留上面的版權、授權與來源位置聲明。原作者 Hagiwo 的原始設計不在本授權範圍內。
