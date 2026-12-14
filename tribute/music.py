"""Synthesized placeholder score: piano -> strings -> orchestral swell, 60 s, cut to the video's sections.
Writes music_generated.wav. Replaced automatically by music.mp3 if that file exists (see render.py)."""
import os, wave
import numpy as np

SR, DUR = 44100, 60
N = SR * DUR
HERE = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def add(sig, start, pan=0.0, gain=1.0):
    i = int(start * SR)
    if i >= N:
        return
    j = min(N, i + len(sig))
    s = sig[: j - i] * gain
    L[i:j] += s * np.sqrt(0.5 * (1 - pan))
    R[i:j] += s * np.sqrt(0.5 * (1 + pan))


def piano(m, vel=0.5, dur=4.0):
    f = mtof(m)
    t = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(t)
    for k in range(1, 11):
        fk = f * k * np.sqrt(1 + 0.0004 * k * k)
        if fk > 15000:
            break
        amp = (1 / k ** 1.4) * (0.35 + vel) ** (0.6 * (k - 1))
        dec = 0.6 * np.exp(-t * (1.2 + 0.5 * k)) + 0.4 * np.exp(-t * (0.25 + 0.12 * k))
        s += amp * np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28)) * dec
    env = np.minimum(1, t / 0.004) * np.clip((dur - t) / 0.4, 0, 1)
    return s * env * vel * 0.22


