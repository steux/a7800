#!/usr/bin/env python3
"""Generates the graphics of the Maria+ showcase demo (maria_plus_gfx.c).

All graphics are procedural (no external assets):
 - a 4KB 160A tileset (16 lines x 256 bytes) holding the color chart swatches,
   the stars and the 8x16 tiles of the clouds, mountains and ground layers,
 - the tile maps of these layers (each one horizontally periodic),
 - an 8x16 ball sprite.
"""
import math
import random
import sys

NB_SPRITES = 160

TILE_W = 8   # pixels (2 bytes in 160A)
TILE_H = 16

def encode_row(pixels):
    """4 pixels (values 0-3) per byte, leftmost pixel in bits 7-6 (160A)"""
    out = []
    for i in range(0, len(pixels), 4):
        p = pixels[i:i + 4]
        out.append((p[0] << 6) | (p[1] << 4) | (p[2] << 2) | p[3])
    return out

class Tileset:
    def __init__(self):
        self.rows = [[0] * 256 for _ in range(TILE_H)]
        self.next = 0
        self.index = {}

    def reserve(self, nbytes):
        off = self.next
        self.next += nbytes
        assert self.next <= 256, "tileset full"
        return off

    def put_raw(self, off, row, data):
        for i, b in enumerate(data):
            self.rows[row][off + i] = b

    def tile(self, pixels):
        """pixels: 16 rows of 8 values. Returns the byte offset of the (deduplicated) tile"""
        key = tuple(tuple(r) for r in pixels)
        if key not in self.index:
            off = self.reserve(2)
            for r in range(TILE_H):
                self.put_raw(off, r, encode_row(pixels[r]))
            self.index[key] = off
        return self.index[key]

