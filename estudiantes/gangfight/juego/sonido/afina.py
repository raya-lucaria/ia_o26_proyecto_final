"""Comprueba la afinación: compara cada instrumento/NOTA-nombre-1.wav con su nota MIDI (sonido instrumento --wav --out CARPETA)."""
import sys, struct, re
import numpy as np
def read(path):
    data = open(path, 'rb').read(); pos = 12
    while pos < len(data):
        tag, size = data[pos:pos+4], struct.unpack('<I', data[pos+4:pos+8])[0]; body = data[pos+8:pos+8+size]
        if tag == b'fmt ': fmt = struct.unpack('<HHIIHH', body[:16])
        elif tag == b'data':
            x = np.frombuffer(body, '<f4' if fmt[0] == 3 else '<i2').astype(float)
            return (x if fmt[0] == 3 else x / 32768).reshape(-1, fmt[1]).mean(1), fmt[2]
        pos += 8 + size + (size & 1)
out = {}
for f in sys.argv[1:]:
    note, name = re.match(r'(\d+)-(.*)-\d+\.wav', f.split('/')[-1]).groups(); note = int(note)
    x, rate = read(f); hz = 440 * 2 ** ((note - 69) / 12)
    seg = x[int(.15 * rate):int(.75 * rate)]
    if len(seg) < rate * .2: seg = x[int(.03 * rate):]
    n = 1 << 19; spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n)); fr = np.fft.rfftfreq(n, 1 / rate)
    # Picos cerca de los primeros armónicos, ponderados.
    cents, weight = 0, 0
    for k in (1, 2, 3):
        m = (fr > hz * k * .955) & (fr < hz * k * 1.047)
        i = np.argmax(spec[m]); p = fr[m][i]; e = spec[m][i]
        cents += 1200 * np.log2(p / (hz * k)) * e; weight += e
        if name in ('marimba',): break
    out.setdefault(name, []).append('%d:%+.0f' % (note, cents / weight))
    out[name + ' '] = ['pico %.2f' % np.abs(x).max()]
for k in sorted(out): print('%-14s' % k, ' '.join(out[k]))
