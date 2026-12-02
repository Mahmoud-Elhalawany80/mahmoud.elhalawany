# GLOW - score and sound design, synthesized from scratch with numpy/scipy.
# Every sound here is generated from oscillators, noise and physical models (Karplus-Strong);
# no samples or loops. Uses per-frame animation data exported by build_scene.py so
# sounds sit exactly on the picture.
#   python3 make_audio.py anim_data.json out.wav
import sys, json, math
import numpy as np
from scipy import signal

SR = 48000
DUR = 20.0
N = int(SR * DUR)
FPS = 24
rng = np.random.default_rng(7)
data = json.load(open(sys.argv[1]))
OUT = sys.argv[2]

def T(n): return np.arange(n) / SR
def fr(f): return (f - 1) / FPS            # frame -> seconds
def db(x): return 10 ** (x / 20)

def sos(kind, f, order=2):
    return signal.butter(order, f, btype=kind, fs=SR, output='sos')
def filt(x, kind, f, order=2): return signal.sosfilt(sos(kind, f, order), x)

def env(n, a=0.005, r=0.05, hold=None):
    """attack / release envelope with raised-cosine ramps (no clicks)."""
    e = np.ones(n)
    na = max(1, int(a * SR)); nr = max(1, int(r * SR))
    e[:na] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, na))
    e[-nr:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, nr))
    return e

class Bus:
    def __init__(self): self.x = np.zeros((2, N))
    def add(self, sig, t, gain=1.0, pan=0.0):
        i0 = int(t * SR)
        if i0 >= N: return
        if i0 < 0: sig = sig[-i0:]; i0 = 0
        n = min(len(sig), N - i0)
        th = (pan + 1) * np.pi / 4
        self.x[0, i0:i0 + n] += sig[:n] * gain * np.cos(th)
        self.x[1, i0:i0 + n] += sig[:n] * gain * np.sin(th)
    def add_st(self, st, t, gain=1.0):
        i0 = int(t * SR); n = min(st.shape[1], N - i0)
        self.x[:, i0:i0 + n] += st[:, :n] * gain