def strings(m, dur, att=0.9, rel=1.4, bright=0.45):
    f = mtof(m)
    n = int((dur + rel) * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for c in (-8, 0, 7):
        fd = f * 2 ** (c / 1200)
        ph0 = rng.uniform(0, 6.28)
        vib = (0.004 * fd / 5.3) * np.cos(2 * np.pi * 5.3 * t + ph0)
        kmax = int(min(14, 7000 / fd))
        for k in range(1, kmax + 1):
            amp = (1 / k) * np.exp(-k * (1 - bright) * 0.45)
            s += amp * np.sin(2 * np.pi * k * (fd * t - vib) + ph0 * k)
    env = (1 - np.exp(-t / (att / 3))) * np.where(t < dur, 1.0, np.exp(-(t - dur) / (rel / 3)))
    return s * env * 0.03


TONES = {"D": (2, 6, 9), "G": (7, 11, 2), "A": (9, 1, 4), "Bm": (11, 2, 6), "Em": (4, 7, 11)}
BASS = {"D": 38, "G": 43, "A": 45, "Bm": 47, "Em": 40}
# (start, end, chord, melody notes) - chord changes land exactly on the video's cuts
SEGS = [
    (0, 4, "D", []), (4, 8, "G", []),
    (8, 11.333, "D", [78, 76]), (11.333, 14.667, "A", [76, 73]), (14.667, 18, "Bm", [74, 78]),
    (18, 21, "G", [79, 78]), (21, 24, "D", [78, 74]), (24, 27, "Em", [76, 79]), (27, 30, "A", [76, 73]),
    (30, 32.6, "Bm", [78, 81]), (32.6, 35.2, "G", [83, 79]), (35.2, 37.8, "D", [81, 78]),
    (37.8, 40.4, "Em", [79, 83]), (40.4, 43, "A", [81, 85]),
    (43, 45.5, "D", [86, 81]), (45.5, 48, "G", [83, 86]), (48, 50.5, "Bm", [86, 83]), (50.5, 53, "A", [85, 88]),
    (53, 60, "D", [86]),
]


def chord_notes(name, lo, hi):
    return [m for m in range(lo, hi) if m % 12 in TONES[name]]


def string_gain(t):
    return float(np.interp(t, [18, 22, 30, 42.9, 43, 53, 60], [0.0, 0.35, 0.45, 0.95, 1.1, 0.95, 0.8]))


for s, e, ch, mel in SEGS:
    dur = e - s
    # piano arpeggio, density and velocity rise through the film
    spacing = float(np.interp(s, [0, 8, 30, 43, 53], [0.55, 0.42, 0.34, 0.31, 0.5]))
    vel = float(np.interp(s, [0, 8, 30, 43, 53], [0.32, 0.4, 0.5, 0.58, 0.45]))
    if s >= 53:  # final: slow rising broken chord
        for i, m in enumerate([50, 57, 62, 66, 69, 74, 78, 81]):
            add(piano(m, 0.42 - i * 0.02, 6.5 - i * 0.4), s + i * 0.38, pan=-0.3 + i * 0.08)
        add(piano(86, 0.45, 5), s + 3.4, pan=0.2)
    else:
        tones = chord_notes(ch, 50, 77)[:5]
        pat = tones + tones[-2:0:-1]
        n = max(1, round(dur / spacing))
        for i in range(n):
            m = pat[i % len(pat)]
            add(piano(m, vel * (1.08 if i % 4 == 0 else 0.92), 3.0), s + i * dur / n, pan=(m - 62) / 30)
        add(piano(BASS[ch] + 12, vel * 0.9, dur + 1.2), s, pan=-0.2)
        if s >= 43:
            add(piano(BASS[ch], vel * 0.8, dur + 1.2), s, pan=-0.2)
    # melody on piano from 8 s
    for k, m in enumerate(mel):
        add(piano(m, vel + 0.12, 3.5), s + k * dur / 2, pan=0.15)
    # strings from 18 s
    g = string_gain(s)
    if g > 0:
        for m in chord_notes(ch, 55, 70):
            add(strings(m, dur, bright=0.3 + 0.35 * g), s, pan=rng.uniform(-0.6, 0.6), gain=g)
        if s >= 30:
            add(strings(BASS[ch], dur, bright=0.4), s, pan=-0.4, gain=g * 1.3)  # cellos
            for k, m in enumerate(mel):  # violins double the melody an octave down
                add(strings(m - 12, dur / max(1, len(mel)), att=0.5, bright=0.5), s + k * dur / max(1, len(mel)), pan=0.3, gain=g * 1.1)

# timpani roll + cymbal swell into the reveal at 43 s, then the hit
t = np.arange(int(1.6 * SR)) / SR
roll = np.sin(2 * np.pi * mtof(38) * t) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 9 * t))) * (t / 1.6) ** 2
add(roll * 0.35, 41.4)
hit_t = np.arange(int(3 * SR)) / SR
add(np.sin(2 * np.pi * mtof(38) * hit_t) * np.exp(-hit_t * 2.2) * 0.5, 43)
noise = rng.standard_normal(int(4.6 * SR))
noise = np.diff(noise, prepend=0) * 0.5  # crude high-pass = shimmer
nt = np.arange(len(noise)) / SR
cym = noise * np.where(nt < 1.6, (nt / 1.6) ** 3, np.exp(-(nt - 1.6) * 1.1)) * 0.05
add(cym, 41.4, pan=0.2)

# reverb: FFT convolution with decaying noise, separate per channel
def reverb(x, seed):
    r = np.random.default_rng(seed)
    n = int(2.6 * SR)
    ir = r.standard_normal(n) * np.exp(-np.arange(n) / SR / 0.5)
    ir = np.convolve(ir, np.ones(6) / 6, mode="same")
    ir /= np.sqrt((ir ** 2).sum())
    size = 1 << int(np.ceil(np.log2(len(x) + n)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[: len(x)]
    return y


L, R = L + 0.45 * reverb(L, 1), R + 0.45 * reverb(R, 2)
mix = np.stack([L, R], 1)
mix /= np.abs(mix).max()
mix = np.tanh(mix * 1.4) / np.tanh(1.4)
tt = np.arange(N) / SR
mix *= (np.minimum(1, tt / 0.5) * np.clip((60 - tt) / 2.5, 0, 1))[:, None]
mix *= 0.89 / np.abs(mix).max()
pcm = (mix * 32767).astype("<i2")
with wave.open(os.path.join(HERE, "music_generated.wav"), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("wrote music_generated.wav")
