# synthesized soundtrack (numpy only) for the POV glowing-hands clip
import numpy as np, wave, sys
sys.path.insert(0, '.')
import pov_motion as M
SR = 48000; DUR = 30.0; N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.RandomState(3)

def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    # vectorised one-pole via lfilter
    from scipy.signal import lfilter
    return lfilter([1 - a], [1, -a], x)
from scipy.signal import lfilter, butter, sosfilt
def bp(x, lo, hi, order=2):
    sos = butter(order, [lo, hi], btype='band', fs=SR, output='sos'); return sosfilt(sos, x)
def hp(x, fc, order=2):
    sos = butter(order, fc, btype='high', fs=SR, output='sos'); return sosfilt(sos, x)
def lpf(x, fc, order=2):
    sos = butter(order, fc, btype='low', fs=SR, output='sos'); return sosfilt(sos, x)
def env_interp(pts):
    xs, ys = zip(*pts); return np.interp(t, xs, ys)
def ss(e0, e1, x):
    u = np.clip((x - e0) / (e1 - e0), 0, 1); return u * u * (3 - 2 * u)

L = np.zeros(N); R = np.zeros(N)
def add(sig, gain=1.0, pan=0.0):
    global L, R
    L += sig * gain * np.sqrt(0.5 * (1 - pan)); R += sig * gain * np.sqrt(0.5 * (1 + pan))

# --- rain (window, muffled) + droplets
w = rng.randn(N); w2 = rng.randn(N)
rain = lpf(hp(w, 300), 4500) * 0.5 + lpf(w2, 900) * 0.4
rainamp = env_interp([(0, 0.25), (3, 0.3), (16, 0.35), (19, 0.7), (22, 0.75), (23.2, 0.2), (23.4, 0.8), (26, 0.6), (30, 0.4)])
add(rain * rainamp, 0.22, -0.1); add(lpf(hp(rng.randn(N), 400), 5000) * rainamp, 0.18, 0.15)
dro = np.zeros(N)
for k in range(int(DUR * 25)):
    i = rng.randint(0, N - 2000); a = rng.uniform(0.2, 1.0)
    n = np.arange(600); dro[i:i + 600] += a * np.sin(2 * np.pi * rng.uniform(1500, 4000) * n / SR) * np.exp(-n / 80)
add(dro * rainamp, 0.05, rng.uniform(-0.5, 0.5))

# --- phone vibration alarm 0.2 - 2.9 s
on = ((t % 1.0) < 0.55) & (t > 0.15) & (t < 2.9)
buzz = np.sign(np.sin(2 * np.pi * 172 * t)) * 0.5 + np.sin(2 * np.pi * 344 * t) * 0.3
buzz = lpf(buzz, 1800) * on * (1 + 0.3 * np.sin(2 * np.pi * 23 * t))
buzz = lpf(buzz, 2500)
add(buzz, 0.16, 0.65)

# --- low energy hum, rises to the burst
hum_amp = env_interp([(0, 0), (3.6, 0), (6, 0.25), (9, 0.35), (11.3, 0.4), (12, 0.6), (16, 0.55), (22, 1.0), (23.0, 1.25), (23.05, 0.0), (23.35, 0.0), (23.4, 0.9), (26, 0.5), (29.5, 0.25), (30, 0)])
hum_f = env_interp([(0, 45), (6, 48), (16, 52), (22, 66), (23.05, 82), (23.4, 40), (30, 38)])
ph = 2 * np.pi * np.cumsum(hum_f) / SR
hum = np.sin(ph) + 0.5 * np.sin(2 * ph + 0.3) + 0.25 * np.sin(3.01 * ph) + 0.15 * np.sin(5.02 * ph)
hum *= 1 + 0.25 * np.sin(2 * np.pi * env_interp([(0, 0.5), (16, 1.0), (22, 6.0), (30, 0.8)]) * t)
add(hum * hum_amp, 0.32)
# rising whine (tension) 16 -> 23
wf = env_interp([(0, 400), (16, 500), (22, 1400), (23.05, 2600), (30, 2600)])
whine = np.sin(2 * np.pi * np.cumsum(wf) / SR) * env_interp([(0, 0), (16, 0), (20, 0.04), (22.5, 0.1), (23.0, 0.16), (23.05, 0), (30, 0)])
add(whine, 0.5)

