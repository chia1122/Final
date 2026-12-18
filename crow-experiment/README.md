# 烏鴉的高 M90，能決定合成方法嗎？

離線報告請用瀏覽器開啟 ASAS_crow_experiment.html。圖表、音訊與盲聽功能都在同一檔。網路僅用於開啟外部文獻。若只想聽特定版本，跳到「直接試聽或盲評」，選好錄音再按「直接顯示方法」。盲評只保留在當下頁面，完成每組七個評分後可以匯出 CSV。請先調低音量。

## 實驗摘要

烏鴉、公雞各有 40 檔。烏鴉的 M90 中位數為 16，公雞為 4.5。三個結果值得分開報告。

- **選段效應**　32 個可分辨單聲與全檔配對，5 檔改票。基頻追蹤率配對變化的中位數為零。短片段不保證更容易辨認基頻。
- **諧波與時間變化**　使用所有有效框的候選基頻，前 12 條諧波能量占比中位數為烏鴉 31.1%、公雞 82.8%。烏鴉的追蹤率中位數只有 5.0%。有些單聲諧波很強，但無法把所有未對齊的能量稱為非週期噪音。
- **重建目標**　烏鴉 40 檔都是自由十峰波形解釋率最高，中位數 67.8%。白噪音加 LPC 在 40 檔的對數頻譜距離都低於自由十峰。就連原先投加法的 7 檔也如此。主觀結果尚未收集。

## 重跑

請將 crow-experiment 與 ASAS_Final_Project_SoundFile、median-480 放在同一層。使用原有 crow 與 rooster 的 80 個 WAV 和 median-480/recordings.csv。套件附選段、範例音檔及所有結果，不另外複製整套原始資料。若同層有原本的 rooster-experiment/results，驗證時會一併核對先前自由兩峰、五峰和十峰的重建結果。

在 crow-experiment 中執行以下指令。實測為 Python 3.12、NumPy 2.3.5、pandas 3.0.1、Pillow 13.0.0。圖表預設使用 Windows 微軟正黑體。其他平台可設定 FONT_TC、FONT_TC_BOLD，指定支援繁體中文的字型檔。

```powershell
python -m pip install -r requirements.txt
python -B experiment.py --workers 3
python -B seed_check.py --workers 3
python -B summarize.py
python -B figures.py
python -B build_report.py
python -B verify.py
```

重跑會更新此資料夾中的同名結果。分析程式可用 --part full 或 --part clips 分開重算。圖文解讀、檢查條件與示例針對這批資料，換資料時應更新。原始錄音、MATLAB 投票與前次實驗均不會被改動。

## 檔案與欄位

| 路徑 | 用途 |
| --- | --- |
| annotation.md、segments.csv | 40 檔的標記方式與 68 個 B/C/D 片段的起訖和依據。 |
| results/full.csv、clips.csv | 各類逐檔及逐段分析。另有一列 first2，重現 2-109231-C-9.wav 前兩秒，排除於 B/C/D 統計。 |
| results/full_frames.csv、clips_frames.csv | 音框索引從各區間的 1 起算，center_s 是原 WAV 的絕對秒數。只有有效框。r 是自相關係數，yin_ok 才是 YIN 通過旗標。 |
| results/full_models.csv、clips_models.csv | 原音、七種主要模型、自由八峰、固定十諧波、自由兩峰。fit 是原始增益波形解釋率，fit_rms 為整段 RMS 匹配後的解釋率。bandfit 為 80–10,000 Hz 內逐框殘差功率解釋率的中位數。 |
| results/summary.csv、correlations.csv | file 與 source 等權統計、可計算樣本數及 Spearman 相關。 |
| results/paired_changes.csv、paired_summary.csv | 每段減去相同錄音全檔結果。median 是逐檔差異中位數，source_delta 先在同來源取差異中位數。 |
| results/vote_check.csv、seeds.csv | 依原投票檢查各模型優勝次數，另附 40 檔 × 5 組種子 × S1/H1 的配對敏感度測試。 |
| results/case_timeline.csv、fixed_grid.csv | 案例逐框低頻占比、主峰與 M90，以及保持原始全檔框格與音量門檻時的片段結果。 |
| results/synthetic_controls.csv | 六組人工訊號，僅用於驗證分析方法。 |
| results/audio、review | 七組試聽共 56 個等 RMS 音檔，另有 68 個人工標記原音片段，各自做峰值調整便於複核。 |
| results/*.png | 四張 1600 × 900 的簡報圖。 |
| credits.csv | 試聽與複核音檔的原始來源 ID、作者、原始授權標示與網址。 |

比例用 0–1 表達，變化值乘以 100 即為百分點。波形或殘差解釋率可為負。NaN 或空白為資料不足，勿改成零。acf_2048 是自相關門檻通過比例，acf2048_n 是通過框數，acf2048_pairs 是相鄰通過對數。herK_all 使用每框最佳候選，即使未達門檻。herK_good 僅使用 r ≥ 0.70 的框，每檔至少十框。shiftK 是兩個偏移版本的平均，gainK 先每框相減再彙總。未通過的候選仍保留在逐框檔。固定諧波對照以通過框的基頻中位數為準，沒有通過框時改用所有候選的中位數。

## 模型與評分

自由峰每條使用頻率與兩個正弦、餘弦係數。時變諧波每框只傳一個共同基頻，再加每條的兩個係數。S1 使用 24 個 LPC 係數和一個增益。S2 另傳基頻。H1 將時變十諧波與殘差的 24 階濾波噪音相加，共 46 個參數。Fixed10 的基頻全檔固定，只計每框更新的 20 個係數。參數量不計一次性的設定、音框遮罩、種子和試聽增益。

S1、H1 共用同一個連續白噪音序列。S2 線性內插逐框候選基頻後積分，以相位越過整數的位置產生脈衝，脈衝能量分配到相鄰樣本。每個全極點濾波器先預跑 2,048 點，再以 Hann 權重匹配目標框能量並正規化重疊相加。S1、S2 未對齊原始相位。LSD 與合成包絡誤差取有效框的平均後才跨檔取中位數。原投票的 LPC_Error_dB 是理論濾波器與原音的逐框包絡誤差中位數，兩者分開使用。

盲聽採各組隨機順序與五點相似度評分。評分按鈕需播放過原音及該樣本才會啟用，沒有最短播放時間限制。按下公開方法或匯出後該組即鎖定。為降低事前提示，正式試聽時可先開啟報告的 #lab 位置，避免受試者先閱讀客觀結果。這份資料未收集真人盲評，不應把客觀排序當成聽感偏好。

## 來源

- [ESC-50，Karol J. Piczak](https://github.com/karolpiczak/ESC-50) 與[逐檔來源及授權](https://github.com/karolpiczak/ESC-50/blob/master/LICENSE)。片段與合成檔供課堂研究比對，包含切段、調整增益及模型重建。使用時請保留來源資料。
- [Mates 等人（2015），美洲烏鴉](https://pmc.ncbi.nlm.nih.gov/articles/PMC4237024/)
- [de Cheveigné 與 Kawahara（2002），YIN](https://doi.org/10.1121/1.1458024)
- [Muyshondt 等人（2017），公雞](https://doi.org/10.1098/rsos.171286)

