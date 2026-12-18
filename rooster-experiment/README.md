# 公雞啼聲的諧波與加法重建實驗

用瀏覽器開啟同層的 `ASAS_rooster_experiment.html` 即可離線看圖、核對分析方法及試聽。播放時請先降低音量。兩張 16:9 PNG 可直接放進原簡報，原報告、投影片及資料集均未改動。

## 如何重跑

保留原始專案目錄結構。將本資料夾置於專案根目錄下，與 `ASAS_Final_Project_SoundFile` 和 `median-480` 並列。需要原本的 `rooster`、`crow` 資料夾各 40 檔以及 `median-480/recordings.csv`。這份實驗包僅附三組試聽檔，沒有複製全部原始資料。

分析使用 Python 3.10 以上及 NumPy 1.24 以上，製圖另需 Pillow 10 以上。實測環境為 Python 3.12、NumPy 2.3.5。於本資料夾執行以下指令，會更新本資料夾內的同名結果。

```powershell
python -B rooster_experiment.py
python -B make_figures.py
python -B build_report.py
python -B verify_results.py
```

只重跑公雞數值時可在第一行加上 `--no-crow`，或以 `--root` 指定原專案根目錄，以 `--out` 將結果寫到其他路徑。後三個步驟使用預設資料夾及完整的兩組資料。製圖預設使用 Windows 微軟正黑體，可用環境變數 `FONT_TC` 和 `FONT_TC_BOLD` 指定其他繁中字型路徑。報告敘述與圖說專為這一批音檔撰寫，更換資料集需要重新撰寫，程式有檢查部分關鍵統計值。

## 輸出欄位

| 檔案或欄位 | 定義 |
|---|---|
| results/per_file.csv | 40 段公雞錄音。每列一檔。source 是檔名的 CLIP_ID，不代表單一動物。 |
| results/per_frame.csv | 7,110 個有效音框。frame_1based 對應未篩選前序號，center_s 為以秒表示的框中心，event_half 的 1、2 代表主要發聲區間前、後半的強音框，0 為其他音框。 |
| results/crow_control.csv | 40 段烏鴉錄音的自由選峰對照。 |
| results/sensitivity.csv | 9 種設定各 40 檔。first_n、last_n 為符合音量與週期性要求的框數。少於 10 框時該半段的基頻中位數與 IQR 記為 nan。 |
| results/summary.csv | file 為每檔等權，source 為先取各來源內的中位數再讓來源等權。value 為中位數或標明的 Spearman 相關，q1、q3 為四分位數。 |
| H12_share、H12_all | 估計 H1、H2 的兩頻帶合計功率占比。前者只用相關值 ≥ 0.70 的音框，後者使用全部有效框。H1_share 與 H2_share 分別取中位數，不能直接相加取得 H12_share。 |
| top2_is_H12、ratio2_rate | 前者為高週期性框中兩大峰各命中 H1、H2 的比例，後者為所有有效框中兩大峰的高低頻比在 1.9–2.1 的比例。 |
| bandK | 每框依 M90 規則累計 K 個峰頻帶的功率占比，再取檔內中位數。 |
| fit_fixed2、fit_harmK、fit_freeK | 固定雙頻、前 K 條整數諧波、每框自由選 K 峰。以完整 5 秒的 1 − 殘差平方和 / 原音平方和評估。 |
| matched5 | 自由選 5 峰重建後，用 M90 相同的有效音框與頻帶計算每框 1 − 殘差功率 / 原音功率，再取中位數。 |
| results/audio、audio_H2、audio_H3 | 依序對應 5-194930-A-1、4-164021-A-1、2-81270-A-1，每組有原音與 6 個合成版本，採組內共同增益。 |

各比率欄位以 0–1 表示，乘以 100 後為百分比。波形指標在理論上也可為負。頻率單位為 Hz。M90 以頻帶為單位。所有重建的評分均在試聽音檔共同調整增益之前執行。

## 來源

- [Muyshondt et al. (2017)，第 3.2 節與圖 5](https://doi.org/10.1098/rsos.171286)
- [ESC-50，Karol J. Piczak](https://github.com/karolpiczak/ESC-50)，公雞與烏鴉錄音取自現有 ASAS 專案。試聽檔供課堂研究比對，原音及其衍生版本保留原資料集適用的授權條件。
