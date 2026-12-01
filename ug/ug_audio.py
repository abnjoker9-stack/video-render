"""Self-made sound for the underground-pool Short: dreamy music-box music + soft ASMR foley. 100% synthesized (no samples).
python3 ug_audio.py out.wav     (needs numpy, scipy, pyloudnorm) -> 48 kHz stereo, about -14 LUFS"""
import sys, os, math
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ug_timing as T
SR = 48000; DUR = T.END / T.FPS + 0.0; N = int(SR * DUR)
rng = np.random.default_rng(11)
L = np.zeros(N); R = np.zeros(N)
def tsec(f): return f / T.FPS
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
def lp(x, hi, o=2): return sosfilt(butter(o, hi, 'low', fs=SR, output='sos'), x)
def hp(x, lo, o=2): return sosfilt(butter(o, lo, 'high', fs=SR, output='sos'), x)
def put(t, sig, gain=1.0, pan=0.0):
    i = int(t * SR); n = min(len(sig), N - i)
    if n <= 0 or i < 0: return
    gl = math.cos((pan + 1) * math.pi / 4); gr = math.sin((pan + 1) * math.pi / 4)
    L[i:i + n] += sig[:n] * gain * gl * 1.414; R[i:i + n] += sig[:n] * gain * gr * 1.414
def env(n, a, d):
    t = np.arange(n) / SR; e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d); return e
def noise(sec): return rng.standard_normal(int(sec * SR))
def fade(sig, fi=0.01, fo=0.05):
    n = len(sig); a = np.ones(n); ki = int(fi * SR); ko = int(fo * SR)
    if ki: a[:ki] = np.linspace(0, 1, ki)
    if ko: a[-ko:] *= np.linspace(1, 0, ko)
    return sig * a
# ---------------------------------------------------------------- foley (all soft, rounded, no harsh highs)
def rustle(t, sec, g=0.12, pan=0.0):
    x = bp(noise(sec), 1500, 6000) * (0.5 + 0.5 * np.abs(lp(noise(sec), 18)) * 6)
    put(t, fade(x, 0.08, 0.25), g, pan)
def scoop(t, g=0.22, pan=0.0):
    sec = 0.22; x = lp(noise(sec), 900) * env(int(sec * SR), 0.01, 0.06) + 0.4 * bp(noise(sec), 2000, 4000) * env(int(sec * SR), 0.003, 0.02)
    put(t, x, g, pan)
def knock(t, f0=420, g=0.2, pan=0.0, d=0.05):     # soft brick / wood tock
    n = int(0.25 * SR); tt = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f0 * tt) + 0.5 * np.sin(2 * np.pi * f0 * 2.37 * tt)) * env(n, 0.001, d) + 0.25 * lp(noise(0.25), 3000) * env(n, 0.0005, 0.008)
    put(t, x, g, pan)
def tile_tap(t, g=0.16, pan=0.0):                  # small ceramic click, rounded
    n = int(0.2 * SR); tt = np.arange(n) / SR; f0 = rng.uniform(2300, 3100)
    x = (np.sin(2 * np.pi * f0 * tt) * env(n, 0.0005, 0.025) + 0.5 * np.sin(2 * np.pi * f0 * 1.52 * tt) * env(n, 0.0005, 0.012)
         + 0.3 * bp(noise(0.2), 2000, 7000) * env(n, 0.0003, 0.004))
    put(t, lp(x, 7000), g, pan)
def thud(t, g=0.25, pan=0.0):
    n = int(0.35 * SR); tt = np.arange(n) / SR
    x = np.sin(2 * np.pi * 95 * tt) * env(n, 0.002, 0.07) + 0.3 * lp(noise(0.35), 600) * env(n, 0.002, 0.05)
    put(t, x, g, pan)
def water_pour(t, sec, g=0.2):
    n = int(sec * SR); base = bp(noise(sec), 300, 2500)
    gurg = np.zeros(n)
    for k in range(int(sec * 22)):
        i = int(rng.uniform(0, n - 4000)); m = 3000; tt = np.arange(m) / SR; f0 = rng.uniform(500, 1300); f1 = f0 * rng.uniform(1.3, 1.9)
        gurg[i:i + m] += np.sin(2 * np.pi * (f0 + (f1 - f0) * tt / tt[-1]) * tt) * env(m, 0.002, 0.012)
    swell = np.minimum(1, np.arange(n) / (0.6 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.8 * SR))
    put(t, (base * 0.6 + gurg * 0.5) * swell, g, -0.2)
def lapping(t, sec, g=0.08):
    n = int(sec * SR); x = lp(noise(sec), 1200) * (0.4 + 0.6 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.7 * np.arange(n) / SR)) ** 2)
    put(t, fade(x, 0.3, 0.5), g, 0.15)
