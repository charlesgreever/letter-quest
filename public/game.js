import { Island } from './island.js';
import { block, icon } from './icons.js';
import { freeWords, spell, quests, shuffled, hunt, readingPrompt, remainingTiles } from './quests.js';
import { aim, blocked, camera, intersects, landing, letterSites, regionAt, step } from './movement.js';
import { panels } from './panels.js';
import { inputs } from './controls.js';
import { sound } from './audio.js';
import { multiplayer } from './live.js';
import { playerHeaders, startProfile, showProfile, expired } from './profiles.js';

const $ = (s) => document.querySelector(s);
const game = {
  playing: false,
  score: 0,
  best: Number(localStorage.getItem('lq_best')) || 0,
  slots: [2, 8, 3, 4, 9],
  selected: 2,
};
let map,
  rules,
  p,
  readInput,
  pin = '',
  toastTimer;
let quest,
  queue = [],
  nextTimer,
  holdQuest = false,
  target,
  near,
  mineLetter,
  swing = 0,
  heading = 0,
  elapsed = 0;
let busy = false,
  hintTime = 0,
  region = '',
  walk = false;

function notice(msg, ms = 1900) {
  clearTimeout(toastTimer);
  const node = $('#panel').open ? $('#status') : $('#toast');
  node.textContent = msg;
  if (node.id === 'toast') {
    node.hidden = false;
    toastTimer = setTimeout(() => (node.hidden = true), ms);
  }
}
let worldOffset = 0;
game.now = () => (performance.now() + worldOffset) / 1000;
function syncClock(response) {
  const seconds = Number(response.headers.get('X-World-Time'));
  if (seconds) worldOffset = seconds * 1000 - performance.now();
}
async function get(path) {
  const response = await fetch(path, { headers: path === '/api/world' ? playerHeaders : {} });
  syncClock(response);
  if (response.status === 401) expired();
  if (!response.ok) throw new Error('Could not read ' + path);
  return response.json();
}
game.write = async (path, method, data) => {
  if (game.pin && !pin) {
    pin = window.prompt('Enter the family PIN to save on this server.') || '';
    if (!pin) throw new Error('A PIN is needed to save.');
  }
  const headers = { 'Content-Type': 'application/json' };
  if (['/api/world', '/api/trade', '/api/profile'].includes(path)) Object.assign(headers, playerHeaders);
  if (pin) headers['X-Letter-Quest-Pin'] = pin;
  const r = await fetch(path, { method, headers, body: JSON.stringify(data) });
  syncClock(r);
  if (r.status === 401 && !['register', 'login'].includes(data.type)) expired();
  if (r.status === 403) {
    pin = '';
    throw new Error(
      game.pin ? 'Check your PIN and try again.' : 'Saving is only available on the home network.',
    );
  }
  const result = await r.json();
  if (!r.ok)
    throw Object.assign(new Error(result.error || 'The island changed. Try again.'), {
      conflict: r.status === 409 ? result : null,
    });
  return result;
};
function sync(state, initial = false) {
  if (!initial && state.revision <= game.state.revision) return;
  game.state = state;
  map.sync(state.edits, initial);
  map.farm.sync(state.farm, game.now());
  if (p && blocked(map, p.x, p.y, p.z)) {
    Object.assign(p, landing(map, Math.floor(p.x), Math.floor(p.z)));
  }
  if (map.letters.some((l) => map.solid(l.x, l.y, l.z) || !map.solid(l.x, l.y - 1, l.z))) scatter();
  $('#coins').innerHTML = icon('coin') + state.coins;
  $('#words').innerHTML = icon('star') + state.words;
  const nextArea = rules.regions.find((r) => r.words > state.words);
  $('#unlock').textContent = nextArea
    ? nextArea.words -
      state.words +
      (nextArea.words - state.words === 1 ? ' word to ' : ' words to ') +
      nextArea.name
    : 'All regions unlocked';
  slots();
  game.ui?.refresh();
}
// Serialize this browser's actions. Only rewards can safely be replayed on a
// newer revision: a changed block or item price needs a new player choice.
let writes = Promise.resolve();
game.change = (action) => {
  const run = async () => {
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        const state = await game.write('/api/world', 'POST', {
          ...action,
          revision: game.state.revision,
        });
        sync(state);
        return true;
      } catch (e) {
        if (!e.conflict) throw e;
        sync(e.conflict);
        if (action.type !== 'word') throw e;
      }
    }
    throw new Error('The island is busy. Try again.');
  };
  const result = writes.then(run);
  writes = result.catch(() => {});
  return result;
};
let refreshing = false;
async function refreshWorld() {
  if (refreshing || document.hidden) return;
  refreshing = true;
  try {
    const r = await fetch('/api/world?since=' + game.state.revision, { headers: playerHeaders });
    syncClock(r);
    if (r.status === 401) return expired();
    if (r.status === 204) return;
    if (!r.ok) throw new Error();
    sync(await r.json());
  } catch {
    notice('Connection lost. Reconnecting…');
  } finally {
    refreshing = false;
  }
}

