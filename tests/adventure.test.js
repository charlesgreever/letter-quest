import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { quests, spell, words, chains, hunt, readingPrompt, remainingTiles } from '../public/quests.js';
import { plantingSite } from '../public/farm.js';
import { step, aim, landing, letterSites } from '../public/movement.js';

const catalog = JSON.parse(fs.readFileSync(new URL('../public/catalog.json', import.meta.url)));

test('out-of-order pickups and repeated letters keep their sound positions', () => {
  const q = spell('sees');
  q.remaining.splice(1, 1);
  assert.deepEqual(remainingTiles(q), [0, 2, 3]);
  q.remaining.shift();
  assert.deepEqual(remainingTiles(q), [2, 3]);
  const swap = spell('pop', 'pot');
  assert.deepEqual(remainingTiles(swap), [2]);
  swap.remaining.pop();
  assert.deepEqual(remainingTiles(swap), []);
});

test('the reader separates cues and words and repeats whole words on demand', () => {
  assert.equal(readingPrompt(spell('sheep')), 'Spell the word. Sheep.');
  assert.equal(readingPrompt(spell('sheep'), true), 'Sheep. Sheep.');
  assert.equal(readingPrompt(spell('hen', 'han')), 'Change a, to e. Hen.');
  assert.equal(readingPrompt({ sentence: 'Is it a hen?' }, true), 'Is it a hen?');
});

test('planting selects the outlined soil, then avoids occupied and locked sites', () => {
  const map = {
    size: 10,
    rules: {
      farm: { reach: 7 },
      regions: [
        { start: 0, end: 5, north: 0, south: 10, words: 0 },
        { start: 5, end: 10, north: 0, south: 10, words: 3 },
      ],
    },
    top: () => 8,
    get: (x, y, z) => (z === 5 && x >= 4 ? 1 : 3),
    idx: (x) => x,
  };
  const p = { x: 4.5, y: 9, z: 3.5, yaw: 0 };
  const target = { x: 5, y: 8, z: 5 };
  assert.deepEqual(plantingSite(map, p, target, {}, 3), target);
  assert.deepEqual(plantingSite(map, p, target, {}, 0), { x: 4, y: 8, z: 5 });
  assert.equal(plantingSite(map, p, target, { 4: {} }, 0), undefined);
});

test('every bundled sentence is read and every word has a playable target', () => {
  for (const lesson of Object.values(catalog.lessons)) {
    const queue = quests(lesson);
    assert.deepEqual(
      queue.filter((q) => q.sentence).map((q) => q.sentence),
      lesson.sentences,
      lesson.id,
    );
    for (const q of queue.filter((q) => q.word)) {
      assert.ok(q.remaining.length > 0 && q.remaining.every((ch) => /^[a-z♥]$/.test(ch)), lesson.id);
      if (q.index >= 0) assert.deepEqual(q.remaining, [q.word[q.index]]);
    }
  }
});

test('a hunt includes both repeated letters and only unrelated extra letters', () => {
  const q = spell('book');
  const letters = hunt(q);
  assert.deepEqual(
    letters.filter((c) => q.word.includes(c)),
    [...q.word],
  );
  assert.equal(letters.length, 6);
  assert.deepEqual(hunt({ remaining: ['♥'], word: 'the' }), ['♥']);
});

test('one-letter changes offer a swap, other transitions spell a full word', () => {
  assert.deepEqual(spell('plum', 'glum').remaining, ['p']);
  for (const [before, after] of [
    ['herd', 'her'],
    ['moon', 'moo'],
    ['act', 'acting'],
    ['dove', 'none'],
    ['cat', 'cat'],
  ]) {
    assert.deepEqual(spell(after, before).remaining, [...after]);
  }
  assert.deepEqual(spell('June').remaining, [...'june']);
});

test('custom lesson parsing preserves duplicate chain steps and repeated letters', () => {
  assert.deepEqual(words('BOOK book, star!'), ['book', 'star']);
  assert.deepEqual(chains('cat > sat > cat\nsit, set'), [
    { steps: ['cat', 'sat', 'cat'] },
    { steps: ['sit', 'set'] },
  ]);
  assert.deepEqual(spell('book').remaining, ['b', 'o', 'o', 'k']);
});

