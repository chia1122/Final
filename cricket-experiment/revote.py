"""Recalibrate the 12-class vote after changing only M90 peak selection.

Run python -B revote.py (NumPy required). Original M90 and LPC are read from
median-480/recordings.csv. All WAVs are reread and every frame count checked.
The 'fixed' vote isolates the metric change. The 'new' vote also updates the
global M90 median. Scores and ties follow vote_median_480.m throughout.
"""
from collections import Counter
from pathlib import Path
from statistics import median
import csv
import wave

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WAV = ROOT / "ASAS_Final_Project_SoundFile"
OUT = HERE / "results"
N, HOP, FS = 2048, 512, 44100
WINDOW = np.hanning(N)
FREQ = np.fft.rfftfreq(N, 1 / FS)
BAND = (FREQ >= 80) & (FREQ <= 10000)


def residual_m90(power):
    """Select the strongest remaining bin, then zero its ±2-bin neighborhood."""
    remaining = power.copy()
    limit = power.sum(axis=1) * 0.1
    ids = np.arange(len(power))
    counts = np.zeros(len(power), dtype=int)
    offsets = np.arange(-2, 3)
    while len(ids):
        peak = remaining[ids].argmax(axis=1)
        cols = np.clip(peak[:, None] + offsets, 0, power.shape[1] - 1)
        remaining[ids[:, None], cols] = 0
        counts[ids] += 1
        ids = ids[remaining[ids].sum(axis=1) > limit[ids]]
    return counts


def measure(path):
    with wave.open(str(path), "rb") as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (FS, 1, 2):
            raise ValueError(f"Expected 44.1 kHz mono 16-bit PCM in {path}")
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32768.0
    a = np.lib.stride_tricks.sliding_window_view(x, N)[::HOP]
    a = a - a.mean(axis=1, keepdims=True)
    energy = (a * a).mean(axis=1)
    active = a[energy >= energy.max() * 1e-3]
    power = np.abs(np.fft.rfft(active * WINDOW, axis=1)[:, BAND]) ** 2
    if np.any(power.sum(axis=1) <= 0):
        raise ValueError(f"No power in band in {path}")
    return len(active), float(np.median(residual_m90(power)))


def predict(m, e, m_limit, e_limit):
    return "Additive" if m / m_limit <= e / e_limit else "Subtractive"


def evidence(m, e, m_limit, e_limit):
    if m <= m_limit and e <= e_limit:
        return "Both plausible"
    if m > m_limit and e > e_limit:
        return "Neither strong"
    return "One meets threshold"


def summarize(group, rows):
    first = rows[0]
    summary = dict(group=group, n=len(rows),
                   active_frames=sum(r["active_frames"] for r in rows),
                   old_median_m90=median(r["old_m90"] for r in rows),
                   new_median_m90=median(r["new_m90"] for r in rows),
                   old_m_limit=first["old_m_limit"], new_m_limit=first["new_m_limit"],
                   lpc_limit_db=first["lpc_limit_db"])
    for key in ("old", "fixed", "new"):
        a = sum(r[key + "_prediction"] == "Additive" for r in rows)
        s = len(rows) - a
        summary[key + "_additive"] = a
        summary[key + "_subtractive"] = s
        summary[key + "_majority"] = "Tie" if a == s else ("Additive" if a > s else "Subtractive")
    summary.update(
        fixed_changed=sum(r["fixed_prediction"] != r["old_prediction"] for r in rows),
        changed=sum(r["changed"] for r in rows),
        a_to_s=sum(r["changed"] and r["old_prediction"] == "Additive" for r in rows),
        s_to_a=sum(r["changed"] and r["old_prediction"] == "Subtractive" for r in rows),
        old_ambiguous=sum(r["old_evidence"] != "One meets threshold" for r in rows),
        new_ambiguous=sum(r["new_evidence"] != "One meets threshold" for r in rows))
    return summary


def write_csv(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    with (ROOT / "median-480" / "recordings.csv").open(encoding="utf-8-sig", newline="") as f:
        original = list(csv.DictReader(f))
    groups = Counter(r["Group"] for r in original)
    paths = [WAV / r["Group"] / r["File"] for r in original]
    if len(groups) != 12 or set(groups.values()) != {40} or len(set(paths)) != 480:
        raise ValueError("Expected 12 groups of 40 unique paths")
    if set(paths) != set(WAV.glob("*/*.wav")):
        raise ValueError("Direct WAV paths disagree with the reference table")
    old_limit = median(float(r["M90"]) for r in original)
    # Use the stored value to preserve MATLAB rounding of the unchanged cutoff.
    e_limit = float(original[0]["Error_limit_dB"])
    if not np.isclose(e_limit, median(float(r["LPC_Error_dB"]) for r in original),
                      rtol=0, atol=1e-12):
        raise ValueError("LPC threshold differs from the global median")
    rows = []
    for ref, path in zip(original, paths):
        m, e = float(ref["M90"]), float(ref["LPC_Error_dB"])
        active, new = measure(path)
        if active != int(ref["ActiveFrames"]):
            raise ValueError(f"Active frame count mismatch in {path}")
        if (float(ref["M_limit"]) != old_limit or float(ref["Error_limit_dB"]) != e_limit or
                predict(m, e, old_limit, e_limit) != ref["Prediction"] or
                evidence(m, e, old_limit, e_limit) != ref["Evidence"]):
            raise ValueError(f"Reference mismatch in {path}")
        rows.append(dict(group=ref["Group"], file=ref["File"], active_frames=active,
                         old_m90=m, new_m90=new, lpc_error_db=e, old_m_limit=old_limit,
                         lpc_limit_db=e_limit, old_prediction=ref["Prediction"],
                         old_evidence=ref["Evidence"],
                         fixed_prediction=predict(new, e, old_limit, e_limit)))
    new_limit = median(r["new_m90"] for r in rows)
    for row in rows:
        m, e = row["new_m90"], row["lpc_error_db"]
        pred = predict(m, e, new_limit, e_limit)
        row.update(new_m_limit=new_limit, new_prediction=pred,
                   new_evidence=evidence(m, e, new_limit, e_limit),
                   changed=int(pred != row["old_prediction"]))
    summaries = [summarize(g, [r for r in rows if r["group"] == g]) for g in sorted(groups)]
    summaries.append(summarize("ALL", rows))
    OUT.mkdir(exist_ok=True)
    write_csv("revote_480.csv", rows)
    write_csv("revote_summary.csv", summaries)
    print("Checked 480 active counts and reference votes.")
    print(f"M90 cutoff {old_limit:g} -> {new_limit:g}, LPC cutoff {e_limit} dB")
    for s in summaries:
        print(s["group"], *[f"{s[k+'_additive']}/{s[k+'_subtractive']}"
                             for k in ("old", "fixed", "new")], "changed", s["changed"])


if __name__ == "__main__":
    main()
