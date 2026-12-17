#!/usr/bin/env python3
# Generates vscroll_gfx.c: the rotating earth of plane 0 and the "1UP" of the HUD.
# Usage: python3 gen_gfx.py vscroll_gfx.c
import math, random, sys
lines = []
def out(s):
    lines.append(s)
random.seed(42)
# value noise on the sphere using random 3D lattice
def lattice(seed):
    rnd = random.Random(seed); g = {}
    def v(i,j,k):
        if (i,j,k) not in g: g[(i,j,k)] = rnd.random()
        return g[(i,j,k)]
    def noise(x,y,z):
        i,j,k = math.floor(x),math.floor(y),math.floor(z)
        fx,fy,fz = x-i,y-j,z-k
        s=lambda t:t*t*(3-2*t)
        fx,fy,fz=s(fx),s(fy),s(fz)
        r=0
        for a in (0,1):
            for b in (0,1):
                for c in (0,1):
                    w=(fx if a else 1-fx)*(fy if b else 1-fy)*(fz if c else 1-fz)
                    r+=w*v(i+a,j+b,k+c)
        return r
    return noise
land = lattice(1); cloud = lattice(2)
def fbm(n,x,y,z,o=4):
    t=0;a=0.5;f=1.0
    for _ in range(o):
        t+=a*n(x*f,y*f,z*f); a*=0.5; f*=2
    return t
# Rotating earth: 7 bands of 16 lines (160B, palettes 4-7 of plane 0). Each band is a
# cylinder strip of the planet's surface, scrolled horizontally at its own speed (its
# period is its circumference), seen through a static 160A mask (palette 3) that cuts
# the disc and draws the night side and the atmosphere rim.
D = 56            # diameter in 160 pixels (and 112 lines tall)
H = 112
VIS = 29          # bytes shown by the texture objects (58 pixels: 56 + 1 for the fine shift)
bayer=[[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]
def surface(lat, lon, x, y):
    cx, cy, cz = math.cos(lat)*math.cos(lon), math.sin(lat), math.cos(lat)*math.sin(lon)
    h = fbm(land, cx*2.2+5, cy*2.2+3, cz*2.2+1)
    c = fbm(cloud, cx*3+11, cy*6+2, cz*3+7, 3)
    th = bayer[y%4][x%4]/16
    if c > 0.6: return (3, 3 if c > 0.66 else 2)                  # clouds
    if abs(cy) > 0.9: return (3, 3)                                # ice
    if h > 0.52:
        if abs(cy) < 0.35 and h < 0.56: return (2, 2 if h+th*0.03 < 0.545 else 3)  # desert
        return (1, 1 if h+th*0.04 > 0.6 else (2 if h+th*0.04 > 0.545 else 3))     # green land
    return (0, 1 if h+th*0.06 < 0.42 else (2 if h+th*0.06 < 0.5 else 3))         # ocean
def enc160b(p0, p1):
    return (p0[1]<<6)|(p0[0]<<2)|(p1[1]<<4)|p1[0]
periods = []
out("// Rotating earth: 7 bands of 16 lines, 160B, each one a strip of the surface whose")
out("// first %d bytes are repeated at its end (for the wrap around)" % VIS)
for k in range(7):
    ny = (16*k + 8 - H/2) / (H/2)
    rk = math.sqrt(1 - ny*ny)
    P = int(round(math.pi*D*rk/2))*2
    periods.append(P)
    rows = []
    for r in range(16):
        y = 16*k + r
        lat = math.asin(max(-1, min(1, (y + 0.5 - H/2)/(H/2))))
        px = [surface(-lat, 2*math.pi*u/P, u, y) for u in range(P)]
        b = [enc160b(px[2*i], px[2*i+1]) for i in range(P//2)]
        rows.append(b + b[:VIS])
    w = len(rows[0])
    flat = [v for row in rows for v in row]
    out("reversed scattered(16,%d) char earth_band%d[%d] = {" % (w, k, len(flat)))
    for i in range(0, len(flat), 16): out("    "+", ".join("0x%02x"%v for v in flat[i:i+16])+("," if i+16<len(flat) else ""))
    out("};")
out("// Band periods (pixels) and rotation speeds (1/256 pixel per frame, one turn in 512 frames)")
out("const char earth_period[7] = {%s};" % ", ".join(str(p) for p in periods))
out("const char earth_speed[7] = {%s};" % ", ".join(str(p//2) for p in periods))
# Mask: 64 pixels (16 bytes 160A) from 4 pixels left of the disc
L = (-0.55, -0.6, 0.58); l = math.sqrt(sum(c*c for c in L)); L=[c/l for c in L]
mask = [[0]*64 for _ in range(H)]
for y in range(H):
    for x in range(64):
        nx = (x - 4 + 0.5 - D/2)/(D/2); ny = (y + 0.5 - H/2)/(H/2)
        r2 = nx*nx + ny*ny
        if r2 > 1:
            mask[y][x] = 1                                  # black space around the disc
            continue
        nz = math.sqrt(1-r2)
        d = nx*L[0] + ny*L[1] + nz*L[2]
        th = bayer[y%4][x%4]/16
        if d < -0.1: mask[y][x] = 2                         # night side
        elif d < 0.25 and th < (0.25 - d)/0.35: mask[y][x] = 2   # dithered terminator
        elif r2 > 0.86 and d > 0.3: mask[y][x] = 3          # atmosphere rim
flat = []
for r in range(16):
    for k in range(7):
        y = 16*k + r
        for b in range(16):
            v = 0
            for i in range(4): v |= mask[y][b*4+i] << (6-2*i)
            flat.append(v)
out("// Earth mask: 7 parts of 16 lines, 16 bytes (160A, palette 3 of plane 0)")
out("reversed scattered(16,112) char earth_mask[1792] = {")
for i in range(0, len(flat), 16): out("    "+", ".join("0x%02x"%v for v in flat[i:i+16])+("," if i+16<len(flat) else ""))
out("};")

font={'1':["..##..",".###..","..##..","..##..","..##..","..##..","######"],
'U':["##..##","##..##","##..##","##..##","##..##","##..##",".####."],
'P':["#####.","##..##","##..##","#####.","##....","##....","##...."]}
pix=[[0]*20 for _ in range(16)]
for ci,ch in enumerate("1UP"):
    for r,line in enumerate(font[ch]):
        for c,v in enumerate(line):
            if v=='#':
                for rr in (1+2*r,2+2*r):
                    pix[rr][ci*7+c]=3 if rr<9 else 2
flat=[]
for r in range(16):
    for b in range(5):
        v=0
        for i in range(4): v|=pix[r][b*4+i]<<(6-2*i)
        flat.append(v)
out("")
out("// \"1UP\" (160A, 20 pixels wide, colors 3 and 2)")
out("holeydma reversed scattered(16,5) char hud_1up[80] = {")
for i in range(0,80,10): out("    "+", ".join("0x%02x"%v for v in flat[i:i+10])+("," if i<70 else ""))
out("};")

open(sys.argv[1], 'w').write("// Generated by gen_gfx.py\n" + "\n".join(lines) + "\n")
