import {
  Engine,
  Scene,
  FreeCamera,
  Vector3,
  Color3,
  Color4,
  Mesh,
  VertexData,
  StandardMaterial,
  DynamicTexture,
  TransformNode,
  CreateBox,
} from './vendor/babylon.js';

const WATER = 7,
  CHUNK = 16,
  TILE = 16,
  ATLAS = 1024;
// Coat and hat colors are shared by the local model, teammates and roster.
export const outfits = [
  ['198ca2', 'f7972c'],
  ['8950ce', 'ee6ba1'],
  ['40924b', '84db4a'],
  ['c44837', 'ff6749'],
  ['3368bf', '59c3fc'],
  ['ce7831', 'fdcf47'],
  ['ad407f', 'c390ef'],
  ['26736b', '43e0bc'],
];
// prettier-ignore
const faces = [
  // outward direction, face brightness, corners
  [[0,1,0], 1, [[0,1,1],[1,1,1],[1,1,0],[0,1,0]]],
  [[0,-1,0], .53, [[0,0,0],[1,0,0],[1,0,1],[0,0,1]]],
  [[-1,0,0], .68, [[0,1,1],[0,1,0],[0,0,0],[0,0,1]]],
  [[1,0,0], .9, [[1,1,0],[1,1,1],[1,0,1],[1,0,0]]],
  [[0,0,1], .73, [[1,1,1],[0,1,1],[0,0,1],[1,0,1]]],
  [[0,0,-1], .85, [[0,1,0],[1,1,0],[1,0,0],[0,0,0]]]
];

function material(scene, name, texture) {
  const m = new StandardMaterial(name, scene);
  m.disableLighting = true;
  m.emissiveColor = Color3.White();
  m.backFaceCulling = false;
  if (texture) m.diffuseTexture = texture;
  return m;
}

function atlas(scene, materials) {
  const texture = new DynamicTexture('tiles', { width: ATLAS, height: TILE }, scene, false, 1);
  const g = texture.getContext();
  for (let n = 0; n < ATLAS / TILE; n++) {
    for (let y = 0; y < TILE; y++)
      for (let x = 0; x < TILE; x++) {
        const noise = ((x * 71) ^ (y * 119) ^ (n * 41) ^ (x * y * 37)) % 29;
        let color = materials[n]?.[1] || 'ffffff';
        let light = 0.9 + noise * 0.006;
        if (n === 1 || n === 5 || n === 13 || n === 14) {
          if (noise < 4) light -= 0.12;
          if (n === 5 || n === 13 || n === 14) light += 0.08 * Math.sin(x * 0.8 + y * 0.7);
        }
        if (n === 62) color = y < 4 + ((x * 31) % 3) ? '79ba39' : 'a66b46';
        if (n === 4 || n === 18) light *= [0.83, 0.9, 1, 1.03, 0.97][x % 5];
        if (n === 63)
          color = Math.max(Math.abs(x - 7.5), Math.abs(y - 7.5)) % 3 < 1 ? 'bc8046' : 'f2b96d';
        if (n === 8 && (y % 4 === 0 || (x + (y >> 2) * 7) % 16 === 0)) light *= 0.72;
        if ([9, 15, 20, 21].includes(n) && (y % 5 === 0 || (x + Math.floor(y / 5) * 5) % 11 === 0))
          light *= 0.72;
        if (n === 22 && y % 6 < 2) light *= 1.13;
        if (n === 23) color = noise < 5 ? 'ffe2ed' : noise > 22 ? 'cf4d88' : 'ff96b4';
        if (n === 24) light *= [0.8, 1, 1, 1.1, 1.1, 1, 0.9, 0.85][x % 8];
        if (n === 28) {
          if (x === 0 || y === 0 || x === 15 || y === 15) color = '8c3827';
          if ([2, 13].includes(x) && [2, 13].includes(y)) color = 'ffe3ab';
        }
        if (n === 29) {
          const d = Math.abs(x - 7.5) + Math.abs(y - 7.5);
          if (d === 7 || d === 8) color = 'fcc879';
          else if (d < 6) color = '64ebae';
        }
        if (n === 30) {
          color = x < 2 || y < 2 || x > 13 || y > 13 ? '594479' : '92eafb';
          if (Math.abs((x - 7.5) * (y - 7.5)) < 4) color = 'ffffff';
        }
        if (n === 31 && x % 4 === 0) light *= 0.65;
        if ([10, 11, 25, 26, 27].includes(n)) {
          const gem = (x - 4) ** 2 + (y - 5) ** 2 < 12 || (x - 11) ** 2 + (y - 10) ** 2 < 14;
          if (!gem) color = n === 27 ? '39294f' : n === 25 ? '8f4f3f' : '5b6177';
          else if (noise < 9) color = 'fffdd9';
        }
        if (n === 17) {
          color = x < 2 || x > 13 || y < 2 || y > 13 || x === 7 || y === 7 ? '995526' : 'ffeb84';
        }
        if (n === 7) light = noise === 0 && x % 3 ? 1.14 : 0.98;
        const rgb = color.match(/../g).map((v) => Math.min(255, Math.floor(parseInt(v, 16) * light)));
        g.fillStyle = 'rgb(' + rgb.join(',') + ')';
        g.fillRect(n * TILE + x, y, 1, 1);
      }
  }
  texture.update();
  return material(scene, 'terrain', texture);
}