def layer_tiles(ts, img, period_tiles):
    """img: list of rows (height multiple of 16) of width period_tiles*8 pixels.
    Returns one map row (list of tile offsets) per 16 lines zone"""
    maps = []
    for z in range(len(img) // TILE_H):
        row = []
        for t in range(period_tiles):
            pix = [img[z * TILE_H + y][t * TILE_W:(t + 1) * TILE_W] for y in range(TILE_H)]
            row.append(ts.tile(pix))
        maps.append(row)
    return maps

def clouds(width, height):
    img = [[0] * width for _ in range(height)]
    blobs = [(14, 20, 12, 7), (34, 16, 10, 6), (58, 30, 14, 7), (80, 12, 9, 5),
             (100, 34, 13, 6), (118, 22, 8, 5)]
    for (cx, cy, rx, ry) in blobs:
        for y in range(height):
            for x in range(width):
                dx = min(abs(x - cx), width - abs(x - cx)) / rx
                dy = (y - cy) / ry
                d = dx * dx + dy * dy
                if d < 1.0:
                    c = 3 if dy < -0.25 else (2 if d < 0.55 else 1)
                    img[y][x] = max(img[y][x], c)
    return img

def mountains(width, height):
    img = [[0] * width for _ in range(height)]
    for x in range(width):
        a = 2 * math.pi * x / width
        h = 46 + 14 * math.sin(a * 2 + 0.6) + 9 * math.sin(a * 3 + 1.9) + 4 * math.sin(a * 7)
        top = height - int(h)
        for y in range(max(top, 0), height):
            depth = y - top
            if depth < 4 and h > 62:
                c = 3          # snow
            elif (x * 7 + y * 3) % 11 == 0 or depth < 2:
                c = 2          # ridges
            else:
                c = 1
            img[y][x] = c
    return img

def ground(width, height):
    img = [[0] * width for _ in range(height)]
    for x in range(width):
        grass = 4 + int(2 * math.sin(2 * math.pi * x / 16))
        for y in range(height):
            if y < grass:
                c = 3 if (x + y) % 5 else 2
            elif y < grass + 2:
                c = 2
            else:
                c = 1 if ((x // 8) + ((y - 6) // 8)) % 2 else 2
            img[y][x] = c
    return img

def ball():
    rows = []
    for y in range(16):
        r = []
        for x in range(8):
            dx = (x - 3.5) / 4.0
            dy = (y - 7.5) / 8.0
            d = dx * dx + dy * dy
            if d > 1.0:
                c = 0
            else:
                hl = (dx + 0.35) ** 2 + (dy + 0.4) ** 2
                c = 3 if hl < 0.12 else (2 if d < 0.6 else 1)
            r.append(c)
        rows.append(r)
    return rows

def c_array(name, data, decl, per_line=16):
    out = '%s %s[%d] = {\n' % (decl, name, len(data))
    for i in range(0, len(data), per_line):
        out += '\t' + ', '.join('0x%02x' % b for b in data[i:i + per_line]) + ',\n'
    return out.rstrip(',\n') + '\n};\n'

def main(out):
    ts = Tileset()
    # Color chart: one 3 bytes swatch (colors 1, 2, 3) on 4 lines per plane
    chart = []
    for plane in range(4):
        off = ts.reserve(3)
        for r in range(4):
            ts.put_raw(off, plane * 4 + r, [0x55, 0xaa, 0xff])
        chart.append(off)
    ts.reserve(1)  # keep tiles 2 bytes aligned
    # Stars: 1 byte graphics, single pixel on a given line
    stars = []
    for (row, val) in [(2, 0x40), (6, 0x0c), (10, 0x30), (13, 0x03)]:
        off = ts.reserve(1)
        ts.put_raw(off, row, [val])
        stars.append(off)
    empty = ts.tile([[0] * 8 for _ in range(16)])

    cl = layer_tiles(ts, clouds(128, 48), 16)
    mo = layer_tiles(ts, mountains(128, 80), 16)
    gr = layer_tiles(ts, ground(64, 32), 8)
    print('tileset: %d of 256 bytes used' % ts.next, file=sys.stderr)

    s = '// Generated by gen_gfx.py - Maria+ showcase demo graphics\n\n'
    s += '#define CHART_P0 %d\n#define CHART_P1 %d\n#define CHART_P2 %d\n#define CHART_P3 %d\n' % tuple(chart)
    s += '#define STAR0 %d\n#define STAR1 %d\n#define STAR2 %d\n#define STAR3 %d\n' % tuple(stars)
    s += '#define CLOUDS_PERIOD %d\n#define MOUNTAINS_PERIOD %d\n#define GROUND_PERIOD %d\n\n' % (128, 128, 64)
    flat = []
    for r in range(TILE_H):
        flat += ts.rows[r]
    s += '// 160A tileset: 16 lines of 256 bytes (CHARBASE of all planes)\n'
    s += c_array('gfx', flat, 'reversed scattered(16,256) char')
    # maps: tile byte offsets, each row followed by its first 21 entries for wrapping
    def maps(name, rows):
        r = ''
        for i, row in enumerate(rows):
            r += c_array('%s%d' % (name, i), (row * 4)[:len(row) + 21], 'const char')
        return r
    s += '\n' + maps('clouds_map', cl) + maps('mountains_map', mo) + maps('ground_map', gr)
    b = []
    for row in ball():
        b += encode_row(row)
    s += '\n// 8x16 ball sprite (160A)\n' + c_array('ball', b, 'holeydma reversed scattered(16,2) char')

    # Initial positions and speeds of the sprites
    random.seed(7800)
    def dec_array(name, data, decl):
        r = '%s %s[%d] = {\n' % (decl, name, len(data))
        for i in range(0, len(data), 16):
            r += '\t' + ', '.join(str(v) for v in data[i:i + 16]) + ',\n'
        return r.rstrip(',\n') + '\n};\n'
    s += '\n#define NB_SPRITES %d\n' % NB_SPRITES
    s += dec_array('init_x', [random.randint(4, 148) for _ in range(NB_SPRITES)], 'const char')
    s += dec_array('init_y', [random.randint(16, 176) for _ in range(NB_SPRITES)], 'const char')
    s += dec_array('init_dx', [random.choice([-2, -1, 1, 2]) for _ in range(NB_SPRITES)], 'const signed char')
    s += dec_array('init_dy', [random.choice([-2, -1, 1, 2]) for _ in range(NB_SPRITES)], 'const signed char')
    open(out, 'w').write(s)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'maria_plus_gfx.c')
