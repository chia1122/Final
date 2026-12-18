"""Generate slide-ready, 16:9 figures from the measured CSV files and original WAVs."""
from pathlib import Path
import csv
from functools import lru_cache
import os
from PIL import Image, ImageDraw, ImageFont
from rooster_experiment import np, N, HOP, W, BIN, LO, HI, read_audio, ranks

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"
S=2
INK="#192D5A"
MUTED="#51627B"
BLUE="#1255CC"
TEAL="#007C79"
GOLD="#EDAF48"
GRID="#D9E2EF"
LIGHT="#F1F6FC"


def read(name):
    with (OUT/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def series(rows, key):
    return np.array([float(r[key]) for r in rows])


@lru_cache(None)
def font(size,bold):
    path=os.getenv("FONT_TC_BOLD" if bold else "FONT_TC", "C:/Windows/Fonts/msjh"+("bd" if bold else "")+".ttc")
    return ImageFont.truetype(path, size*S)


def txt(x,y,s,size=24,color=INK,b=False,anchor="lm"):
    ft=font(size,b)
    box=draw.textbbox((x*S,y*S),s,font=ft,anchor=anchor)
    assert box[0]>=0 and box[2]<=1600*S and box[1]>=0 and box[3]<=900*S, (s,box)
    draw.text((x*S,y*S), s, font=ft,fill=color,anchor=anchor)


def line(x,y,a,b,c=GRID,w=1):
    draw.line((x*S,y*S,a*S,b*S),fill=c,width=int(w*S))


def rect(x,y,a,b,c):
    draw.rectangle((x*S,y*S,a*S,b*S), fill=c)


def point(x,y,c,r=7):
    draw.ellipse(((x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S),fill=c,outline="white",width=2*S)


def new(title, subtitle, label):
    global img,draw
    img=Image.new("RGB",(1600*S,900*S),"white")
    draw=ImageDraw.Draw(img)
    rect(68,49,80,83,GOLD)
    txt(99,66,"ASAS   /   "+label,22,BLUE,True)
    txt(1532,66,"ESC-50     /     公雞啼聲實驗",21,MUTED,True,"rm")
    txt(66,136,title,46,INK,True)
    txt(69,204,subtitle,26,MUTED)
    line(68,241,1532,241)


def save(name, note):
    line(68,812,1532,812)
    txt(68,853,note,20,MUTED)
    img.save(OUT/name, optimize=True)


def spectrum():
    frames=read("per_frame.csv")
    new("兩段啼聲的基頻都接近 600 Hz，最強的諧波卻不同",
        "各取主要發聲區間後半段的 86 個高週期性音框，比較基頻（H1）與第二諧波（H2）合計占多少能量。","01    諧波結構")
    for col,(fn,h,color,pale) in enumerate([("4-164021-A-1.wav",2,BLUE,"#E8F0FF"),("2-81270-A-1.wav",3,TEAL,"#E1F4F0")]):
        dx=col*752
        a=68+dx
        rows=[r for r in frames if r["file"]==fn and r["event_half"]=="2" and r["good"]=="1"]
        idx=series(rows,"frame_1based").astype(int)-1
        assert len(idx)==86
        x=read_audio(HERE.parent/"ASAS_Final_Project_SoundFile"/"rooster"/fn)
        z=np.lib.stride_tricks.sliding_window_view(x,N)[::HOP][idx]
        p=abs(np.fft.rfft((z-z.mean(1,keepdims=True))*W))**2
        med=np.median(p/p[:,LO:HI+1].sum(axis=1)[:,None],axis=0)
        db=10*np.log10(np.maximum(1e-5, med))
        hz=np.median(series(rows,"F0_Hz"))
        h12=np.median(series(rows,"H1")+series(rows,"H2"))
        main=np.sum(abs(series(rows,"peak1_Hz")/series(rows,"F0_Hz")-h)<=.1)
        txt(a,284,f"估計基頻 {hz:.0f} Hz",32,color,True)
        txt(a+710,284,fn,21,MUTED,False,"rm")
        txt(a,329,f"最強峰落在第{['二','三'][col]}諧波附近的音框有 {main} / 86 個",24)
        xx=lambda f:a+68+f/2600*637
        yy=lambda n:393-n/50*226
        for n in (0,-10,-20,-30,-40,-50):
            line(xx(0),yy(n),xx(2600),yy(n))
            txt(xx(0)-15, yy(n),str(n),19,MUTED,False,"rm")
        txt(a+5,369,"dB",18,MUTED)
        for f in (0,600,1200,1800,2400):
            line(xx(f),yy(-50),xx(f),yy(-50)+6,MUTED)
            txt(xx(f),yy(-50)+26,str(f),19,MUTED,False,"mm")
        txt(a+711,645,"Hz",18,MUTED,False,"rm")
        for j in [1,2,3]:
            line(xx(j*hz),yy(0),xx(j*hz),yy(-50),"#B4C2D8",1)
            txt(xx(j*hz),369,f"H{j}",23,color if j==h else MUTED,True,"mm")
        points=[(xx(i*BIN)*S,yy(db[i])*S) for i in range(LO,int(2600/BIN)+1)]
        draw.polygon([*points,(points[-1][0],yy(-50)*S),(points[0][0],yy(-50)*S)],fill=pale)
        draw.line(points,fill=color,width=3*S,joint="curve")
        peak=LO+np.argmax(med[LO:int(2600/BIN)])
        point(xx(peak*BIN),yy(db[peak]),color,8)
        rect(a,687,a+710,775,pale)
        txt(a+24,730,"H1 + H2 能量占比中位數",25,INK,True)
        txt(a+684,730,f"{h12:.1%}",42,color,True,"rm")
    save("ASAS_rooster_harmonics.png","每框功率除以 80 Hz–10 kHz 總功率後，逐頻格取中位數並轉為 dB。圖示至 2,600 Hz。H1、H2 各計最近頻格及左右各兩格。")


def fit():
    r=read("per_file.csv")
    c=read("crow_control.csv")
    new("每框用 5 個強峰重建，公雞的波形解釋率高於烏鴉",
        "公雞與烏鴉各 40 段。每框獨立選峰，估計每個正弦波的頻率、振幅與相位，再將相鄰音框重疊相加。","02    加法重建")
    txt(68,289,"公雞的 M90 越低，5 峰重建通常越好",29,INK,True)
    txt(68,340,"整段波形解釋率",21,MUTED)
    txt(741,340,"Spearman ρ = -0.91",22,BLUE,True,"rm")
    x=lambda a:156+a/17*590
    y=lambda b:674-b*281
    for i in range(0,101,20):
        line(x(0),y(i/100),x(17),y(i/100))
        txt(x(0)-17,y(i/100),f"{i}%",20,MUTED,False,"rm")
    for i in range(0,17,2):
        txt(x(i),704,str(i),20,MUTED,False,"mm")
    txt((x(0)+x(17))/2,753,"M90（逐檔頻帶數中位數）",22,MUTED,False,"mm")
    m=series(r,"M90")
    v=series(r,"fit_free5")
    assert np.round(np.corrcoef(ranks(m),ranks(v))[0,1],2)==-.91
    for a,b in zip(m,v):
        point(x(a),y(b),BLUE,7.5)
    line(794,279,794,770)
    txt(841,289,"兩類錄音的波形解釋率中位數",29,INK,True)
    for x0,col,name in [(846,BLUE,"公雞"),(960,TEAL,"烏鴉")]:
        rect(x0,333,x0+18,351,col)
        txt(x0+29,342,name,21)
    for j,k in enumerate((2,5,10)):
        top=398+j*129
        txt(844,top+35,f"{k} 峰",25,INK,True)
        for i,(rows,col) in enumerate([(r,BLUE),(c,TEAL)]):
            pct=np.median(series(rows,f"fit_free{k}"))
            left=933
            xx=left+pct*485
            yy=top+i*41
            rect(left,yy,left+485,yy+29,LIGHT)
            rect(left,yy,xx,yy+29,col)
            txt(1528,yy+14,f"{pct:.1%}",24,col,True,"rm")
    txt(841,765,"5 峰重建時，兩類中位數相差 29.3 個百分點。",23,BLUE,True)
    save("ASAS_rooster_fit.png","波形解釋率 = 1 - 殘差平方和 / 原音平方和，以完整 5 秒計算。散點圖每點代表一段公雞錄音，部分點重疊。此指標未評估聽感。")


if __name__=="__main__":
    spectrum()
    fit()
