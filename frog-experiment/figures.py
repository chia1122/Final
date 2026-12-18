"""Build two 16:9 figures from verified results. Pillow 10+, traditional Chinese font."""
import os, argparse
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from envelope import OUT,BASE,MS,FS,N,HOP,W,STEP,read,read_csv,rms
INK='#112F42'; GREEN='#007D72'; AMBER='#AC490E'; GREY='#4A6576'; LINE='#D5E0E2'
PAPER='#FCFDFC'; LIGHT='#FBEBD7'; BLUE='#324B9B'
S=2
@lru_cache(None)
def font(sz,bold):
    return ImageFont.truetype(os.environ.get('FONT_TC_BOLD' if bold else 'FONT_TC',
                        'msjhbd.ttc' if bold else 'msjh.ttc'),round(sz*S))
def label(x,y,txt,sz=26,clr=INK,bold=False,anchor='lm'):
    dr.text((round(x*S),round(y*S)),txt,font=font(sz,bold),anchor=anchor,fill=clr)
def coords(seq):
    return tuple(round(v*S) for v in seq)
def rect(x,y,xx,yy,color):
    dr.rectangle(coords((x,y,xx,yy)),fill=color)
def line(x,y,xx,yy,color,w=1.5):
    dr.line(coords((x,y,xx,yy)),fill=color,width=int(S*w))
def point(x,y,r,color):
    dr.ellipse(coords((x-r,y-r,x+r,y+r)),fill=color)
def start(num,head,sub):
    global im, dr
    im=Image.new('RGB',(1920*S,1080*S),PAPER)
    dr=ImageDraw.Draw(im)
    rect(0,0,1920,10,GREEN)
    label(78,58,'ASAS    /    蛙鳴的時間結構',26,GREEN,True)
    label(1842,58,num+'    /    02',25,GREY,True,'rm')
    label(75,128,head,54,INK,True)
    label(79,204,sub,29,GREY)
    line(78,245,1842,245,LINE,2)
def finish(name,foot):
    line(78,990,1842,990,LINE,2)
    label(78,1034,foot,23,GREY)
    im.resize((1920,1080),Image.Resampling.LANCZOS).save(OUT/name)

