"""Dibuja onda y espectrograma de varios WAV para revisarlos a ojo.

Uso: ver.py SALIDA.png archivo.wav [archivo.wav ...] [--seg 0.6] [--cols 4] [--alto 190]
"""
import sys, struct
import numpy as np
from PIL import Image, ImageDraw


def read(path):
    data = open(path, 'rb').read()
    pos, fmt = 12, None
    while pos < len(data):
        tag, size = data[pos:pos + 4], struct.unpack('<I', data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if tag == b'fmt ':
            fmt = struct.unpack('<HHIIHH', body[:16])
        elif tag == b'data':
            kind, ch, rate, _, _, bits = fmt
            x = np.frombuffer(body, '<f4' if kind == 3 else '<i2').astype(np.float64)
            if kind != 3:
                x = x / 32768
            return x.reshape(-1, ch), rate
        pos += 8 + size + (size & 1)


# Negro, morado, naranja, amarillo.
STOPS = np.array([[0, 0, 4], [40, 11, 84], [101, 21, 110], [159, 42, 99], [212, 72, 66], [245, 125, 21], [250, 193, 39], [252, 255, 164]], float)


def color(v):
    x = np.clip(v, 0, 1) * (len(STOPS) - 1)
    i = np.minimum(x.astype(int), len(STOPS) - 2)
    f = (x - i)[..., None]
    return (STOPS[i] * (1 - f) + STOPS[i + 1] * f).astype(np.uint8)


def picture(path, width, height, seconds):
    x, rate = read(path)
    mono = x.mean(axis=1)
    total = int((seconds or len(mono) / rate) * rate)
    mono = np.pad(mono, (0, max(0, total - len(mono))))[:total]
    img = Image.new('RGB', (width, height), (18, 18, 24))
    draw = ImageDraw.Draw(img)
    wave_h = height // 4
    edges = np.linspace(0, total, width + 1).astype(int)
    for i in range(width):
        s = mono[edges[i]:max(edges[i] + 1, edges[i + 1])]
        draw.line([(i, wave_h / 2 - s.max() * wave_h / 2), (i, wave_h / 2 - s.min() * wave_h / 2)], fill=(120, 220, 200))
    size = 1024 if total < rate * 1.5 else 2048
    padded = np.pad(mono, (size // 2, size))
    win = np.hanning(size)
    cols = []
    for i in range(width):
        s = padded[int(i * total / width):][:size]
        cols.append(np.abs(np.fft.rfft(s * win)) / (size / 4))
    spec = 20 * np.log10(np.array(cols).T + 1e-7)
    h = height - wave_h - 14
    freqs = 40 * (20000 / 40) ** (np.arange(h)[::-1] / (h - 1))
    bins = np.clip(freqs * size / rate, 0, size // 2)
    lo = bins.astype(int)
    f = (bins - lo)[:, None]
    hi = np.minimum(lo + 1, size // 2)
    img.paste(Image.fromarray(color(((spec[lo] * (1 - f) + spec[hi] * f) + 84) / 78)), (0, wave_h))
    for hz in (100, 1000, 10000):
        y = wave_h + int((1 - np.log(hz / 40) / np.log(500)) * (h - 1))
        draw.line([(0, y), (5, y)], fill=(255, 255, 255))
        draw.text((7, y - 5), f'{hz // 1000}k' if hz >= 1000 else str(hz), fill=(255, 255, 255))
    peak = 20 * np.log10(np.abs(x).max() + 1e-9)
    name = path.split('/')[-1].replace('.wav', '')
    draw.text((3, height - 13), f'{name}  {len(x) / rate:.2f}s  {peak:.1f}dB', fill=(255, 220, 120))
    return img


def main():
    args, seconds, cols, height, files = sys.argv[2:], None, 4, 190, []
    while args:
        a = args.pop(0)
        if a == '--seg':
            seconds = float(args.pop(0))
        elif a == '--cols':
            cols = int(args.pop(0))
        elif a == '--alto':
            height = int(args.pop(0))
        else:
            files.append(a)
    width = 1600 // cols - 6
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new('RGB', (1600, rows * (height + 6)), (0, 0, 0))
    for i, f in enumerate(files):
        sheet.paste(picture(f, width, height, seconds), (i % cols * (width + 6), i // cols * (height + 6)))
    sheet.save(sys.argv[1])


main()
