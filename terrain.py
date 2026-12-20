"""The same base island is sent to every player. Only changes go in the save."""
import gzip
import math
import random

SIZE, HEIGHT, BOTTOM, SEA = 192, 80, -24, 5
OLD_SIZE, OLD_HEIGHT = 96, 36
(AIR, GRASS, DIRT, ROCK, LOG, LEAF, SAND, WATER, BOARD, BRICK, AMBER, CRYSTAL,
 SNOW, MAPLE, PINE, ROOF, PLASTER, GLASS, TIMBER, PATH, GOLD, TEAL) = range(22)
CLAY, BLOOM, BASALT, COPPER, JADE, OPAL, PLATE, MOSAIC, STAR, CACTUS = range(22, 32)
# Block IDs are part of the save format. Append new materials at the end.
MATERIALS = [
    ("Air", "ffffff"), ("Grass", "8ace47"), ("Dirt", "ad7248"), ("Stone", "929caa"),
    ("Log", "92552c"), ("Leaves", "58ae38"), ("Sand", "f7d68a"), ("Water", "38bdd9"),
    ("Planks", "e6a657"), ("Bricks", "b95743"), ("Amber", "ffae24"), ("Crystal", "45eeeb"),
    ("Snow", "effbff"), ("Maple", "ff862b"), ("Pine", "198264"), ("Red tiles", "d54b36"),
    ("Limestone", "ffe3b5"), ("Lantern", "ffdb59"), ("Timber", "673f31"),
    ("Trail", "e2b66c"), ("Gold", "ffba2e"), ("Blue tiles", "168894"),
    ("Red clay", "c35d3a"), ("Blossom", "ff95bc"), ("Basalt", "423956"),
    ("Copper", "f58948"), ("Jade", "48e695"), ("Opal", "c981ff"),
    ("Copper panels", "cc6939"), ("Jade mosaic", "149c82"), ("Star lamp", "94f6ff"),
    ("Cactus", "45935a"),
]
REGIONS = [
    dict(name="Willow Vale", start=28, end=68, north=0, south=96, words=0, x=48, z=32,
         tile=GRASS, description="Village, meadow and mine"),
    dict(name="Amber Woods", start=0, end=28, north=0, south=96, words=3, x=19, z=44,
         tile=MAPLE, description="Maples and amber ore"),
    dict(name="Frost Peaks", start=68, end=96, north=0, south=96, words=7, x=77, z=44,
         tile=SNOW, description="Snow and crystal caves"),
    dict(name="Sun Mesa", start=96, end=192, north=0, south=96, words=10, x=110, z=44,
         tile=CLAY, description="Red rock spires and copper mines", ore=COPPER),
    dict(name="Petal Glen", start=0, end=96, north=96, south=192, words=14, x=14, z=140,
         tile=BLOOM, description="Blossom groves and jade caverns", ore=JADE),
    dict(name="Starfall", start=96, end=192, north=96, south=192, words=18, x=110, z=140,
         tile=OPAL, description="Basalt needles and opal vaults", ore=OPAL),
]


def region(x, z):
    return next(r for r in REGIONS if r["start"] <= x < r["end"] and r["north"] <= z < r["south"])


def index(x, y, z):
    return x + (z + (y - BOTTOM) * SIZE) * SIZE


def old_index(key):
    """Map an original world edit to the identical (x, y, z) in the expanded array."""
    if not 0 <= key < OLD_SIZE ** 2 * OLD_HEIGHT:
        raise ValueError("Invalid original island index")
    row, x = divmod(key, OLD_SIZE)
    y, z = divmod(row, OLD_SIZE)
    return index(x, y, z)


def original_island():
    # Keep the original extents and RNG sequence stable for existing builds.
    SIZE, HEIGHT = OLD_SIZE, OLD_HEIGHT

    def index(x, y, z):
        return x + (z + y * SIZE) * SIZE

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