def trace(x,peak_rows,frame,y,cap,detail):
    first=(frame-1)*HOP
    center=(first+N/2)*MS
    scale=1600/160
    def xx(t):
        return 1020+(t-center)*scale
    e=rms(x); el=rms(x,N,STEP)
    ts=(np.arange(len(e))*STEP+W//2)*MS
    tl=(np.arange(len(el))*STEP+N//2)*MS
    mx=e.max()
    def yy(v):
        return y+220-202*v/mx
    a,b=xx(first*MS),xx((first+N)*MS)
    rect(a,y-4,b,y+220,LIGHT)
    line(a,y-3,a,y+220,'#D78F50',1.8)
    line(b,y-3,b,y+220,'#D78F50',1.8)
    for z in [0,.5,1]:
        yp=yy(z*mx)
        line(220,yp,1820,yp, LINE,1.8)
        label(194,yp,f'{z:.1f}',22,GREY,False,'rm')
    for z in [-80,-60,-40,-20,0,20,40,60,80]:
        xp=xx(z+center)
        line(xp,y+220,xp,y+227,GREY)
        label(xp,y+251,f'{z:+d}' if z else '0',22,GREY,False,'mm')
    for t,v,c in [(ts,e,GREEN),(tl,el,BLUE)]:
        indices=np.where(abs(t-center)<=80.5)[0]
        dr.line([coords((xx(t[i]),yy(v[i]))) for i in indices],fill=c,width=4*S,joint='curve')
    selected=[int(z['sample']) for z in peak_rows if first<=int(z['sample'])<first+N]
    for t in selected:
        point(xx(t*MS),yy(e[(t-W//2)//STEP]),10,PAPER)
        point(xx(t*MS),yy(e[(t-W//2)//STEP]),7.5,AMBER)
    label(77,y-37,cap,30,INK,True)
    label(1020,y-37,f'窗內有 {len(selected)} 個峰',28,AMBER,True,'mm')
    label(1840,y-37,detail,24,GREY,False,'rm')

def waveform(root):
    start('01','同一個 46.44 ms 音框，能容納幾個峰？',
          '以相同的 0.50 ms 步距觀察振幅變化。短窗能分開相鄰的峰與谷，長窗會把它們平均在一起。')
    line(83,288,149,288,GREEN,5)
    label(166,288,'3.99 ms RMS',26,GREEN,True)
    line(443,288,509,288,BLUE,5)
    label(526,288,'46.44 ms RMS',26,BLUE,True)
    rect(826,273,873,303,LIGHT)
    point(849,288,7,AMBER)
    label(892,288,'原音框範圍與峰值位置',25,AMBER,True)
    label(1840,288,'橫軸為距音框中心的時間（ms）',24,GREY,False,'rm')
    trace(read(OUT/'pulsed.wav'),read_csv(OUT/'control_peaks.csv'),17,372,
          '合成對照   /   週期設定為 22 ms','第 17 框  ·  0.186–0.232 秒')
    name='1-15689-A-4.wav'
    peaks=[r for r in read_csv(OUT/'peaks.csv') if r['file']==name]
    trace(read(root/'ASAS_Final_Project_SoundFile'/'frog'/name),peaks,379,701,
          '實錄範例   /   全檔峰距中位數為 10.98 ms','1-15689-A-4  ·  第 379 框  ·  4.389–4.435 秒')
    finish('frog_envelope.png','兩條曲線共用各檔短窗 RMS 最大值正規化。陰影標示原音框的時間範圍，峰數不含 Hann 權重。合成參數參考 Kuczynski 等人（2010）。')

def distribution():
    rows=sorted([r for r in read_csv(OUT/'files.csv') if int(r['runs'])],key=lambda r:float(r['period_ms']))
    assert len(rows)==18
    start('02','18 段錄音通過規律性篩選，16 段出現同框多峰',
          '40 段實錄來自 21 個來源。下圖只列出能辨識規律峰列的 18 段，合計 10 個來源。每列對應一段 5 秒錄音。')
    x0,x1=409,1180
    b0,b1=1270,1785
    def tx(t):
        return x0+t/90*(x1-x0)
    label(77,295,'錄音檔名',28,INK,True)
    label(x0,295,'相鄰峰距中位數（ms）',28,GREEN,True)
    label(1110,295,'虛線為文獻的 22 ms',23,AMBER,True,'rm')
    label(b0,295,'多峰框占全部有效框的比例',28,BLUE,True)
    for i in range(len(rows)):
        y=387+32.7*i
        if i%2==0:
            rect(72,y-16,1848,y+16,'#F1F5F6')
    for t in [0,15,30,45,60,75,90]:
        xp=tx(t)
        line(xp,367,xp,965,LINE,1)
        label(xp,344,str(t),22,GREY,False,'mm')
    for t in [0,25,50,75,100]:
        xp=b0+(b1-b0)*t/100
        line(xp,367,xp,965,LINE,1)
        label(xp,344,str(t)+'%',22,GREY,False,'mm')
    for yp in range(367,961,12):
        line(tx(22),yp,tx(22),yp+6,AMBER,2.4)
    for i,r in enumerate(rows):
        y=387+32.7*i
        label(78,y,r['file'][:-4],23,INK,True)
        p=float(r['period_ms'])
        t=tx(p)
        line(x0,y,t,y,GREEN,2.8)
        point(t,y,6.4,GREEN)
        label(t+11,y,f'{p:.1f}',22,GREEN,True)
        z=float(r['multi_of_active_2048'])
        xp=b0+(b1-b0)*z
        if z:
            rect(b0,y-6,xp,y+6,BLUE)
        label(xp+12,y,f'{100*z:.1f}%',22,BLUE,True)
    finish('frog_intervals.png','同一峰列至少有兩個峰落在 46.44 ms 框內才計為多峰框。逐檔比例的中位數為 41.2%。同來源的錄音可能重複取自相同聲景。')

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=BASE.parent)
    waveform(parser.parse_args().root)
    distribution()

