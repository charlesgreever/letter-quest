"""The same base island is sent to every player. Only changes go in the save."""
import gzip
import math
import random

SIZE, HEIGHT, SEA = 96, 36, 5
(AIR, GRASS, DIRT, ROCK, LOG, LEAF, SAND, WATER, BOARD, BRICK, AMBER, CRYSTAL,
 SNOW, MAPLE, PINE, ROOF, PLASTER, GLASS, TIMBER, PATH, GOLD, TEAL) = range(22)
# Block IDs are part of the save format. Append new materials at the end.
MATERIALS = [
    ("Air", "ffffff"), ("Grass", "8ace47"), ("Dirt", "ad7248"), ("Stone", "929caa"),
    ("Log", "92552c"), ("Leaves", "58ae38"), ("Sand", "f7d68a"), ("Water", "38bdd9"),
    ("Planks", "e6a657"), ("Bricks", "b95743"), ("Amber", "ffae24"), ("Crystal", "45eeeb"),
    ("Snow", "effbff"), ("Maple", "ff862b"), ("Pine", "198264"), ("Red tiles", "d54b36"),
    ("Limestone", "ffe3b5"), ("Lantern", "ffdb59"), ("Timber", "673f31"),
    ("Trail", "e2b66c"), ("Gold", "ffba2e"), ("Blue tiles", "168894"),
]
REGIONS = [
    dict(name="Willow Vale", start=28, end=68, words=0, x=48, z=32),
    dict(name="Amber Woods", start=0, end=28, words=3, x=19, z=44),
    dict(name="Frost Peaks", start=68, end=SIZE, words=7, x=77, z=44),
]


def region(x):
    return next(r for r in REGIONS if r["start"] <= x < r["end"])


def index(x, y, z):
    return x + (z + y * SIZE) * SIZE


