# ASAS 蛙鳴時間包絡實驗

以瀏覽器開啟同層的 ASAS_frog_experiment.html 即可離線閱讀。報告含兩張 16:9 圖、一段 ESC-50 原音、兩段從原音擷取包絡後的單音示範，以及三段合成對照。請先調低音量。圖檔可直接放入簡報。

## 可直接放入報告的結果

我們以 3.99 ms 矩形窗、0.50 ms 步距估計振幅包絡，並以自相關與連續峰距篩選規律峰列。在 40 段 ESC-50 蛙鳴中，18 段符合條件，其中 16 段至少有一個 46.44 ms 音框涵蓋同一峰列的兩個以上包絡峰。18 段的逐檔峰距中位數為 10.98 ms，多峰框占全部有效框的逐檔比例中位數為 41.2%。因此保留原窗計算 M90 與 LPC，另以短窗描述振幅變化。這批資料無法推定蛙種、鳴囊狀態或哪種合成方法的聽感較佳。

## 重現方式

將 frog-experiment 資料夾放在專案根目錄下，與 ASAS_Final_Project_SoundFile 和 median-480 並列。需有原始 frog 目錄中的 40 檔 WAV 及 median-480/recordings.csv。壓縮檔未包含整套資料集。

實測 Python 3.12、NumPy 2.3.5、Pillow 13.0.0。前兩個步驟只需 NumPy。製圖預設使用 Windows 微軟正黑體，其他平台可用 FONT_TC 和 FONT_TC_BOLD 環境變數指定正體中文常規及粗體字型。於本資料夾執行以下指令，將重建本資料夾內的結果，不會寫入原始錄音或原投票表。

~~~powershell
python -B spectral.py
python -B run.py
python -B figures.py
python -B report.py
python -B verify.py
~~~

除獨立核對用的 spectral.py 外，其他指令可加 --root 指定專案根目錄。報告與驗證的預期值對應本批 40 檔。更換資料時應重新檢查圖說與統計值。

## 實驗如何判讀

- 每段先取各自的峰距、半高寬與框比例，再彙整檔案。相同 CLIP_ID 的錄音可能相依，來源等權版本另見 summary.csv。
- 原始 2,048 點窗每 512 點移動一次。窗內峰數按同一峰列的時間位置計算。每個較短計數區間沿用原中心點，不涉及短窗版本的 M90。
- 合成波形參照 Kuczynski 等人（2010）實驗一。第 1 個脈衝從 0.1 秒開始，載波連續鎖相。對 0 至 1 的 u，設 g(u) = (1 − exp(−3u)) / (1 − exp(−3))。4 ms 上升段取 g(u)，7 ms 下降段取 1 − g(u)，其餘 11 ms 振幅為零。指數係數 3 與跨脈衝相位選擇為本實驗設定，沒有使用論文原始聲檔。
- 原規則先取局部峰，才補剩餘功率最高的格點。residual_first 每次直接取未被計入的最高格點，兩法均取左右各兩格。此為選取順序對照，不能替換原 M90 後沿用原來的投票基準。
- A、B 示範使用同一條 2,131.8 Hz 正弦波。RMS 包絡以線性內插回到原取樣率，兩端各 5 ms 淡入淡出。原音與兩段示範整體 RMS 相同。此為控制變因示範。

## 結果資料夾 results

| 檔案 | 內容 |
|---|---|
| files.csv | 40 列。原 M90、LPC 與票向，頻帶能量占比，自相關、峰距、半高寬及各窗寬的計數。空欄表示無法估計。 |
| peaks.csv | 1,846 個合格峰。sample 為自 0 起算的取樣點，train 與 peak 自 1 起算，prev_gap_ms 只在同一峰列內計算。 |
| frames.csv | 14,086 個原始有效框。frame 自 1 起算，start_sample 自 0 起算。peaks 是 2,048 點內單一峰列的最大峰數，其他欄位另標點數。未通過篩選的檔案皆記 0，代表無合格峰。 |
| summary.csv、sensitivity.csv | 主設定與 10 個單項變更的摘要和逐檔表。near_22 定義為峰距在 19.8 到 24.2 ms 之間。 |
| controls.csv、control_peaks.csv、control_frames.csv | 三個合成對照的統計值，以及脈衝雙音的逐峰與逐框紀錄。 |
| alignment.csv、contrast.csv | 合成脈衝前補零的框對齊試驗、各種窗長與步距的峰谷對比。 |
| listening.csv | 兩段單音示範的實際 RMS 與重測結果。 |

所有 share 與 multi_of 欄位為 0 到 1 之間的比例。fixed_pair_share 是最接近 1,300 與 2,600 Hz 的兩格各自向左右延伸兩格，wide_share 改成各 ±250 Hz，top2_share 是原 M90 規則前兩次選取的合計。hit 為至少有一個合格峰的框數，multi 為同列至少有兩峰的框數。local_runs 為未施加自相關門檻的峰列數，runs 為最終通過列數。

## 資料與參考文獻

- [Gridi-Papp (2008)](https://doi.org/10.1121/1.2897001)，樹蛙發聲狀態與諧波分布。
- [Kuczynski et al. (2010)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2912757/)，實驗一、圖 1A。
- [Piczak (2015)，ESC-50](https://github.com/karolpiczak/ESC-50)。報告內嵌的 1-15689-A-4.wav 取自 reinsamba 的 [tree frog.wav](https://freesound.org/people/reinsamba/sounds/15689/)（原作 CC BY），由 ESC-50 選段。demo_176.wav、demo_2048.wav 是取其包絡後合成的教學示範。[音源署名](https://github.com/karolpiczak/ESC-50/blob/master/LICENSE) 與 [資料集授權 CC BY-NC 3.0](https://creativecommons.org/licenses/by-nc/3.0/)。

