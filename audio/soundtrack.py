#!/usr/bin/env python3
"""Procedural score + sound design for "The White Fox of the Four Seasons" (144 s seamless loop).

Everything is synthesised from code, with no samples and no third-party audio:
  * Score (80 BPM, 48 bars, D major -> A major -> F# minor -> B minor -> D major). Felt piano (modal, inharmonic,
    3-string beating), koto (plucked modal string with oshide bends, yuri vibrato and sararin glissandi),
    shakuhachi (scooped breathy flute), string ensemble (detuned additive saws), bass, glass bells, a temple bell
    (bonsho, with beating), and taiko + blade for the iai cut.
  * Sound design locked to picture: wind and gusts, lake lapping and bubbles, spring songbirds and an uguisu, the
    hanafubuki petal gust, a summer cicada chorus, rain with distant thunder, higurashi and bell crickets at dusk,
    lantern crackle, dry autumn leaves, the crimson leaf touching the water, the koiguchi click and draw at the
    iai trigger, a winter howl, snow hush, singing lake ice, the fox's winter breath (synced to every exhale of the
    rig), ear flicks, tail swishes, and the thaw (ice crack, meltwater drips).

The output is deterministic (each component draws from its own named seed). It loops seamlessly: every voice and
noise bed is rendered into circular buffers, noise is shaped in the frequency domain over the full loop, and the
reverbs are circular convolutions, so the thaw rings straight into the opening of spring. Timing comes from
scene/config.py and scene/fox_v9_motion.py (season timeline, iai trigger, breath cycle, ear flicks, tail twitches).

Usage:  python3 audio/soundtrack.py --out build/audio/white_fox_soundtrack
        -> <out>.wav (48 kHz / 24-bit stereo) and <out>.flac, mastered to -16 LUFS integrated, <= -1 dBTP.
"""
from __future__ import annotations

import argparse
import ast
import math
import subprocess
import sys
import time
import zlib
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scene.config import FPS, TOTAL_SECONDS  # noqa: E402

SR = 48000
LOOP = float(TOTAL_SECONDS)          # 144 s
N = int(LOOP * SR)
BEAT = 0.75                          # 80 BPM
BAR = 4 * BEAT                       # 3 s -> 48 bars; 8-bar season holds, 4-bar transitions
TARGET_LUFS = -16.0
CEILING_DBTP = -1.0


def _motion_constants() -> dict:
    """Read the fox performance tables from scene/fox_v9_motion.py without importing bpy."""
    src = (ROOT / "scene" / "fox_v9_motion.py").read_text()
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ("EAR_FLICKS", "TAIL_TWITCHES", "BREATH_PERIOD"):
                out[node.targets[0].id] = ast.literal_eval(node.value)
    return out


MOTION = _motion_constants()


def tf(frame: float) -> float:
    """Frame number (1-based, 24 fps) -> seconds on the loop."""
    return (frame - 1) / FPS


def hz(m: float) -> float:
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def rng_for(name: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(name.encode()) ^ 4207)


