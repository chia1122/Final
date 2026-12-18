# 公雞與母雞的原音、加法與減法合成比較

頁面預設跟隨系統，也可以在頁首切換淺色或深色。圖表與播放器會同步切換，列印採淺色。深色圖檔位於 results/ASAS_rooster_vs_hen_dark.png。

下載 ASAS_rooster_vs_hen.html 後，用 Chrome 或 Edge 直接開啟即可離線試聽，無需安裝 Python。公雞與母雞各選五峰完整波形分數由低到高的第 20 檔。若預覽環境限制 JavaScript，頁面會保留預設版的原生播放器，請在瀏覽器開啟下載的 HTML 使用滑桿。

## 即時試聽

- 點 A 原音、B 加法或 C 減法開始播放，再點同一版可暫停。單獨播放時，切換版本保留播放位置。可點波形跳轉，公雞預設循環前 1.9 秒，母雞循環整段 5 秒。取消循環可聽完整錄音一次。
- 公雞和母雞各自保留設定。B 每框可選 1–32 個正弦波，C 可選 2–64 階 LPC。拖動、按加減鍵或在滑桿使用方向鍵都能調整。單獨播放時調整哪一個參數，就會切到對應版本。停止時先調整參數，再按播放。還原鈕只把該組重設為 5 個正弦波和 24 階 LPC。
- 按「依序播放」以目前參數連聽 A、B、C，各 5 秒，間隔 0.3 秒。連播時暫停循環，調整參數不會跳過正在播放的版本。下載按鈕會儲存目前選取版本的完整 5 秒、44.1 kHz 單聲道 PCM16 WAV。
- 互動版用每組整段原音的 RMS 為準，A、B、C 比 ABC 目錄的預設檔統一保留 4 dB 餘裕。190 組設定均可匹配整段音量，無需觸發備用的 0.90 峰值限制。滑桿不會重算下方的 80 檔統計或改變其他固定播放器。

## 互動版計算方式

- live_data.py 擷取兩個示範檔各有效音框的前 32 個強峰、加窗後正規化自相關及能量，另存合成激勵。results/live 的兩個二進位檔保留雙精度頻率和自相關，激勵按各檔峰值量化為 16 位元，僅儲存有效框和濾波器預熱區間。
- live-add.js 在瀏覽器對內嵌原音去除各框平均，用 Hann 加權最小平方法重新配適 K 組正弦、餘弦係數，再以重疊相加輸出。live-lpc.js 用 Levinson–Durbin 遞迴由同一組自相關得到各階 LPC 係數，依選定階數重新濾波，激勵與原音短時能量固定。
- 預設 5 個與 24 階直接讀取已封裝的 Python 試聽版本。其他每個整數值都由 live-core.js 及上述兩個模組在瀏覽器計算。正弦擬合的輸入與濾波激勵均經量化，與 Python 雙精度計算有細微差異。listen.js 優先用 Web Worker 進行運算，若環境限制 Worker 則使用主執行緒。以 Web Audio 播放，切換時以 12 ms 交叉淡化銜接。

## 試聽與減法合成

- results/rooster/ABC 與 results/hen/ABC 各包含 reference.wav、additive.wav、subtractive.wav 與一個 15.6 秒的連播 WAV。每組匹配三版整段 RMS，保留各版內部強弱變化，峰值不高於 0.90。這不是主觀等響度校準。原來 12 個 WAV 與 80 檔加法分析數據保留不變。
- 減法合成使用包內各組的 original.wav 估計參數。取樣率 44,100 Hz，窗長 2,048 點，步長 512 點，對稱 Hann 窗，保留距最大 RMS 30 dB 以內的有效框。估算 150–1,000 Hz 的基頻與正規化自相關。連續有效音框內的基頻用三點中位數平滑，再逐樣本線性內插，連續累計相位以產生脈衝列。
- 由自相關峰 q 算出脈衝功率權重 w = clip((q − 0.35) / 0.55, 0, 1)。逐樣本內插 w，將正規化脈衝乘上 √w，白噪聲乘上 √(1−w) 後相加。公雞和母雞的隨機種子分別為 20261218、20261219。激勵不含任何原音樣本或實際的預測殘差。
- 24 階自相關 LPC，對角載入 1e−9，係數 aₖ 乘 0.999ᵏ。每框濾波前加入 2,048 點合成激勵預熱，保留隨後一框，對齊原始框的 Hann 加權能量，再做窗和正規化重疊相加。整檔兩端加 3 ms 淡化。results/listening_levels.csv 記錄 RMS、峰值、極點半徑等檢查值。
- 減法只合成兩個示範檔。80 檔的重建分數維持原加法分析。因為減法聲源的相位是新生成的，沒有把它加入逐樣本殘差的分數排行。

