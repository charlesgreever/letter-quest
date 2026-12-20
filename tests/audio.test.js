import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sound } from '../public/audio.js';

// Advance the player by firing actual media events, without wall-clock waits.
function player(t) {
  const clips = [],
    requests = [];
  class FakeAudio {
    constructor() {
      clips.push(this);
      this.currentTime = 0;
      this.duration = 1;
    }
    play() {
      this.onloadedmetadata?.();
      return Promise.resolve();
    }
    pause() {
      this.paused = true;
    }
  }
  const globals = {
    Audio: FakeAudio,
    localStorage: { getItem: () => null, setItem() {} },
    window: {},
    cancelAnimationFrame() {},
  };
  t.after(() => game.stopSpeech());
  for (const [key, value] of Object.entries(globals)) {
    const original = Object.getOwnPropertyDescriptor(globalThis, key);
    Object.defineProperty(globalThis, key, { value, configurable: true });
    t.after(() => {
      if (original) Object.defineProperty(globalThis, key, original);
      else delete globalThis[key];
    });
  }
  t.mock.method(globalThis, 'fetch', async (url) => {
    requests.push(new URL(url, 'http://localhost'));
    return new Response('audio', { headers: { 'X-Phonics': '[[0,0,1,"name"]]' } });
  });
  const game = { voices: [{ id: 'clear' }] };
  sound(game);
  return { game, clips, requests };
}
const tick = () => new Promise((resolve) => setImmediate(resolve));

test('rapid pickups play to completion in order and supersede stale hints', async (t) => {
  const { game, clips, requests } = player(t);
  const heard = [];
  const cue = (event) => {
    if (event) heard.push(event[3]);
  };
  const first = game.phonics('cat', 2, false, cue);
  await tick();
  game.speakHint('Find C');
  const last = game.phonics('cat', 0, true, cue);
  await tick();
  assert.equal(clips.length, 1);
  assert(!clips[0].paused);
  clips[0].onended();
  await first;
  await tick();
  assert.equal(clips.length, 2);
  assert.equal(requests[1].searchParams.get('index'), '0');
  assert.equal(requests[1].searchParams.get('finish'), '1');
  assert.deepEqual(heard, ['name', 'name']);
  clips[1].onended();
  await last;
  assert.equal(requests.length, 2);
});

test('muting stops the current clip, cancels queued pickups and leaves a fresh reader', async (t) => {
  const { game, clips, requests } = player(t);
  const first = game.phonics('cat', 0, false, () => {});
  const second = game.phonics('cat', 1, false, () => {});
  await tick();
  game.toggleSound();
  await Promise.all([first, second, game.phonics('cat', 2, true, () => {})]);
  assert.equal(requests.length, 1);
  assert(clips[0].paused);
  game.toggleSound();
  game.speed = 'slow';
  const replay = game.phonics('cat', -1, true, () => {});
  await tick();
  assert.equal(clips[1].playbackRate, 0.82);
  assert.equal(clips[1].preservesPitch, true);
  clips[1].onended();
  await replay;
});