function slots() {
  const bar = $('#hotbar');
  bar.replaceChildren();
  game.slots.forEach((id, i) => {
    const b = document.createElement('button');
    const [name, color] = rules.materials[id],
      count = game.state.inventory[id] || 0;
    b.innerHTML = '<small>' + (i + 1) + '</small>' + block(color) + '<b>' + count + '</b>';
    b.title = name + ' × ' + count;
    b.setAttribute('aria-label', b.title);
    b.classList.toggle('selected', id === game.selected);
    b.onclick = () => game.equip(id);
    bar.append(b);
  });
}
game.equip = (id) => {
  if (!game.slots.includes(id)) game.slots[game.slots.indexOf(game.selected)] = id;
  game.selected = id;
  slots();
  notice(rules.materials[id][0], 900);
};
function titleLabel() {
  const l = game.catalog.lessons[game.lesson];
  $('#activeLesson').textContent = l
    ? 'Lesson ' + l.id + '  •  ' + l.title
    : game.custom.length
      ? game.custom.length + ' practice words'
      : 'Free play';
}
game.choose = (id, list) => {
  game.lesson = id;
  game.custom = list;
  localStorage.setItem('lq_lesson', id);
  localStorage.setItem('lq_words', JSON.stringify(list));
  titleLabel();
  play();
};

let activeCue;
function showWord() {
  $('#instruction').textContent = quest.prompt;
  const row = $('#letters');
  row.replaceChildren();
  const left = remainingTiles(quest);
  [...quest.word].forEach((ch, i) => {
    const tile = document.createElement('i');
    tile.textContent = ch.toUpperCase();
    if (quest.remaining[0] === '♥') tile.className = 'heart';
    else if (!left.includes(i)) tile.className = 'got';
    else if (quest.index >= 0) tile.className = 'needed';
    row.append(tile);
  });
  if (activeCue) highlight(activeCue);
}

