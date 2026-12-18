# ASAS｜蟋蟀錄音的 5 kHz 主峰與 M90

用瀏覽器開啟 `ASAS_cricket_experiment.html`。報告內嵌 4 張圖和 7 個試聽版本，無須連網。請先調低音量。圖檔為 1920 × 1080 PNG，可直接插入原簡報。建議先用 `ASAS_cricket_event.png` 說明主峰與能量占比，再以 `ASAS_cricket_frame196.png` 說明選峰順序。原報告與主程式未改動。

## 主要結果

蟋蟀 40 檔原法 M90 中位數 20，改成每步選取剩餘最強格點得到 13。重估 480 檔的共同門檻後，減法票數由 30 變成 24。此為敏感度分析，沒有新的合成品質標籤。單一 5 kHz 正弦波加 7 dB 訊噪比的帶限噪聲能得到 M90 中位數 21。這個合成條件無法推定實際錄音有多少個體或多少背景噪聲。

## 重跑

請把整個 `cricket-experiment` 資料夾放在原 ASAS 專案根目錄，與 `ASAS_Final_Project_SoundFile`、`median-480` 並列。需要原 12 類共 480 個 WAV 及 `median-480/recordings.csv`。實驗包沒有複製整套資料。僅重跑合成對照可單獨使用 `controls.py`。

使用 Python 3.10 以上、NumPy 1.24 以上，製圖及驗證另需 Pillow 10 以上。於本資料夾執行下列指令，會產生或更新本資料夾內的實驗結果。製圖預設使用 Windows 微軟正黑體，其他平台請以環境變數 `FONT_TC` 和 `FONT_TC_BOLD` 指向支援繁中的字型檔。數據及說明針對這批檔案，替換資料時須更新圖說、測試及報告敘述。

```powershell
python -B cricket_experiment.py
python -B events.py
python -B controls.py
python -B revote.py
python -B make_figures.py
python -B build_report.py
python -B verify_results.py
```

## 資料與指標

所有數值表都在 `results` 下，比例以 0–1 記錄。數值取中位數時先在每檔有效框內計算，再跨檔比較。不同 take 可屬同一原始錄音，來源等權時另於各 CLIP_ID 內取中位數。投票統計則先平均同來源內的得票率。

| 檔案 | 內容 |
|---|---|
| per_file.csv | 40 檔，含來源、PCM 雜湊、三種頻帶數、各選段與功率指標。 |
| per_frame.csv | 16,955 個有效框。frame_1based 為去除低能量框之前從 1 開始的序號，時間以秒為單位。 |
| summary.csv | 檔案等權或來源等權的中位數、四分位數及範圍。 |
| frequency_sensitivity.csv | 各檔最高功率格點位於 5 kHz ±250、500、1000 Hz 的框比例。 |
| events.csv | 3 檔的完整錄音與不同參考頻帶門檻。frames 為 0 時沒有符合條件的連續音框，空白欄位不參與比較。 |
| frame196_trace.csv | 5-216213-A-13.wav 第 196 框的兩種選取順序、中心頻率、新增與累積占比。 |
| controls.csv | 4 組無噪聲條件與 9 種訊噪比各 10 次試驗。M90_greedy 對應 residual。 |
| revote_480.csv | 全體逐檔數值。old 沿用原表，fixed 改選剩餘最強格點且固定門檻 10，new 另以重估門檻 9 投票。LPC 沿用原表。 |
| revote_summary.csv | 12 類及全體票數與改票方向。 |

- **original** 與 MATLAB 同樣以原始局部峰的高度排序，逐步收集中心左右各兩格的能量。重疊部分不重計，若中心已被覆蓋就跳過。所有局部峰都用完仍不到 90% 時才補選剩餘最強格點。fallback_rate 為需要補選的框比例。
- **residual** 每一步都從尚未覆蓋的功率中取最大值，其他規則不變。它是另一個選取策略，仍不保證帶數最少。
- **minimum** 動態規劃求自由選取互不重疊的 5 格區間時，達到 90% 所需的最少區間數。只用於描述能量集中度，未用於投票。每步以「略過末格」與「加上末 5 格及其前綴的最佳組合」兩者較大值更新。程式另以窮舉核對小型範例。
- **peak_at_5k_rate** 是最強格點位於 4.5–5.5 kHz 的有效框比例。share_5k 是該帶功率除以 80 Hz–10 kHz 功率的框間中位數。mean_spectrum_peak_Hz 是有效框平均功率譜的最高格點。peak_iqr_Hz 是逐框最強格點頻率的四分位距，主峰換軌時也會變大。share_fixed100 以平均功率譜主峰 ±100 Hz 計算。
- **share_lt2k** 指分析頻帶內低於 2 kHz 的功率占比。share_inband 的分母為非直流單邊頻譜的功率和。two_peaks_rate 是 2–8 kHz 有兩個相距至少 300 Hz、各自五格能量占比至少 10% 的局部峰的框比例。這些指標皆無法辨識聲源。
- **loud、ref** 以 0.05 秒為步距選 0.5 秒區間，至少有 20 個完整有效框。分別按時域總平方和與參考頻帶絕對功率平均值挑選。q4、q1 為未加窗去平均功率最高與最低的各四分之一有效框，框數向上取整。選段後仍用原分析範圍評分。
- **events** 僅在過半音框主峰位於 4.5–5.5 kHz 的檔案中，選取該頻帶功率距最大值 6 dB 內、至少連續 3 框且累積功率最高的區間，另列 3、10 dB 供比較。這是探索性篩選，無法確認為單一個體或單次發聲。

## 文獻及錄音來源

- [Jonsson et al. (2021)，圖 3B](https://doi.org/10.3389/fevo.2021.647786)
- [ESC-50 資料集](https://github.com/karolpiczak/ESC-50) 及[逐檔授權](https://github.com/karolpiczak/ESC-50/blob/master/LICENSE)。試聽來自原專案的 ESC-50 片段，供非商業課堂研究。
- [Sclolex，crickets.wav](https://freesound.org/people/Sclolex/sounds/210540/) 與 [Znalac，Crickets Orchestra.flac](https://freesound.org/people/Znalac/sounds/163697/) 為 CC0。前者另擷取 0.522–0.813 秒。
- [RSilveira_88，Crickets_04.wav](https://freesound.org/people/RSilveira_88/sounds/216213/)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，使用 ESC-50 已剪輯、轉取樣率和單聲道版本。

