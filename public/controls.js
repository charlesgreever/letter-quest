import { clamp } from './movement.js';

export function inputs(game) {
  const key = new Set();
  let sx = 0,
    sy = 0,
    hold = '',
    cool = 0,
    stickId = null,
    lookId = null,
    px,
    py;
  const stick = document.querySelector('#stick'),
    canvas = document.querySelector('#game');
  const modal = () => document.querySelector('dialog').open;
  function center() {
    sx = 0;
    sy = 0;
    stickId = null;
    stick.firstElementChild.style.transform = '';
  }
  function updateStick(e) {
    if (e.pointerId !== stickId) return;
    const r = stick.getBoundingClientRect(),
      radius = r.width * 0.32;
    const x = e.clientX - r.left - r.width / 2,
      y = e.clientY - r.top - r.height / 2;
    const d = Math.max(radius, Math.hypot(x, y));
    sx = x / d;
    sy = -y / d;
    stick.firstElementChild.style.transform = 'translate(' + sx * radius + 'px,' + -sy * radius + 'px)';
  }
  stick.onpointerdown = (e) => {
    stickId = e.pointerId;
    stick.setPointerCapture(stickId);
    updateStick(e);
  };
  stick.onpointermove = updateStick;
  stick.onlostpointercapture = center;
  canvas.onpointerdown = (e) => {
    if (!game.playing) return;
    lookId = e.pointerId;
    px = e.clientX;
    py = e.clientY;
    canvas.setPointerCapture(lookId);
  };
  canvas.onpointermove = (e) => {
    if (e.pointerId !== lookId) return;
    game.p.yaw -= (e.clientX - px) * 0.006;
    game.p.pitch = clamp(game.p.pitch - (e.clientY - py) * 0.005, -0.65, 1.12);
    px = e.clientX;
    py = e.clientY;
  };
  canvas.onlostpointercapture = () => {
    lookId = null;
  };
  function use(type) {
    hold = type;
    cool = 0.39;
    if (type === 'jump') key.add('Jump');
    else game.hit(type);
  }
  for (const type of ['mine', 'build', 'jump']) {
    const b = document.getElementById(type);
    b.onpointerdown = (e) => {
      e.preventDefault();
      b.setPointerCapture(e.pointerId);
      b.classList.add('pressed');
      use(type);
    };
    b.onlostpointercapture = () => {
      b.classList.remove('pressed');
      if (type === 'jump') key.delete('Jump');
      if (hold === type) hold = '';
    };
    b.onclick = (e) => {
      if (!e.detail) {
        use(type);
        hold = '';
      }
    };
  }
  game.pauseControls = () => {
    center();
    key.clear();
    hold = '';
    lookId = null;
    document.querySelectorAll('.pressed').forEach((b) => b.classList.remove('pressed'));
  };
  window.addEventListener('blur', game.pauseControls);
  const keys = { KeyE: 'mine', KeyF: 'mine', KeyQ: 'build', KeyR: 'build' };
  window.addEventListener('keydown', (e) => {
    if (
      !game.playing ||
      modal() ||
      e.metaKey ||
      e.ctrlKey ||
      e.altKey ||
      e.target.matches('input,textarea,select')
    )
      return;
    if (e.code === 'Space') e.preventDefault();
    if (e.repeat) return;
    key.add(e.code);
    if (keys[e.code]) use(keys[e.code]);
    if (e.code === 'KeyV') game.view();
    if (e.code === 'KeyG') game.ui.open('crops');
    if (e.code === 'KeyB') game.ui.open('bag');
    if (e.code === 'KeyM') game.ui.open('map');
    if (e.code === 'KeyP') game.ui.open('players');
    if (e.code === 'KeyH') game.live.wave();
    if (e.code === 'Escape') game.ui.open('guide');
    if (/^Digit[1-5]$/.test(e.code)) game.equip(game.slots[Number(e.code[5]) - 1]);
  });
  window.addEventListener('keyup', (e) => {
    key.delete(e.code);
    if (keys[e.code] === hold) hold = '';
  });
  const held = (...codes) => (codes.some((c) => key.has(c)) ? 1 : 0);
  return (dt) => {
    cool -= dt;
    if (hold && hold !== 'jump' && cool <= 0) {
      game.hit(hold);
      cool = 0.27;
    }
    const jump = held('Space', 'Jump');
    key.delete('Jump');
    return {
      right: sx + held('KeyD', 'ArrowRight') - held('KeyA', 'ArrowLeft'),
      forward: sy + held('KeyW', 'ArrowUp') - held('KeyS', 'ArrowDown'),
      jump,
    };
  };
}
