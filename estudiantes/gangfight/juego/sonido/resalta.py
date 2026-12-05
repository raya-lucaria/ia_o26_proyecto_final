"""Cuánto sobresalen los golpes en una grabación del juego (--gf-reel). Uso: resalta.py sonido.wav ...

Busca ataques: momentos en que la sonoridad de 30 ms sube de golpe sobre lo que había en los 0.4 s anteriores. También dice
qué parte de ese ataque está en la banda que reproducen las bocinas de una laptop (300 Hz a 6 kHz).
"""
import sys, struct
import numpy as np
def read(path):
    data = open(path, 'rb').read(); pos = 12
    while pos < len(data):
        tag, size = data[pos:pos+4], struct.unpack('<I', data[pos+4:pos+8])[0]; body = data[pos+8:pos+8+size]
        if tag == b'fmt ': fmt = struct.unpack('<HHIIHH', body[:16])
        elif tag == b'data':
            x = np.frombuffer(body, '<f4' if fmt[0] == 3 else '<i2').astype(np.float64)
            return (x if fmt[0] == 3 else x / 32768).reshape(-1, fmt[1]), fmt[2]
        pos += 8 + size + (size & 1)
def band(x, rate, lo, hi):
    n = len(x); f = np.fft.rfftfreq(n, 1 / rate); s = np.fft.rfft(x, axis=0)
    g = 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 8) / np.sqrt(1 + (f / hi) ** 8)
    return np.fft.irfft(s * g[:, None], n, axis=0)
def env(x, rate):
    hop, win = rate // 100, int(rate * .03)
    p = np.cumsum(np.concatenate([[0], (x ** 2).sum(1)]))
    i = np.arange(0, len(x) - win, hop)
    return 10 * np.log10((p[i + win] - p[i]) / win + 1e-10)
print('%-34s %8s %12s %12s %16s' % ('grabación', 'ataques', 'mediana', 'los 10 más', 'en laptop (med.)'))
for f in sys.argv[1:]:
    x, rate = read(f)
    e, small = env(band(x, rate, 60, 14000), rate), env(band(x, rate, 300, 6000), rate)
    found, last = [], -99
    for t in range(45, len(e) - 6):
        before = np.median(e[t-42:t-3])
        if e[t] - before > 5 and e[t] == e[t:t+6].max() and e[t] >= e[t-1] and t - last > 9:
            found.append((e[t] - before, small[t:t+3].max() - np.median(small[t-42:t-3]))); last = t
    a = np.array(found) if found else np.zeros((1, 2)); top = np.sort(a[:, 0])[-10:]
    print('%-34s %8d %9.1f dB %9.1f dB %13.1f dB' % ('/'.join(f.split('/')[-2:]), len(found), np.median(a[:, 0]), top.mean(), np.median(a[:, 1])))
