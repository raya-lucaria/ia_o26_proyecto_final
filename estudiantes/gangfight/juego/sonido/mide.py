"""Balance por bandas, duración y pico de cada sonido. Uso: mide.py archivo.wav ..."""
import sys, struct
import numpy as np
sys.argv, args = sys.argv[:1], sys.argv[1:]
def read(path):
    data = open(path, 'rb').read(); pos = 12
    while pos < len(data):
        tag, size = data[pos:pos+4], struct.unpack('<I', data[pos+4:pos+8])[0]; body = data[pos+8:pos+8+size]
        if tag == b'fmt ': fmt = struct.unpack('<HHIIHH', body[:16])
        elif tag == b'data':
            x = np.frombuffer(body, '<f4' if fmt[0] == 3 else '<i2').astype(float)
            return (x if fmt[0] == 3 else x / 32768).reshape(-1, fmt[1]), fmt[2]
        pos += 8 + size + (size & 1)
bands = [63, 125, 250, 500, 1000, 2000, 4000, 8000]
print('%-26s' % 'dB por banda (120 ms)', ' '.join('%5s' % (b if b < 1000 else f'{b//1000}k') for b in bands), '  pico  cresta  -20dB a los  centro')
for f in args:
    x, rate = read(f); m = x.mean(1)
    seg = m[:int(.12 * rate)]; seg = np.pad(seg, (0, 16384 - len(seg)))
    p = np.abs(np.fft.rfft(seg)) ** 2; hz = np.fft.rfftfreq(16384, 1 / rate)
    e = np.array([p[(hz >= b / 1.414) & (hz < b * 1.414)].sum() for b in bands])
    d = 10 * np.log10(e / e.max() + 1e-9)
    win = int(.005 * rate); env = np.sqrt(np.convolve(m ** 2, np.ones(win) / win, 'same'))
    top = env.max(); idx = np.where(env > top * .1)[0]
    crest = 20 * np.log10(np.abs(m).max() / np.sqrt((m[:int(.1*rate)] ** 2).mean()))
    print('%-26s' % f.split('/')[-1][:-4], ' '.join('%5.0f' % v for v in d), '%6.1f %6.1f %8.0f ms %8.0f Hz' % (20*np.log10(np.abs(x).max()), crest, idx[-1] / rate * 1000, (p*hz).sum()/p.sum()))
