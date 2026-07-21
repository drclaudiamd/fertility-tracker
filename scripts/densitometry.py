#!/usr/bin/env python3
"""Measure test-strip line intensity from a photo.

Reads a rectangular crop covering a strip's result window and reports the
pink-channel peaks found along the strip. Peaks are the lines: the control
line and (if present) the test line. Amplitudes are comparable within a
single photo only, never across photos.

Usage:
    densitometry.py PHOTO --box X0 Y0 X1 Y1 [--along y] [--plot OUT.png]

--box     crop covering the result window, generous margins are fine
--along   axis the strip runs along: 'y' for a vertical strip (lines are
          horizontal bands), 'x' for a horizontal strip. Default y.

Reported amplitude is pink signal above a rolling-median baseline, so
lighting gradients and the grey membrane/pad junction do not register as
lines. A junction shows as a broad step; a real line is a narrow peak.
"""

import argparse

import numpy as np
from PIL import Image
from numpy.lib.stride_tricks import sliding_window_view


def pink_profile(path, box, along):
    a = np.asarray(Image.open(path).crop(box)).astype(float)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    pink = r - (g + b) / 2
    p = pink.mean(axis=0) if along == "x" else pink.mean(axis=1)

    k = 201 if len(p) > 400 else 101
    pad = np.pad(p, k // 2, mode="edge")
    baseline = np.median(sliding_window_view(pad, k), axis=1)
    return np.convolve(p - baseline, np.ones(9) / 9, mode="same")


def find_peaks(signal, min_amplitude=0.8, separation=60, limit=4):
    peaks = []
    work = signal.copy()
    for _ in range(limit):
        i = int(np.argmax(work))
        if work[i] < min_amplitude:
            break
        peaks.append((i, float(work[i])))
        work[max(0, i - separation):i + separation] = -1e9
    return sorted(peaks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("--box", nargs=4, type=int, required=True,
                    metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--along", choices=["x", "y"], default="y")
    ap.add_argument("--plot")
    args = ap.parse_args()

    signal = pink_profile(args.photo, tuple(args.box), args.along)
    peaks = find_peaks(signal)

    if not peaks:
        print("no lines detected — check the crop covers the result window")
    for position, amplitude in peaks:
        print(f"peak at {position}: amplitude {amplitude:.1f}")

    if len(peaks) >= 2:
        amps = [a for _, a in peaks]
        print(f"ratio faintest/darkest: {min(amps) / max(amps):.2f}")

    if args.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.figure(figsize=(10, 3))
        plt.plot(signal, lw=1.2)
        plt.axhline(0, color="gray", lw=0.5)
        plt.ylabel("pink signal")
        plt.tight_layout()
        plt.savefig(args.plot, dpi=110)
        print(f"wrote {args.plot}")


if __name__ == "__main__":
    main()
