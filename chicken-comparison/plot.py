"""Render a slide-sized figure with true zero baselines. Requires Pillow and TC fonts."""
import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from compare import OUT, GROUPS, read_csv

def values():
    return {(row["group"],row["metric"]):float(row["value"])
            for row in read_csv(OUT/"summary.csv") if row["unit"]=="file"}

S=2
@lru_cache(None)
def font(size,bold):
    name=os.getenv("FONT_TC_BOLD" if bold else "FONT_TC","C:/Windows/Fonts/msjh"+("bd" if bold else "")+".ttc")
    return ImageFont.truetype(name,size*S)

def txt(x,y,text,size=23,c=None,b=False,anchor="lm"):
    ft=font(size,b)
    box=d.textbbox((x*S,y*S),text,anchor=anchor,font=ft)
    assert min(box)>=0 and box[2]<=im.width and box[3]<=im.height,(text,box)
    d.text((x*S,y*S),text,font=ft,anchor=anchor,fill=c or ink)

def rect(x,y,r,b,color):
    d.rectangle(tuple(v*S for v in (x,y,r,b)),fill=color)

def draw(dark=False):
    global im,d,ink
    if dark:
        background,ink,muted,grid="#101923","#EDF3FC","#BECDE0","#394B62"
        colors=("#8EBEFF","#66E0CA")
        track,highlight="#29394F","#1C2D43"
    else:
        background,ink,muted,grid="#FFFFFF","#162B51","#50617B","#DCE5EF"
        colors=("#1856BD","#007971")
        track,highlight="#F1F5FA","#EFF5FC"
    im=Image.new("RGB",(1600*S,900*S),background)
    d=ImageDraw.Draw(im)
    a=values()
    def val(g,k):
        return a[g,k]
    diff=(val("rooster","free5")-val("hen","free5"))*100
    rect(69,49,80,81,"#F3AC39")
    txt(98,65,"ASAS     /     公雞與母雞的加法合成",23,ink,True)
    for i,name in enumerate(("公雞","母雞")):
        x=1183+i*186
        rect(x,54,x+21,75,colors[i])
        txt(x+32,65,name+"  40 段",22,colors[i],True)
    txt(66,142,f"每框選 5 個強峰，公雞的波形解釋率高出 {diff:.1f} 個百分點",44,ink,True)
    txt(68,209,"公雞錄音中週期明顯的音框占比較高。只比較這些音框時，兩類聲音達到 90% 能量所需的頻帶數更接近。",24,muted)
    rect(68,253,1532,254,grid)
    rect(801,290,802,704,grid)
    txt(68,305,"不同峰數下的整段波形解釋率",30,ink,True)
    txt(854,305,"不同選框條件下的 M90",30,ink,True)
    txt(68,353,"完整 5 秒原音與重建音逐樣本比較",22,muted)
    txt(854,353,"涵蓋 90% 能量所需的頻帶數，越少表示越集中",22,muted)
    for j,k in enumerate((2,5,10)):
        y=408+j*106
        txt(70,y+32,f"{k} 峰",25,ink,True)
        for i,g in enumerate(GROUPS):
            v=val(g,f"free{k}")
            yp=y+i*37
            rect(167,yp,658,yp+26,track)
            rect(167,yp,167+491*v,yp+26,colors[i])
            txt(756,yp+13,f"{v:.1%}",24,colors[i],True,"rm")
    for j,(key,label) in enumerate([("M90","全部有效框"),("M90_periodic","高週期性框")]):
        y=408+j*123
        txt(855,y+32,label,24,ink,True)
        for i,g in enumerate(GROUPS):
            v=val(g,key)
            yp=y+i*37
            rect(1012,yp,1452,yp+26,track)
            rect(1012,yp,1012+44*v,yp+26,colors[i])
            txt(1525,yp+13,f"{v:g}",25,colors[i],True,"rm")
    txt(855,667,"高週期性框占比",23,muted)
    txt(1070,667,f"公雞 {val('rooster','periodic'):.1%}",25,colors[0],True)
    txt(1280,667,f"母雞 {val('hen','periodic'):.1%}",25,colors[1],True)
    rect(68,735,1532,807,highlight)
    txt(91,771,"只評估高週期性框，五峰的頻帶內解釋率為",24,ink,True)
    txt(650,771,f"公雞 {val('rooster','matched5_periodic'):.1%}",25,colors[0],True)
    txt(846,771,f"母雞 {val('hen','matched5_periodic'):.1%}",25,colors[1],True)
    txt(1510,771,"此處以 80 Hz–10 kHz 逐框評分。",21,muted,False,"rm")
    txt(68,852,"ESC-50 兩類各 40 檔，以逐檔結果的中位數呈現。有效框門檻為檔內最大 RMS 的 -30 dB，高週期性框的正規化自相關至少為 0.70。",19,muted)
    im.save(OUT/("ASAS_rooster_vs_hen_dark.png" if dark else "ASAS_rooster_vs_hen.png"),optimize=True)

if __name__=="__main__":
    draw()
    draw(True)