def hz(note):
    names = {'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3, 'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7,
             'G#': 8, 'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11}
    n, o = note[:-1], int(note[-1])
    return 440.0 * 2 ** ((names[n] + 12 * (o + 1) - 69) / 12)

# ------------------------------------------------------------------ instruments
def celesta(f, dur=2.4, vel=1.0):
    n = int(dur * SR); t = T(n)
    parts = [(1, 1.0, 1.5), (2, 0.32, 0.8), (3, 0.10, 0.45), (4.07, 0.07, 0.3), (5.95, 0.025, 0.18)]
    y = np.zeros(n)
    for r, a, d in parts:
        if f * r > 16000: continue
        y += a * np.sin(2 * np.pi * f * r * t + rng.uniform(0, 6)) * np.exp(-t / (d * (1.4 - 0.3 * vel)))
    click = filt(rng.standard_normal(n) * np.exp(-t / 0.002), 'high', 3000) * 0.05
    return (y + click) * env(n, 0.002, 0.3) * vel

def pluck(f, dur=2.0, bright=0.5, vel=1.0):
    """Karplus-Strong plucked string (harp / pizzicato)."""
    n = int(dur * SR); p = int(round(SR / f))
    buf = filt(rng.uniform(-1, 1, p), 'low', min(SR / 2.2, 1500 + 9000 * bright))
    y = np.zeros(n); damp = 0.996 if f < 400 else 0.993
    b = list(buf)
    for i in range(n):
        v = b[i % p]
        nxt = b[(i + 1) % p]
        y[i] = v
        b[i % p] = damp * 0.5 * (v + nxt)
    y = filt(y, 'high', 60)
    return y * env(n, 0.001, 0.25) * vel / (np.max(np.abs(y)) + 1e-9)

def saw_add(f, t, maxh=6000, det=1.0):
    y = np.zeros_like(t); k = 1
    while f * k < maxh and k < 60:
        y += np.sin(2 * np.pi * f * k * t * det) / k; k += 1
    return y

def pad(freqs, dur, attack=1.2, release=1.6, cutoff=1600, voices=4, vib=0.0018, vol=1.0):
    n = int(dur * SR); t = T(n)
    y = np.zeros(n)
    for f in freqs:
        for v in range(voices):
            det = 2 ** ((v - (voices - 1) / 2) * 6 / 1200)
            ph = vib * np.sin(2 * np.pi * (4.6 + 0.4 * v) * t + v)
            y += saw_add(f * det, t * (1 + ph) + rng.uniform(0, 1), maxh=min(6000, cutoff * 3))
    y = filt(y, 'low', cutoff, 2)
    e = np.ones(n)
    na = min(int(attack * SR), n // 2); nr = min(int(release * SR), n - na)
    e[:na] = np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    e[-nr:] *= np.cos(np.linspace(0, np.pi / 2, nr)) ** 2
    y = y * e
    return vol * y / (np.sqrt(np.mean(y ** 2)) + 1e-9) * 0.1

def bell(f, dur=3.0, vel=1.0):
    n = int(dur * SR); t = T(n)
    y = np.zeros(n)
    for r, a, d in [(1, 1, 2.2), (2.76, 0.45, 1.2), (5.4, 0.25, 0.6), (8.93, 0.12, 0.3), (0.5, 0.2, 2.5)]:
        y += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t / d)
    return y * env(n, 0.002, 0.4) * vel

def tone_sweep(f0, f1, dur, shape=1.0, vib=0.0):
    n = int(dur * SR); t = T(n)
    f = f0 + (f1 - f0) * (t / dur) ** shape
    f = f * (1 + vib * np.sin(2 * np.pi * 7 * t))
    return np.sin(2 * np.pi * np.cumsum(f) / SR)

def noise(n): return rng.standard_normal(n)

def pink(n):
    w = rng.standard_normal(n); X = np.fft.rfft(w)
    fr_ = np.fft.rfftfreq(n, 1 / SR); fr_[0] = 1
    y = np.fft.irfft(X / np.sqrt(fr_), n)
    return y / np.std(y)

def frame_curve(arr):
    """per-frame values -> per-sample curve (smooth)."""
    x = np.array(arr, float); tf = (np.arange(len(x))) / FPS
    y = np.interp(T(N), tf, x)
    return filt(y, 'low', 30, 1)

# ------------------------------------------------------------------ MUSIC
mus = Bus()
# Act 1 (tension): lonely A minor, low drone, sparse celesta
mus.add(pad([hz('A1'), hz('A2')], 9.6, attack=2.5, release=2.0, cutoff=500, vol=1.2), 0.0, 0.9)
mus.add(pad([hz('A3'), hz('C4'), hz('E4')], 4.4, attack=2.0, release=1.5, cutoff=1300, vol=0.7), 0.0, 0.55, -0.2)
mus.add(pad([hz('D3'), hz('F3'), hz('A3'), hz('E4')], 3.8, attack=1.2, release=1.4, cutoff=1500, vol=0.8), 3.9, 0.6, 0.2)
for t, nn, v in [(0.9, 'E5', 0.6), (1.75, 'C5', 0.5), (2.6, 'B4', 0.5), (3.45, 'A4', 0.55),
                 (4.6, 'D5', 0.5), (5.35, 'F5', 0.45), (6.1, 'E5', 0.45)]:
    mus.add(celesta(hz(nn), 2.6, v), t, 0.55, 0.15)
# glow dies: dissonant E/F whisper, then a falling sigh motif
mus.add(pad([hz('E2'), hz('F3'), hz('B3')], 2.2, attack=0.6, release=1.2, cutoff=900, vol=0.6), 7.4, 0.5)
for t, nn, v in [(8.25, 'E5', 0.42), (8.62, 'D5', 0.4), (9.0, 'C5', 0.38), (9.5, 'B4', 0.42)]:
    mus.add(celesta(hz(nn), 2.4, v), t, 0.55, -0.1)
# Act 2 (hope): warm light in the fog
mus.add(pad([hz('F2'), hz('C3')], 5.2, attack=1.5, release=1.2, cutoff=600, vol=1.0), 9.4, 0.7)
mus.add(pad([hz('F3'), hz('A3'), hz('C4'), hz('E4')], 5.2, attack=2.2, release=1.0, cutoff=1900, vol=0.9), 9.4, 0.6)
for i, nn in enumerate(['C6', 'E6', 'G6', 'A6']):
    mus.add(celesta(hz(nn), 2.2, 0.28 + 0.05 * i), 9.9 + 0.45 * i, 0.45, 0.4 - 0.25 * i)
for i, nn in enumerate(['F3', 'A3', 'C4', 'E4', 'F4', 'A4', 'C5', 'E5']):
    mus.add(pluck(hz(nn), 2.5, 0.5, 0.35 + 0.05 * i), 11.2 + 0.1 * i, 0.32, -0.3 + 0.08 * i)
# Act 3 (curiosity): playful pizzicato as Bloom lands, held breath before the touch
for t, nn, v in [(12.85, 'G4', 0.7), (13.25, 'C5', 0.6), (13.5, 'A4', 0.6), (13.85, 'D5', 0.5)]:
    mus.add(pluck(hz(nn), 1.2, 0.35, v), t, 0.3, 0.1)
mus.add(pad([hz('G2'), hz('D3'), hz('G3'), hz('C4'), hz('D4')], 2.6, attack=1.0, release=0.5, cutoff=1500, vol=0.7), 12.5, 0.5)
mus.add(pad([hz('G5')], 1.3, attack=0.8, release=0.3, cutoff=3000, voices=2, vol=0.4), 13.4, 0.25, 0.3)
# Act 4 (warmth): C major bloom at the ignition, harp, melody, vi-IV-I
IGN = fr(350)
mus.add(pad([hz('C2'), hz('C3'), hz('G3')], DUR - IGN, attack=0.9, release=2.5, cutoff=700, vol=1.2), IGN, 0.8)
mus.add(pad([hz('C4'), hz('E4'), hz('G4'), hz('D5')], 2.3, attack=0.5, release=1.0, cutoff=2600, vol=1.0), IGN, 0.65)
mus.add(pad([hz('A3'), hz('C4'), hz('E4'), hz('A4')], 1.9, attack=0.6, release=0.9, cutoff=2400, vol=0.9), IGN + 1.6, 0.6)
mus.add(pad([hz('F3'), hz('A3'), hz('C4'), hz('F4')], 1.6, attack=0.6, release=0.9, cutoff=2400, vol=0.9), IGN + 2.8, 0.6)
mus.add(pad([hz('C4'), hz('E4'), hz('G4'), hz('D5')], DUR - (IGN + 3.9), attack=0.8, release=2.0, cutoff=2400, vol=1.0), IGN + 3.9, 0.65)
for i, nn in enumerate(['C4', 'E4', 'G4', 'C5', 'E5', 'G5', 'C6']):
    mus.add(pluck(hz(nn), 3.0, 0.55, 0.6), IGN + 0.05 + 0.085 * i, 0.4, -0.4 + 0.13 * i)
mel = [(0.75, 'G5', 0.55), (1.15, 'A5', 0.5), (1.45, 'C6', 0.65), (2.2, 'E5', 0.5), (2.6, 'D5', 0.45), (2.95, 'C5', 0.5),
       (3.5, 'A4', 0.45), (3.9, 'C5', 0.5), (4.6, 'G5', 0.55), (4.95, 'E5', 0.5), (5.15, 'D5', 0.45), (5.4, 'C5', 0.65)]
for t, nn, v in mel:
    mus.add(celesta(hz(nn), 3.0, v), IGN + t * 0.78, 0.55, 0.1)
    mus.add(pluck(hz(nn) / 2, 2.0, 0.3, v * 0.5), IGN + t * 0.78, 0.12, -0.2)
for i, nn in enumerate(['C5', 'G5', 'E6']):
    mus.add(celesta(hz(nn), 3.4, 0.35), IGN + 3.95 + 0.12 * i, 0.4, 0.2 * i)

# ------------------------------------------------------------------ AMBIENCE
amb = Bus()
w = pink(N)
wl, wr = filt(w, 'band', [180, 900]), filt(np.roll(w, 7919), 'band', [200, 1000])
wenv = 0.25 + 0.12 * np.sin(2 * np.pi * T(N) / 7.3) ** 2
gust = np.exp(-((T(N) - 5.0) / 0.9) ** 2) * 1.3
cold = np.clip(1.0 - (T(N) - 14.5) / 3.0, 0.35, 1.0)
amb.x[0] += wl * (wenv + gust) * cold * 0.05
amb.x[1] += wr * (wenv + gust * 0.8) * cold * 0.05
gw = filt(pink(N), 'band', [600, 2400]) * gust * 0.03
amb.x[0] += gw; amb.x[1] += np.roll(gw, 300)
def cricket(f0, rate, n):
    t = T(n); car = np.sin(2 * np.pi * f0 * t)
    pulse = (np.sin(2 * np.pi * 32 * t) > 0.2).astype(float)
    chirp_ = ((t * rate) % 1.0) < 0.12
    e = filt(pulse * chirp_, 'low', 400, 1)
    return car * e
for k, (f0, rate, pan, g) in enumerate([(4300, 1.6, -0.7, 0.012), (4700, 1.25, 0.6, 0.009), (3900, 2.1, 0.2, 0.007), (5100, 0.9, -0.2, 0.006)]):
    c = cricket(f0, rate, N) * np.interp(T(N), [0, 14, 17, 20], [1, 1, 1.5, 1.3])
    amb.add(np.roll(c, k * 9000), 0, g, pan)

# ------------------------------------------------------------------ SOUND EFFECTS (on picture)
fx = Bus()
pg = np.array(data['pip_glow'])
glowc = frame_curve(pg)
hum_t = T(N)
hum = (np.sin(2 * np.pi * 196 * hum_t) + 0.5 * np.sin(2 * np.pi * 294 * hum_t + 1) + 0.25 * np.sin(2 * np.pi * 588 * hum_t))
camB_mask = np.interp(hum_t, [fr(97) - 0.1, fr(97), fr(216), fr(216) + 0.1, fr(289), fr(290), fr(480)], [0.3, 1, 1, 0.4, 0.4, 0.8, 0.6])
fx.add(hum * np.clip(glowc, 0, 3) / 3 * camB_mask, 0, 0.09, 0.0)
# effort push + sputters
fx.add(tone_sweep(140, 320, 0.35, 0.7) * env(int(0.35 * SR), 0.05, 0.12) * 0.5 + filt(noise(int(0.35 * SR)), 'band', [300, 1500]) * env(int(0.35 * SR), 0.1, 0.1) * 0.15, fr(172), 0.35)
for f_ in (181, 184, 186, 189, 192):
    n = int(0.09 * SR); t = T(n)
    s = filt(noise(n), 'band', [1800, 7000]) * np.exp(-t / 0.018) + 0.6 * np.sin(2 * np.pi * (900 - 4000 * t) * t) * np.exp(-t / 0.03)
    fx.add(s * env(n, 0.001, 0.02), fr(f_), 0.22 * (1.0 if f_ < 190 else 0.6), 0.05)
# little creature voices (tiny synthesized coos)
def coo(f0, f1, dur, vib=0.02, breath=0.25):
    n = int(dur * SR); t = T(n)
    v = tone_sweep(f0, f1, dur, 1.2, vib)
    v = 0.7 * v + 0.3 * np.sign(v) * np.abs(v) ** 0.5
    v = filt(v, 'band', [250, 2600])
    b = filt(noise(n), 'band', [800, 3000]) * breath
    e = np.sin(np.linspace(0, np.pi, n)) ** 1.5
    return (v + b) * e
fx.add(coo(520, 360, 0.75, 0.03, 0.35), fr(198), 0.18, 0.0)        # sad sigh
fx.add(coo(430, 640, 0.22, 0.0, 0.2), fr(236), 0.16, -0.1)          # gasp "oh!"
fx.add(coo(600, 720, 0.18, 0.0, 0.15), fr(296), 0.12, 0.0)          # curious "hm?"
fx.add(coo(700, 980, 0.16, 0.0, 0.1), fr(355), 0.15, 0.0)           # surprise at ignition
for k, t0 in enumerate([fr(384), fr(386.5), fr(389)]):              # Bloom giggle
    fx.add(coo(900 + 60 * k, 1150 + 60 * k, 0.09, 0.0, 0.1), t0, 0.08, -0.35)
fx.add(coo(620, 1050, 0.25, 0.0, 0.1), fr(380), 0.14, 0.05)         # Pip "wheee"
# wings: Bloom approach (loudness from distance to camera, pan from screen position)
bd = np.array(data['bloom_dist']); bp = np.array(data['bloom_pan']); fl = np.array(data['bloom_flap'])
dist = frame_curve(bd); pan = frame_curve(bp); flap = frame_curve(fl)
n = N; t = T(n)
strokes = (0.5 + 0.5 * np.sin(2 * np.pi * 12 * t)) ** 3
wn = filt(noise(n), 'band', [150, 1800]) * strokes + 0.3 * np.sin(2 * np.pi * 85 * t) * strokes
loud = np.clip(0.25 / np.maximum(dist, 0.08), 0, 3.0) * flap
th = (np.clip(pan, -1, 1) + 1) * np.pi / 4
fx.x[0] += wn * loud * np.cos(th) * 0.05
fx.x[1] += wn * loud * np.sin(th) * 0.05
pf = frame_curve(np.array(data['pip_flap']))
fx.x += (filt(noise(N), 'band', [200, 2200]) * strokes * pf * 0.03)[None, :]
# contacts: landings and hops
def tap(g=1.0, f0=130):
    n = int(0.12 * SR); t = T(n)
    s = np.sin(2 * np.pi * f0 * t * (1 - 0.3 * t / 0.12)) * np.exp(-t / 0.03) + filt(noise(n), 'band', [400, 2500]) * np.exp(-t / 0.008) * 0.4
    return s * env(n, 0.001, 0.03) * g
fx.add(tap(1.0, 150), fr(308.5), 0.25, -0.25)
fx.add(tap(0.6, 170), fr(318), 0.15, 0.05); fx.add(tap(0.9, 160), fr(324), 0.22, 0.05)
fx.add(tap(0.6, 170), fr(380), 0.15, 0.05); fx.add(tap(1.0, 150), fr(395), 0.25, 0.05)
fx.add(tap(0.5, 190), fr(384), 0.1, -0.25); fx.add(tap(0.8, 180), fr(394), 0.16, -0.25)
def boing(dur=0.25, f0=300, f1=700):
    return tone_sweep(f0, f1, dur, 0.5) * np.exp(-T(int(dur * SR)) / 0.08) * env(int(dur * SR), 0.003, 0.05)
fx.add(boing(), fr(379), 0.07, 0.05); fx.add(boing(0.2, 380, 820), fr(383.5), 0.05, -0.25)
# the touch: crystal chime, spark crackle, warm ignition swell
fx.add(bell(hz('G6'), 3.0, 1.0), fr(347), 0.12, 0.0)
fx.add(bell(hz('D7'), 2.5, 0.6), fr(349), 0.06, 0.15)
for k in range(60):
    t0 = fr(350) + rng.exponential(0.25)
    n = int(0.03 * SR); s = filt(noise(n), 'high', 3500) * np.exp(-T(n) / 0.004)
    fx.add(s, t0, 0.05 * math.exp(-(t0 - fr(350)) / 0.5), rng.uniform(-0.5, 0.5))
n = int(1.6 * SR); t = T(n)
sw = filt(noise(n), 'band', [200, 3000]) * (t / 1.6) ** 0.6 * np.exp(-np.maximum(t - 0.7, 0) / 0.35)
sw += 0.6 * tone_sweep(130, 262, 1.6, 0.5) * np.sin(np.linspace(0, np.pi, n)) ** 2
fx.add(sw * env(n, 0.05, 0.3), fr(348), 0.12)
# fireflies: tiny glassy pings as they rise
for k in range(46):
    t0 = rng.uniform(fr(368), 19.4)
    f0 = rng.choice([hz('C7'), hz('E7'), hz('G7'), hz('D7'), hz('A6')])
    n = int(0.5 * SR); tt = T(n)
    s = np.sin(2 * np.pi * f0 * tt) * np.exp(-tt / 0.09) + 0.3 * np.sin(2 * np.pi * f0 * 2.01 * tt) * np.exp(-tt / 0.05)
    fx.add(s * env(n, 0.002, 0.1), t0, 0.018, rng.uniform(-0.8, 0.8))

# ------------------------------------------------------------------ reverb + master
def reverb_ir(seconds=2.4, damp=0.6):
    n = int(seconds * SR); t = T(n)
    ir = np.zeros((2, n))
    for c in range(2):
        x = rng.standard_normal(n) * np.exp(-t / (seconds / 6.9 * 2.0))
        lo = filt(x, 'low', 9000 * (1 - damp) + 1500)
        k = np.exp(-t / 0.8)
        ir[c] = k * x + (1 - k) * lo
        ir[c, :int(0.012 * SR)] = 0
    return ir / np.sqrt(np.sum(ir ** 2, axis=1, keepdims=True))

IR = reverb_ir()
def verb(bus, wet):
    out = np.zeros_like(bus.x)
    for c in range(2):
        out[c] = signal.fftconvolve(bus.x[c], IR[c], mode='full')[:N]
    return bus.x * (1 - wet * 0.35) + out * wet

mus_, amb_, fx_ = verb(mus, 0.55) * db(-8), verb(amb, 0.25) * db(10), verb(fx, 0.3) * db(-1)
import os
if os.environ.get('STEMS'):
    for nm, b in (('mus', mus_), ('amb', amb_), ('fx', fx_)):
        r = [20 * np.log10(np.sqrt(np.mean(b[:, int(i * SR):int((i + 1) * SR)] ** 2)) + 1e-9) for i in range(20)]
        print(nm, ' '.join('%4.0f' % x for x in r))
mix = mus_ + amb_ + fx_
mix = filt(mix, 'high', 28, 2)
# gentle bus compression (RMS follower) and soft limiting, no hard clipping
lvl = np.sqrt(filt(np.mean(mix ** 2, axis=0), 'low', 4, 1).clip(1e-12))
thr = db(-20); gr = np.where(lvl > thr, (thr / lvl) ** 0.25, 1.0)
mix = mix * gr
peak = np.max(np.abs(mix)); mix = mix / peak * db(-1.5)
mix = np.tanh(mix * 1.1) / np.tanh(1.1) * db(-1.0)
fade = np.ones(N); fi, fo = int(0.6 * SR), int(1.4 * SR)
fade[:fi] = np.sin(np.linspace(0, np.pi / 2, fi)) ** 2
fade[-fo:] = np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
mix *= fade
print('peak', np.max(np.abs(mix)), 'rms dB', 20 * np.log10(np.sqrt(np.mean(mix ** 2))))
d = np.abs(np.diff(mix, axis=1)).max()
print('max sample step', d)
pcm = (mix.T * 32767 * 0.999).astype(np.int16)
import wave
with wave.open(OUT, 'wb') as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes(pcm.tobytes())
print('wrote', OUT)