// One mesh per chunk, with only the faces bordering air or water.
class Geometry {
  constructor() {
    this.data = new VertexData();
    Object.assign(this.data, { positions: [], indices: [], colors: [], uvs: [], normals: [] });
  }
  face(f, x, y, z, w, h, d, tint, tile = 0, shade = 1) {
    const [normal, light, points] = faces[f],
      v = this.data,
      first = v.positions.length / 3;
    for (let i = 0; i < 4; i++) {
      const [a, b, c] = points[i];
      v.positions.push(x + a * w, y + b * h, z + c * d);
      v.normals.push(...normal);
      const l = light * shade;
      v.colors.push(tint[0] * l, tint[1] * l, tint[2] * l, 1);
      v.uvs.push((tile * TILE + (i === 1 || i === 2 ? 15.95 : 0.05)) / ATLAS, i < 2 ? 0.999 : 0.001);
    }
    v.indices.push(first, first + 1, first + 2, first, first + 2, first + 3);
  }
  box(x, y, z, w, h, d, color) {
    const rgb = Color3.FromHexString('#' + color).asArray();
    for (let f = 0; f < 6; f++) this.face(f, x - w / 2, y, z - d / 2, w, h, d, rgb);
  }
  mesh(scene, mat, name) {
    if (!this.data.positions.length) return null;
    const mesh = new Mesh(name, scene);
    this.data.applyToMesh(mesh);
    mesh.material = mat;
    mesh.isPickable = false;
    return mesh;
  }
}