def generate():
    rng = random.Random(317)
    cells = bytearray(SIZE * SIZE * HEIGHT)

    def put(x, y, z, block):
        if 0 <= x < SIZE and 0 <= z < SIZE and 0 <= y < HEIGHT:
            cells[index(x, y, z)] = block

    def fill(x, y, z, w, h, d, block):
        for i in range(x, x + w):
            for j in range(y, y + h):
                for k in range(z, z + d):
                    put(i, j, k, block)

    def peak(x, z, cx, cz, radius, height):
        return height * max(0, 1 - math.hypot(x - cx, z - cz) / radius)

    def ground(x, z):
        wave = math.sin(x * .23) + math.sin(z * .34 + x * .09) + math.cos(z * .18 - x * .26)
        outer = min(1, max(0, (math.hypot(x-48, z-42) - 12) / 12))
        hill = max(peak(x, z, *p) for p in [
            (13, 63, 19, 11), (75, 73, 19, 18), (45, 82, 22, 14), (28, 72, 14, 10),
            (85, 23, 19, 16), (35, 15, 10, 6), (18, 19, 12, 8), (59, 12, 10, 6)])
        h = 8 + int(round(wave * outer + hill))
        if (33 <= x <= 57 and 26 <= z <= 54) or (10 <= x <= 85 and 42 <= z <= 46):
            h = 8
        river = abs(x - (62 + math.sin((z - 44) * .16) * 2.5))
        if river < 6 and not (x <= 57 and 40 <= z <= 51):
            h = min(h, 3 + max(0, int(river - 1)))
        edge = min(x, z, SIZE-1-x, SIZE-1-z) + math.sin((x+z) * .34)
        return max(2, min(h, int(1.4 * edge)))

    for z in range(SIZE):
        for x in range(SIZE):
            h = ground(x, z)
            top = SAND if h <= SEA + 1 else SNOW if x >= 68 or h >= 17 else GRASS
            for y in range(h + 1):
                block = top if y == h else DIRT if y >= h - 2 else ROCK
                if block == ROCK and 0 < y < h - 2 and rng.random() < .065:
                    block = AMBER if x < 28 else CRYSTAL if x >= 68 else ROCK
                put(x, y, z, block)
            for y in range(h + 1, SEA + 1):
                put(x, y, z, WATER)
            if (abs(x - 48) <= 1 and 34 <= z <= 53) or (abs(z - 44) <= 1 and 10 <= x <= 85):
                put(x, 8, z, PATH if h == 8 else BOARD)

    # Walkable tunnels open at both ends of the hills.
    for x, z, ore in [(35, 15, ROCK), (14, 63, AMBER), (75, 73, CRYSTAL)]:
        fill(x-1, 8, z-10, 3, 4, 21, AIR)
        for dz in range(-9, 10):
            if dz % 3 == 0:
                put(x-2, 9, z+dz, ore)
                put(x+2, 8, z+dz, GLASS)
    for x in [58, 66]:
        for z in [42, 46]:
            fill(x, 5, z, 1, 6, 1, TIMBER)
            put(x, 11, z, GLASS)
    for z in [42, 46]:
        fill(58, 8, z, 9, 2, 1, BOARD)

    def tree(x, z, kind, h):
        base = ground(x, z)
        if base <= SEA + 1 or cells[index(x, base+1, z)]:
            return
        fill(x, base+1, z, 1, h, 1, LOG)
        radii = [2, 2, 1, 2, 1, 1, 0] if kind == PINE else [2, 2, 2, 1]
        for level, radius in enumerate(radii):
            for dx in range(-radius, radius+1):
                for dz in range(-radius, radius+1):
                    if radius == 2 and abs(dx) == 2 and abs(dz) == 2:
                        continue
                    if not dx and not dz and level == 0:
                        continue
                    block = SNOW if x >= 68 and radius <= 1 and level >= 4 else kind
                    put(x+dx, base+h+level, z+dz, block)

    for _ in range(315):
        x, z = rng.randrange(4, 92), rng.randrange(4, 92)
        if abs(z-44) < 5 or (29 < x < 61 and 23 < z < 61):
            continue
        kind = rng.choice([LEAF, MAPLE, MAPLE]) if x < 28 else PINE if x >= 68 else LEAF
        tree(x, z, kind, rng.randrange(3, 6))
    for x,z,k,h in [(39,32,LEAF,4), (35,40,MAPLE,5), (56,35,LEAF,4), (32,52,PINE,5),
                    (43,52,LEAF,4), (56,52,MAPLE,4), (47,59,PINE,4), (55,27,LEAF,4)]:
        tree(x, z, k, h)
    for x, ore in [(18, AMBER), (76, CRYSTAL)]:
        for dx in range(-3, 4):
            for dz in (40, 48):
                y = ground(x+dx, dz)
                fill(x+dx, y+1, dz, 1, 1 + rng.randrange(2), 1, rng.choice([ROCK, ore, ore]))

    def cottage(cx, z, roof):
        base = 8
        fill(cx-3, base, z, 7, 1, 6, BOARD)
        for x in range(cx-3,cx+4):
            for dz in range(6):
                if abs(x-cx) == 3 or dz in (0,5):
                    corner = abs(x-cx) == 3 and dz in (0,5)
                    fill(x, base+1, z+dz, 1, 4, 1, TIMBER if corner else PLASTER)
                else:
                    fill(x, base+1, z+dz, 1, 4, 1, AIR)
        fill(cx, base+1, z, 1, 3, 1, AIR)
        for side in (-1,1):
            fill(cx+side*2, base+2, z, 1, 2, 1, GLASS)
            fill(cx+side*3, base+2, z+2, 1, 2, 2, GLASS)
        for i in range(5):
            w = 4-i
            fill(cx-w, base+5+i, z-1, w*2+1, 1, 8, roof)
            if w > 0:
                fill(cx-w+1, base+5+i, z, w*2-1, 1, 6, PLASTER)
        put(cx, base+7, z, GLASS)
        fill(cx+2, base+6, z+4, 1, 4, 1, BRICK)

    cottage(39, 46, ROOF)
    cottage(51, 54, TEAL)
    # Striped farm stall just off the path.
    for x in (52, 56):
        for z in (46, 49):
            fill(x, 9, z, 1, 4, 1, TIMBER)
    fill(52, 9, 46, 5, 1, 1, BOARD)
    for x in range(51, 58):
        for z in range(45, 51):
            put(x, 13 if z in (47,48) else 12, z, ROOF if x % 2 else PLASTER)
    for x in (43, 53):
        fill(x, 9, 40, 1, 2, 1, ROCK if x == 43 else LOG)
        put(x, 11, 40, GLASS)
    return bytes(cells)


BASE = generate()
COMPRESSED = gzip.compress(BASE, mtime=0)