def crickets(t, sec, g=0.03):
    n = int(sec * SR); out = np.zeros(n)
    for pan_, f0, rate in ((-0.6, 4300, 2.3), (0.5, 4700, 1.7)):
        tt = np.arange(n) / SR; gate = (np.sin(2 * np.pi * rate * tt) > 0.6) * (np.sin(2 * np.pi * 28 * tt) > 0)
        out += np.sin(2 * np.pi * f0 * tt) * lp(gate.astype(float), 300)
    put(t, fade(out, 0.6, 0.6), g, 0.0)
def sparkle(t, g=0.07):
    for k, fr in enumerate((2093, 2637, 3136, 4186)):
        n = int(1.4 * SR); tt = np.arange(n) / SR
        put(t + k * 0.07, np.sin(2 * np.pi * fr * tt) * env(n, 0.002, 0.35), g, -0.4 + 0.25 * k)

# hook
rustle(tsec(0), 1.5, 0.10, 0.3); lapping(tsec(4), 1.4, 0.07); sparkle(tsec(6), 0.05)
# grab + lift
rustle(tsec(T.GRAB[1] - 3), 1.2, 0.12, 0.25); thud(tsec(T.LIFT[1] - 1), 0.10)
# dig: a scoop on every dip of the tweezers (period 12 frames)
for f in range(T.DIG_R[0], T.DIG_P[1] + 4):
    if f % 12 == 6: scoop(tsec(f), 0.2 * rng.uniform(0.8, 1.1), rng.uniform(-0.4, 0.4))
# bricks: P = NROWS * t^1.5 ; tap each time P passes a quarter row (min spacing 0.1 s)
NROWS = 16; last = -1
for f in range(T.WALLS[0], T.WALLS[1]):
    for sub in range(4):
        tt = (f + sub / 4 - T.WALLS[0]) / (T.WALLS[1] - T.WALLS[0]); P = NROWS * tt ** 1.5 * 4
        if int(P) != int(NROWS * max(0, tt - 0.25 / (T.WALLS[1] - T.WALLS[0])) ** 1.5 * 4) and tsec(f + sub / 4) - last > 0.1:
            last = tsec(f + sub / 4); knock(last, rng.uniform(330, 470), 0.16, rng.uniform(-0.5, 0.5))
knock(tsec(T.RIM + 8), 260, 0.18, 0.0, 0.08)
thud(tsec(T.SHELL + 8), 0.12)
# tiles: P = N * t^2.2 ; tap per tile, min spacing 0.07 s
NT = 536; last = -1; prevP = 0
for i in range(T.TILES[1] - T.TILES[0]):
    for sub in range(8):
        tt = (i + sub / 8) / (T.TILES[1] - T.TILES[0]); P = int(NT * tt ** 2.2)
        if P != prevP and tsec(T.TILES[0] + i + sub / 8) - last > (0.13 if P < 20 else 0.075):
            last = tsec(T.TILES[0] + i + sub / 8) + 0.06; tile_tap(last, 0.14 * rng.uniform(0.8, 1.1), rng.uniform(-0.5, 0.5))
        prevP = P
for k in range(6): knock(tsec(T.COPING[0] + 2 + k * 2.2), 520, 0.12, rng.uniform(-0.3, 0.3), 0.03)
for k in range(14): knock(tsec(T.PLANKS[0] + 3 + k * 2.3), rng.uniform(560, 700), 0.12, rng.uniform(-0.4, 0.4), 0.035)
for k in range(9): knock(tsec(T.STAIRS[0] + 2 + k * 2.4), rng.uniform(300, 380), 0.15, 0.4, 0.06)
knock(tsec(T.RAIL + 8), 600, 0.1, 0.4)
for nm, t0 in T.FURN: (thud if nm.startswith(("07_sofa", "07_rug", "07_pillow")) else knock)(tsec(t0 + 7), *( (0.10,) if nm.startswith(("07_sofa", "07_rug", "07_pillow")) else (rng.uniform(500, 800), 0.08, rng.uniform(-0.4, 0.4), 0.03)))
water_pour(tsec(T.WATER[0]), (T.WATER[1] - T.WATER[0]) / T.FPS + 0.4, 0.17)
lapping(tsec(T.WATER[1]), (T.NIGHT[1] - T.WATER[1]) / T.FPS, 0.06)
# night
crickets(tsec(T.NIGHT[0]), (T.CLOSE[0] - T.NIGHT[0]) / T.FPS + 0.5, 0.022); sparkle(tsec(T.NIGHT[0] + 8), 0.06)
# close
rustle(tsec(T.CLOSE[0] + 4), 1.4, 0.10, 0.25); thud(tsec(T.CLOSE[1] - 10), 0.08)

