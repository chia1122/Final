"""Verify this cohort, synthesis on known tones, WAV scores and offline report assets."""
from base64 import b64decode
from html.parser import HTMLParser
from pathlib import Path
import csv
from rooster_experiment import (np, read_audio, get_frames, pitch, harmonics,
                                resynthesize, SR, N, LO, HI, EXAMPLE)

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"


def csv_rows(name):
    with (OUT/name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_signal():
    t=np.arange(SR)/SR
    x=.23*np.sin(2*np.pi*580*t)+.47*np.sin(2*np.pi*1160*t+.8)
    idx,z,_=get_frames(x)
    f,q=pitch(z)
    assert np.max(abs(f-580))<.1 and q.min()>.99
    y=resynthesize(x,idx,z,{"fit":f[:,None]*[1,2]})["fit"]
    assert np.mean((x[N:-N]-y[N:-N])**2)<1e-7
    e=harmonics(np.ones((1,N//2+1)),np.array([100.]))
    assert np.isclose(e.sum(),8/(HI-LO+1)), "low frequency bins must be clipped and counted once"


def test_data():
    files=csv_rows("per_file.csv")
    crow=csv_rows("crow_control.csv")
    frames=csv_rows("per_frame.csv")
    assert len(files)==len(crow)==40 and len(frames)==7110 and len(csv_rows("sensitivity.csv"))==360
    assert sum(int(r["good"]) for r in frames)==4819
    assert len({r["source"] for r in files})==33 and len({r["source"] for r in crow})==28
    assert np.median([float(r["M90"]) for r in files])==4.5
    assert all(0<=float(r["H1"])+float(r["H2"])<=1.000001 for r in frames)
    assert all(float(r["fit_free2"])<float(r["fit_free5"])<float(r["fit_free10"]) for r in files+crow)
    paired=[r for r in files if min(int(r[k]) for k in ["first_n","last_n"])>=10]
    near=[r for r in paired if 540<=float(r["last_Hz"])<=660]
    stable=[r for r in paired if float(r["first_IQR_Hz"])>float(r["last_IQR_Hz"])]
    assert (len(paired),len(near),len(stable),sum(r in near for r in stable))==(39,11,21,6)
    return {r["file"]:r for r in files}


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images=[]
        self.sounds=[]
        self.targets=[]
        self.links=[]

    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag in ("img","audio"):
            data=b64decode(d["src"].split(",",1)[1],validate=True)
            (self.images if tag=="img" else self.sounds).append(data)
        if "id" in d:
            self.targets.append(d["id"])
        if tag=="a" and d["href"].startswith("#"):
            self.links.append(d["href"][1:])


def test_report(by_name):
    parser=Assets()
    parser.feed((HERE/"ASAS_rooster_experiment.html").read_text(encoding="utf-8"))
    assert len(parser.images)==2 and len(parser.sounds)==13
    assert set(parser.links)==set(parser.targets)
    assert all(p.read_bytes() in parser.images for p in OUT.glob("ASAS*.png"))
    check=[]
    for folder,name in [("audio_H2","4-164021-A-1.wav"),("audio_H3","2-81270-A-1.wav"),("audio",EXAMPLE)]:
        base=OUT/folder
        x=read_audio(base/"original.wav")
        assert len(x)==5*SR
        keys=["original","fixed2","harm2","harm5","free2","free5","free10"]
        for k in keys[1:]:
            y=read_audio(base/(k+".wav"))
            assert len(y)==5*SR and np.max(abs(y))<.94
            score=1-np.sum((x-y)**2)/np.sum(x*x)
            assert abs(score-float(by_name[name]["fit_"+k]))<.00001
        for k in keys if folder=="audio" else ["original","harm2","free5"]:
            check.append((base/(k+".wav")).read_bytes())
    assert check==parser.sounds


if __name__=="__main__":
    test_signal()
    test_report(test_data())
    print("PASS: known tones, spectral boundaries, cohort, 18 WAV scores, 13 embedded WAVs, 2 figures and navigation")
