export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const regionAt = (regions, x, z) =>
  regions.find((r) => x >= r.start && x < r.end && z >= (r.north ?? 0) && z < (r.south ?? Infinity));
const cellsAround = [-0.27, 0.27];

export function intersects(p, x, y, z) {
  return (
    Math.abs(p.x - x - 0.5) < 0.78 && Math.abs(p.z - z - 0.5) < 0.78 && p.y < y + 1 && p.y + 1.84 > y
  );
}

export function blocked(map, x, y, z) {
  for (const dx of cellsAround)
    for (const dz of cellsAround) {
      const i = Math.floor(x + dx),
        j = Math.floor(z + dz);
      if (i < 0 || j < 0 || i >= map.size || j >= map.size || y < (map.bottom ?? 0) + 1) return true;
      for (let k = Math.floor(y + 0.001); k <= Math.floor(y + 1.83); k++)
        if (map.solid(i, k, j)) return true;
    }
  return false;
}

export function landing(map, x, z) {
  const y = map.top(x, z);
  return {
    x: x + 0.5,
    z: z + 0.5,
    y: y + (map.get(x, y, z) === 7 ? 0.55 : 1),
    vy: 0,
    yaw: 0,
    pitch: 0.24,
    grounded: true,
  };
}

export function step(map, p, dt, input, boots, words, locked) {
  let { right, forward, jump } = input;
  const amount = Math.max(1, Math.hypot(right, forward));
  const speed = ((boots ? 7.3 : 5.25) * dt) / amount;
  const dx = (Math.cos(p.yaw) * right + Math.sin(p.yaw) * forward) * speed;
  const dz = (Math.cos(p.yaw) * forward - Math.sin(p.yaw) * right) * speed;
  function move(x, z) {
    const next = regionAt(map.rules.regions, x, z);
    if (!next) return;
    if (next.words > words) return locked(next);
    if (blocked(map, x, p.y, z)) {
      if (!p.grounded || blocked(map, x, p.y + 1, z) || blocked(map, p.x, p.y + 1, p.z)) return;
      p.y += 1;
    }
    p.x = x;
    p.z = z;
  }
  if (dx) move(p.x + dx, p.z);
  if (dz) move(p.x, p.z + dz);
  if (jump && p.grounded) {
    p.vy = boots ? 10.8 : 8.8;
    p.grounded = false;
  }
  p.vy = Math.max(-20, p.vy - 23 * dt);
  const y = p.y + p.vy * dt;
  if (blocked(map, p.x, y, p.z)) {
    if (p.vy <= 0) {
      p.y = Math.floor(y + 0.001) + 1;
      p.grounded = true;
    }
    p.vy = 0;
  } else {
    p.y = y;
    p.grounded = false;
  }
  const x = Math.floor(p.x),
    z = Math.floor(p.z);
  if (map.get(x, Math.floor(p.y + 0.44), z) === 7 && p.vy < 0) {
    p.y = Math.floor(p.y + 0.44) + 0.56;
    p.vy = 0;
    p.grounded = true;
  }
}

// The last empty voxel before the hit is the only face the player can build on.
export function aim(map, p, reach) {
  let place = null;
  const tilt = clamp(p.pitch + 0.32, -0.8, 1.5),
    flat = Math.cos(tilt);
  for (let t = 0; t <= reach; t += 0.045) {
    const x = Math.floor(p.x + Math.sin(p.yaw) * flat * t),
      z = Math.floor(p.z + Math.cos(p.yaw) * flat * t);
    const y = Math.floor(p.y + 1.48 - Math.sin(tilt) * t);
    if (x < 0 || z < 0 || x >= map.size || z >= map.size || y < (map.bottom ?? 0)) break;
    if (map.solid(x, y, z)) return { x, y, z, id: map.get(x, y, z), place };
    place = { x, y, z };
  }
  return null;
}

export function camera(map, p, playing) {
  const sin = Math.sin(p.yaw),
    cos = Math.cos(p.yaw),
    tilt = p.pitch;
  const eye = p.y + 1.44;
  // Leave room for a teammate on either side of the player on tall phones.
  const portrait = playing && map.engine.getRenderWidth() < 0.75 * map.engine.getRenderHeight();
  map.cam.fov = portrait ? 1.32 : 1.04;
  const shoulder = !playing ? 0 : portrait ? 0.21 : 0.33;
  const distance = !playing ? 6.65 : p.firstPerson ? 0 : portrait ? 7.5 : 5.9;
  let d = 0.05;
  while (d < distance) {
    const x = Math.floor(p.x - sin * d + cos * shoulder * d),
      z = Math.floor(p.z - cos * d - sin * shoulder * d);
    if (map.solid(x, Math.floor(eye + Math.tan(tilt) * d), z)) break;
    d += 0.1;
  }
  d = Math.max(0.03, d - 0.22);
  map.player.setEnabled(d > 0.84);
  map.cam.position.set(
    p.x - sin * d + cos * shoulder * d,
    eye + Math.tan(tilt) * d,
    p.z - cos * d - sin * shoulder * d,
  );
  map.cam.rotation.set(
    d > 0.84 ? tilt - 0.07 : tilt + 0.32,
    p.yaw - (d > 0.84 ? shoulder * (portrait ? 0.94 : 0.64) : 0),
    0,
  );
}

export function letterSites(map, p, count, words) {
  const used = [],
    sin = Math.sin(p.yaw),
    cos = Math.cos(p.yaw);
  function candidate(side, dist, spacing) {
    const x = Math.floor(p.x + side * cos + dist * sin),
      z = Math.floor(p.z - side * sin + dist * cos);
    if (
      x < 1 ||
      x >= map.size - 1 ||
      z < 1 ||
      z >= map.size - 1 ||
      regionAt(map.rules.regions, x, z).words > words
    )
      return;
    if (used.some((l) => Math.hypot(x - l.x, z - l.z) < spacing)) return;
    // Find a walkable floor near the reader's level, including under a cave roof.
    for (const offset of [0, -1, 1, -2, 2, -3, 3]) {
      const y = Math.floor(p.y) + offset;
      if (![1, 2, 3, 6, 8, 12, 19, 22, 24, 28, 29, 30].includes(map.get(x, y - 1, z))) continue;
      if (map.get(x, y, z) || map.get(x, y + 1, z)) continue;
      used.push({ x, z, y });
      return;
    }
  }
  for (let i = 0; i < count; i++) {
    const col = i % 4,
      slots = Math.min(count - 4 * Math.floor(i / 4), 4);
    candidate((col - (slots - 1) * 0.5) * 2.7, 5 + Math.floor(i / 4) * 3.6 + (col % 2) * 1.4, 2);
  }
  for (let n = 0; n < 160 && used.length < count; n++) {
    const r = 4 + Math.floor(n / 16);
    candidate(r * Math.cos(n * 2.4), r * Math.sin(n * 2.4), n < 100 ? 2 : 1);
  }
  // Underground, in a dense forest, or inside a player's own structure, use
  // open spaces near the player rather than leaving a word impossible to finish.
  for (let r = 1; r <= 16 && used.length < count; r++)
    for (let i = -r; i <= r && used.length < count; i++) {
      const x = Math.floor(p.x + i),
        z = Math.floor(p.z + r * (i % 2 ? 1 : -1)),
        y = Math.floor(p.y);
      if (
        x < 0 ||
        x >= map.size ||
        z < 0 ||
        z >= map.size ||
        regionAt(map.rules.regions, x, z).words > words
      )
        continue;
      if (!used.some((l) => l.x === x && l.z === z) && !map.solid(x, y, z)) used.push({ x, y, z });
    }
  return used;
}
