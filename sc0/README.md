# SC0 / Maria+ support

SC0 is an Atari 2600/7800 on a chip. Its Maria graphics chip has an enhanced "+" mode
(Maria+), and the chip adds 4KB of RAM and two POKEYs. A7800 emulates it with two machines:

| Machine     | Description                            |
|-------------|----------------------------------------|
| `a7800sc0`  | Atari 7800+ (SC0 chip, Maria+), NTSC   |
| `a7800psc0` | Atari 7800+ (SC0 chip, Maria+), PAL    |

```
a7800 a7800sc0 -cart game.a78
```

As long as the PLUS register is not written, an SC0 behaves as an original 7800, so
existing cartridges run unchanged. The only visible difference is that the PLUS register
(0x38, ex OFFSET) reads `'+'` (0x2B), which lets software detect an SC0. The original
`a7800*` machines are not modified.

## PLUS register (0x38)

| Bit | Name   | Effect |
|-----|--------|--------|
| 0   | POKEY1 | Embedded POKEY mapped at 0x440 (takes precedence over the cartridge) |
| 1   | POKEY2 | Embedded POKEY mapped at 0x450 |
| 3   | PLUS   | Maria+ mode: CPU and RIOT timer at 3.58 MHz, 4KB RAM at 0x2800-0x37FF, Maria+ DMA engine |
| 5   | PPAL   | Enhanced "Maria+" palette |

## Maria+ mode

The Maria+ DMA engine follows `maria_plus_dma_layered.v`, at the granularity of the
scanline based MARIA emulation of A7800:

- 4 planes. The register sets at 0x20, 0x120, 0x220 and 0x320 each drive a plane
  (DPPH/DPPL, CHARBASE, the CW bit of CTRL and 8 palettes). Planes are processed one
  after the other on each line, plane 0 first (so plane 3 is in front). Plane 0 is always
  active, planes 1 to 3 are processed as long as the upper nibble of their DPPH is not 0.
  Each plane has its own zones (DLL), offsets, holey DMA settings and DLIs.
- Only 0x20 sets the background color, and only 0x3C sets the DMA, read mode, border and
  kangaroo bits. Up to 97 colors are displayed in 160A/B.
- DMA timings: 1 cycle per access (header 4 or 5 cycles, 1 cycle per graphics byte, 2 in
  write mode 0 when followed by another graphics byte, 1 cycle per character fetch),
  3 cycles for an object in a DMA hole (checked once on PPH + OFFSET), 2 cycles to end a
  display list, 3 cycles per DLL entry fetch. The line limit is the original MARIA one.
- DMA kill: a 5 bytes header with bit 6 of its second byte (DK) at 0 stops the plane
  for the current line, unless the object falls in a DMA hole.
- When Maria+ is not active, writes to 0x120-0x33F still update the plane registers (so
  they can be set before activating Maria+), and also go to the 0x20 set, like the mirrors
  of the original MARIA.

The enhanced palette lives in pens 256-511 of the SC0 machines. Its values were sampled
from Figure 3 of the SC0 datasheet (rev A1).

## Not emulated

- The "second bank of 4x24 colors switched through a flag in CTRL" mentioned in the
  datasheet: no register description is available.
- The stereo split of the POKEYs (channels 1-2 left, 3-4 right): POKEYs are mixed to mono.
- The muting of the cartridge sound input when POKEY1 is active, and the i2c startup
  configuration (BIOS bypass, HDMI, overlay...).

## Demos

[`demo/`](demo) holds a cc7800 program that shows 4 planes scrolling at different speeds
(parallax), the 97 colors chart and 160 8x16 sprites, with music on both POKEYs.
The fire button toggles the enhanced palette.

![Maria+ showcase](demo/screenshot.png)

```
python3 gen_gfx.py maria_plus_gfx.c          # optional, regenerates the graphics
cc7800 -I<cc7800>/headers maria_plus_showcase.c -o maria_plus_showcase.a78
a7800 a7800sc0 -cart maria_plus_showcase.a78
```

[`demo_vscroll/`](demo_vscroll) is based on the Maria+ shmup example of cc7800 and reuses its
graphics. It shows 3 planes scrolling vertically at different speeds: stars with a big rotating
earth going down, far terrain and near terrain. The 4th plane holds the sprites (the spaceship,
moved with the joystick, whose fire blows up the 8 skulls in big explosions) and the 1UP / score
HUD. The terrain planes cut their bottom zone with a DMA kill object: the object sits in a holey
DMA hole for the first lines of the zone, so they are drawn, and kills the DMA of the plane for
the next lines. The earth is made of 7 bands of 16 lines, each one a strip of the planet scrolled
horizontally at its own speed under a mask that cuts the disc and draws its night side.

![Maria+ vertical scrolling](demo_vscroll/screenshot.png)

```
python3 gen_gfx.py vscroll_gfx.c              # optional, regenerates the earth and the HUD
cc7800 -I<cc7800>/headers maria_plus_vscroll.c -o maria_plus_vscroll.a78
a7800 a7800sc0 -cart maria_plus_vscroll.a78
```
