# self-made synthesized soundtrack for the dream-room preview (numpy only, no samples, no third-party audio)
import numpy as np, sys
from scipy.io import wavfile
SR = 44100; FPS = 24; DUR = 25.0; N = int(SR * DUR); rng = np.random.default_rng(11)
out = np.zeros((N, 2))
def F(f): return f / float(FPS)
def env(n, a, d):
    t = np.arange(n) / SR; return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)
def add(sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= N: return
    sig = sig[: N - i]; out[i:i + len(sig), 0] += sig * gain * np.sqrt(0.5 * (1 - pan)); out[i:i + len(sig), 1] += sig * gain * np.sqrt(0.5 * (1 + pan))
def lp(x, a):
    y = np.zeros_like(x); s = 0.0
    for k in range(len(x)): s += a * (x[k] - s); y[k] = s
    return y
def lpf(x, a):   # fast-ish one pole via ufunc trick for long buffers
    from scipy.signal import lfilter
    return lfilter([a], [1, a - 1], x)
def hp(x, a): return x - lpf(x, a)

# ---------------------------------------------------------------- instruments
def mbox(freq, dur=1.6, vel=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    s = (np.sin(2 * np.pi * freq * t) * np.exp(-t / 0.9) + 0.35 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t / 0.35)
         + 0.18 * np.sin(2 * np.pi * freq * 3.01 * t) * np.exp(-t / 0.18) + 0.08 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t / 0.06))
    s *= np.minimum(1, t / 0.002); return s * vel
def jingle(t0, g=1.0, n_=6):
    for k in range(n_):
        n = int(0.25 * SR); t = np.arange(n) / SR; s = np.zeros(n)
        for fr in rng.uniform(2600, 7200, 4): s += np.sin(2 * np.pi * fr * t + rng.uniform(0, 6)) * np.exp(-t / rng.uniform(0.03, 0.09))
        add(s / 4, t0 + k * rng.uniform(0.008, 0.03), 0.22 * g * (1 - k / (n_ + 2)), rng.uniform(-0.4, 0.4))
    n = int(0.03 * SR); add(hp(rng.standard_normal(n), 0.3) * env(n, 0.0005, 0.006), t0, 0.25 * g)
def step(t0, g=0.08):
    n = int(0.08 * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * (180 + 120 * np.exp(-t / 0.01)) * t) * env(n, 0.001, 0.02) + 0.3 * lpf(rng.standard_normal(n), 0.2) * env(n, 0.001, 0.01)
    add(s, t0, g, rng.uniform(-0.2, 0.2))
def bloop(t0, f0=320, f1=900, g=0.3):
    n = int(0.14 * SR); t = np.arange(n) / SR; fr = f0 + (f1 - f0) * (1 - np.exp(-t / 0.03))
    s = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(n, 0.003, 0.05); add(s, t0, g, rng.uniform(-0.3, 0.3))
    n2 = int(0.012 * SR); add(hp(rng.standard_normal(n2), 0.4) * env(n2, 0.0003, 0.003), t0, 0.1)
def tinkle(t0, g=0.05, n_=5):
    for k in range(n_):
        fr = rng.choice([2093, 2349, 2637, 3136, 3520, 4186]); n = int(0.6 * SR); t = np.arange(n) / SR
        add(np.sin(2 * np.pi * fr * t) * env(n, 0.002, 0.12), t0 + k * 0.045 + rng.uniform(0, 0.02), g, rng.uniform(-0.7, 0.7))
def chime(t0, base=784.0, g=0.12):
    for k, m in enumerate([1.0, 1.25, 1.5, 2.0]):
        add(mbox(base * m, 2.0), t0 + k * 0.07, g * (0.8 + 0.1 * k), -0.3 + 0.2 * k)
    tinkle(t0 + 0.2, 0.04, 6)
def whoosh(t0, dur, g=0.12, rise=True):
    n = int(dur * SR); s = rng.standard_normal(n); a = np.linspace(0.02, 0.3, n) if rise else np.linspace(0.3, 0.02, n)
    y = np.zeros(n); st = 0.0
    for k in range(n): st += a[k] * (s[k] - st); y[k] = st
    add(y * np.sin(np.pi * np.arange(n) / n) ** 2, t0, g)
def whoomp(t0, g=0.5):
    n = int(0.7 * SR); t = np.arange(n) / SR; fr = 48 + 90 * np.exp(-t / 0.05)
    s = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(n, 0.004, 0.16) + 0.6 * lpf(rng.standard_normal(n), 0.03) * env(n, 0.002, 0.08)
    add(s, t0, g)