const field = {
  size: 96,
  rules: {
    regions: [
      { start: 0, end: 28, words: 3 },
      { start: 28, end: 68, words: 0 },
      { start: 68, end: 96, words: 7 },
    ],
  },
  get: (x, y, z) => (y <= 8 ? 1 : 0),
  top: () => 8,
  solid: (x, y, z) => y <= 8,
};
test('locked borders stop walking and open when the word goal is reached', () => {
  const p = landing(field, 28, 44);
  let message;
  const move = (n) =>
    step(field, p, 0.03, { right: -1, forward: 0 }, false, n, (r) => (message = r.words));
  for (let i = 0; i < 10; i++) move(2);
  assert.equal(message, 3);
  assert.ok(p.x >= 28);
  for (let i = 0; i < 10; i++) move(3);
  assert.ok(p.x < 28);
});
test('a new quest never spawns a required letter across a locked border', () => {
  for (const x of [28, 48, 67]) {
    const p = landing(field, x, 44);
    p.yaw = x === 28 ? -Math.PI / 2 : Math.PI / 2;
    const sites = letterSites(field, p, 12, 0);
    assert.equal(new Set(sites.map((l) => [l.x, l.y, l.z].join())).size, 12);
    assert.ok(sites.every((l) => l.x >= 28 && l.x < 68));
  }
});
test('building places the selected item on the nearest facing surface', () => {
  const p = landing(field, 48, 32);
  const ground = aim(field, p, 5);
  assert.equal(ground.y, 8);
  assert.equal(ground.place.y, 9);
  const wall = { ...field, solid: (x, y, z) => z === 34 || y <= 8 };
  const hit = aim(wall, p, 5);
  assert.equal(hit.z, 34);
  assert.equal(hit.place.z, 33);
});

import { beside, follow } from '../public/live.js';

test('teammates move smoothly, turn the short way and snap when travelling', () => {
  const p = { x: 10, y: 9, z: 8, heading: 3.1 };
  const next = { x: 11, y: 10, z: 8, heading: -3.1 };
  follow(p, next, 1 / 60);
  assert.ok(p.x > 10 && p.x < 11 && p.y > 9 && p.y < 10);
  assert.ok(p.heading > 3.1);
  follow(p, { ...next, x: 64 }, 1 / 60);
  assert.equal(p.x, 64);
});

test('Meet chooses open ground without stacking players or crossing locked borders', () => {
  const friend = { x: 67.5, y: 9, z: 40.5 };
  const occupied = { x: 65.5, y: 9, z: 40.5 };
  const spot = beside(field, friend, [friend, occupied], 0);
  assert.ok(spot.x < 68);
  assert.equal(spot.y, 9);
  assert.ok(Math.hypot(spot.x - friend.x, spot.z - friend.z) >= 1.2);
  assert.notDeepEqual(spot, occupied);
});

test('walk, Meet and letters obey the southern border, including at cave depth', () => {
  const underground = {
    ...field,
    bottom: -24,
    get: (x, y) => (y <= -14 || y >= -7 ? 3 : 0),
    top: () => 12,
    solid: (x, y) => y <= -14 || y >= -7,
    rules: {
      regions: [
        { start: 0, end: 96, north: 0, south: 48, words: 0 },
        { start: 0, end: 96, north: 48, south: 96, words: 10 },
      ],
    },
  };
  const p = { ...landing(field, 32, 47), y: -13 };
  let locked;
  for (let i = 0; i < 10; i++)
    step(underground, p, 0.03, { right: 0, forward: 1 }, false, 9, (r) => (locked = r.words));
  assert.equal(locked, 10);
  assert.ok(p.z < 48);
  const sites = letterSites(underground, p, 8, 9);
  assert.equal(sites.length, 8);
  assert.ok(sites.every((l) => l.z < 48 && l.y === -13));
  assert.ok(beside(underground, p, [], 9).z < 48);
  assert.equal(aim(underground, p, 5).y, -14);
  for (let i = 0; i < 10; i++)
    step(underground, p, 0.03, { right: 0, forward: 1 }, false, 10, () => assert.fail());
  assert.ok(p.z > 48);
});