export class Island {
  constructor(canvas, rules, base) {
    this.rules = rules;
    this.base = base;
    this.cells = base.slice();
    this.size = rules.size;
    this.bottom = rules.bottom;
    this.height = rules.height + this.bottom;
    this.lamps = new Set();
    this.edits = {};
    this.chunks = new Map();
    this.engine = new Engine(canvas, false, { preserveDrawingBuffer: false, stencil: false });
    this.engine.setHardwareScalingLevel(1 / Math.min(1.5, devicePixelRatio));
    const scene = (this.scene = new Scene(this.engine));
    scene.clearColor = new Color4(0.39, 0.76, 1, 1);
    scene.fogMode = Scene.FOGMODE_LINEAR;
    scene.fogColor = new Color3(0.72, 0.9, 1);
    scene.fogStart = 21;
    scene.fogEnd = 65;
    scene.skipPointerMovePicking = true;
    this.cam = new FreeCamera('follow', new Vector3(48, 13, 24), scene);
    this.cam.minZ = 0.05;
    this.cam.maxZ = 100;
    this.cam.fov = 1.04;
    this.tiles = atlas(scene, rules.materials);
    this.flat = material(scene, 'paint');
    this.letters = [];
    this.player = this.hero();
    this.sky();
    this.animals = this.sheep();
    this.cursor = this.makeCursor();
    window.addEventListener('resize', () => this.engine.resize());
  }
  idx(x, y, z) {
    return x + (z + (y - this.bottom) * this.size) * this.size;
  }
  get(x, y, z) {
    if (x < 0 || z < 0 || x >= this.size || z >= this.size || y < this.bottom || y >= this.height)
      return 0;
    return this.cells[this.idx(x, y, z)];
  }
  solid(x, y, z) {
    const id = this.get(x, y, z);
    return id !== 0 && id !== WATER;
  }
  top(x, z, groundOnly = false) {
    for (let y = this.height - 1; y >= this.bottom; y--) {
      const id = this.get(x, y, z);
      if (id && (!groundOnly || ![4, 5, 13, 14, 23].includes(id))) return y;
    }
    return 0;
  }
  overview(canvas, p, words) {
    // Draw from the current terrain, including builds and mined areas.
    const size = this.size;
    canvas.width = canvas.height = size;
    const g = canvas.getContext('2d');
    const image = g.createImageData(size, size);
    const colors = this.rules.materials.map(([, hex]) => parseInt(hex, 16));
    for (let x = 0; x < size; x++) {
      let last = this.top(x, 0);
      for (let z = 0; z < size; z++) {
        const h = this.top(x, z);
        const rgb = colors[this.get(x, h, z)];
        const light = Math.max(0.57, Math.min(1.18, 0.95 + (h - last) * 0.13));
        const i = 4 * (x + z * size);
        image.data[i] = (rgb >> 16) * light;
        image.data[i + 1] = ((rgb >> 8) & 255) * light;
        image.data[i + 2] = (rgb & 255) * light;
        image.data[i + 3] = 255;
        last = h;
      }
    }
    g.putImageData(image, 0, 0);
    for (const r of this.rules.regions) {
      if (words < r.words) {
        g.fillStyle = '#10243e99';
        g.fillRect(r.start, r.north, r.end - r.start, r.south - r.north);
      }
      g.strokeStyle = '#122439aa';
      g.strokeRect(r.start, r.north, r.end - r.start, r.south - r.north);
      g.fillStyle = '#13273f';
      g.fillRect(r.x - 4, r.z - 4, 9, 9);
      g.fillStyle = words < r.words ? '#9caabb' : '#ffcf32';
      g.fillRect(r.x - 2, r.z - 2, 5, 5);
    }
    g.translate(p.x, p.z);
    g.rotate(-p.yaw);
    g.fillStyle = 'white';
    g.strokeStyle = '#16273d';
    g.lineWidth = 2;
    g.beginPath();
    g.moveTo(0, 9);
    g.lineTo(-6, -6);
    g.lineTo(0, -3);
    g.lineTo(6, -6);
    g.closePath();
    g.fill();
    g.stroke();
  }
  sync(next, initial = false) {
    const dirty = new Set();
    const mark = (x, z) => {
      if (x >= 0 && z >= 0 && x < this.size && z < this.size) dirty.add((x >> 4) + ',' + (z >> 4));
    };
    if (initial) {
      for (const id of [17, 30])
        for (let i = this.cells.indexOf(id); i !== -1; i = this.cells.indexOf(id, i + 1))
          this.lamps.add(i);
    }
    for (const key of new Set([...Object.keys(next), ...Object.keys(this.edits)])) {
      const id = next[key] ?? this.base[key];
      if (this.cells[key] === id) continue;
      this.cells[key] = id;
      const x = key % this.size,
        z = Math.floor(key / this.size) % this.size;
      if (this.lamps.delete(Number(key)) || id === 30 || id === 17) {
        if (id === 30 || id === 17) this.lamps.add(Number(key));
        for (const dx of [-6, 0, 6]) for (const dz of [-6, 0, 6]) mark(x + dx, z + dz);
      }
      mark(x, z);
      mark(x - 1, z);
      mark(x + 1, z);
      mark(x, z - 1);
      mark(x, z + 1);
    }
    this.edits = next;
    for (const key of dirty) if (this.chunks.has(key)) this.rebuild(key);
  }
  // Keep the nearby geometry resident, then fill distant chunks over several frames.
  stream(p) {
    const cx = Math.floor(p.x / CHUNK),
      cz = Math.floor(p.z / CHUNK);
    const center = cx + ',' + cz;
    if (this.center !== center) {
      this.center = center;
      this.pending = [];
      for (const [key, meshes] of this.chunks) {
        const [x, z] = key.split(',').map(Number);
        if (Math.hypot(x - cx, z - cz) > 6) {
          for (const mesh of meshes) mesh.dispose();
          this.chunks.delete(key);
        }
      }
      for (let x = Math.max(0, cx - 5); x <= Math.min(cx + 5, this.size / CHUNK - 1); x++)
        for (let z = Math.max(0, cz - 5); z <= Math.min(cz + 5, this.size / CHUNK - 1); z++) {
          const key = x + ',' + z;
          const distance = Math.hypot(x - cx, z - cz);
          if (this.chunks.has(key) || distance > 5.5) continue;
          if (distance < 2) this.rebuild(key);
          else this.pending.push({ key, distance });
        }
      this.pending.sort((a, b) => b.distance - a.distance);
    }
    for (let n = 0; n < 2 && this.pending.length; n++) this.rebuild(this.pending.pop().key);
  }
  rebuild(key) {
    const [cx, cz] = key.split(',').map((n) => n * CHUNK);
    const lights = [];
    for (const i of this.lamps) {
      const x = i % this.size,
        z = Math.floor(i / this.size) % this.size;
      if (x >= cx - 6 && x < cx + CHUNK + 6 && z >= cz - 6 && z < cz + CHUNK + 6)
        lights.push([x, Math.floor(i / (this.size * this.size)) + this.bottom, z]);
    }
    const cells = new Geometry(),
      flora = new Geometry();
    for (let x = cx; x < cx + CHUNK; x++)
      for (let z = cz; z < cz + CHUNK; z++) {
        const top = this.top(x, z),
          hash = Math.abs(Math.sin(x * 7.73 + z * 28.314) * 4356) % 1;
        let shade = 1;
        for (let y = top; y >= this.bottom; y--) {
          const id = this.get(x, y, z);
          if (!id) continue;
          for (let f = 0; f < 6; f++) {
            const [dx, dy, dz] = faces[f][0];
            if (f === 1 && y === this.bottom) continue;
            const near = this.get(x + dx, y + dy, z + dz);
            if (near && (near !== WATER || id === WATER)) continue;
            const tile = id === 1 && f >= 2 ? 62 : id === 4 && f < 2 ? 63 : id;
            let l = shade * (0.965 + 0.06 * hash);
            if (f === 0 && id !== 7 && (this.solid(x + 1, y + 1, z) || this.solid(x, y + 1, z + 1)))
              l *= 0.82;
            if (id === 17 || id === 30) l = 1.3;
            else if (shade < 1 || y < 5) {
              if (y < 4) l *= 0.69;
              for (const [lx, ly, lz] of lights) {
                const d2 = (x - lx) ** 2 + (y - ly) ** 2 + (z - lz) ** 2;
                l = Math.max(l, 1.15 - d2 * 0.025);
              }
            }
            cells.face(f, x, y, z, 1, id === WATER && y === top ? 0.86 : 1, 1, [1, 1, 1], tile, l);
          }
          if (id !== WATER) shade = 0.73;
        }
        if (this.get(x, top, z) === 1 && hash < 0.33) {
          const bx = x + 0.25 + hash,
            bz = z + 0.55;
          flora.box(bx, top + 1, bz, 0.065, 0.32, 0.06, '498d37');
          flora.box(bx + 0.07, top + 1, bz + 0.08, 0.1, 0.17, 0.08, '69ab27');
          if (hash < 0.17) {
            const petal = ['fffbcb', 'ffbb25', 'ff5741', 'c697ff'][x % 4];
            flora.box(bx, top + 1.25, bz, 0.25, 0.14, 0.24, petal);
            flora.box(bx, top + 1.38, bz, 0.12, 0.065, 0.12, 'ffe741');
          }
        }
        if (this.get(x, top, z) === WATER && hash < 0.25)
          flora.box(x + 0.5, top + 0.861, z + 0.5, 0.2 + hash * 2, 0.01, 0.06, 'a4effa');
      }
    this.chunks.get(key)?.forEach((m) => m.dispose());
    this.chunks.set(
      key,
      [cells.mesh(this.scene, this.tiles, 'land'), flora.mesh(this.scene, this.flat, 'detail')].filter(
        Boolean,
      ),
    );
  }
  sky() {
    const sky = new Geometry();
    for (let i = 0; i < 48; i++) {
      const a = i * 2.4,
        r = 22 + (i % 6) * 6,
        x = Math.cos(a) * r,
        z = Math.sin(a) * r,
        y = 13 + (i % 4) * 3;
      sky.box(x, y, z, 6 + (i % 5), 1.25, 4, 'ffffff');
      sky.box(x + 1, y + 1.24, z, 3 + (i % 4), 1.3, 3, 'ffffff');
    }
    for (let i = 0; i < sky.data.colors.length; i += 4) {
      const light = sky.data.colors[i];
      sky.data.colors[i] = 0.68 + 0.32 * light;
      sky.data.colors[i + 1] = 0.79 + 0.21 * light;
      sky.data.colors[i + 2] = 1;
    }
    this.clouds = sky.mesh(this.scene, this.flat, 'clouds');
    this.clouds.applyFog = false;
    const sun = new Geometry();
    sun.box(28, 18, 55, 7, 7, 0.5, 'fff7c1');
    this.sun = sun.mesh(this.scene, this.flat, 'sun');
    this.sun.applyFog = false;
  }
  hero(slot = 0) {
    const root = new TransformNode('explorer', this.scene);
    root.slot = slot;
    const [coat, hat] = outfits[slot];
    const part = (name, x, y, z, boxes) => {
      const g = new Geometry();
      for (const b of boxes) g.box(...b);
      const mesh = g.mesh(this.scene, this.flat, name);
      mesh.parent = root;
      mesh.position.set(x, y, z);
      return mesh;
    };
    part('coat', 0, 0, 0, [
      [0, 0.5, 0, 0.54, 0.63, 0.36, coat],
      [0, 1.04, 0, 0.62, 0.16, 0.45, 'ee5334'],
      [-0.19, 0.83, -0.25, 0.17, 0.24, 0.11, 'ff6d33'],
      [0, 0.58, -0.24, 0.44, 0.41, 0.21, '905031'],
      [0, 0.76, -0.28, 0.47, 0.17, 0.23, 'ce823f'],
      [0, 0.71, -0.406, 0.1, 0.11, 0.025, 'ffce45'],
      [0, 1.2, 0, 0.58, 0.5, 0.54, 'ffbd81'],
      [0, 1.21, -0.17, 0.6, 0.5, 0.27, '55322a'],
      [0, 1.58, 0, 0.62, 0.18, 0.58, '643429'],
      [0, 1.68, 0, 0.69, 0.19, 0.65, hat],
      [0, 1.86, 0, 0.47, 0.08, 0.5, hat],
      [0, 1.63, 0.2, 0.7, 0.08, 0.43, hat],
      [0, 1.26, 0.275, 0.12, 0.028, 0.022, '954e38'],
      [-0.2, 1.48, 0.265, 0.14, 0.12, 0.06, '643429'],
      [-0.14, 1.34, 0.273, 0.06, 0.09, 0.02, '202837'],
      [0.14, 1.34, 0.273, 0.06, 0.09, 0.02, '202837'],
    ]);
    root.legs = [];
    root.arms = [];
    for (const s of [-1, 1]) {
      root.legs.push(
        part('boots', s * 0.145, 0.53, 0, [
          [0, -0.4, 0, 0.24, 0.42, 0.25, '304f70'],
          [0, -0.53, 0.03, 0.26, 0.19, 0.32, '563735'],
        ]),
      );
      root.arms.push(
        part('sleeve', s * 0.35, 1.03, 0, [
          [0, -0.34, 0, 0.18, 0.38, 0.28, coat],
          [0, -0.5, 0, 0.16, 0.18, 0.2, 'ffbf84'],
        ]),
      );
    }
    const tool = part('pick', 0, -0.43, 0.02, [
      [0, 0, 0.14, 0.075, 0.075, 0.77, '97522f'],
      [0, -0.24, 0.47, 0.1, 0.48, 0.13, 'b1ccdf'],
      [0, -0.13, 0.49, 0.12, 0.21, 0.14, '586783'],
    ]);
    tool.parent = root.arms[1];
    tool.rotation.y = 0.7;
    tool.rotation.x = -0.45;
    root.shadow = this.shadow(1);
    return root;
  }
  outfit(slot) {
    if (this.player.slot === slot) return;
    this.removeHero(this.player);
    this.player = this.hero(slot);
  }
  removeHero(root) {
    root.shadow.dispose(false, true);
    root.label?.dispose(false, true);
    root.dispose();
  }
  nameTag(root, name) {
    if (root.nickname === name) return;
    root.nickname = name;
    root.label?.dispose(false, true);
    const width = Math.max(144, name.length * 25 + 40);
    const tex = new DynamicTexture('nickname', { width, height: 64 }, this.scene, false, 2);
    const ctx = tex.getContext();
    ctx.fillStyle = '#192e48';
    ctx.fillRect(0, 0, width, 64);
    ctx.fillStyle = '#' + outfits[root.slot][1];
    ctx.fillRect(0, 55, width, 9);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 36px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(name, width / 2, 41, width - 14);
    tex.update();
    const geometry = new Geometry();
    geometry.face(5, -width / 340, -0.19, 0, width / 170, 0.38, 0, [1, 1, 1], 0, 1 / 0.85);
    geometry.data.uvs = [0, 1, 1, 1, 1, 0, 0, 0];
    const mat = material(this.scene, 'name tag', tex);
    root.label = geometry.mesh(this.scene, mat, 'name tag');
    root.label.billboardMode = Mesh.BILLBOARDMODE_ALL;
  }
  shadow(width) {
    const m = CreateBox('shade', { width, height: 0.01, depth: width * 0.68 }, this.scene);
    m.material = material(this.scene, 'shadow');
    m.material.emissiveColor = Color3.FromHexString('#243145');
    m.material.alpha = 0.27;
    return m;
  }
  sheep() {
    return [
      [45, 40],
      [53, 36],
      [31, 31],
      [22, 44],
      [75, 43],
      [45, 49],
    ].map(([x, z], i) => {
      const g = new Geometry();
      g.box(0, 0.35, 0, 0.85, 0.67, 1.08, 'fff8df');
      g.box(0, 0.52, 0.59, 0.54, 0.5, 0.44, '623d32');
      g.box(0, 0.88, 0.55, 0.64, 0.21, 0.5, 'fffded');
      for (const s of [-1, 1]) {
        g.box(s * 0.16, 0.79, 0.818, 0.065, 0.08, 0.02, 'fffde8');
        g.box(s * 0.34, 0.78, 0.61, 0.2, 0.12, 0.2, '472e28');
        for (const t of [-1, 1]) g.box(s * 0.25, 0, t * 0.35, 0.15, 0.38, 0.17, '67432f');
      }
      const m = g.mesh(this.scene, this.flat, 'sheep');
      return { m, x, z, i, shadow: this.shadow(1.1) };
    });
  }
  makeCursor() {
    const g = new Geometry();
    for (const a of [-0.5, 0.5])
      for (const b of [-0.5, 0.5]) {
        g.box(a, -0.51, b, 0.036, 1.02, 0.036, 'ffffde');
        g.box(a, b - 0.018, 0, 0.036, 0.036, 1.03, 'ffffde');
        g.box(0, a - 0.018, b, 1.03, 0.036, 0.036, 'ffffde');
      }
    const m = g.mesh(this.scene, this.flat, 'aim');
    m.setEnabled(false);
    return m;
  }
  letter(x, y, z, text, heart) {
    const texture = new DynamicTexture('glyph', 128, this.scene, false, 1);
    const g = texture.getContext();
    g.fillStyle = heart ? '#982649' : '#aa5114';
    g.fillRect(0, 0, 128, 128);
    g.fillStyle = heart ? '#ff91ba' : '#fff295';
    g.fillRect(5, 5, 118, 115);
    g.fillStyle = heart ? '#f64578' : '#ffbd21';
    g.fillRect(10, 13, 108, 102);
    g.font = 'bold 86px sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillStyle = '#fff6c6';
    g.fillText(text, 64, 73);
    g.fillStyle = heart ? '#fff' : '#753614';
    g.fillText(text, 64, 68);
    texture.update();
    const edge = { x: 0, y: 0, z: 0.14, w: 1 };
    const box = CreateBox(
      'letter',
      { size: 1.03, faceUV: [edge, undefined, edge, edge, edge, edge] },
      this.scene,
    );
    box.material = material(this.scene, 'gold', texture);
    const shadow = this.shadow(0.94);
    shadow.position.set(x + 0.5, y + 0.02, z + 0.5);
    const sparkle = new Geometry();
    for (const s of [-1, 1]) {
      sparkle.box(s * 0.78, 0.12 * s, 0, 0.065, 0.3, 0.06, 'fff9a2');
      sparkle.box(s * 0.78, 0.12 * s + 0.12, 0, 0.25, 0.065, 0.065, 'fff9a2');
    }
    const star = sparkle.mesh(this.scene, this.flat, 'sparkle');
    star.parent = box;
    return {
      x,
      y,
      z,
      box,
      shadow,
      remove() {
        shadow.dispose(false, true);
        const mat = box.material;
        box.dispose();
        mat.dispose(false, true);
      },
    };
  }
  animateHero(m, p, t, moving, heading, action, wave) {
    m.position.set(p.x, p.y, p.z);
    m.rotation.y = heading;
    m.shadow.position.set(p.x, this.floor(p.x, p.y, p.z) + 0.015, p.z);
    const swing = moving ? Math.sin(t * 12) * 0.64 : 0;
    m.legs[0].rotation.x = m.arms[1].rotation.x = swing;
    m.legs[1].rotation.x = m.arms[0].rotation.x = -swing;
    m.arms[1].rotation.x -= action;
    m.arms[0].rotation.z = wave > 0 ? -2.5 + 0.42 * Math.sin(wave * 17) : 0;
    if (m.label) {
      const distance = Vector3.Distance(this.cam.position, m.position);
      const scale = Math.min(3, Math.max(0.78, distance / 8));
      m.label.position.set(p.x, p.y + 2.13 + scale * 0.24, p.z);
      m.label.scaling.setAll(scale);
      m.label.setEnabled(distance < 42 && distance > 1);
    }
  }
  animate(p, t, moving, heading, action, wave) {
    this.stream(p);
    this.animateHero(this.player, p, t, moving, heading, action, wave);
    this.clouds.position.set(p.x + Math.sin(t * 0.03) * 4, 9, p.z);
    this.sun.position.set(p.x, 7, p.z);
    for (const { m, x, z, i, shadow } of this.animals) {
      const a = t * 0.37 + i * 3,
        px = x + Math.sin(a) * 1.25,
        pz = z + Math.cos(a);
      const h = this.top(Math.floor(px), Math.floor(pz), true) + 1;
      m.position.set(px, h + Math.abs(Math.sin(t * 3)) * 0.05, pz);
      shadow.position.set(px, h + 0.015, pz);
      m.rotation.y = a + Math.PI / 2;
    }
    for (const l of this.letters) {
      l.box.position.set(l.x + 0.5, l.y + 0.94 + Math.sin(t * 2.7 + l.x) * 0.12, l.z + 0.5);
      l.box.rotation.y = p.yaw + 0.14 * Math.sin(t * 2 + l.z);
      l.box.scaling.setAll(l.highlight ? 1.15 + Math.sin(t * 10) * 0.12 : 1);
    }
  }
  floor(x, y, z) {
    while (
      y > this.bottom &&
      !this.solid(Math.floor(x), Math.floor(y - 0.01), Math.floor(z)) &&
      this.get(Math.floor(x), Math.floor(y - 0.01), Math.floor(z)) !== WATER
    )
      y -= 0.25;
    return Math.floor(y - 0.01) + 1;
  }
}