function highlight(cue) {
  activeCue = cue;
  const [, start, end, kind] = cue || [];
  const group = quest.word.slice(start, end).toUpperCase();
  const labels = {
    name: 'Letter name',
    team: group + ' together',
    sound: group + (end - start > 1 ? ' together' : ' sound'),
    silent: 'Silent ' + group,
    blend: 'Sound it out',
    word: 'Whole word',
  };
  $('#instruction').textContent = labels[kind] || quest.prompt;
  for (const row of [$('#letters'), $('#banner strong')])
    if (row)
      Array.from(row.children).forEach((tile, i) =>
        tile.classList.toggle('speaking', i >= start && i < end),
      );
}
function clearLetters() {
  map.letters.forEach((l) => l.remove());
  map.letters = [];
  near = mineLetter = null;
}
function scatter() {
  clearLetters();
  if (!quest?.remaining?.length) return;
  const letters = hunt(quest);
  const sites = letterSites(map, p, letters.length, game.state.words);
  sites.forEach(({ x, y, z }, i) => {
    const ch = letters[i];
    const l = map.letter(x, y, z, ch.toUpperCase(), ch === '♥');
    l.ch = ch;
    map.letters.push(l);
  });
}
function banner(title, subtitle) {
  const node = $('#banner');
  node.textContent = title;
  const sub = document.createElement('span');
  sub.textContent = subtitle;
  node.append(sub);
  node.hidden = false;
}
let narration = 0;
function finishReading(index) {
  clearTimeout(nextTimer);
  const ticket = ++narration;
  const earliest = performance.now() + 2200;
  game.phonics(quest.word, index, true, highlight).then(() => {
    if (ticket !== narration || !game.playing) return;
    nextTimer = setTimeout(next, Math.max(450, earliest - performance.now()));
  });
}
function readQuest(repeat = false) {
  if (holdQuest && quest.word) {
    game.stopSpeech();
    return finishReading(-1);
  }
  const text = readingPrompt(quest, repeat);
  if (!holdQuest) return game.speak(text);
  // Keep the sentence on screen through the end of the recording.
  const advance = (ms) => {
    clearTimeout(nextTimer);
    nextTimer = setTimeout(next, Math.max(4400, ms));
  };
  advance(text.length * 120);
  game.speak(text, (seconds) => advance(seconds * 1000 + 800));
}
function next() {
  narration++;
  game.stopSpeech();
  clearTimeout(nextTimer);
  clearLetters();
  $('#banner').hidden = true;
  holdQuest = false;
  if (!queue.length) {
    const set = game.custom.length
      ? game.custom
      : freeWords[Math.min(6, 3 + Math.floor(game.score / 500))];
    queue = shuffled(set).map((w) => spell(w));
  }
  quest = queue.shift();
  hintTime = 0;
  if (quest.sentence) {
    holdQuest = true;
    $('#instruction').textContent = 'Read together';
    $('#letters').replaceChildren();
    banner(quest.sentence, 'Read it!');
    readQuest();
    return;
  }
  scatter();
  showWord();
  readQuest();
}
async function reward(completed) {
  const word = completed.word;
  const old = game.state.words;
  try {
    await game.change({ type: 'word', word });
    if (game.playing && quest === completed)
      $('#banner span').textContent = 'Well done!  +' + rules.reward + ' coins';
    const area = rules.regions.find((r) => r.words > old && r.words <= game.state.words);
    const gear = Object.values(rules.gear).find((g) => g.words > old && g.words <= game.state.words);
    if (area || gear) notice((area || gear).name + ' unlocked!', 3600);
  } catch (e) {
    notice('Reward not saved. ' + e.message, 4200);
  }
}
function collect(l) {
  l.remove();
  map.letters.splice(map.letters.indexOf(l), 1);
  const slot = quest.remaining.indexOf(l.ch);
  if (slot < 0) {
    game.chime(180);
    notice('Try a letter in ' + quest.word.toUpperCase());
    return;
  }
  const index = l.ch === '♥' ? -1 : remainingTiles(quest).find((i) => quest.word[i] === l.ch);
  quest.remaining.splice(slot, 1);
  game.score += 20;
  near = null;
  showWord();
  if (quest.remaining.length) {
    game.chime(610);
    game.phonics(quest.word, index, false, highlight);
    if (!map.letters.length) scatter();
    return;
  }
  game.score += 50;
  game.best = Math.max(game.best, game.score);
  localStorage.setItem('lq_best', String(game.best));
  holdQuest = true;
  clearLetters();
  game.chime(493, true);
  banner('', 'Well done!');
  const word = document.createElement('strong');
  for (const ch of quest.word.toUpperCase()) {
    const tile = document.createElement('i');
    tile.textContent = ch;
    word.append(tile);
  }
  $('#banner').prepend(word);
  finishReading(index);
  celebrate();
  reward(quest);
}
function celebrate() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  for (let i = 0; i < 32; i++) {
    const bit = document.createElement('i');
    bit.className = 'confetti';
    bit.style.background = ['#ffca36', '#6ee95a', '#ff7364', '#fff6cb'][i % 4];
    $('#hud').append(bit);
    const dx = (Math.random() - 0.5) * 75;
    const arc = 9 + Math.random() * 26;
    bit.animate(
      [
        { transform: 'translate(0,0)' },
        { transform: 'translate(' + dx * 0.65 + 'vw,-' + arc + 'vh) rotate(270deg)', offset: 0.35 },
        { transform: 'translate(' + dx + 'vw,40vh) rotate(750deg)', opacity: 0 },
      ],
      950 + Math.random() * 650,
    ).onfinish = () => bit.remove();
  }
}
function hint() {
  if (holdQuest) return;
  if (!map.letters.length || (near && near.d > 15)) scatter();
  if (!near) {
    notice('Look ahead for the glowing letters');
    return;
  }
  p.yaw = Math.atan2(near.x + 0.5 - p.x, near.z + 0.5 - p.z);
  p.pitch = 0.24;
  hintTime = 4;
  game.speakHint(near.ch === '♥' ? 'Find the heart' : 'Look for the glowing letter ' + near.ch);
}
function targets() {
  const reach = game.state.gear.includes('pick') ? 7 : 5;
  target = aim(map, p, reach);
  near = mineLetter = null;
  for (const l of map.letters) {
    l.highlight = false;
    l.d = Math.hypot(l.x + 0.5 - p.x, l.y - p.y, l.z + 0.5 - p.z);
    if (l.d < reach - 0.8 && (!mineLetter || l.d < mineLetter.d)) mineLetter = l;
    if (quest.remaining?.includes(l.ch) && (!near || l.d < near.d)) near = l;
  }
  $('#bearing').hidden = !near;
  if (near) {
    near.highlight = hintTime > 0;
    const a = Math.atan2(near.x + 0.5 - p.x, near.z + 0.5 - p.z) - p.yaw;
    $('#arrow').style.transform = 'rotate(' + (a - Math.PI / 2) + 'rad)';
    $('#distance').textContent = Math.ceil(near.d) + ' away';
  }
  map.cursor.setEnabled(!!target && !mineLetter);
  if (target) map.cursor.position.set(target.x + 0.5, target.y + 0.5, target.z + 0.5);
  const label = mineLetter
    ? 'Mine  ' + mineLetter.ch.toUpperCase()
    : target
      ? rules.materials[target.id][0]
      : '';
  if ($('#target').textContent !== label) $('#target').textContent = label;
}
game.hit = async (type) => {
  if (busy || !game.playing || $('#panel').open) return;
  targets();
  swing = 1.4;
  game.live.hit();
  if (type === 'mine' && mineLetter) {
    collect(mineLetter);
    return;
  }
  const hit = type === 'build' ? target?.place : target;
  if (!hit) {
    notice('Look down at a block first', 900);
    return;
  }
  const { x, y, z } = hit;
  if (type === 'build') {
    if (
      intersects(p, x, y, z) ||
      game.live.players.some((other) => other.id !== game.live.me?.id && intersects(other, x, y, z)) ||
      map.letters.some((l) => l.x === x && l.z === z && l.y === y)
    ) {
      notice('Choose an open spot');
      return;
    }
    if (!game.state.inventory[game.selected]) {
      notice('No ' + rules.materials[game.selected][0].toLowerCase() + ' left. Check the bag.');
      return;
    }
  }
  busy = true;
  try {
    const id = type === 'build' ? game.selected : [1, 19].includes(target.id) ? 2 : target.id;
    const before = game.state.inventory[id] || 0;
    await game.change({ type, x, y, z, item: id });
    game.chime(type === 'mine' ? 144 : 239);
    notice(
      (type === 'mine' ? '+' + (game.state.inventory[id] - before) + ' ' : 'Built • ') +
        rules.materials[id][0],
      800,
    );
  } catch (e) {
    notice(e.message);
  } finally {
    busy = false;
  }
};
function moveTo(r) {
  game.p = p = landing(map, r.x, r.z);
  heading = 0;
  region = '';
}
game.travel = (r) => {
  moveTo(r);
  p.firstPerson = $('#view').classList.contains('on');
  if (r.words) {
    p.yaw = Math.PI / 2;
    heading = p.yaw;
  }
  game.live.spread();
  if (!game.playing) play();
  else scatter();
  notice(r.name);
};
game.title = () => {
  narration++;
  game.live.stop();
  clearTimeout(nextTimer);
  clearLetters();
  game.stopSpeech();
  game.playing = false;
  $('#hud').hidden = true;
  $('#title').hidden = false;
  $('#view').classList.remove('on');
  moveTo(rules.regions[0]);
  titleLabel();
};
game.view = () => {
  p.firstPerson = !p.firstPerson;
  p.pitch = p.firstPerson ? -0.015 : 0.32;
  $('#view').classList.toggle('on', p.firstPerson);
  notice(p.firstPerson ? 'First person' : 'Third person', 950);
};
game.retryPin = () => {
  const value = window.prompt('Enter the family PIN to join the island.');
  if (!value) return;
  pin = value;
  game.live.stop();
  game.live.start();
};
function play() {
  if (game.pin && !pin) {
    pin = window.prompt('Enter the family PIN to save on this server.') || '';
    if (!pin) {
      notice('A PIN is needed for the shared world.');
      return;
    }
  }
  game.playing = true;
  $('#hud').hidden = false;
  $('#title').hidden = true;
  p.pitch = p.firstPerson ? -0.015 : 0.32;
  p.yaw = 0;
  heading = 0;
  game.score = 0;
  game.chime();
  const lesson = game.catalog.lessons[game.lesson];
  queue = lesson ? quests(lesson) : [];
  next();
  game.live.start();
}
function frame() {
  const dt = Math.min(0.038, map.engine.getDeltaTime() / 1000);
  elapsed += dt;
  hintTime -= dt;
  walk = false;
  if (game.playing && !$('#panel').open) {
    const input = readInput(dt);
    walk = !!(input.right || input.forward);
    if (walk) heading = p.yaw + Math.atan2(input.right, input.forward);
    step(map, p, dt, input, game.state.gear.includes('boots'), game.state.words, (r) => {
      notice('Spell ' + (r.words - game.state.words) + ' more to enter ' + r.name, 1200);
    });
    const r = regionAt(rules.regions, p.x, p.z);
    if (region !== r.name) {
      region = r.name;
      $('#region').innerHTML = icon('map') + region;
    }
    targets();
  } else if (!game.playing) {
    p.pitch = 0.025;
    heading = Math.PI - 0.22;
    p.yaw = Math.sin(elapsed * 0.13) * 0.085;
    map.cursor.setEnabled(false);
  }
  swing = Math.max(0, swing - dt * 6);
  camera(map, p, game.playing);
  const wave = game.live.frame(dt, elapsed);
  map.animate(p, elapsed, walk, heading, swing, wave);
  map.farm.animate(p, elapsed, game.now(), game.playing);
  map.scene.render();
}
async function start() {
  startProfile();
  for (const el of document.querySelectorAll('[data-icon]'))
    el.insertAdjacentHTML('afterbegin', icon(el.dataset.icon));
  const [initial, terrain, catalog, shared, voiceData] = await Promise.all([
    get('/api/world'),
    fetch('/api/terrain').then((r) => r.arrayBuffer()),
    get('/api/lessons').catch(() => get('/catalog.json')),
    get('/api/words').catch(() => null),
    get('/api/voices').catch(() => ({ voices: [{ id: 'teacher', label: 'Teacher' }] })),
  ]);
  showProfile(initial.account);
  rules = game.rules = initial.rules;
  if (terrain.byteLength !== rules.size ** 2 * rules.height) throw new Error('Island data unavailable.');
  game.pin = initial.pin;
  game.voices = voiceData.voices;
  game.catalog = catalog;
  const choice = localStorage.getItem('lq_lesson');
  game.lesson = choice ?? (shared?.words.length ? '' : '39b');
  game.custom = game.lesson
    ? []
    : (shared?.words ?? JSON.parse(localStorage.getItem('lq_words') || '[]'));
  sound(game);
  map = new Island($('#game'), rules, new Uint8Array(terrain));
  game.land = map;
  game.target = () => target;
  game.overview = (canvas) => map.overview(canvas, p, game.state.words);
  sync(initial.world, true);
  readInput = inputs(game);
  game.live = multiplayer(game, map, {
    pose: () => ({ heading, walking: walk }),
    pin: () => pin,
    worldChanged: refreshWorld,
    notice,
    relocate(point, yaw) {
      Object.assign(p, point, { yaw, vy: 0, grounded: true });
      heading = yaw;
      scatter();
    },
  });
  game.ui = panels(game);
  game.title();
  $('#play').innerHTML = icon('play') + 'Play';
  $('#play').disabled = false;
  $('#play').onclick = play;
  $('#hint').onclick = hint;
  $('#view').onclick = game.view;
  $('#say').onclick = () => readQuest(true);
  map.engine.runRenderLoop(frame);
  setInterval(refreshWorld, 2400);
  document.addEventListener('visibilitychange', refreshWorld);
  if (sessionStorage.getItem('lq_signin')) {
    sessionStorage.removeItem('lq_signin');
    game.ui.open('profiles');
    notice('Log in again to open your saved bag.');
  } else if (location.hash === '#play' || new URLSearchParams(location.search).get('play') === '1')
    play();
}
start().catch((e) => {
  console.error(e);
  $('#play').textContent = 'Try again';
  $('#play').disabled = false;
  $('#play').onclick = () => location.reload();
  $('#activeLesson').textContent = 'Could not start the island. ' + e.message;
});