# --- electric crackle
cr = np.zeros(N)
def crackle_at(i, amp, length=900):
    n = min(length, N - i); seg = rng.randn(n) * np.exp(-np.arange(n) / (length / 5)) * amp
    cr[i:i + n] += seg
for k in range(N // 240):
    tt = k * 240 / SR
    arc_on = (np.sin(tt * 9.7) > 0.55 and tt > 6.5) or tt > 18.5
    base = 0.0
    if 4 < tt < M.TB - 0.3: base = 0.015 + 0.05 * ss(11, 13, tt) * (1 - ss(14, 16, tt))
    if arc_on and tt < M.TB - 0.3: base += 0.12 + 0.25 * ss(16, 22, tt)
    if M.TB <= tt < M.TB + 2.4: base += 1.0 * np.exp(-(tt - M.TB) * 1.2)
    if rng.rand() < base * 1.5:
        crackle_at(k * 240 + rng.randint(0, 240), rng.uniform(0.3, 1.0) * (0.6 + base), rng.randint(200, 1800))
cr = hp(cr, 1200)
add(cr, 0.35, 0.0)
# zappy arcs (buzzing square bursts)
z = np.zeros(N)
for k in range(140):
    tt = rng.uniform(6.5, M.TB + 2.0)
    if tt < 16 and np.sin(tt * 9.7) <= 0.55: continue
    i = int(tt * SR); n = int(rng.uniform(0.03, 0.12) * SR); n = min(n, N - i)
    f0 = rng.uniform(90, 220); nn = np.arange(n)
    seg = np.sign(np.sin(2 * np.pi * f0 * nn / SR + 3 * np.sin(2 * np.pi * 37 * nn / SR))) * np.exp(-nn / (n / 2.5)) * rng.uniform(0.2, 0.6)
    z[i:i + n] += seg
add(lpf(z, 5000), 0.12, 0.0)

# --- cup lift whoosh / books paper flutter
def whoosh(t0, dur, amp, lo=300, hi=2500, pan=0.0):
    i = int(t0 * SR); n = int(dur * SR); n = min(n, N - i)
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 2
    sig = bp(rng.randn(n), lo, hi) * e * amp
    tmp = np.zeros(N); tmp[i:i + n] = sig; add(tmp, 1.0, pan)
whoosh(11.3, 0.9, 0.25, 200, 1500, -0.5)
flut = np.zeros(N)
tt = 12.2
while tt < M.TB:
    rate = 7 + 10 * ss(16, 22, tt)
    i = int(tt * SR); n = int(0.03 * SR)
    flut[i:i + n] += bp(rng.randn(n), 1500, 6000) * np.exp(-np.arange(n) / (n / 4)) * (0.3 + 0.5 * ss(16, 22, tt))
    tt += 1 / rate * rng.uniform(0.7, 1.3)
add(flut, 0.18, -0.6)

# --- lamp flicker buzz
lampbuzz = np.zeros(N)
for k in range(int(16.3 * 12), int(M.TB * 12)):
    tt = k / 12
    r = np.random.RandomState(k)
    on_ = (r.rand() > 0.45) * r.uniform(0.4, 1.0)
    if on_ > 0:
        i = int(tt * SR); n = int(SR / 12); nn = np.arange(n)
        lampbuzz[i:i + n] += on_ * (np.sign(np.sin(2 * np.pi * 100 * nn / SR)) * 0.4 + 0.2 * np.sin(2 * np.pi * 300 * nn / SR))
add(lpf(lampbuzz, 3000), 0.06, -0.7)

# --- heartbeat (rising)
hb = np.zeros(N)
tt = 14.4
while tt < 23.0:
    bpm = 70 + 70 * ss(14.4, 22.8, tt); amp = 0.4 + 0.6 * ss(15, 22, tt)
    for off, a in ((0, 1.0), (0.18, 0.7)):
        i = int((tt + off) * SR); n = int(0.18 * SR); nn = np.arange(n)
        if i + n < N: hb[i:i + n] += a * amp * np.sin(2 * np.pi * 48 * nn / SR * (1 - nn / n * 0.4)) * np.exp(-nn / (0.04 * SR))
    tt += 60 / bpm
add(hb, 0.5)

# --- outside thunder (after flash at 18.3)
th = np.zeros(N); i = int(18.9 * SR); n = int(3.5 * SR)
th[i:i + n] = lpf(rng.randn(n), 140) * np.exp(-np.arange(n) / (1.1 * SR)) * (1 - np.exp(-np.arange(n) / (0.15 * SR)))
add(th, 1.2, 0.2)

# --- burst: whoosh in, boom, rumble, glass crack, debris
whoosh(M.TB - 0.22, 0.26, 0.9, 400, 6000)
i = int(M.TB * SR); n = N - i; nn = np.arange(n) / SR
boom = np.sin(2 * np.pi * (38 + 60 * np.exp(-nn * 9)) * nn) * np.exp(-nn * 1.6) * 1.0
boom += lpf(rng.randn(n), 220) * np.exp(-nn * 0.7) * 1.2
crack = hp(rng.randn(n), 2000) * np.exp(-nn * 22) * 0.9
b = np.zeros(N); b[i:] = boom; add(b, 0.9)
c = np.zeros(N); c[i:] = crack; add(c, 0.6)
# glass crack + tinkle
g = np.zeros(N)
for k in range(60):
    tt = M.TB + 0.05 + rng.exponential(0.25); j = int(tt * SR); m = int(0.08 * SR)
    if j + m >= N: continue
    mm = np.arange(m)
    f1 = rng.uniform(2500, 7500)
    g[j:j + m] += (np.sin(2 * np.pi * f1 * mm / SR) * 0.6 + hp(rng.randn(m), 3000) * 0.5) * np.exp(-mm / (0.012 * SR)) * rng.uniform(0.2, 0.9) * np.exp(-(tt - M.TB) * 1.5)
for k in range(5):
    j = int((M.TB + 0.06 + k * 0.02) * SR); m = int(0.05 * SR)
    g[j:j + m] += hp(rng.randn(m), 1500) * np.exp(-np.arange(m) / (0.008 * SR)) * 1.2
add(g, 0.45, 0.1)
# objects hitting walls
for tt, a, pan in ((M.TB + 0.42, 0.8, -0.6), (M.TB + 0.55, 0.6, -0.7), (M.TB + 0.7, 0.5, -0.5), (M.TB + 0.95, 0.35, -0.6)):
    j = int(tt * SR); m = int(0.25 * SR); mm = np.arange(m)
    s_ = (np.sin(2 * np.pi * 120 * mm / SR) * 0.6 + lpf(rng.randn(m), 1500)) * np.exp(-mm / (0.04 * SR)) * a
    tmp = np.zeros(N); tmp[j:j + m] = s_; add(tmp, 0.5, pan)
# heavy breathing after (filtered noise synced to visual breath)
br = np.zeros(N)
bt = np.arange(int(23.8 * 100), int(30 * 100)) / 100
for tt in bt:
    b_, ba = M.breath(tt)
    j = int(tt * SR); m = SR // 100
    br[j:j + m] = rng.randn(m) * max(0, b_) * ba
br = bp(br, 500, 2200) * env_interp([(0, 0), (23.8, 0), (24.5, 0.12), (29, 0.08), (30, 0)])
add(br, 1.0)

# silence just before the hit: duck everything 23.05-23.12 except the whoosh build
duck = 1 - 0.85 * (ss(23.0, 23.07, t) * (1 - ss(M.TB - 0.25, M.TB - 0.02, t)))
L *= duck; R *= duck
# fades
fade = ss(0.0, 0.3, t) * (1 - ss(28.6, 30.0, t))
L *= fade; R *= fade
mx = max(np.abs(L).max(), np.abs(R).max()); L /= mx * 1.05; R /= mx * 1.05
st = np.stack([L, R], 1)
with wave.open('pov_audio.wav', 'wb') as wf_:
    wf_.setnchannels(2); wf_.setsampwidth(2); wf_.setframerate(SR)
    wf_.writeframes((st * 32767).astype(np.int16).tobytes())
print('ok')