## 重現

本資料夾放在原 ASAS 專案根目錄下。需要原本的 ASAS_Final_Project_SoundFile/rooster、ASAS_Final_Project_SoundFile/hen、median-480/recordings.csv 及同層 rooster-experiment/rooster_experiment.py。壓縮包已附上公雞實驗共用的運算模組，未包含整套原音。若在另一個位置解壓，可將下列第一行的 .. 替換成原專案的完整路徑。請保留既有專案中的原始檔。

在 chicken-comparison 目錄，以 Python 3.10 以上和 NumPy 1.24 以上執行。製圖另需 Pillow 10 以上，預設 Windows 微軟正黑體，可用 FONT_TC 與 FONT_TC_BOLD 環境變數指定繁中字型。測試版本為 Python 3.12、NumPy 2.3.5、Pillow 13。

```powershell
python -B compare.py --root ..
python -B subtractive.py
python -B live_data.py
python -B plot.py
python -B report.py
```

程式會更新本資料夾中的分析結果。若只重建網頁，解壓後執行 report.py 即可。重新產生預設試聽檔與模型可先執行 subtractive.py 和 live_data.py。沒有原始資料集時會沿用封裝的 32 個強峰頻率。腳本、樣式、模型與播放器均內嵌在 HTML 中。

報告敘述對應本次資料，換其他錄音時需重新分析、調整網頁與循環範圍。compare.py 會檢查 80 檔的有效框與 M90 是否吻合原專案。report.py 會回算 10 組加法分數，核對兩組 RMS、14 個內嵌 WAV 與兩張圖表。選用的 Node.js 18 以上測試指令為 `node check-live.cjs`，會跑過所有 190 個設定，檢查訊號長度、能量、峰值、相鄰設定差異，並將預設參數的重新合成結果與 Python 的音檔比較。

## CSV 與指標

- per_file.csv 為完整 80 檔。per_frame.csv 為 19,560 個有效框，frame_1based 為篩選前的音框序號。examples.csv 列出兩個試聽樣本。
- summary.csv 以 file 表示每檔等權，source 表示同來源先取中位數再按來源等權，source_exclusive 則再排除跨類共用的兩個來源。value 為中位數或欄位所指的 Spearman 相關係數。sensitivity.csv 含 7 種設定各 80 檔，改變評分框或基頻搜尋條件，沿用原本的自由五峰重建。
- LPC_dB、additive 沿用原報告。additive 的 1 表示推薦加法，0 表示推薦減法。其他量化結果從 WAV 計算。
- 周期性欄位 periodic 表示高週期性框占有效框的比例。f0_Hz 只採用高週期性框。f0f1_good 為高週期性框中基頻與第二諧波兩帶的合計能量占比，f0f1_all 保留所有基頻候選值。少於 10 框的分組以 nan 標記。
- bandK 為 K 個峰頻帶的能量比。freeK 與 harmK 則分別為 K 個獨立強峰和 K 條整數倍諧波合成的整段波形解釋率。gain_2to5 與 gain_5to10 表示同一檔案增加強峰數後的分數變化。
- below80 為完整錄音低於 80 Hz 的能量占比。bandlimited5 維持完整時長，對原音與殘差的整段 FFT 取 80 Hz–10 kHz 評分。matched5 使用相同頻段逐框計算後取中位數。欄位後綴 periodic 及 other 表示只看高週期性音框或其餘音框。
- 比率及分數皆以 1 代表 100%。波形分數是 1 減去殘差與原始平方和之比，理論上可為負值。分數不能直接換算為聽感相似度。

原音取自專案使用的 [ESC-50](https://github.com/karolpiczak/ESC-50) 錄音。試聽用原音與衍生版本保留適用的原資料授權條件。