def ss(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def tvec(T: float) -> np.ndarray:
    return np.arange(int(T * SR)) / SR


def sos_bp(lo, hi, order=2):
    return signal.butter(order, [lo, min(hi, SR * 0.45)], "bandpass", fs=SR, output="sos")


def sos_lp(fc, order=2):
    return signal.butter(order, fc, "low", fs=SR, output="sos")


def sos_hp(fc, order=2):
    return signal.butter(order, fc, "high", fs=SR, output="sos")


# ----------------------------------------------------------------------------------------------------------------
# Loop-aware buses, envelopes and noise
# ----------------------------------------------------------------------------------------------------------------
class Bus:
    """Circular stereo bus: anything that rings past 144 s lands at the start of the loop."""

    def __init__(self, name):
        self.name = name
        self.x = np.zeros((2, N))

    def add(self, t0, sig, pan=0.0, gain=1.0):
        sig = np.asarray(sig, dtype=np.float64)
        if sig.ndim == 1:
            a = (float(np.clip(pan, -1, 1)) + 1.0) * math.pi / 4.0
            chans = (sig * (math.cos(a) * gain * math.sqrt(2)), sig * (math.sin(a) * gain * math.sqrt(2)))
        else:
            chans = (sig[0] * gain, sig[1] * gain)
        s = int(round(t0 * SR)) % N
        n = chans[0].shape[0]
        i = 0
        while i < n:
            p = (s + i) % N
            m = min(n - i, N - p)
            self.x[0, p:p + m] += chans[0][i:i + m]
            self.x[1, p:p + m] += chans[1][i:i + m]
            i += m


_T_ALL = None


def t_all():
    global _T_ALL
    if _T_ALL is None:
        _T_ALL = np.arange(N) / SR
    return _T_ALL


def curve(keys, t=None):
    """Cyclic smoothstep envelope over the loop; keys are (seconds, value)."""
    t = t_all() if t is None else np.asarray(t, dtype=np.float64)
    ks = sorted(keys)
    xs = np.array([ks[-1][0] - LOOP] + [k[0] for k in ks] + [ks[0][0] + LOOP])
    ys = np.array([ks[-1][1]] + [k[1] for k in ks] + [ks[0][1]])
    i = np.clip(np.searchsorted(xs, t, side="right") - 1, 0, len(xs) - 2)
    span = xs[i + 1] - xs[i]
    u = np.where(span > 0, (t - xs[i]) / np.where(span > 0, span, 1.0), 1.0)
    return ys[i] + (ys[i + 1] - ys[i]) * ss(u)


def fkeys(keys):
    return [(tf(f), v) for f, v in keys]


def loop_noise(rng, lo, hi, tilt_db_oct=0.0, order=2):
    """Unit-RMS noise over the whole loop with a smooth band-pass and spectral tilt; circular, so seamless."""
    f = np.fft.rfftfreq(N, 1.0 / SR)
    f[0] = 1e-3
    mag = np.ones_like(f)
    if lo > 0:
        mag /= np.sqrt(1.0 + (lo / f) ** (2 * order))
    mag /= np.sqrt(1.0 + (f / hi) ** (2 * order))
    mag *= (f / 1000.0) ** (tilt_db_oct / 6.0206)
    mag[0] = 0.0
    x = np.fft.irfft(mag * (rng.standard_normal(f.size) + 1j * rng.standard_normal(f.size)), N)
    return x / (np.sqrt(np.mean(x * x)) + 1e-12)


def loop_lfo(rng, ks=(3, 5, 7, 11, 13, 17, 23, 29), lo=0.0, hi=1.0):
    """Slow random modulation built only from loop harmonics (k cycles per loop): seamless by construction."""
    t = t_all()
    y = np.zeros(N)
    for k in ks:
        y += rng.uniform(0.5, 1.0) / math.sqrt(k) * np.sin(2 * math.pi * k * t / LOOP + rng.uniform(0, 2 * math.pi))
    y = (y - y.min()) / (y.max() - y.min())
    return lo + (hi - lo) * y


def tv_bandpass(x, fc, q, block=256, circular=False):
    """Band-pass with a time-varying centre frequency (per-sample array); state carried across blocks."""
    pre = 2 * SR if circular else 0
    if circular:
        x = np.concatenate([x[-pre:], x])
        fc = np.concatenate([fc[-pre:], fc])
    y = np.empty_like(x)
    zi = np.zeros(2)
    for s in range(0, len(x), block):
        c = float(fc[min(s + block // 2, len(fc) - 1)])
        w = 2 * math.pi * min(c, SR * 0.45) / SR
        al = math.sin(w) / (2 * q)
        a0 = 1 + al
        b = np.array([al, 0.0, -al]) / a0
        a = np.array([1.0, -2 * math.cos(w) / a0, (1 - al) / a0])
        y[s:s + block], zi = signal.lfilter(b, a, x[s:s + block], zi=zi)
    return y[pre:]


# ----------------------------------------------------------------------------------------------------------------
# Instruments
# ----------------------------------------------------------------------------------------------------------------
LP_KNOCK = sos_lp(1100)
HP_CLICK = sos_hp(2500)


def piano(m, dur, vel, rng):
    """Felt piano: inharmonic modal partials, two-stage decay, 3-string beating on the low partials, damper."""
    f0 = hz(m)
    tail = 0.5
    T = dur + tail
    t = tvec(T)
    B = 0.00012 * 2 ** ((m - 60) / 18)
    tau = float(np.clip(9.0 * 2 ** (-(m - 48) / 15), 0.9, 9.0))
    fc = 900 + 2600 * vel
    y = np.zeros(t.size)
    for k in range(1, int(min(24, 11000 / f0)) + 1):
        fk = k * f0 * math.sqrt(1 + B * k * k)
        a = (1.0 / k ** 0.9) * math.exp(-0.5 * (fk / fc) ** 2) * (abs(math.sin(math.pi * k / 7.3)) + 0.12)
        if a < 2e-4 or fk > 15000:
            continue
        tk = tau / (1.0 + 0.45 * (k - 1) * (f0 / 440.0) ** 0.5)
        dec = 0.72 * np.exp(-t / tk) + 0.28 * np.exp(-t / (3.5 * tk))
        ns = 3 if k <= 6 else 1
        acc = np.zeros(t.size)
        for s in range(ns):
            det = (s - 1) * 0.9 if ns == 3 else 0.0
            acc += np.sin(2 * math.pi * fk * (1 + det / 1731.2) * t + rng.uniform(0, 2 * math.pi))
        y += a * dec * acc / ns
    y *= np.minimum(1.0, t / 0.004) * np.clip((T - t) / tail, 0, 1) ** 2
    kn = int(0.012 * SR)
    knock = signal.sosfilt(LP_KNOCK, rng.standard_normal(kn) * np.exp(-np.arange(kn) / (0.002 * SR)))
    y[:kn] += 0.05 * vel * knock
    return y * vel


def koto(m, vel, rng, oshi=0.0, oshi_at=0.32, yuri=False, slide=0.0, ring=None):
    """Plucked silk/tetron string: bright plectrum spectrum, fast high-partial decay, expressive pitch."""
    f0 = hz(m)
    T = ring or float(np.clip(5.0 * (220 / f0) ** 0.35, 2.2, 5.5))
    t = tvec(T)
    cents = np.zeros(t.size)
    if oshi:
        cents += oshi * 100 * ss((t - oshi_at) / 0.16)
    if slide:
        cents -= slide * 100 * (1 - ss(t / 0.09))
    if yuri:
        cents += 13 * np.sin(2 * math.pi * 5.2 * t) * ss((t - 0.45) / 0.4)
    phase = 2 * math.pi * np.cumsum(f0 * 2 ** (cents / 1200)) / SR
    tau0 = float(np.clip(2.4 * (262 / f0) ** 0.45, 0.8, 4.2))
    y = np.zeros(t.size)
    for k in range(1, int(min(30, 12000 / f0)) + 1):
        a = abs(math.sin(math.pi * k * 0.21)) / k ** 0.85
        tk = tau0 / (1 + 0.32 * (k - 1))
        y += a * np.exp(-t / tk) * np.sin(k * math.sqrt(1 + 6e-5 * k * k) * phase + rng.uniform(0, 6.283))
    y *= np.minimum(1.0, t / 0.0015)
    cn = int(0.006 * SR)
    y[:cn] += 0.12 * signal.sosfilt(HP_CLICK, rng.standard_normal(cn)) * np.exp(-np.arange(cn) / (0.0012 * SR))
    body = signal.sosfilt(sos_bp(180, 520), y)
    return (y + 0.35 * body) * vel


def shakuhachi(m, dur, vel, rng, slide=1.0):
    """Bamboo flute: meri-kari scoop, delayed vibrato, muraiki breath burst and airy noise."""
    f0 = hz(m)
    T = dur + 0.4
    t = tvec(T)
    cents = -slide * 90 * (1 - ss(t / 0.22))
    cents += 16 * ss((t - 0.45) / 0.6) * np.sin(2 * math.pi * 5.0 * t + 0.6 * np.sin(2 * math.pi * 0.7 * t))
    phase = 2 * math.pi * np.cumsum(f0 * 2 ** (cents / 1200)) / SR
    env = ss(t / 0.14) * (0.78 + 0.22 * ss(t / max(dur, 0.3))) * np.clip((T - t) / 0.4, 0, 1) ** 1.5
    tone = np.zeros(t.size)
    for k, h in enumerate((1.0, 0.32, 0.11, 0.05, 0.025), start=1):
        tone += h * (env ** (0.5 + 0.5 * k)) * np.sin(k * phase + rng.uniform(0, 6.283))
    nz = rng.standard_normal(t.size)
    breath = 0.22 * signal.sosfilt(sos_bp(f0 * 0.82, f0 * 1.25), nz) * 3.0 + 0.05 * signal.sosfilt(sos_bp(1500, 7000), nz)
    burst = 0.5 * np.exp(-t / 0.09) * signal.sosfilt(sos_bp(600, 5000), rng.standard_normal(t.size))
    return (tone * env + breath * env + burst * ss(t / 0.02)) * vel


def string_note(m, T, att, rel, bright, rng, detunes=(-7.0, 0.0, 6.0)):
    """One note of the string ensemble: three detuned additive saws, delayed vibrato, spread across the stereo field."""
    t = tvec(T)
    f0 = hz(m)
    env = ss(t / att) * np.clip((T - t) / rel, 0, 1) ** 1.3
    out = np.zeros((2, t.size))
    for v, det in enumerate(detunes):
        vib = 1 + 0.0011 * np.sin(2 * math.pi * (4.9 + 0.35 * v) * t + rng.uniform(0, 6.283)) * ss((t - 0.5) / 0.8)
        drift = 1 + 0.0006 * np.sin(2 * math.pi * 0.13 * (v + 1) * t + rng.uniform(0, 6.283))
        phase = 2 * math.pi * np.cumsum(f0 * 2 ** (det / 1200) * vib * drift) / SR
        s = np.zeros(t.size)
        for k in range(1, int(min(14, 9000 / f0)) + 1):
            s += (1.0 / k) / (1 + (k * f0 / bright) ** 2) * np.sin(k * phase + rng.uniform(0, 6.283))
        a = (((v - 1) * 0.55) + 1) * math.pi / 4
        out[0] += s * math.cos(a)
        out[1] += s * math.sin(a)
    return out * env / len(detunes)


def bass_note(m, T, rng):
    t = tvec(T)
    env = ss(t / 0.5) * np.clip((T - t) / 1.2, 0, 1) ** 1.2
    f0 = hz(m)
    y = sum(h * np.sin(2 * math.pi * k * f0 * t + rng.uniform(0, 6.283)) for k, h in ((1, 1.0), (2, 0.5), (3, 0.2)))
    return y * env


def glass_bell(m, vel, rng):
    f0 = hz(m)
    t = tvec(4.5)
    y = np.zeros(t.size)
    for r, a, tau in ((1.0, 1.0, 2.2), (2.756, 0.3, 0.9), (5.404, 0.12, 0.4), (8.933, 0.05, 0.2)):
        y += a * np.exp(-t / tau) * np.sin(2 * math.pi * f0 * r * t + rng.uniform(0, 6.283))
    y += 0.4 * np.exp(-t / 2.0) * np.sin(2 * math.pi * (f0 + 1.3) * t)
    return y * np.minimum(1, t / 0.001) * vel


def temple_bell(rng, hum=61.7):
    """Bonsho: long hum and strike partials with the slow beating (unari) of a large cast bell."""
    t = tvec(20.0)
    y = np.zeros(t.size)
    for r, a, tau, beat in ((1.0, 0.8, 14, 0.35), (2.0, 1.0, 9, 0.7), (2.38, 0.5, 6, 0.9), (3.0, 0.45, 5, 0.0),
                            (4.0, 0.3, 3.5, 0.0), (5.04, 0.2, 2.5, 0.0), (6.2, 0.12, 1.6, 0.0), (8.1, 0.06, 1.0, 0.0)):
        f = hum * r
        y += a * np.exp(-t / tau) * 0.5 * (np.sin(2 * math.pi * (f - beat / 2) * t) + np.sin(2 * math.pi * (f + beat / 2) * t + rng.uniform(0, 6.283)))
    th = int(0.08 * SR)
    y[:th] += 0.6 * signal.sosfilt(sos_lp(400), rng.standard_normal(th)) * np.exp(-np.arange(th) / (0.015 * SR))
    return y * np.minimum(1, t / 0.003)


def taiko(rng):
    t = tvec(3.0)
    f = 58 + 55 * np.exp(-t / 0.035)
    ph = 2 * math.pi * np.cumsum(f) / SR
    y = sum(a * np.exp(-t / tau) * np.sin(r * ph) for r, a, tau in ((1, 1.0, 0.85), (1.59, 0.45, 0.32), (2.14, 0.3, 0.22), (2.65, 0.18, 0.15)))
    nz = rng.standard_normal(t.size)
    y += 0.5 * signal.sosfilt(sos_lp(1500), nz) * np.exp(-t / 0.012) + 0.25 * signal.sosfilt(sos_bp(1500, 4000), nz) * np.exp(-t / 0.006)
    return y * np.minimum(1, t / 0.0008)


def blade(rng):
    """Katana leaving the koiguchi: rising scrape (0-0.17 s) into a shimmering steel ring."""
    t = tvec(2.6)
    sc_n = int(0.26 * SR)
    fc = 1400 * 4.2 ** np.linspace(0, 1, sc_n)
    scrape = tv_bandpass(rng.standard_normal(sc_n), fc, 3.5, block=128)
    ts = np.arange(sc_n) / SR
    scrape *= ss(ts / 0.03) * np.clip((0.26 - ts) / 0.08, 0, 1)
    y = np.zeros(t.size)
    y[:sc_n] += 0.9 * scrape / (np.abs(scrape).max() + 1e-9)
    tr = np.clip(t - 0.17, 0, None)
    on = (t >= 0.17) * np.minimum(1, tr / 0.002)
    for f, a, tau in ((2093, 1.0, 1.6), (3317, 0.7, 1.2), (4421, 0.55, 0.9), (5873, 0.4, 0.7), (7349, 0.25, 0.5), (9112, 0.15, 0.35)):
        y += on * a * np.exp(-tr / tau) * 0.5 * (np.sin(2 * math.pi * (f - 1.3) * tr) + np.sin(2 * math.pi * (f + 1.3) * tr + 1.0)) * 0.35
    return y


def whoosh(rng, T, f_from, f_to, peak=0.4, q=1.6):
    n = int(T * SR)
    u = np.arange(n) / n
    fc = f_from * (f_to / f_from) ** u
    y = tv_bandpass(rng.standard_normal(n), fc, q, block=128)
    env = np.where(u < peak, ss(u / peak), ss((1 - u) / (1 - peak)))
    return y * env / (np.sqrt(np.mean((y * env) ** 2)) + 1e-9) * 0.25


def drop(rng, f0=None, tau=0.025, rise=2.2):
    f0 = f0 or rng.uniform(900, 2200)
    t = tvec(0.12)
    ph = 2 * math.pi * np.cumsum(f0 * (1 + rise * t / 0.04)) / SR
    y = np.sin(ph) * np.exp(-t / tau) * np.minimum(1, t / 0.0008)
    y[:48] += 0.3 * rng.standard_normal(48) * np.exp(-np.arange(48) / 10)
    return y


def ice_ping(rng):
    t = tvec(0.9)
    f = rng.uniform(500, 800) + rng.uniform(3500, 5000) * np.exp(-t / 0.09)
    ph = 2 * math.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t / 0.25) + 0.3 * np.sin(2 * ph) * np.exp(-t / 0.12)) * np.minimum(1, t / 0.0005)


def ice_crack(rng):
    t = tvec(1.2)
    nz = rng.standard_normal(t.size)
    y = 0.9 * nz * np.exp(-t / 0.012) + 0.7 * np.sin(2 * math.pi * 80 * t) * np.exp(-t / 0.3)
    for _ in range(7):
        s = int(rng.uniform(0.02, 0.35) * SR)
        y[s:s + 240] += rng.uniform(0.2, 0.6) * rng.standard_normal(240) * np.exp(-np.arange(240) / 40)
    return signal.sosfilt(sos_hp(40), y)


def syllable(rng, f_a, f_b, dur, harm=0.12, curve_pow=1.0):
    t = tvec(dur)
    u = t / dur
    f = f_a + (f_b - f_a) * u ** curve_pow
    ph = 2 * math.pi * np.cumsum(f) / SR
    env = np.sin(math.pi * u) ** 1.5
    return (np.sin(ph) + harm * np.sin(2 * ph)) * env


def bird_phrase(rng, kind):
    parts = []
    if kind == "uguisu":            # "hoo... ho-ke-kyo"
        t = tvec(1.1)
        f = 1150 + 200 * ss(t / 1.1) + 8 * np.sin(2 * math.pi * 6 * t)
        ph = 2 * math.pi * np.cumsum(f) / SR
        parts += [np.sin(ph) * ss(t / 0.25) * np.clip((1.1 - t) / 0.12, 0, 1) * (0.6 + 0.4 * t / 1.1), np.zeros(int(0.18 * SR)),
                  syllable(rng, 2450, 2100, 0.10), np.zeros(int(0.04 * SR)), syllable(rng, 3000, 3500, 0.07),
                  np.zeros(int(0.03 * SR))]
        t = tvec(0.32)
        f = 3400 + 250 * np.sin(math.pi * np.minimum(1, t / 0.12)) - 1100 * ss((t - 0.12) / 0.2)
        parts.append(np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(math.pi * t / 0.32) ** 1.2)
    elif kind == "trill":
        for _ in range(int(rng.integers(8, 16))):
            parts += [syllable(rng, 5200, 3500, 0.025), np.zeros(int(0.02 * SR))]
    else:                           # warbler phrase
        for _ in range(int(rng.integers(6, 11))):
            a, b = rng.uniform(2500, 6200), rng.uniform(2500, 6200)
            parts += [syllable(rng, a, b, rng.uniform(0.04, 0.11), curve_pow=rng.uniform(0.5, 2.0)), np.zeros(int(rng.uniform(0.02, 0.06) * SR))]
    return np.concatenate(parts)


def higurashi(rng):
    """Evening cicada 'kana-kana-kana': pulsed tone falling in pitch and rate."""
    T = 4.6
    t = tvec(T)
    pulses = np.zeros(t.size)
    p, interval = 0.0, 0.085
    while p < T - 0.1:
        i = int(p * SR)
        L = int(0.05 * SR)
        pulses[i:i + L] += np.sin(np.linspace(0, math.pi, L)) ** 2
        p += interval
        interval *= 1.012
    f = 4900 - 800 * t / T
    ph = 2 * math.pi * np.cumsum(f) / SR
    y = np.sin(ph) * (1 + 0.3 * np.sin(2 * math.pi * 380 * t)) * pulses
    return y * ss(t / 0.3) * np.clip((T - t) / 1.5, 0, 1)


def suzumushi(rng, f0):
    """Bell cricket 'riiin': a trilled pure tone."""
    t = tvec(0.42)
    am = 0.5 + 0.5 * np.sin(2 * math.pi * 52 * t)
    return np.sin(2 * math.pi * f0 * t) * am * np.sin(math.pi * t / 0.42) ** 0.8


def grain_noise(rng, T, lo, hi, tau):
    t = tvec(T)
    return signal.sosfilt(sos_bp(lo, hi), rng.standard_normal(t.size)) * np.exp(-t / tau)


# ----------------------------------------------------------------------------------------------------------------
# Composition
# ----------------------------------------------------------------------------------------------------------------
# Bar -> (bass root, upper string voicing). 0-7 spring (D), 8-11 hanafubuki, 12-19 summer (A), 20-23 ink,
# 24-31 autumn (F#m), 32-35 iai, 36-43 winter (Bm), 44-47 thaw (V of D, resolving into bar 0 across the seam).
CHORDS = [
    (38, [54, 57, 61, 64]), (38, [54, 57, 61, 64]), (35, [54, 57, 61, 62]), (31, [54, 59, 61, 62]),
    (42, [57, 62, 64, 66]), (40, [55, 59, 62, 66]), (31, [54, 57, 59, 62]), (33, [54, 59, 62, 64]),
    (35, [54, 57, 61, 62]), (31, [54, 59, 61, 62]), (40, [55, 59, 62, 66]), (44, [56, 59, 64, 66]),
    (33, [56, 59, 61, 64]), (42, [57, 59, 61, 64]), (38, [57, 61, 64, 66]), (40, [57, 59, 61, 64]),
    (37, [56, 59, 61, 64]), (38, [56, 57, 61, 66]), (35, [57, 62, 64, 66]), (40, [57, 59, 62, 64]),
    (38, [57, 61, 62, 66]), (35, [57, 61, 62, 66]), (31, [54, 59, 61, 62]), (37, [54, 56, 59, 66]),
    (42, [56, 57, 61, 64]), (38, [57, 61, 62, 66]), (35, [54, 57, 61, 62]), (37, [54, 56, 59, 61]),
    (42, [56, 57, 61, 64]), (40, [56, 57, 61, 64]), (38, [57, 61, 64, 66]), (37, [54, 56, 59, 62]),
    (35, [54, 61, 62]), (35, [54, 61, 62, 66]), (35, [55, 59, 62, 64]), (42, [54, 59, 61, 64]),
    (35, [61, 62, 66, 71]), (31, [62, 66, 67, 71]), (40, [62, 66, 67, 71]), (42, [61, 64, 66, 71]),
    (35, [61, 62, 66, 71]), (33, [62, 64, 66, 69]), (31, [62, 66, 69, 71]), (42, [61, 64, 66, 71]),
    (31, [57, 59, 62, 66]), (40, [55, 59, 62, 66]), (33, [54, 59, 62, 64]), (33, [55, 59, 62, 64]),
]
# Per-bar (pad level, brightness Hz, octave-up "lift" layer)
PAD = ([(0.55, 3400, 0), (0.6, 3400, 0), (0.62, 3400, 0), (0.6, 3400, 0), (0.6, 3500, 0), (0.65, 3500, 0), (0.68, 3500, 0), (0.66, 3500, 0.1)]
       + [(0.75, 3800, 0.4), (0.9, 4200, 0.7), (0.95, 4200, 0.8), (0.85, 4000, 0.5)]
       + [(0.75, 4200, 0.2), (0.72, 4200, 0.1), (0.78, 4300, 0.25), (0.72, 4200, 0.1), (0.5, 3200, 0), (0.45, 3000, 0), (0.55, 3000, 0.15), (0.55, 3000, 0.1)]
       + [(0.5, 2800, 0), (0.55, 2700, 0), (0.6, 2700, 0.1), (0.6, 2700, 0.1)]
       + [(0.68, 2600, 0), (0.66, 2600, 0), (0.7, 2600, 0.1), (0.68, 2600, 0.1), (0.72, 2700, 0.15), (0.7, 2600, 0.1), (0.62, 2500, 0), (0.35, 2400, 0)]
       + [(0.0, 3000, 0), (0.32, 3600, 0.25), (0.42, 3800, 0.3), (0.52, 4000, 0.35)]
       + [(0.45, 5000, 0.3), (0.45, 5000, 0.3), (0.48, 5000, 0.35), (0.45, 5000, 0.3), (0.45, 5000, 0.3), (0.48, 5000, 0.35), (0.5, 5000, 0.4), (0.5, 4800, 0.3)]
       + [(0.6, 3800, 0.3), (0.72, 3900, 0.5), (0.8, 3900, 0.6), (0.7, 3700, 0.3)])

PIANO = [  # (bar, beat, midi, beats, velocity)
    (0, 1.0, 69, 0.5, .55), (0, 1.5, 74, 0.5, .6), (0, 2.0, 76, 1.0, .62), (0, 3.0, 78, 1.0, .6),
    (1, 0.0, 81, 2.5, .66), (1, 3.0, 78, 0.5, .5), (1, 3.5, 76, 0.5, .5),
    (2, 0.0, 74, 1.5, .6), (2, 1.5, 78, 0.5, .52), (2, 2.0, 73, 2.0, .55), (3, 0.0, 71, 3.0, .5),
    (4, 1.0, 69, 0.5, .55), (4, 1.5, 74, 0.5, .6), (4, 2.0, 76, 1.0, .62), (4, 3.0, 78, 1.0, .6),
    (5, 0.0, 83, 1.5, .68), (5, 1.5, 81, 0.5, .55), (5, 2.0, 78, 1.0, .58), (5, 3.0, 76, 1.0, .55),
    (6, 0.0, 74, 1.0, .58), (6, 1.0, 76, 1.0, .58), (6, 2.0, 78, 2.0, .6), (7, 0.0, 76, 3.5, .55),
    (8, 0.0, 78, 1.0, .66), (8, 1.0, 81, 1.0, .7), (8, 2.0, 83, 2.0, .74),
    (9, 0.0, 86, 2.0, .78), (9, 2.0, 85, 1.0, .7), (9, 3.0, 83, 1.0, .68),
    (10, 0.0, 81, 1.5, .72), (10, 1.5, 83, 0.5, .66), (10, 2.0, 79, 2.0, .68),
    (11, 0.0, 78, 2.0, .64), (11, 2.0, 76, 1.0, .6), (11, 3.0, 80, 1.0, .6),
    (12, 0.0, 85, 1.5, .66), (12, 1.5, 83, 0.5, .58), (12, 2.0, 81, 1.0, .6), (12, 3.0, 76, 1.0, .55),
    (13, 0.0, 78, 2.0, .6), (13, 2.0, 81, 1.0, .58), (13, 3.0, 83, 1.0, .6),
    (14, 0.0, 85, 1.0, .66), (14, 1.0, 88, 1.0, .68), (14, 2.0, 86, 2.0, .64),
    (15, 0.0, 83, 3.0, .6), (15, 3.0, 81, 0.5, .5), (15, 3.5, 83, 0.5, .5), (16, 0.0, 85, 3.0, .5),
    (17, 1.0, 76, 1.0, .45), (17, 2.0, 78, 2.0, .45),
    (18, 0.0, 86, 1.0, .5), (18, 1.0, 85, 1.0, .48), (18, 2.0, 81, 2.0, .5), (19, 0.0, 83, 2.0, .5), (19, 2.0, 76, 2.0, .45),
    (24, 0.0, 73, 1.5, .6), (24, 1.5, 76, 0.5, .55), (24, 2.0, 78, 2.0, .6),
    (25, 0.0, 76, 1.0, .58), (25, 1.0, 73, 1.0, .55), (25, 2.0, 69, 2.0, .55),
    (26, 0.0, 71, 1.0, .55), (26, 1.0, 73, 0.5, .52), (26, 1.5, 74, 0.5, .52), (26, 2.0, 78, 2.0, .6),
    (27, 0.0, 80, 1.5, .62), (27, 1.5, 78, 0.5, .55), (27, 2.0, 71, 2.0, .52),
    (28, 0.0, 81, 1.5, .64), (28, 1.5, 80, 0.5, .56), (28, 2.0, 78, 1.0, .58), (28, 3.0, 76, 1.0, .55),
    (29, 0.0, 73, 3.0, .55), (30, 0.0, 78, 1.0, .55), (30, 1.0, 76, 1.0, .52), (30, 2.0, 69, 2.0, .5), (31, 0.0, 68, 2.0, .42),
    (36, 2.0, 78, 2.0, .42), (37, 1.0, 83, 3.0, .4), (38, 0.0, 79, 2.0, .4), (38, 2.0, 78, 2.0, .4), (39, 0.0, 76, 4.0, .38),
    (41, 2.0, 81, 2.0, .38), (42, 0.0, 83, 1.0, .4), (42, 1.0, 86, 1.0, .42), (42, 2.0, 90, 2.0, .42), (43, 0.0, 88, 4.0, .38),
    (44, 1.0, 69, 0.5, .5), (44, 1.5, 74, 0.5, .55), (44, 2.0, 76, 1.0, .58), (44, 3.0, 78, 1.0, .58),
    (45, 0.0, 79, 2.0, .6), (45, 2.0, 76, 2.0, .55), (46, 0.0, 78, 2.0, .58), (46, 2.0, 74, 2.0, .55), (47, 0.0, 76, 3.0, .5),
]

SHAKU = [  # (seconds, midi, duration, velocity, scoop)
    (98.0, 78, 2.0, .6, 1.0), (100.2, 76, 0.6, .5, 0.0), (100.8, 74, 1.6, .55, 0.5), (102.8, 71, 2.4, .6, 1.0),
    (105.6, 74, 0.5, .5, 0.0), (106.1, 76, 0.5, .52, 0.0), (106.6, 78, 2.6, .6, 0.6),
    (120.3, 83, 1.6, .55, 1.0), (122.0, 81, 0.5, .48, 0.0), (122.5, 78, 1.8, .55, 0.5), (124.6, 76, 0.5, .48, 0.0),
    (125.1, 78, 2.4, .55, 0.8),
]

YO_D = [62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86]
HIRA_F = [86, 85, 81, 80, 78, 74, 73, 69, 68, 66]


def bt(bar, beat):
    return bar * BAR + beat * BEAT


def koto_events():
    ev = []

    def arp(bar, beat, notes, step, vel):
        for i, m in enumerate(notes):
            ev.append((bt(bar, beat + i * step), m, vel, {}))

    def sararin(t0, notes, dt, vel):
        for i, m in enumerate(notes):
            ev.append((t0 + i * dt, m, vel * (0.75 + 0.25 * math.sin(math.pi * i / max(1, len(notes) - 1))), {}))

    arp(1, 2.0, [62, 66, 69, 74], 0.5, .45); arp(3, 2.0, [59, 66, 71, 73], 0.5, .42)
    arp(5, 2.0, [64, 71, 74, 78], 0.5, .45); arp(7, 2.0, [64, 69, 71, 76], 0.5, .42)
    sararin(24.0, YO_D, 0.045, .5); sararin(30.0, YO_D[::-1], 0.05, .48); sararin(33.0, YO_D[2:9], 0.06, .4)
    arp(13, 2.0, [61, 64, 69, 73], 0.5, .4); arp(15, 2.0, [64, 69, 71, 76], 0.5, .4); arp(19, 2.0, [64, 69, 71, 74], 0.5, .38)
    r = rng_for("koto-rain")
    for i in range(8):
        ev.append((48.8 + i * 0.68 + r.uniform(-0.15, 0.15), int(r.choice([81, 83, 85, 88, 90])), .26, {}))
    ev.append((bt(20, 1.5), 71, .55, {"oshi": 2.0, "ring": 4.0}))
    for beat, m, v, kw in ((0, 66, .5, {}), (1, 69, .48, {}), (1.5, 71, .48, {}), (2, 73, .55, {"yuri": True})):
        ev.append((bt(21, beat), m, v, kw))
    for beat, m in ((0, 74), (1, 73), (2, 71), (3, 69)):
        ev.append((bt(22, beat), m, .5, {}))
    ev += [(bt(23, 0), 68, .5, {"yuri": True}), (bt(23, 2), 71, .45, {}), (bt(23, 3), 71, .45, {"oshi": 2.0})]
    sararin(72.0, HIRA_F, 0.05, .5)
    arp(25, 2.0, [62, 69, 73, 78], .5, .42); arp(27, 2.0, [61, 66, 68, 73], .5, .42)
    arp(29, 2.0, [57, 61, 68, 69], .5, .4); arp(30, 2.0, [62, 66, 69, 74], .5, .38)
    sararin(132.0, YO_D, 0.05, .45); arp(46, 2.0, [62, 66, 69, 71], .5, .4); arp(47, 2.0, [64, 69, 71, 74], .5, .38)
    return ev


T_KOIGUCHI = tf(2300)
T_IAI = tf(2312)
T_WINTER_BELL = tf(2598)


def render_music(mus: Bus, imp: Bus):
    t0 = time.time()
    r = rng_for("strings")
    for b, ((root, voicing), (lvl, bright, lift)) in enumerate(zip(CHORDS, PAD)):
        if lvl <= 0:
            continue
        start = b * BAR - 0.35
        T = BAR + 1.6
        for m in voicing:
            mus.add(start, string_note(m, T, 0.9, 1.3, bright, r), gain=0.11 * lvl)
            if lift > 0:
                mus.add(start, string_note(m + 12, T, 1.1, 1.3, bright * 1.2, r), gain=0.07 * lvl * lift)
        mus.add(start, bass_note(root, T, r), pan=0.0, gain=0.11 * lvl)
    print(f"  strings+bass {time.time() - t0:.0f}s", flush=True)
    r = rng_for("piano")
    for bar, beat, m, beats, vel in PIANO:
        dur = beats * BEAT + 0.6
        mus.add(bt(bar, beat), piano(m, dur, vel, r), pan=(m - 76) / 40.0, gain=0.24)
    r = rng_for("koto")
    for t, m, vel, kw in koto_events():
        mus.add(t, koto(m, vel, r, **kw), pan=-0.25 + (m - 62) / 60.0, gain=0.17)
    r = rng_for("shakuhachi")
    for t, m, dur, vel, sl in SHAKU:
        mus.add(t, shakuhachi(m, dur, vel, r, slide=sl), pan=-0.15, gain=0.2)
    r = rng_for("bells")
    t = 54.0
    while t < 63.0:   # summer dusk: fireflies
        mus.add(t, glass_bell(int(r.choice([81, 85, 88, 90, 93])), r.uniform(.25, .45), r), pan=r.uniform(-.7, .7), gain=0.05)
        t += r.uniform(0.6, 1.5)
    t = 109.5
    while t < 131.0:  # winter: glass bells in the snow
        mus.add(t, glass_bell(int(r.choice([83, 86, 88, 90, 95, 98])), r.uniform(.25, .45), r), pan=r.uniform(-.8, .8), gain=0.045)
        t += r.uniform(1.4, 3.2)
    imp.add(T_WINTER_BELL, temple_bell(r), pan=0.2, gain=0.12)
    print(f"  melodic voices {time.time() - t0:.0f}s", flush=True)
    # Iai: a beat of silence (ma), the koiguchi click, then the draw, the cut and the drum.
    r = rng_for("iai")
    imp.add(T_IAI - 0.17, blade(r), pan=0.3, gain=0.22)
    imp.add(T_IAI + 0.02, taiko(r), pan=0.0, gain=0.5)
    stab = sum(string_note(m, 4.5, 0.02, 3.8, 2400, r) for m in (23, 35, 42, 47, 54))
    imp.add(T_IAI, stab, gain=0.12)
    imp.add(T_IAI + 0.06, whoosh(r, 0.45, 500, 2600, peak=0.35), pan=0.4, gain=0.5)


def render_ambience(amb: Bus, sfx: Bus):
    t0 = time.time()
    tt = t_all()
    w_winter = curve([(0, 0), (96.3, 0), (99.0, 0.75), (108, 1), (132, 1), (140, 0)])
    duck = curve([(0, 1), (95.0, 1), (95.7, 0.08), (96.28, 0.08), (96.6, 1)])
    gust = loop_lfo(rng_for("gust"), lo=0.35, hi=1.25)
    wind_lvl = curve([(0, .35), (22, .35), (29, 1.0), (35, .4), (40, .25), (48, .3), (50, .55), (54, .25), (62, .3),
                      (70, .45), (94, .45), (95.6, 0.1), (96.4, 0.1), (97.2, 1.1), (100, .6), (108, .55), (132, .55),
                      (135, .45), (140, .35)])
    for ch in range(2):
        r = rng_for(f"wind{ch}")
        g = gust * wind_lvl * duck
        y = (0.06 * loop_noise(r, 110, 450, -3) * g + 0.03 * loop_noise(r, 300, 1600, -2) * g ** 1.5
             + 0.012 * loop_noise(r, 1200, 7000, -2) * g ** 2.2)
        fc = 380 + 260 * gust
        howl = tv_bandpass(loop_noise(r, 100, 3000), fc, 7.0, circular=True)
        y += 0.035 * howl * w_winter * gust ** 1.5 * duck
        y += 0.010 * loop_noise(r, 4000, 14000, -2) * w_winter * duck                              # snow hush
        y += 0.022 * loop_noise(r, 2500, 10000, -1) * curve([(0, .15), (23, .2), (29, 1), (34, .3), (38, 0), (138, 0), (142, .15)]) * g  # petals
        leaf = curve([(0, .2), (30, .2), (36, .6), (60, .6), (70, 1.0), (95, 1.0), (96.3, 0), (138, 0), (142, .2)])
        y += 0.014 * loop_noise(r, 1800, 9000, -1) * leaf * gust ** 2.5 * duck
        lap = loop_lfo(r, ks=(31, 37, 43, 53, 61, 71, 83, 97), lo=0, hi=1) ** 2.2
        water = curve([(0, .8), (95, .8), (99, .35), (108, .15), (132, .15), (138, .5), (143, .8)])
        y += (0.05 * loop_noise(r, 90, 520, -3) * lap + 0.012 * loop_noise(r, 500, 2600, -2) * lap ** 2) * water * duck
        y += 0.009 * loop_noise(r, 3800, 7600) * (1 + 0.5 * np.sin(2 * math.pi * 90 * tt)) * curve([(30, 0), (38, 1), (47, 1), (49, 0)])  # cicada chorus
        rain = curve(fkeys([(1100, 0), (1165, 0), (1195, 1), (1245, 1), (1275, 0), (1300, 0)]))
        y += 0.05 * loop_noise(r, 700, 12000, -1.5) * rain
        lant = curve(fkeys([(1, 0), (1250, 0), (1360, .6), (1440, .6), (1729, 0), (2304, 0), (2593, 1), (3168, 1), (3300, 0)]))
        y += 0.006 * loop_noise(r, 80, 600) * lant
        amb.x[ch] += y
    print(f"  noise beds {time.time() - t0:.0f}s", flush=True)

    def scatter(name, t_from, t_to, rate, make, gain, pan=(-0.8, 0.8), weight=None, bus=amb):
        r = rng_for(name)
        t = t_from
        while t < t_to:
            t += r.exponential(1.0 / rate)
            w = 1.0 if weight is None else float(weight(t))
            if w > 0.02 and t < t_to:
                bus.add(t % LOOP, make(r), pan=r.uniform(*pan), gain=gain * w * r.uniform(0.5, 1.0))

    lap_w = lambda t: float(curve([(0, .8), (95, .8), (99, .3), (108, .1), (132, .1), (138, .5), (143, .8)], [t])[0])
    scatter("bubbles", 0, LOOP, 1.3, lambda r: drop(r, r.uniform(300, 900), tau=r.uniform(0.008, 0.02), rise=0.8), 0.03, weight=lap_w)
    rain_w = lambda t: float(curve(fkeys([(1100, 0), (1165, 0), (1195, 1), (1245, 1), (1275, 0), (1300, 0)]), [t])[0])
    scatter("raindrops", tf(1160), tf(1280), 140, lambda r: drop(r, r.uniform(1200, 4200), tau=r.uniform(0.003, 0.01)), 0.03, weight=rain_w)
    thunder = signal.sosfilt(sos_lp(160), rng_for("thunder").standard_normal(int(7 * SR)))
    tt7 = np.arange(thunder.size) / SR
    env = sum(np.exp(-np.clip(tt7 - o, 0, None) / d) * (tt7 >= o) for o, d in ((0.0, 1.2), (0.6, 0.8), (1.4, 1.6), (2.6, 1.1)))
    amb.add(tf(1205), thunder * env * ss(tt7 / 0.25), pan=-0.3, gain=0.05)
    lant_w = lambda t: float(curve(fkeys([(1, 0), (1250, 0), (1360, .6), (1440, .6), (1729, 0), (2304, 0), (2593, 1), (3168, 1), (3300, 0)]), [t])[0])
    scatter("crackle", tf(1250), tf(3300), 7, lambda r: grain_noise(r, 0.006, 1000, 6000, r.uniform(0.0006, 0.002)), 0.035, pan=(0.25, 0.5), weight=lant_w)
    aut_w = lambda t: float(curve([(60, 0), (70, 1), (95.2, 1), (96.3, 0)], [t])[0])
    scatter("leafticks", 66, 96, 5, lambda r: grain_noise(r, 0.01, 2500, 9000, r.uniform(0.001, 0.003)), 0.018, weight=aut_w)
    # Birds: spring songbirds and an uguisu; they return with the thaw.
    r = rng_for("birds")
    for t in (1.2, 3.9, 8.4, 10.8, 13.6, 18.9, 21.4, 25.2, 139.2, 142.6):
        amb.add(t, signal.sosfilt(sos_lp(7500), bird_phrase(r, "trill" if r.random() < 0.3 else "warble")), pan=r.uniform(-.85, .85), gain=0.018)
    for t, p in ((5.6, -0.55), (16.2, 0.6), (140.6, -0.4)):
        amb.add(t, bird_phrase(r, "uguisu"), pan=p, gain=0.026)
    # Summer dusk: higurashi; dusk + autumn: bell crickets.
    for t, p in ((54.6, -0.6), (57.9, 0.5), (61.2, -0.2)):
        amb.add(t, higurashi(r), pan=p, gain=0.012)
    cr_w = lambda t: float(curve([(52, 0), (56, 1), (64, 1), (70, .55), (94.5, .55), (95.4, 0)], [t])[0])
    for k, f0 in enumerate((4250, 4420, 4100)):
        scatter(f"cricket{k}", 53, 95.4, 0.7, lambda rr, f0=f0: suzumushi(rr, f0 * rr.uniform(0.99, 1.01)), 0.01, weight=cr_w)
    # Ink transition: the crimson leaf touches the water, then the ink ring blooms outward.
    sfx.add(tf(1446), drop(r, 1500, tau=0.04, rise=1.6), pan=0.35, gain=0.12)
    sfx.add(tf(1446) + 0.05, grain_noise(r, 0.25, 400, 3000, 0.05), pan=0.35, gain=0.02)
    for t0_, T, fa, fb, pk, g, p in ((24.3, 9.0, 300, 4500, 0.5, 0.35, -0.5), (60.6, 7.5, 160, 1800, 0.45, 0.22, 0.35),
                                     (96.35, 5.0, 900, 260, 0.12, 0.4, 0.0), (132.2, 8.0, 220, 2800, 0.55, 0.25, 0.0)):
        sw = whoosh(r, T, fa, fb, peak=pk, q=1.2)
        sfx.add(t0_, np.stack([sw, np.roll(sw, int(0.011 * SR))]), gain=g)   # ring-front swell per transition
    # Iai: koiguchi click in the silence.
    click = grain_noise(r, 0.03, 2500, 9000, 0.002) + 0.4 * np.sin(2 * math.pi * 3150 * tvec(0.03)) * np.exp(-tvec(0.03) / 0.008)
    sfx.add(T_KOIGUCHI, click, pan=0.3, gain=0.09)
    # Winter: singing ice, a groan; the fox's breath on every exhale of the rig's breath cycle.
    for t in (110.6, 116.9, 121.7, 127.3):
        sfx.add(t, ice_ping(r), pan=r.uniform(-.7, .7), gain=0.018)
    bp = MOTION["BREATH_PERIOD"]
    breath_w = lambda f: float(curve(fkeys([(2550, 0), (2620, 1), (3140, 1), (3220, 0)]), [tf(f)])[0])
    for k in range(int(3456 / bp) + 1):
        e = k * bp + bp // 2
        w = breath_w(e)
        if w > 0.02:
            T = 1.3
            tb = tvec(T)
            nz = signal.sosfilt(sos_bp(450, 2600), r.standard_normal(tb.size)) + 0.5 * signal.sosfilt(sos_bp(900, 1300), r.standard_normal(tb.size))
            sfx.add(tf(e), nz * ss(tb / 0.08) * np.clip((T - tb) / 1.0, 0, 1) ** 1.6, pan=0.0, gain=0.03 * w)
            sfx.add(tf(e - 44), nz[: int(0.7 * SR)] * np.sin(np.linspace(0, math.pi, int(0.7 * SR))) ** 2, pan=0.0, gain=0.012 * w)
    # Thaw: the ice cracks, meltwater drips speed up, spring returns.
    sfx.add(132.3, ice_crack(r), pan=-0.2, gain=0.12)
    drip_w = lambda t: float(curve([(0, 0.3), (3, 0), (131.5, 0), (134, 0.6), (143, 1.0)], [t])[0])
    scatter("drips", 131.5, LOOP + 3, 2.2, lambda rr: drop(rr, rr.uniform(1400, 2600), tau=0.03), 0.05, weight=lambda t: drip_w(t % LOOP), bus=sfx)
    # Fox: ear flicks and tail swishes (fur on fur, very close and quiet).
    for f, *_rest in MOTION["EAR_FLICKS"]:
        dbl = bool(_rest[-1])
        fl = grain_noise(r, 0.09, 1500, 6000, 0.02)
        sfx.add(tf(f), fl, pan=0.0, gain=0.012)
        if dbl:
            sfx.add(tf(f) + 0.18, fl, pan=0.0, gain=0.01)
    for f in MOTION["TAIL_TWITCHES"]:
        sw = signal.sosfilt(sos_bp(200, 1500), r.standard_normal(int(0.3 * SR))) * np.sin(np.linspace(0, math.pi, int(0.3 * SR))) ** 2
        sfx.add(tf(f), sw, pan=-0.1, gain=0.012)
    print(f"  events {time.time() - t0:.0f}s", flush=True)


# ----------------------------------------------------------------------------------------------------------------
# Space, mix and master
# ----------------------------------------------------------------------------------------------------------------
def make_ir(rng, rt60, length, predelay, bright=1.0, early=0):
    n = int(length * SR)
    t = np.arange(n) / SR
    f = np.fft.rfftfreq(n, 1 / SR)
    irs = []
    for _ in range(2):
        W = np.fft.rfft(rng.standard_normal(n))
        out = np.zeros(n)
        for lo, hi, k in ((0, 300, 1.25), (300, 2500, 1.0), (2500, 7000, 0.62 * bright), (7000, SR, 0.35 * bright)):
            out += np.fft.irfft(np.where((f >= lo) & (f < hi), W, 0), n) * 10.0 ** (-3.0 * t / (rt60 * k))
        out *= np.clip(t / 0.015, 0, 1)
        for _j in range(early):
            d = int(rng.uniform(0.004, 0.07) * SR)
            out[d] += rng.choice([-1, 1]) * rng.uniform(2, 6) * math.exp(-d / SR / 0.05)
        irs.append(np.concatenate([np.zeros(int(predelay * SR)), out]))
    ir = np.array(irs)
    return ir / np.sqrt(np.sum(ir ** 2) / 2)


def circ_conv(x, ir):
    out = np.empty_like(x)
    for ch in range(2):
        out[ch] = np.fft.irfft(np.fft.rfft(x[ch]) * np.fft.rfft(ir[ch], N), N)
    return out


def lufs(x):
    s1 = signal.tf2sos([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
    s2 = signal.tf2sos([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    p = 0
    for ch in x:
        z = signal.sosfilt(s2, signal.sosfilt(s1, np.concatenate([ch[-SR:], ch])))[SR:]
        c = np.concatenate([[0.0], np.cumsum(z * z)])
        idx = np.arange(0, len(z) - blk + 1, hop)
        p = p + (c[idx + blk] - c[idx]) / blk
    lk = -0.691 + 10 * np.log10(p + 1e-20)
    p1 = p[lk > -70]
    rel = -0.691 + 10 * np.log10(np.mean(p1)) - 10
    return float(-0.691 + 10 * np.log10(np.mean(p[lk > max(-70, rel)])))


def true_peak_db(x):
    return float(20 * np.log10(max(np.abs(signal.resample_poly(ch, 4, 1)).max() for ch in x) + 1e-12))


def limiter(x, ceiling_db):
    c = 10 ** (ceiling_db / 20)
    need = np.minimum(1.0, c / np.maximum(np.abs(x).max(axis=0), 1e-9))
    la = int(0.003 * SR)
    g = minimum_filter1d(need, size=2 * la + 1, mode="wrap")
    g = uniform_filter1d(g, size=la, mode="wrap")
    rel = int(0.08 * SR)
    g = np.minimum(g, uniform_filter1d(minimum_filter1d(g, size=rel, mode="wrap"), size=rel, mode="wrap"))
    return x * g, float(20 * np.log10(g.min()))


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "build" / "audio" / "white_fox_soundtrack"))
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    mus, imp, amb, sfx = Bus("music"), Bus("impact"), Bus("ambience"), Bus("sfx")
    print("music...", flush=True)
    render_music(mus, imp)
    print("ambience...", flush=True)
    render_ambience(amb, sfx)
    duck_m = curve([(0, 1), (94.6, 1), (95.6, 0.12), (96.27, 0.12), (96.32, 1)])
    mus.x *= duck_m
    for b in (mus, imp, amb, sfx):
        print(f"  bus {b.name:9s} rms {rms_db(b.x):6.1f} dBFS  peak {20 * np.log10(np.abs(b.x).max() + 1e-12):6.1f}", flush=True)
    print("reverbs...", flush=True)
    hall = make_ir(rng_for("hall"), 3.4, 4.5, 0.025, bright=0.9, early=14)
    outdoor = make_ir(rng_for("outdoor"), 1.6, 2.2, 0.012, bright=1.0, early=6)
    mix = (mus.x + 0.42 * circ_conv(mus.x, hall) + imp.x + 0.5 * circ_conv(imp.x, hall)
           + amb.x + 0.22 * circ_conv(amb.x, outdoor) + sfx.x + 0.3 * circ_conv(sfx.x, outdoor))
    F = np.fft.rfftfreq(N, 1 / SR)
    hpf = 1 / np.sqrt(1 + (24.0 / np.maximum(F, 1e-3)) ** 8)
    mix = np.stack([np.fft.irfft(np.fft.rfft(ch) * hpf, N) for ch in mix])
    lo = lufs(mix)
    mix *= 10 ** ((TARGET_LUFS - lo) / 20)
    ceiling = CEILING_DBTP - 0.3
    for _ in range(4):
        lim, gr = limiter(mix, ceiling)
        tp = true_peak_db(lim)
        if tp <= CEILING_DBTP:
            break
        ceiling -= (tp - CEILING_DBTP) + 0.1
    final_lufs = lufs(lim)
    print(f"master: {lo:.1f} LUFS raw -> {final_lufs:.2f} LUFS, true peak {tp:.2f} dBTP, max gain reduction {gr:.2f} dB", flush=True)
    f32 = out.with_suffix(".f32.wav")
    wavfile.write(f32, SR, lim.T.astype(np.float32))
    for ext, codec in ((".wav", ["-c:a", "pcm_s24le"]), (".flac", ["-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24"])):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f32), *codec, str(out.with_suffix(ext))], check=True)
    f32.unlink()
    print(f"wrote {out.with_suffix('.wav')} and .flac in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
