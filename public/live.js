import { landing, regionAt, blocked } from './movement.js';
import { playerHeaders, profile } from './profiles.js';

const interval = 80;
const round = (n) => Math.round(n * 1000) / 1000;

// Snap on travel. Use the shortest turn through the angle wrap on normal steps.
export function follow(p, target, dt) {
  const far = Math.hypot(p.x - target.x, p.y - target.y, p.z - target.z) > 4;
  const fraction = far ? 1 : 1 - Math.exp(-dt * 19);
  for (const axis of ['x', 'y', 'z']) p[axis] += (target[axis] - p[axis]) * fraction;
  const turn = target.heading - p.heading;
  p.heading += Math.atan2(Math.sin(turn), Math.cos(turn)) * fraction;
}

export function beside(map, friend, others, words, offset = 0) {
  const spots = [
    [2, 0],
    [-2, 0],
    [0, 2],
    [2, 2],
    [-2, 2],
    [0, -2],
    [2, -2],
    [-2, -2],
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1],
  ];
  // Simultaneous arrivals can see the same initial coordinates. Give each
  // outfit its own first choice before trying the other open spots.
  for (let i = 0; i < spots.length; i++) {
    const [dx, dz] = spots[(i + offset) % spots.length];
    const x = Math.floor(friend.x) + dx,
      z = Math.floor(friend.z) + dz;
    if (
      x < 0 ||
      z < 0 ||
      x >= map.size ||
      z >= map.size ||
      regionAt(map.rules.regions, x, z).words > words
    )
      continue;
    if (others.some((p) => Math.hypot(p.x - x - 0.5, p.z - z - 0.5) < 1.2)) continue;
    for (const y of [Math.floor(friend.y), Math.floor(friend.y) + 1, Math.floor(friend.y) - 1]) {
      if (map.solid(x, y - 1, z) && !blocked(map, x + 0.5, y, z + 0.5))
        return { x: x + 0.5, y, z: z + 0.5 };
    }
    const spot = landing(map, x, z);
    if (Math.abs(spot.y - friend.y) < 2) return { x: spot.x, y: spot.y, z: spot.z };
  }
  return null;
}

