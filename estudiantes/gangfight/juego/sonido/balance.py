"""Balance por octavas de piezas largas, ancho estéreo y dinámica. Uso: balance.py archivo.wav ..."""
import sys, struct
import numpy as np
def read(path):
    data = open(path, 'rb').read(); pos = 12
    while pos < len(data):
        tag, size = data[pos:pos+4], struct.unpack('<I', data[pos+4:pos+8])[0]; body = data[pos+8:pos+8+size]
        if tag == b'fmt ': fmt = struct.unpack('<HHIIHH', body[:16])
        elif tag == b'data':
            x = np.frombuffer(body, '<f4' if fmt[0] == 3 else '<i2').astype(np.float32)
            return (x if fmt[0] == 3 else x / 32768).reshape(-1, fmt[1]), fmt[2]
        pos += 8 + size + (size & 1)
bands = [63, 125, 250, 500, 1000, 2000, 4000, 8000]
print('%-22s' % 'dB por octava', ' '.join('%5s' % (b if b < 1000 else f'{b//1000}k') for b in bands), '  ancho(lado/centro)  correlación')
for f in sys.argv[1:]:
    x, rate = read(f)
    if x.shape[1] == 1: x = np.repeat(x, 2, 1)
    n = 8192; spec = np.zeros(n // 2 + 1); win = np.hanning(n)
    for i in range(0, len(x) - n, n):
        for c in range(2): spec += np.abs(np.fft.rfft(x[i:i+n, c] * win)) ** 2
    hz = np.fft.rfftfreq(n, 1 / rate)
    e = np.array([spec[(hz >= b / 1.414) & (hz < b * 1.414)].sum() for b in bands]); d = 10 * np.log10(e / e.max())
    mid, side = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
    print('%-22s' % f.split('/')[-1][:-4], ' '.join('%5.0f' % v for v in d), '%12.1f dB %14.2f' % (10 * np.log10((side ** 2).mean() / (mid ** 2).mean() + 1e-9), np.corrcoef(x[:, 0], x[:, 1])[0, 1]))