def generate():
    cells = bytearray(SIZE * SIZE * HEIGHT)
    old = original_island()
    for offset in range(0, len(old), OLD_SIZE):
        dest = old_index(offset)
        cells[dest:dest + OLD_SIZE] = old[offset:offset + OLD_SIZE]
    cells[:index(0, 0, 0)] = bytes([ROCK]) * index(0, 0, 0)
    rng = random.Random(786)

    def put(x, y, z, block):
        if 0 <= x < SIZE and 0 <= z < SIZE and BOTTOM < y < HEIGHT + BOTTOM:
            cells[index(x, y, z)] = block

    def pillar(x, z, low, high, block):
        for y in range(low, high + 1):
            put(x, y, z, block)

    def grove(x, z, h, ore):
        if ore == COPPER:
            pillar(x, z, h+1, h+5, CACTUS)
            for side, y in [(-1, 2), (1, 3)]:
                pillar(x+side, z, h+y, h+y+1, CACTUS)
        elif ore == JADE:
            pillar(x, z, h+1, h+6, LOG)
            for dy, r in enumerate((2, 3, 3, 2, 1)):
                for dx in range(-r, r+1):
                    for dz in range(-r, r+1):
                        if dx*dx + dz*dz <= r*r+1:
                            put(x+dx, h+5+dy, z+dz, BLOOM if rng.random() > .12 else LEAF)
        else:
            height = rng.randint(5, 19)
            for dx in range(-2, 3):
                for dz in range(-2, 3):
                    tip = h + height - (dx*dx + dz*dz)*3
                    if tip > h:
                        pillar(x+dx, z+dz, h-2, tip, BASALT)
                        put(x+dx, tip+1, z+dz, OPAL if abs(dx)+abs(dz) < 2 else TEAL)
            put(x, h+height+2, z, STAR)

    def landscape(r):
        ox, oz, ore = r['start'], r['north'], r['ore']
        for u in range(96):
            for v in range(96):
                x, z = u + ox, v + oz
                wave = math.sin(u*.18) * 1.8 + math.cos(v*.22)*1.7 + math.sin((u+v)*.11)
                ridge = max(0, math.sin(u*.15) * math.cos(v*.13))
                h = round(10 + wave + ridge * (19 if ore == COPPER else 10))
                edge = min(u, v, 95-u, 95-v)
                if ore == COPPER and h > 13:
                    h = 15 + (h - 13) // 3 * 3
                if ore == JADE and abs(v - 23 - 5*math.sin(u*.15)) < 4:
                    h = 4
                h = max(2, min(h, edge * 2))
                # A flat approach leads under the ridge into each mine.
                if abs(v-44) <= 9 and 5 <= u <= 30:
                    h = 8
                if 31 <= u <= 48 and abs(v-44) < 12:
                    h = max(h, 17 - abs(v-44)//2 + round(2*math.sin(u*.73)))
                top = {COPPER: CLAY, JADE: GRASS, OPAL: BASALT}[ore]
                pillar(x, z, 0, h-3, {COPPER: CLAY, JADE: ROCK, OPAL: BASALT}[ore])
                pillar(x, z, h-2, h-1, DIRT if ore == JADE else top)
                put(x, h, z, SAND if h <= SEA+1 else top)
                pillar(x, z, h+1, SEA, WATER)
                if ore == COPPER and h >= 15:
                    for y in range(11, h-1, 5):
                        put(x, y, z, SAND)
                        put(x, y+1, z, CLAY)
                if (edge > 5 and h > 6 and abs(v-44) > 10 and
                        rng.random() < (.028 if ore == JADE else .013)):
                    grove(x, z, h, ore)
        # Small landmarks frame the entrance without blocking the path.
        for u, v in [(18, 37), (21, 51), (27, 37), (30, 51)]:
            grove(ox+u, oz+v, 8, ore)
        for dx in range(-14, 14):
            for dz in (-1, 0, 1):
                put(r['x']+dx, 8, r['z']+dz, PATH if dx >= -10 else BOARD)

    def cavern(cx, cy, cz, ore):
        for dx in range(-10, 11):
            for dz in range(-10, 11):
                d = math.hypot(dx, dz)
                if d > 9.8 + math.sin(dx*.7 + dz):
                    continue
                x, z = cx+dx, cz+dz
                high = cy+int(5 + (10-d)*.75 + math.sin(dx)*1.3)
                pillar(x, z, cy+1, high, AIR)
                if d > 5 and abs(dz) > 2 and abs(dx) > 2 and rng.random() < .18:
                    pillar(x, z, cy+1, cy+rng.randint(1, 5), ore)
                if rng.random() < .14:
                    put(x, high+1, z, ore)
                if rng.random() < .04:
                    put(x, cy, z, STAR)

    def mine(r):
        x, z, ore = r['x']+13, r['z'], r['ore']
        # Each entrance uses local stone, a distinct roof and a sample of the seam.
        trim, wall, light = {COPPER: (PLATE, BRICK, GLASS), JADE: (MOSAIC, TIMBER, GLASS),
                             OPAL: (TEAL, BASALT, STAR)}[ore]
        for side in (-1, 1):
            for dx in (1, 2, 3):
                for dz in (3, 4):
                    pillar(x+dx, z+side*dz, 9, 14, wall)
            for dz in (3, 4):
                put(x+1, 10, z+side*dz, trim)
                put(x+1, 13, z+side*dz, trim)
            put(x+1, 12, z+side*3, light)
            for dz in (5, 6):
                pillar(x, z+side*dz, 9, 15-dz, ore)
        for dz in range(-5, 6):
            peak = {COPPER: 1 if abs(dz) < 3 else 0, JADE: int(abs(dz) == 5),
                    OPAL: 4-abs(dz)}[ore]
            for dx in range(1, 5):
                pillar(x+dx, z+dz, 15, 15+peak, trim)
            if peak >= 1:
                put(x+1, 16, z+dz, ore)
        put(x+1, 15, z, light)
        cavern(x+57, -15, z, ore)
        # Two blocks of tread per step. Keep the center clear all the way to the vault.
        for i in range(58):
            y = 8 - min(23, max(0, (i-6)//2))
            for dz in range(-3, 4):
                if abs(dz) < 3:
                    pillar(x+i, z+dz, y+1, y+6, AIR)
                    put(x+i, y, z+dz, BOARD if abs(dz) == 1 else ROCK)
                elif i >= 9 and i % 6 in (3,4):
                    pillar(x+i, z+dz, y+1, y+2, ore)
                if i % 8 == 6:
                    if abs(dz) == 3:
                        pillar(x+i, z+dz, y+1, y+5, TIMBER)
                    put(x+i, y+6, z+dz, TIMBER)
            if i % 8 == 6:
                put(x+i, y+5, z, light)
        for i, side in [(24, -1), (40, 1), (56, -1)]:
            y = 8 - min(23, (i-6)//2)
            for j in range(2, 24):
                for dx in range(-2, 3):
                    pillar(x+i+dx, z+j*side, y+1, y+5, AIR)
                    if dx == 0 and j % 6 == 4:
                        put(x+i, y, z+j*side, GLASS)
            cavern(x+i, y, z+24*side, ore)

    def village(cx, cz, roof, trim):
        # A pair of walk-in houses and covered stalls face each other across the trail.
        for side in (-1, 1):
            center = cx-5
            for dx in range(-4, 5):
                x = center+dx
                for dz in range(4, 11):
                    z = cz + side*dz
                    pillar(x, z, 9, 19, AIR)
                    put(x, 8, z, BOARD)
                    if abs(dx) == 3 or dz in (5, 9):
                        if abs(dx) <= 3 and 5 <= dz <= 9:
                            pillar(x, z, 9, 12, TIMBER if abs(dx)==3 and dz in (5,9) else PLASTER)
                            if dx == 0 and dz == 5:
                                pillar(x, z, 9, 11, AIR)
                            elif (abs(dx)==2 and dz==5) or (abs(dx)==3 and dz==7):
                                put(x, 10, z, GLASS)
                    if dx == 0 and dz == 4:
                        put(x, 12, z, trim)
                    for h in range(5-abs(dx)):
                        put(x, 13+h, z, roof if h == 4-abs(dx) else PLASTER)
            for dx in range(-2, 3):
                x = cx+3+dx
                for dz in range(4, 8):
                    z = cz + side*dz
                    pillar(x, z, 9, 14, AIR)
                    put(x, 8, z, BOARD)
                    if dz == 5:
                        put(x, 9, z, trim)
                    if abs(dx)==2 and dz in (5,7):
                        pillar(x, z, 9, 12, TIMBER)
                    put(x, 13 if dz in (5,6) else 12, z, roof if dx%2 else PLASTER)
            put(cx+3, 11, cz+side*4, GLASS)

    for r in REGIONS[3:]:
        landscape(r)
    # Veins lie below the old build limit too. Richer materials stay in their own regions.
    for r, ore in zip(REGIONS, (ROCK, AMBER, CRYSTAL, COPPER, JADE, OPAL)):
        for _ in range((r['end']-r['start'])*10):
            x = rng.randrange(r['start']+2, r['end']-2)
            z = rng.randrange(r['north']+2, r['south']-2)
            y = rng.randrange(BOTTOM+1, -1)
            for dx in (-1, 0, 1):
                put(x+dx, y, z, ore)
                put(x+dx, y+1, z+rng.choice((-1, 0, 1)), ore)
    for r in REGIONS[3:]:
        mine(r)
    village(110, 44, ROOF, PLATE)
    village(14, 140, TEAL, MOSAIC)
    for cx, cz, ore in [(48, 43, ROCK), (14, 63, AMBER), (76, 73, CRYSTAL)]:
        cavern(cx, -17, cz, ore)
    return bytes(cells)


BASE = generate()
COMPRESSED = gzip.compress(BASE, mtime=0)