FX_L, FX_R = L.copy(), R.copy()
# ---------------------------------------------------------------- music: dreamy, cute music box + warm pad, 80 bpm, F major
L[:] = 0; R[:] = 0
BPM = 80.0; beat = 60 / BPM
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def musicbox(t, m, g=0.11, pan=0.0):
    f = mtof(m); n = int(2.2 * SR); tt = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * tt) * env(n, 0.002, 0.7) + 0.35 * np.sin(2 * np.pi * f * 2 * tt) * env(n, 0.002, 0.3)
         + 0.12 * np.sin(2 * np.pi * f * 3.01 * tt) * env(n, 0.001, 0.12) + 0.05 * np.sin(2 * np.pi * f * 5.4 * tt) * env(n, 0.001, 0.04))
    put(t, x, g, pan)
def pad(t, sec, notes, g=0.035):
    n = int(sec * SR); tt = np.arange(n) / SR; x = np.zeros(n)
    for m in notes:
        for det in (-0.12, 0.0, 0.11):
            f = mtof(m + det); ph = rng.uniform(0, 6.28)
            x += np.sin(2 * np.pi * f * tt + ph) + 0.22 * np.sin(2 * np.pi * 2 * f * tt + ph) + 0.08 * np.sin(2 * np.pi * 3 * f * tt)
    x = lp(x, 1400) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.25 * tt))
    a = np.minimum(1, tt / 0.9) * np.minimum(1, (sec - tt) / 1.0); put(t, x * a, g / len(notes), 0.0)
def softbass(t, m, sec, g=0.09):
    n = int(sec * SR); tt = np.arange(n) / SR; f = mtof(m)
    x = np.sin(2 * np.pi * f * tt) * np.minimum(1, tt / 0.03) * np.exp(-tt / 1.2) * np.minimum(1, (sec - tt) / 0.2); put(t, x, g, 0.0)
# chords (2 beats each would be busy; 4 beats = 3 s each): Fmaj7 Am7 Bbmaj7 C6sus -> repeat
CH = [([53, 57, 60, 64], 41), ([57, 60, 64, 67], 45), ([58, 62, 65, 69], 46), ([60, 65, 67, 69], 48)]
MEL = [[77, None, 76, 72, 74, None, 72, None], [76, None, 72, 69, 72, None, 74, 76], [74, None, 72, 70, 69, None, 72, None], [72, 74, 76, None, 79, None, 77, None]]
t0 = 0.0; k = 0
while t0 < DUR:
    notes, b = CH[k % 4]; sec = 4 * beat
    pad(t0, sec + 1.0, notes); softbass(t0, b, sec)
    for i, m in enumerate(MEL[k % 4]):
        if m is not None: musicbox(t0 + i * beat / 2, m + (12 if (k // 4) % 2 and i % 4 == 0 else 0), 0.10 * (0.9 + 0.2 * rng.random()), -0.25 + 0.5 * (i % 2))
    for i in range(4): musicbox(t0 + i * beat + beat / 2 * 0, notes[i % 4] + 12, 0.035, 0.4 - 0.8 * (i % 2))   # soft arpeggio
    t0 += sec; k += 1
# reverb (synthetic decaying noise IR, stereo)
def reverb(x, sec=2.6, seed=0):
    r_ = np.random.default_rng(seed); n = int(sec * SR); tt = np.arange(n) / SR
    ir = r_.standard_normal(n) * np.exp(-tt / (sec / 6.5)); ir = lp(ir, 5000); ir[:int(0.012 * SR)] = 0; ir /= np.sqrt(np.sum(ir ** 2))
    return fftconvolve(x, ir)[:len(x)]
ML = L * 0.7 + reverb(L, seed=1) * 0.55; MR = R * 0.7 + reverb(R, seed=2) * 0.55
FXL = FX_L * 0.85 + reverb(FX_L, 1.2, 3) * 0.18; FXR = FX_R * 0.85 + reverb(FX_R, 1.2, 4) * 0.18
# music sits under the foley (about -9 dB relative), gently ducked during the busiest build moments
def rms(x): return np.sqrt(np.mean(x ** 2) + 1e-12)
mg = 0.5 * rms(np.concatenate([FXL, FXR])) / rms(np.concatenate([ML, MR])) * 1.0
outL = FXL + ML * mg; outR = FXR + MR * mg
fi = int(0.4 * SR); fo = int(0.6 * SR); w = np.ones(N); w[:fi] = np.linspace(0.3, 1, fi); w[-fo:] = np.linspace(1, 0.3, fo)
out = np.stack([outL * w, outR * w], 1)
import pyloudnorm as pyln
meter = pyln.Meter(SR); lufs = meter.integrated_loudness(out); out = pyln.normalize.loudness(out, lufs, -14.0)
peak = np.max(np.abs(out))
if peak > 0.89: out = np.tanh(out / 0.89 * 1.0) * 0.89  # gentle soft limit
print("LUFS before", round(lufs, 1), "after", round(meter.integrated_loudness(out), 1), "peak", round(float(np.max(np.abs(out))), 3))
from scipy.io import wavfile
wavfile.write(sys.argv[1] if len(sys.argv) > 1 else "ug_audio.wav", SR, (out * 32767).astype(np.int16))
