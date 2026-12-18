"""Build a separate Markdown copy in the ASAS root. The source report and slides stay intact."""
from pathlib import Path
import re
home=Path(__file__).resolve().parent
root=home.parent
s=(root/'ASAS_synthesis_report.md').read_text(encoding='utf-8-sig')
section=(home/'ASAS_mammals_section.md').read_text(encoding='utf-8')
s=s.replace('本文的 01–12 對應 PowerPoint 第 2–13 頁。','本文沿用 01–12 的原簡報編號。第 12 節已加入哺乳類重建實驗，附錄 F 提供完整數據與方法。本版為更新講稿，原簡報檔維持原樣。')
s=s.replace('這些票數用來安排試做順序，重建品質仍待合成與盲聽驗證。','這些票數用來安排試做順序。接著以貓、狗、豬、羊的 160 段錄音重建驗證，檢查同樣的投票結果是否對應相同的聲學特性。真人盲聽仍待收集。')
a=s.index('## 12 ｜')
b=s.index('## 附錄 A',a)
prior=s[a:b]
current="""## 12 ｜ 同樣投減法的豬與羊，要用同一種聲源嗎？

原投減法的豬叫有 31 段，羊叫有 30 段。固定每框的 24 階 LPC 濾波器，分別用白噪聲與週期脈衝驅動。脈衝時序依候選基頻變化，兩種聲源都按原音框能量匹配增益。

| 原投減法的錄音 | 前五峰功率 | 高週期性框 | 脈衝使 SC 降低 | 脈衝使 LSD 降低 |
|---|---:|---:|---:|---:|
| 豬 | 68.6% | 5.3% | 5/31 | 0/31 |
| 羊 | 68.8% | 20.9% | 20/30 | 0/30 |

**讀圖重點**　兩組的能量集中度相近，羊具有明顯週期的音框較多。線性頻譜相對誤差（SC）受強峰影響較大，對數頻譜距離（LSD）也重視微弱頻帶。脈衝對羊叫的強峰較有幫助，但白噪聲對這 61 段的 LSD 都較有利。

**從鳥、蟲到哺乳類**　公雞示範少數強峰如何重建主要聲音，烏鴉與蟋蟀說明選段及背景聲如何影響分析。豬與羊再把「濾波器能否描述包絡」和「哪一種聲源能重現時間結構」分開檢驗。貓與狗的加法票雖同為 32/40，八峰加法的波形解釋率中位數仍相差約 10 個百分點。

**結尾講稿**　「我們原先用兩個特徵決定先做哪一版。豬和羊多數都投減法，前五個峰值頻帶也都涵蓋約七成能量。但如果把白噪聲換成週期脈衝，羊有三分之二的錄音改善了強峰附近的重建，豬只有約六分之一。把微弱頻帶也算進來，這 61 段的對數頻譜距離又都由白噪聲勝出。所以投票只能決定第一步。要選聲源，還得看週期性，以及想保留聲音的哪一部分。」 

[四類實驗報告](mammals-followup/ASAS_mammals_report.pdf) · [離線盲聽](mammals-followup/ASAS_mammals_blind.html) · 完整實驗見附錄 F。盲聽頁不提供客觀分數，適合先讓聽者獨立作答。

---

"""
s=s[:a]+current+s[b:]
previous=prior[prior.index('1. **對齊'):prior.index('**結尾講稿**')].strip()
s=s.rstrip()+'\n15. Boersma, P. (1993). [Accurate short-term analysis of the fundamental frequency and the harmonics-to-noise ratio of a sampled sound](https://www.fon.hum.uva.nl/paul/papers/Proceedings_1993.pdf). *IFA Proceedings*, 17, 97–110. 參見式 4。本文使用簡化的自相關估計。\n'
section=section.replace('(pig_sheep.svg)','(mammals-followup/pig_sheep.png)')
section=re.sub(r'^(#{2,3}) ',r'#\1 ',section,flags=re.M)
s+='\n---\n\n## 附錄 F ｜ 貓、狗、豬、羊的聲學特徵與合成驗證\n\n'+section.split('\n',1)[-1].strip()+'\n\n'
s+='### 如何把結果用到其他類別\n\n'+previous+'\n\n參考 [11, 15]。哺乳類試驗的[方法、限制與重現流程](mammals-followup/README.md)另列。以上跨類別驗證計畫仍需依錄音來源保留獨立測試集。\n'
assert s.count('## 12 ｜')==1 and s.count('## 附錄 F')==1
(root/'ASAS_synthesis_report_mammals.md').write_text(s,encoding='utf-8')
