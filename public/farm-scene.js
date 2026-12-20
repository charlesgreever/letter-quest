import { TransformNode } from './vendor/babylon.js';

// Farm objects share the terrain material and use the server clock for growth and grazing.
export class FarmScene {
  constructor(map, Geometry) {
    this.map = map;
    this.Geometry = Geometry;
    this.rules = map.rules.farm;
    this.models = new Map();
    this.talk = document.querySelector('#talk');
    this.button = document.querySelector('#farm');
  }
  part(parent, boxes, y = 0, z = 0) {
    const geo = new this.Geometry();
    for (const box of boxes) geo.box(...box);
    const m = geo.mesh(this.map.scene, this.map.flat, 'farm');
    m.parent = parent;
    m.position.set(0, y, z);
    return m;
  }
  crop(root, plot, stage) {
    const ripe = stage === 3;
    const boxes = [[0, 0.006, 0, 1, 0.055, 1, plot.watered ? '542f26' : '945030']];
    for (let i = -1; i <= 1; i++) {
      const x = i * 0.31;
      boxes.push([x, 0.058, 0, 0.25, 0.06, 0.96, plot.watered ? '754230' : 'b36a3d']);
      for (const j of [-1, 1]) {
        const z = j * 0.21 + i * 0.04;
        const h = 0.14 + stage * 0.15 + 0.05 * j;
        const green = ripe && plot.kind === 'wheat' ? 'e99c1a' : '579e26';
        boxes.push(
          [x, 0.1, z, 0.07, h, 0.07, green],
          [x + 0.06, 0.1 + h * 0.4, z, 0.14, 0.08, 0.09, '8fcf38'],
        );
        if (plot.kind === 'carrot') {
          boxes.push([x - 0.055, 0.19, z, 0.075, 0.16 + 0.06 * stage, 0.08, '40912c']);
          if (stage > 1) boxes.push([x, 0.1, z, 0.19, ripe ? 0.23 : 0.11, 0.17, 'ff7921']);
        } else if (stage > 0) {
          if (plot.kind === 'corn') boxes.push([x - 0.07, 0.15 + h * 0.4, z, 0.16, 0.12, 0.1, '6bb12a']);
          boxes.push([
            x,
            0.1 + h,
            z,
            0.12,
            0.14 + stage * 0.04,
            0.13,
            ripe ? (plot.kind === 'corn' ? 'ffbf13' : 'ffd553') : 'a7cd4d',
          ]);
        }
      }
    }
    this.part(root, boxes);
    root.position.set(plot.x + 0.5, plot.y + 1, plot.z + 0.5);
  }
  animal(root, kind, wild, mine) {
    const cow = kind === 'cow',
      hen = kind === 'hen';
    const fur = cow ? 'f7eee2' : hen ? 'fff6c9' : 'fff9ed';
    const face = cow ? '82422c' : hen ? fur : '6d4230';
    const body = [],
      head = [];
    root.legs = [];
    if (hen) {
      body.push([0, 0.21, 0, 0.51, 0.39, 0.58, fur], [0, 0.49, -0.29, 0.23, 0.21, 0.16, 'dc7e39']);
      head.push(
        [0, 0, 0, 0.34, 0.38, 0.33, fur],
        [0, 0.38, 0, 0.09, 0.12, 0.2, 'd53932'],
        [0, 0.13, 0.22, 0.19, 0.08, 0.17, 'ff9d15'],
        [0, 0.01, 0.19, 0.09, 0.12, 0.08, 'e5382d'],
      );
    } else {
      body.push([0, 0.36, 0, 0.84, 0.66, 1.12, fur], [0, 0.73, -0.58, 0.17, 0.17, 0.15, face]);
      head.push([0, 0, 0, 0.56, 0.48, 0.49, face], [0, 0.41, 0, 0.6, 0.17, 0.54, fur]);
      if (cow) {
        body.push(
          [0.09, 0.34, 0, 0.31, 0.14, 0.3, 'efaaa4'],
          [0.19, 0.73, -0.29, 0.52, 0.31, 0.42, face],
          [-0.23, 0.41, 0.15, 0.4, 0.38, 0.43, face],
        );
        head.push([0, -0.04, 0.24, 0.49, 0.21, 0.13, 'f69185']);
      }
    }
    for (const side of [-1, 1]) {
      if (hen) body.push([side * 0.255, 0.28, 0, 0.11, 0.26, 0.43, 'efc47f']);
      else {
        head.push([side * 0.33, 0.24, 0, 0.17, 0.12, 0.15, face]);
        if (cow)
          head.push(
            [side * 0.24, 0.51, -0.1, 0.09, 0.21, 0.1, 'f4dca9'],
            [side * 0.12, 0.06, 0.31, 0.055, 0.045, 0.03, face],
          );
      }
      head.push([
        side * (hen ? 0.095 : 0.155),
        hen ? 0.23 : 0.26,
        hen ? 0.167 : 0.247,
        0.065,
        0.087,
        0.035,
        '202539',
      ]);
      for (const end of hen ? [0] : [-1, 1]) {
        const leg = this.part(
          root,
          hen
            ? [
                [side * 0.115, -0.22, 0.025, 0.055, 0.24, 0.07, 'e27719'],
                [side * 0.115, -0.23, 0.07, 0.08, 0.05, 0.13, 'ffad22'],
              ]
            : [
                [side * 0.25, -0.4, 0, 0.17, 0.43, 0.18, face],
                [side * 0.25, -0.4, 0, 0.18, 0.1, 0.19, '3a2621'],
              ],
          hen ? 0.23 : 0.4,
          end * 0.35,
        );
        root.legs.push(leg);
      }
    }
    if (!wild) {
      const w = hen ? 0.44 : 0.86;
      body.push(
        [0, hen ? 0.47 : 0.39, hen ? 0.2 : 0.48, w, hen ? 0.1 : 0.62, 0.11, mine ? '26b7c0' : 'c981d5'],
        [0, hen ? 0.4 : 0.34, hen ? 0.28 : 0.55, 0.14, 0.14, 0.09, 'ffb82b'],
      );
    }
    this.part(root, body);
    root.head = this.part(root, head, hen ? 0.48 : 0.56, hen ? 0.27 : 0.58);
    root.shadow = this.map.shadow(hen ? 0.66 : 1);
    root.scale = cow ? 1.14 : 1;
  }
  villager(root, person, slot) {
    const coat = person.color,
      skin = ['cb8051', 'f6b786', 'a96342', 'ffd09e', 'dc8e63', 'a46642'][slot];
    const boxes = [
      [0, 0.38, 0, 0.62, 0.76, 0.43, coat],
      [0, 0.47, 0.227, 0.42, 0.48, 0.06, 'fff4cf'],
      [0, 0.53, 0.26, 0.35, 0.17, 0.04, 'ca8146'],
      [0, 1.12, 0, 0.6, 0.55, 0.51, skin],
      [0, 1.47, 0, 0.63, 0.19, 0.56, '562c25'],
      [0, 1.27, 0.28, 0.13, 0.1, 0.09, skin],
      [0, 1.61, 0, 0.9, 0.09, 0.76, slot % 2 ? '754131' : 'ffcb54'],
      [0, 1.7, 0, 0.57, 0.2, 0.54, slot % 2 ? coat : 'e39622'],
      [0, 1.71, 0, 0.59, 0.065, 0.56, coat],
    ];
    for (const s of [-1, 1])
      boxes.push(
        [s * 0.17, 0, 0, 0.24, 0.42, 0.31, '443645'],
        [s * 0.17, 0, 0.06, 0.25, 0.16, 0.36, '64351f'],
        [s * 0.16, 1.34, 0.26, 0.073, 0.088, 0.035, '2d2335'],
        [s * 0.22, 1.26, 0.26, 0.09, 0.04, 0.02, 'ed735a'],
      );
    boxes.push([-0.39, 0.66, 0, 0.19, 0.43, 0.27, coat], [-0.39, 0.56, 0, 0.19, 0.18, 0.21, skin]);
    this.part(root, boxes);
    root.arm = this.part(
      root,
      [
        [0.39, -0.39, 0, 0.19, 0.43, 0.26, coat],
        [0.39, -0.53, 0, 0.18, 0.18, 0.2, skin],
      ],
      1.05,
    );
    root.shadow = this.map.shadow(1);
    root.slot = slot;
    this.map.nameTag(root, person.name + ' · ' + person.role);
  }
  sync(farm, now) {
    this.data = farm;
    this.lastSecond = Math.floor(now);
    const keep = new Set();
    const ensure = (key, row, version, init) => {
      keep.add(key);
      let model = this.models.get(key);
      if (!model || model.version !== version) {
        if (model) this.remove(model);
        const root = new TransformNode(key, this.map.scene);
        init(root);
        model = { root, version };
        this.models.set(key, model);
      }
      model.row = row;
      model.ground = this.map.top(row.x, row.z) + 1;
    };
    for (const [id, plot] of Object.entries(farm.plots)) {
      const fraction = (now - plot.planted) / Math.max(1, plot.ready - plot.planted);
      const stage = now >= plot.ready ? 3 : Math.max(0, Math.floor(3 * fraction));
      ensure('plot' + id, plot, plot.kind + stage + plot.watered, (r) => this.crop(r, plot, stage));
    }
    this.rules.wild.forEach((a, i) => {
      if ((farm.respawn[i] || 0) <= now)
        ensure('wild' + i, a, i, (r) => this.animal(r, a.kind, true, false));
    });
    for (const [id, a] of Object.entries(farm.animals))
      ensure('pet' + id, a, Number(id), (r) => this.animal(r, a.kind, false, a.mine));
    Object.values(this.rules.traders).forEach((person, i) =>
      ensure('npc' + i, person, i, (r) => this.villager(r, person, i)),
    );
    for (const [key, model] of this.models)
      if (!keep.has(key)) {
        this.remove(model);
        this.models.delete(key);
      }
    this.button.classList.toggle(
      'ripe',
      Object.values(farm.plots).some((p) => p.mine && p.ready <= now),
    );
  }
  remove({ root }) {
    root.label?.dispose(false, true);
    root.shadow?.dispose(false, true);
    root.dispose();
  }
  animate(p, t, now, playing) {
    if (Math.floor(now) !== this.lastSecond) this.sync(this.data, now);
    let talk = false;
    for (const { root: r, row, version, ground: y } of this.models.values()) {
      const x = row.x + 0.5,
        z = row.z + 0.5;
      if (!r.shadow) {
        r.setEnabled(Math.hypot(p.x - x, p.z - z) < 42);
        continue;
      }
      const d = Math.hypot(x - p.x, y - p.y, z - p.z);
      const show = d < 42;
      r.setEnabled(show);
      r.shadow.setEnabled(show);
      if (r.label) r.label.setEnabled(playing && d < 12);
      if (!show) continue;
      if (r.arm) {
        talk ||= d <= this.rules.reach;
        r.position.set(x, y, z);
        r.label.position.set(x, y + 2.25 + 0.035 * Math.sin(t * 2), z);
        r.label.scaling.setAll(Math.max(0.8, d * 0.14));
        r.rotation.y = d < 9 ? Math.atan2(p.x - x, p.z - z) : Math.PI;
        r.arm.rotation.x =
          d < 6 && Math.sin(t * 1.7 + version) > 0.25 ? -2.25 + 0.35 * Math.sin(t * 8) : -0.28;
      } else {
        const a = now * 0.63 + version * 2.4;
        const size = r.scale * (row.grown > now ? 0.58 : 1);
        r.scaling.setAll(size);
        r.shadow.scaling.setAll(size);
        const walk = Math.sin(a * 0.47) > 0.05;
        const angle = a + Math.sin(a * 2) * 0.4;
        r.position.set(x + 0.32 * Math.sin(angle), y, z + 0.32 * Math.cos(angle));
        r.rotation.y = angle + Math.PI / 2;
        r.head.rotation.x = 0.06 + (walk ? 0.05 * Math.sin(a * 6) : 0.54 + 0.19 * Math.sin(a * 5));
        r.legs.forEach(
          (leg, i) => (leg.rotation.x = (i === 1 || i === 2 ? -1 : 1) * Math.sin(a * 7) * 0.27),
        );
      }
      r.shadow.position.set(r.position.x, y + 0.015, r.position.z);
    }
    this.talk.hidden = !talk;
  }
}