def boing(t0, f0=300, g=0.18, dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR; fr = f0 * (1 + 0.9 * t / dur) * (1 + 0.06 * np.sin(2 * np.pi * 18 * t))
    add(np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(n, 0.003, dur * 0.5), t0, g)
def swish(t0, dur, g=0.15):
    n = int(dur * SR); s = hp(rng.standard_normal(n), 0.15); am = 0.6 + 0.4 * np.sin(2 * np.pi * 9 * np.arange(n) / SR) ** 2
    add(lpf(s, 0.25) * am * np.sin(np.pi * np.arange(n) / n), t0, g)
def bonk(t0, g=0.55, f0=620):
    n = int(0.4 * SR); t = np.arange(n) / SR; fr = f0 * (1 - 0.35 * (1 - np.exp(-t / 0.04)))
    s = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env(n, 0.001, 0.07) + 0.5 * np.sin(2 * np.pi * np.cumsum(fr * 2.7) / SR) * env(n, 0.001, 0.03)
    add(s, t0, g); n2 = int(0.015 * SR); add(hp(rng.standard_normal(n2), 0.3) * env(n2, 0.0003, 0.004), t0, 0.3)
def slide(t0, dur, f0=1400, f1=500, g=0.07):
    n = int(dur * SR); t = np.arange(n) / SR; fr = f0 + (f1 - f0) * (t / dur) ** 1.4
    add(np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.sin(np.pi * t / dur) ** 0.5, t0, g)
def knock(t0, g=0.35):
    n = int(0.15 * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * 210 * t) * env(n, 0.001, 0.03) + 0.6 * np.sin(2 * np.pi * 530 * t) * env(n, 0.001, 0.015); add(s, t0, g)
def poof(t0, g=0.25):
    n = int(0.5 * SR); add(lpf(rng.standard_normal(n), 0.05) * env(n, 0.01, 0.12), t0, g)

# ---------------------------------------------------------------- events (mirror dream_anim.py timeline)
SOFA_POP = [48, 60, 72, 84, 96]; RUG_POP = [224, 234, 244, 254]; LAMP_POP = [318, 328, 338, 348]; PLANT_POP = [408, 414, 420]; PAINT_POP = [452, 458, 464]
jingle(0.0, 0.6, 4); jingle(F(5), 1.0); jingle(F(12), 0.55, 4); jingle(F(16), 0.3, 3); jingle(F(19), 0.15, 2)
for k in range(7): step(F(-2 + k * 6.5) if k else 0.02, 0.06)
for i, f in enumerate(SOFA_POP): bloop(F(f), 300 + 40 * i, 820 + 90 * i, 0.3); tinkle(F(f) + 0.05, 0.03, 3)
chime(F(146), 784); whoosh(F(152), 0.6, 0.08, False); whoosh(F(164), F(28), 0.12); whoomp(F(192)); poof(F(192), 0.2)
boing(F(198), 320, 0.16); boing(F(210), 380, 0.16)
for i, f in enumerate(RUG_POP): bloop(F(f), 340 + 40 * i, 900 + 80 * i, 0.27); tinkle(F(f) + 0.05, 0.025, 3)
chime(F(266), 880); whoosh(F(270), F(16), 0.08); swish(F(288), F(22), 0.2); poof(F(310), 0.12)
for k in range(5): step(F(314 + k * 5.5), 0.05)
for i, f in enumerate(LAMP_POP): bloop(F(f), 380 + 40 * i, 980 + 80 * i, 0.27); tinkle(F(f) + 0.05, 0.025, 3)
chime(F(360), 988); whoosh(F(364), F(10), 0.08); slide(F(374), F(14)); bonk(F(388)); bonk(F(398), 0.3, 700)
for i, f in enumerate(PLANT_POP): bloop(F(f), 420 + 60 * i, 1050 + 100 * i, 0.24)
chime(F(430), 1047, 0.1); whoosh(F(434), F(12), 0.06); whoomp(F(446), 0.25)
for i, f in enumerate(PAINT_POP): bloop(F(f), 460 + 60 * i, 1150 + 100 * i, 0.24)
chime(F(474), 1175, 0.1); whoosh(F(478), F(16), 0.07); knock(F(494)); knock(F(494) + 0.09, 0.15)
boing(F(500), 260, 0.14, 0.5); poof(F(520), 0.3)
for k, fr in enumerate([1568, 1319, 1175, 988, 784, 659]): add(mbox(fr, 2.2), F(514) + k * 0.12, 0.06, -0.5 + 0.2 * k)
for k in range(10):   # soft crickets at night
    t0 = F(540) + k * 0.36 + 0.05 * rng.random(); n = int(0.12 * SR); tt = np.arange(n) / SR
    add(np.sin(2 * np.pi * 4300 * tt) * (np.sin(2 * np.pi * 40 * tt) > 0) * env(n, 0.005, 0.05), t0, 0.012, 0.5 * np.sin(k))

# ---------------------------------------------------------------- music box loop: curious -> warm -> lullaby (96 bpm)
BEAT = 60 / 96.0
def nt(name):
    names = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    return 440.0 * 2 ** ((names[name[0]] + (1 if "#" in name else 0) + 12 * (int(name[-1]) - 4)) / 12)
mel = []   # (beat, note, vel)
# curious (bars 1-2, A minor, staccato questions)
for b, n_ in [(0, "A4"), (0.5, "C5"), (1, "E5"), (2, "D5"), (2.5, "C5"), (3, "B4"), (4, "A4"), (4.5, "C5"), (5, "E5"), (6, "G5"), (6.5, "F5"), (7, "E5")]: mel.append((b, n_, 0.8))
for b, n_ in [(8, "D5"), (8.5, "E5"), (9, "F5"), (10, "E5"), (11, "B4")]: mel.append((b, n_, 0.75))
# warm (bars 4-9, C - F - Am - G)
warm = [(12, "E5"), (13, "G5"), (14, "C6"), (15, "G5"), (16, "F5"), (17, "A5"), (18, "C6"), (19, "A5"), (20, "E5"), (21, "A5"), (22, "C6"), (23, "B5"),
        (24, "G5"), (25, "B5"), (26, "D6"), (27, "B5"), (28, "E5"), (29, "G5"), (30, "C6"), (31, "E6"), (32, "F5"), (33, "A5"), (34, "C6"), (35, "A5")]
for b, n_ in warm: mel.append((b, n_, 0.7))
# lullaby (last bars, slower, resolving back to the opening A)
for b, n_ in [(36, "E5"), (37.5, "D5"), (38, "C5"), (39, "B4")]: mel.append((b, n_, 0.55))
bass = [(0, "A3"), (2, "E3"), (4, "A3"), (6, "C4"), (8, "D3"), (10, "E3"), (12, "C3"), (14, "G3"), (16, "F3"), (18, "C4"), (20, "A3"), (22, "E3"),
        (24, "G3"), (26, "D3"), (28, "C3"), (30, "G3"), (32, "F3"), (34, "C4"), (36, "A3"), (38, "E3")]
for b, n_, v in mel:
    t0 = b * BEAT
    if t0 < DUR: add(mbox(nt(n_), 1.8, v), t0, 0.09, 0.15)
for b, n_ in bass:
    t0 = b * BEAT
    if t0 < DUR: add(mbox(nt(n_), 2.2, 0.8), t0, 0.07, -0.2)
# soft pad underneath, warmer from bar 4
t = np.arange(N) / SR; pad = np.zeros(N)
chords = [(0, ["A3", "C4", "E4"]), (12 * BEAT, ["C4", "E4", "G4"]), (16 * BEAT, ["F3", "A3", "C4"]), (20 * BEAT, ["A3", "C4", "E4"]), (24 * BEAT, ["G3", "B3", "D4"]),
          (28 * BEAT, ["C4", "E4", "G4"]), (32 * BEAT, ["F3", "A3", "C4"]), (36 * BEAT, ["A3", "C4", "E4"])]
for i, (s0, fs) in enumerate(chords):
    s1 = chords[i + 1][0] if i + 1 < len(chords) else DUR
    m = ((t >= s0) & (t < s1)).astype(float); m = lpf(m, 0.0004)
    for n_ in fs: f_ = nt(n_); pad += m * (np.sin(2 * np.pi * f_ * t) + 0.25 * np.sin(2 * np.pi * f_ * 2.003 * t)) / 3
pad *= np.minimum(1, t / 0.4) * (0.6 + 0.4 * (t > 12 * BEAT))
out[:, 0] += pad * 0.03; out[:, 1] += pad * 0.03
out *= np.minimum(1, (DUR - t) / 0.08)[:, None]
out /= max(1e-6, np.abs(out).max()) / 0.9
wavfile.write(sys.argv[1] if len(sys.argv) > 1 else "dream_audio.wav", SR, out.astype(np.float32))
print("ok")
