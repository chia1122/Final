# 36 段候選音檔逐段檢查

依前次波形評分重現候選順序。聲源與背景干擾待試聽。最強區間適合先定位高能量事件，也可能是干擾。

較活躍時間以 50 ms 為單位，門檻隨各檔音量調整。強弱差是最強與最弱各 20% 小窗 RMS 的中位數比值。平頂篩查尋找連續至少 8 個完全相同的樣本，且振幅達該檔峰值的 90%。未觸發仍可能有其他失真。

| 類別 | 順序 | WAV | 較活躍時間 (秒) | 強弱差 (dB) | 最強 50 ms 起點 (秒) | 峰值 (dBFS) | 平頂處數 |
|---|---:|---|---:|---:|---:|---:|---:|
| cat | 1 | [1-34094-A-5.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cat/1-34094-A-5.wav>) | 3.20 | 25.5 | 2.20 | -3.4 | 0 |
| cat | 2 | [1-79113-A-5.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cat/1-79113-A-5.wav>) | 3.90 | 56.3 | 0.95 | -19.4 | 0 |
| cat | 3 | [2-83934-B-5.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cat/2-83934-B-5.wav>) | 3.35 | 19.6 | 2.35 | -9.2 | 0 |
| chirping_birds | 1 | [5-243459-B-14.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/chirping_birds/5-243459-B-14.wav>) | 3.35 | 21.7 | 4.50 | -8.2 | 0 |
| chirping_birds | 2 | [5-243448-A-14.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/chirping_birds/5-243448-A-14.wav>) | 4.35 | 54.7 | 3.20 | -18.4 | 0 |
| chirping_birds | 3 | [2-72547-D-14.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/chirping_birds/2-72547-D-14.wav>) | 3.20 | 21.4 | 1.90 | -17.3 | 0 |
| cow | 1 | [5-202795-A-3.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cow/5-202795-A-3.wav>) | 2.90 | 25.4 | 4.85 | -4.0 | 0 |
| cow | 2 | [4-174860-A-3.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cow/4-174860-A-3.wav>) | 2.90 | 23.9 | 4.15 | -3.2 | 0 |
| cow | 3 | [4-181955-A-3.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/cow/4-181955-A-3.wav>) | 4.35 | 15.7 | 0.10 | -0.7 | 0 |
| crickets | 1 | [5-216216-A-13.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crickets/5-216216-A-13.wav>) | 3.30 | 26.8 | 0.30 | -10.7 | 0 |
| crickets | 2 | [5-204352-B-13.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crickets/5-204352-B-13.wav>) | 4.20 | 18.8 | 2.30 | -10.9 | 0 |
| crickets | 3 | [3-162786-A-13.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crickets/3-162786-A-13.wav>) | 3.20 | 19.2 | 4.50 | -8.1 | 0 |
| crow | 1 | [1-56233-A-9.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crow/1-56233-A-9.wav>) | 3.35 | 24.4 | 0.15 | -6.2 | 0 |
| crow | 2 | [3-129264-A-9.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crow/3-129264-A-9.wav>) | 3.95 | 71.2 | 1.30 | -6.0 | 0 |
| crow | 3 | [4-173865-A-9.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/crow/4-173865-A-9.wav>) | 3.65 | 26.2 | 3.30 | -1.8 | 0 |
| dog | 1 | [3-136288-A-0.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/dog/3-136288-A-0.wav>) | 4.40 | 22.7 | 1.50 | -9.2 | 0 |
| dog | 2 | [2-117271-A-0.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/dog/2-117271-A-0.wav>) | 2.85 | 24.4 | 1.20 | -0.3 | 0 |
| dog | 3 | [5-217158-A-0.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/dog/5-217158-A-0.wav>) | 2.80 | 27.9 | 0.65 | -2.4 | 0 |
| frog | 1 | [2-52085-B-4.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/frog/2-52085-B-4.wav>) | 3.60 | 27.8 | 2.55 | -0.8 | 0 |
| frog | 2 | [4-99193-A-4.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/frog/4-99193-A-4.wav>) | 3.15 | 22.3 | 4.20 | -1.7 | 0 |
| frog | 3 | [1-18757-A-4.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/frog/1-18757-A-4.wav>) | 3.80 | 18.8 | 3.90 | -0.5 | 0 |
| hen | 1 | [5-248341-B-6.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/hen/5-248341-B-6.wav>) | 3.35 | 37.7 | 1.40 | -5.7 | 0 |
| hen | 2 | [3-178096-A-6.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/hen/3-178096-A-6.wav>) | 3.75 | 21.4 | 3.15 | -0.1 | 0 |
| hen | 3 | [1-72229-A-6.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/hen/1-72229-A-6.wav>) | 3.55 | 19.4 | 0.10 | -2.9 | 0 |
| insects | 1 | [2-99955-A-7.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/insects/2-99955-A-7.wav>) | 3.30 | 34.8 | 2.50 | -14.2 | 0 |
| insects | 2 | [4-130891-A-7.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/insects/4-130891-A-7.wav>) | 3.05 | 67.2 | 2.05 | -5.7 | 0 |
| insects | 3 | [2-81970-C-7.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/insects/2-81970-C-7.wav>) | 4.45 | 22.1 | 1.05 | -25.9 | 0 |
| pig | 1 | [4-132383-B-2.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/pig/4-132383-B-2.wav>) | 3.65 | 22.8 | 2.60 | -3.2 | 0 |
| pig | 2 | [2-37870-A-2.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/pig/2-37870-A-2.wav>) | 3.65 | 19.3 | 2.35 | -5.1 | 0 |
| pig | 3 | [4-147240-A-2.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/pig/4-147240-A-2.wav>) | 4.40 | 15.6 | 2.75 | -5.8 | 0 |
| rooster | 1 | [4-164021-A-1.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/rooster/4-164021-A-1.wav>) | 2.65 | 74.2 | 1.90 | -1.9 | 0 |
| rooster | 2 | [1-43382-A-1.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/rooster/1-43382-A-1.wav>) | 2.50 | 80.4 | 0.50 | -0.2 | 0 |
| rooster | 3 | [3-154957-A-1.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/rooster/3-154957-A-1.wav>) | 2.50 | 88.0 | 1.45 | -0.0 | 0 |
| sheep | 1 | [4-250864-A-8.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/sheep/4-250864-A-8.wav>) | 3.45 | 37.8 | 0.50 | -0.1 | 0 |
| sheep | 2 | [5-200329-A-8.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/sheep/5-200329-A-8.wav>) | 3.20 | 24.3 | 4.95 | -18.4 | 0 |
| sheep | 3 | [1-49409-A-8.wav](<C:/Users/Chia/Desktop/BIIC/ASAS/Final/ASAS_Final_Project_SoundFile/sheep/1-49409-A-8.wav>) | 4.00 | 18.2 | 4.80 | -5.2 | 0 |