export function multiplayer(game, map, { pose, pin, worldChanged, relocate, notice }) {
  let active = false,
    connection,
    retryTimer,
    entering = false,
    hit = 0,
    wave = 0,
    waveTime = 0;
  let preferred = profile.name;
  const peers = new Map();
  const live = {
    me: null,
    players: [],
    offer: null,
    async farm(data) {
      if (!connection?.token) throw new Error('Join the island to farm.');
      return game.change({ ...data, type: 'farm', token: connection.token });
    },
    async trade(data) {
      if (!connection?.token) throw new Error('Join the island to trade.');
      await game.write('/api/trade', 'POST', { ...data, token: connection.token });
    },
    status: 'Joining…',
    hit() {
      hit++;
    },
    wave() {
      wave++;
      waveTime = 1.6;
    },
    spread(others = live.players.filter((p) => p.id !== live.me?.id)) {
      if (!others.some((p) => Math.hypot(p.x - game.p.x, p.z - game.p.z) < 1.2)) return;
      const point = beside(map, game.p, others, game.state.words, Math.max(0, (live.me?.slot ?? 0) - 1));
      if (point) relocate(point, game.p.yaw);
    },
    rename(value) {
      preferred = value.trim();
      if (connection) connection.name = preferred;
    },
    meet(id) {
      const friend = peers.get(id)?.goal;
      if (!friend) return notice('That player has left.');
      const point = beside(
        map,
        friend,
        live.players.filter((p) => p.id !== live.me.id),
        game.state.words,
      );
      if (!point) return notice('There is no open spot nearby.');
      relocate(point, Math.atan2(friend.x - point.x, friend.z - point.z));
      notice('Joined ' + friend.name);
    },
    frame(dt, t) {
      waveTime = Math.max(0, waveTime - dt);
      for (const peer of peers.values()) {
        follow(peer.pos, peer.goal, dt);
        peer.swing = Math.max(0, peer.swing - dt * 6);
        peer.wave = Math.max(0, peer.wave - dt);
        map.animateHero(
          peer.model,
          peer.pos,
          t,
          peer.goal.walking,
          peer.pos.heading,
          peer.swing,
          peer.wave,
        );
      }
      return waveTime;
    },
    start() {
      if (active) return;
      active = true;
      entering = true;
      connect();
    },
    stop() {
      active = false;
      clearTimeout(retryTimer);
      if (connection) disconnect(connection);
      waveTime = 0;
    },
  };

  function publish() {
    const incoming = live.offer && live.offer.recipient === live.me?.id;
    const text = incoming ? 'Trade!' : live.me ? live.players.length + ' online' : live.status;
    const button = document.querySelector('#online');
    button.textContent = text;
    button.parentElement.setAttribute('aria-label', incoming ? 'Players, new trade offer' : 'Players');
    button.parentElement.classList.toggle('connected', !!live.me);
    button.parentElement.classList.toggle('incoming', !!incoming);
    game.ui?.playersChanged();
  }
  function position() {
    const p = game.p;
    const { heading, walking } = pose();
    return {
      x: round(p.x),
      y: round(p.y),
      z: round(p.z),
      heading: round(Math.atan2(Math.sin(heading), Math.cos(heading))),
      walking,
      hit,
      wave,
    };
  }
  function send(body, options = {}) {
    const headers = { 'Content-Type': 'application/json' };
    if (body.type === 'join') Object.assign(headers, playerHeaders);
    if (pin()) headers['X-Letter-Quest-Pin'] = pin();
    return fetch('/api/live', { method: 'POST', headers, body: JSON.stringify(body), ...options });
  }
  function syncPlayers(c, packet) {
    if (packet.token) {
      c.token = packet.token;
      c.id = packet.you;
      c.timer = setInterval(() => update(c), interval);
    }
    const me = packet.players.find((p) => p.id === c.id);
    if (!me) throw new Error('Missing player');
    const offerChanged = packet.offer?.id !== live.offer?.id;
    const changed =
      offerChanged ||
      !live.me ||
      live.players.length !== packet.players.length ||
      packet.players.some(
        (p, i) =>
          p.name !== live.players[i].name ||
          p.id !== live.players[i].id ||
          regionAt(map.rules.regions, p.x, p.z) !==
            regionAt(map.rules.regions, live.players[i].x, live.players[i].z),
      );
    live.me = me;
    live.players = packet.players;
    live.offer = packet.offer;
    live.status = 'Connected';
    map.outfit(me.slot);
    for (const [id, peer] of peers) {
      if (!packet.players.some((p) => p.id === id)) {
        map.removeHero(peer.model);
        peers.delete(id);
        notice(peer.goal.name + ' left');
      }
    }
    for (const p of packet.players) {
      if (p.id === me.id) continue;
      let peer = peers.get(p.id);
      if (!peer) {
        peer = { model: map.hero(p.slot), pos: { ...p }, goal: p, swing: 0, wave: 0 };
        peers.set(p.id, peer);
        if (!packet.token) notice(p.name + ' joined');
      }
      map.nameTag(peer.model, p.name);
      if (p.hit !== peer.goal.hit) peer.swing = 1.4;
      if (p.wave !== peer.goal.wave) {
        peer.wave = 1.6;
        notice(p.name + ' waved!');
      }
      peer.goal = p;
    }
    if (entering) {
      entering = false;
      live.spread(packet.players.filter((p) => p.id < me.id));
    }
    if (changed) publish();
    if (packet.result && c.lastResult !== packet.result.id) {
      c.lastResult = packet.result.id;
      notice(packet.result.message, 3500);
    }
    if (offerChanged && live.offer?.recipient === me.id) {
      const sender = live.players.find((p) => p.id === live.offer.sender);
      notice(sender.name + ' sent a trade! Open Players to review.', 4800);
    }
    if (packet.revision > game.state.revision) worldChanged();
    if (packet.token) update(c);
  }
  async function update(c) {
    if (connection !== c || c.pending) return;
    const pos = position(),
      value = JSON.stringify(pos);
    if (value === c.last && c.name === undefined && performance.now() - c.sent < 2000) return;
    c.pending = true;
    c.last = value;
    c.sent = performance.now();
    const name = c.name;
    c.name = undefined;
    try {
      const res = await send(
        { type: 'move', token: c.token, pose: pos, name },
        { signal: c.controller.signal },
      );
      if (!res.ok) throw new Error('Player lost');
    } catch {
      if (connection === c) c.controller.abort();
    } finally {
      c.pending = false;
    }
  }
  function disconnect(c) {
    connection = null;
    c.controller.abort();
    clearInterval(c.timer);
    clearTimeout(c.timeout);
    if (c.token)
      send({ type: 'leave', token: c.token }, { keepalive: true }).catch(() => {
        /* Server expires disconnected tabs. */
      });
    for (const peer of peers.values()) map.removeHero(peer.model);
    peers.clear();
    live.players = [];
    live.me = null;
    live.offer = null;
    map.outfit(0);
    publish();
  }
  async function connect() {
    const c = (connection = { controller: new AbortController() });
    live.status = 'Joining…';
    publish();
    const watchdog = () => {
      clearTimeout(c.timeout);
      c.timeout = setTimeout(() => c.controller.abort(), 10000);
    };
    watchdog();
    try {
      const response = await send(
        { type: 'join', name: preferred, pose: position() },
        { signal: c.controller.signal },
      );
      if (!response.ok) {
        if (response.status === 409) {
          const { inUse } = await response.json();
          if (inUse && connection === c && entering) {
            game.title();
            game.ui.open('profiles');
            notice('This player is already online. Choose another player or add one.');
            return;
          }
          c.error = inUse ? 'Rejoining…' : 'Island full';
        }
        if (response.status === 403) c.error = 'Access denied';
        throw new Error('Could not join');
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      while (connection === c) {
        const { value, done } = await reader.read();
        if (done || connection !== c) break;
        watchdog();
        const lines = (buffer + decoder.decode(value, { stream: true })).split('\n');
        buffer = lines.pop();
        for (const line of lines) syncPlayers(c, JSON.parse(line));
      }
    } catch (error) {
      if (error.name !== 'AbortError' && !c.error) console.warn('Reconnecting to the island', error);
    } finally {
      if (connection === c) {
        live.status = c.error || 'Rejoining…';
        disconnect(c);
        if (active) retryTimer = setTimeout(connect, c.error ? 6000 : 1200);
      }
    }
  }
  window.addEventListener('pagehide', () => live.stop());
  window.addEventListener('pageshow', () => {
    if (game.playing) live.start();
  });
  return live;
}
