import { itemIcon, icon } from './icons.js';
import { farmPanel, farmTabs } from './farm.js';
import { words, chains } from './quests.js';
import { outfits } from './island.js';
import { regionAt } from './movement.js';
import { picker, profile } from './profiles.js';
import { compose, refreshTrade, sharedChest } from './trading.js';

const $ = (s) => document.querySelector(s);
const panel = $('#panel'),
  body = $('#contents'),
  nav = $('nav');
const labels = {
  crops: 'Crops',
  animals: 'Animals',
  villages: 'Villages',
  bag: 'Bag',
  craft: 'Craft',
  market: 'Shop',
  orders: 'Orders',
  gear: 'Upgrades',
  lessons: 'Lessons',
  map: 'World map',
  guide: 'How to play',
  players: 'Players',
  profiles: 'Player profiles',
};
const tabs = ['bag', 'craft', 'market', 'orders', 'gear'];

function action(name, fn, disabled = false) {
  const b = document.createElement('button');
  b.innerHTML = name;
  b.disabled = disabled;
  b.onclick = fn;
  return b;
}
function line(image, title, text, ...buttons) {
  const el = document.createElement('div');
  el.className = 'item';
  el.innerHTML = image + '<div><h3>' + title + '</h3><small>' + text + '</small></div>';
  el.append(...buttons);
  body.append(el);
}
function status(text) {
  $('#status').textContent = text;
}

export function panels(game) {
  let current = '';
  const { rules } = game;
  const name = (i) => rules.materials[i][0],
    tile = (i) => itemIcon(rules, i);
  const farm = farmPanel(game, { body, panel, line, action, status, refresh });
  setInterval(() => {
    if (panel.open && farmTabs.includes(current)) farm.tick();
  }, 400);
  function controls() {
    const { state: s } = game;
    const amount = (n) => s.inventory[n] || 0;
    function trade(type, item) {
      return async () => {
        try {
          const ok = await game.change({ type, item });
          if (ok && panel.open)
            status(
              type === 'craft'
                ? 'Crafted ' + name(item).toLowerCase() + ' and added it to the bag.'
                : 'Saved • ' + s.coins + ' coins → ' + game.state.coins + ' coins',
            );
        } catch (e) {
          status(e.message);
        }
      };
    }
    const coins = (n) => icon('coin') + n;
    if (tabs.includes(current) || farmTabs.includes(current))
      $('#panel h2').textContent = labels[current] + ' · ' + s.coins + ' coins';
    if (farmTabs.includes(current)) return farm.render(current);
    if (current === 'bag') {
      body.innerHTML = '<p>Equip a block to build with it. Open Players to trade.</p>';
      for (const [key, n] of Object.entries(s.inventory))
        if (n > 0) {
          const id = Number(key);
          if (id >= rules.blockCount) {
            line(
              tile(id),
              name(id) + ' × ' + n,
              'Farm goods',
              action('Farm', () => open('crops')),
            );
            continue;
          }
          line(
            tile(id),
            name(id) + ' × ' + n,
            game.selected === id ? 'Equipped' : 'Building block',
            action('Equip', () => {
              game.equip(id);
              panel.close();
            }),
          );
        }
      if (!Object.values(s.inventory).some(Boolean))
        body.append('Bag empty. Mine a block to collect it!');
      sharedChest(game, body, status);
    } else if (current === 'craft') {
      body.innerHTML = '<p>Craft with materials from your bag.</p>';
      for (const r of rules.crafts) {
        const needs = Object.entries(r.needs);
        line(
          tile(r.item),
          name(r.item) + ' × ' + r.count,
          needs.map(([id, n]) => name(id) + ' ' + amount(id) + '/' + n).join(' · '),
          action(
            'Craft',
            trade('craft', r.item),
            needs.some(([id, n]) => amount(id) < n),
          ),
        );
      }
    } else if (current === 'market') {
      body.innerHTML = '<p>Mine and sell blocks, or earn ' + rules.reward + ' coins for each word.</p>';
      for (const [key, price] of Object.entries(rules.prices)) {
        const id = Number(key),
          cost = price * 2 + 1;
        const required = rules.marketUnlocks[id] || 0;
        const locked = s.words < required;
        line(
          tile(id),
          name(id),
          amount(id) + ' in bag' + (locked ? ' · Buy at ' + required + ' words' : ''),
          action('Sell ' + coins(price), trade('sell', id), !amount(id)),
          action('Buy ' + coins(cost), trade('buy', id), locked || s.coins < cost),
        );
      }
    } else if (current === 'orders') {
      body.innerHTML = '<p>Each order pays the player who delivers it, once per island.</p>';
      for (const [id, order] of Object.entries(rules.orders)) {
        const done = s.delivered.includes(id),
          locked = s.words < order.words;
        const needs = Object.entries(order.needs);
        const available = needs.every(([block, n]) => amount(block) >= n);
        const progress = needs
          .map(([block, n]) => name(block) + ' ' + amount(block) + '/' + n)
          .join(' · ');
        line(
          tile(needs[0][0]),
          order.name,
          done ? 'Thank you!' : locked ? 'Opens at ' + order.words + ' words' : progress,
          action(
            done ? 'Delivered' : 'Deliver +' + coins(order.reward),
            trade('deliver', id),
            done || locked || !available,
          ),
        );
      }
    } else if (current === 'gear') {
      body.innerHTML = '<p>Spend your coins to buy upgrades for everyone on the island.</p>';
      for (const [id, g] of Object.entries(rules.gear)) {
        const owned = s.gear.includes(id),
          locked = s.words < g.words;
        const needs = Object.entries(g.needs || {});
        line(
          id === 'vein' ? tile(25) : icon(id),
          g.name,
          g.description +
            ' · ' +
            Math.min(g.words, s.words) +
            '/' +
            g.words +
            ' words' +
            (owned ? '' : needs.map(([n, q]) => ' · ' + name(n) + ' ' + amount(n) + '/' + q).join('')),
          action(
            owned ? 'Owned' : locked ? 'Locked' : 'Buy ' + coins(g.price),
            trade('upgrade', id),
            owned || locked || s.coins < g.price || needs.some(([n, q]) => amount(n) < q),
          ),
        );
      }
    } else if (current === 'map') {
      body.innerHTML =
        '<div id="atlas"><canvas aria-label="Island terrain and your position"></canvas><div><h3></h3><small></small><p></p></div></div>';
      const { x, y, z } = game.p;
      $('#atlas h3').textContent = regionAt(rules.regions, x, z).name;
      $('#atlas small').textContent =
        'X ' + Math.floor(x) + ' · Y ' + Math.floor(y) + ' · Z ' + Math.floor(z);
      $('#atlas p').textContent =
        y < 0
          ? 'You’re underground. Travel to any open spot to return to the surface.'
          : 'You’re the white arrow. Gold squares mark open travel spots. Spell together to open more.';
      game.overview($('#atlas canvas'));
      rules.regions.forEach((r) => {
        const locked = r.words > s.words;
        line(
          tile(r.tile),
          r.name,
          r.description,
          action(
            locked ? s.words + ' / ' + r.words + ' words' : 'Travel',
            () => {
              game.travel(r);
              panel.close();
            },
            locked,
          ),
        );
      });
    }
  }
  function roster() {
    const { me, players, status: connection } = game.live;
    const list = $('#roster');
    if (!list) return;
    refreshTrade(game, status);
    list.replaceChildren();
    if (!me) {
      list.textContent = connection;
      if (connection === 'Access denied' && game.pin) list.append(action('Enter PIN', game.retryPin));
      return;
    }
    for (const p of players) {
      const self = p.id === me.id;
      const item = document.createElement('div');
      item.className = 'item';
      const badge = document.createElement('span');
      badge.className = 'player-color';
      badge.style.background = '#' + outfits[p.slot][0];
      badge.style.borderTopColor = '#' + outfits[p.slot][1];
      const detail = document.createElement('div');
      const title = document.createElement('h3');
      title.textContent = p.name + (self ? ' (you)' : '');
      const location = document.createElement('small');
      location.textContent = regionAt(rules.regions, p.x, p.z).name;
      detail.append(title, location);
      const button = self
        ? action('Wave', () => {
            panel.close();
            game.live.wave();
          })
        : action('Meet', () => {
            panel.close();
            game.live.meet(p.id);
          });
      item.append(badge, detail, button);
      if (!self) item.append(action('Trade', () => compose(game, p, status), !!game.live.offer));
      list.append(item);
    }
    if (players.length === 1) list.append('Open this game on another device and press Play to join.');
  }
  function playersPanel() {
    body.innerHTML =
      '<div id="exchange"></div><div id="roster"></div><form id="nickname"><label>Your nickname<input maxlength="16" autocomplete="off" placeholder="Use my island name"></label><button>Save name</button></form>';
    const input = $('#nickname input');
    input.value = profile.name;
    $('#nickname').onsubmit = async (event) => {
      event.preventDefault();
      const value = input.value.trim();
      if (!/^[\p{L}\p{N} -]*$/u.test(value)) {
        status('Use letters, numbers, spaces or dashes.');
        return;
      }
      try {
        await profile.rename(value, game);
        game.live.rename(profile.name);
        status(
          profile.signedIn
            ? 'Nickname saved. Use your original name to log in.'
            : 'Nickname saved on this device.',
        );
      } catch (err) {
        status(err.message);
      }
    };
    roster();
  }
  function guide() {
    body.innerHTML =
      '<p>Collect a letter to hear its name and sound. Watch the gold letters as the sounds blend into the word. Tap the speaker to replay the blend, word or sentence.</p>' +
      '<div class="reader"><label>Reading voice<select id="voice"></select></label>' +
      '<label>Reading speed<select id="speed"><option value="normal">Normal</option><option value="slow">Slow</option></select></label></div>' +
      '<div class="row" id="soundSettings"><button id="previewVoice">Preview voice</button></div>' +
      '<p>Walk with the stick, arrow keys or WASD. Drag to look around. Tap the eye or press V to switch views. Press Space to jump.</p>' +
      '<p>Follow the arrow to a gold letter. Get close and tap Mine (E or F). Find every letter to win coins. The light bulb points out the next one.</p>' +
      '<p>Mine outlined blocks to fill the bag. Choose a block and tap Build (Q or R) to put it against the outlined face. Look down to build at your feet.</p>' +
      '<p>Open your bag (B) to craft supplies and fill orders. Your blocks and coins are yours. Everyone shares the island, upgrades and area unlocks. Tap the region name (M) to travel.</p>' +
      '<p>In Sun Mesa, Petal Glen and Starfall, follow the plank tracks under the timber arches. Mine copper, jade and opal to craft panels, mosaics and star lamps. Travel from the map to get back above ground.</p>' +
      '<p>Open Farm (G) for seeds. Plant, water and harvest on grass or dirt. Feed sheep wheat, cows carrots and hens corn. Raise a pair to breed babies. Visit villages in Farm to trade.</p>' +
      '<p>Open Players (P) to trade with a friend, set a nickname, meet or wave (H). Check what you give and get before accepting. Choose a player on the title screen to change bags.</p>' +
      '<p id="stats"></p>';
    $('#stats').textContent =
      'Score ' + game.score + ' · Best ' + game.best + ' · ' + game.state.words + ' words on the island';
    const v = $('#voice');
    game.voices.forEach(({ id, label }) => v.add(new Option(label, id, false, game.voice === id)));
    v.onchange = () => game.setVoice(v.value);
    $('#speed').value = game.speed;
    $('#speed').onchange = () => game.setSpeed($('#speed').value);
    $('#previewVoice').onclick = game.preview;
    $('#soundSettings').append(
      action(game.muted ? 'Turn sound on' : 'Mute', () => {
        game.toggleSound();
        guide();
      }),
    );
    const row = document.createElement('div');
    row.className = 'row';
    row.append(
      action('Lessons', () => open('lessons')),
      action('Back to title', () => {
        panel.close();
        game.title();
      }),
    );
    body.append(row);
  }
  function lessons() {
    body.replaceChildren($('#lessons').content.cloneNode(true));
    const select = $('#catalog'),
      data = game.catalog;
    function list() {
      select.replaceChildren();
      const ids = Object.keys(data.lessons).sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
      for (const id of ids) {
        select.add(new Option(id + ' • ' + data.lessons[id].title, id, false, id === game.lesson));
      }
      preview();
    }
    function preview() {
      const l = data.lessons[select.value];
      $('#preview').textContent = l
        ? [l.concept, l.words.slice(0, 5).join(', ')].filter(Boolean).join(' · ')
        : 'Lesson catalog unavailable';
      $('#useLesson').disabled = !l;
    }
    list();
    select.onchange = preview;
    $('#useLesson').onclick = () => {
      panel.close();
      game.choose(select.value, []);
    };
    $('#wordsBox').value = game.custom.join('\n');
    async function setWords(list) {
      try {
        await game.write('/api/words', 'PUT', { words: list });
        panel.close();
        game.choose('', list);
      } catch (e) {
        status('Shared list not saved. ' + e.message);
        if (list.length)
          $('#status').append(
            action('Practice here', () => {
              panel.close();
              game.choose('', list);
            }),
          );
      }
    }
    $('#useWords').onclick = () => {
      const list = words($('#wordsBox').value);
      if (!list.length) {
        status('Enter words with 2 to 12 letters.');
        return;
      }
      setWords(list);
    };
    $('#clearWords').onclick = () => setWords([]);
    $('#addLesson').onsubmit = async (e) => {
      e.preventDefault();
      const form = e.target;
      const l = Object.fromEntries(new FormData(form));
      l.words = words(l.words);
      l.hearts = words(l.hearts);
      l.chains = chains(l.chains);
      l.sentences = l.sentences
        .split(/\n/)
        .map((x) => x.trim())
        .filter(Boolean);
      try {
        const saved = await game.write('/api/lessons', 'POST', l);
        Object.assign(data, saved.catalog);
        list();
        select.value = saved.lesson.id;
        preview();
        form.reset();
        form.parentElement.open = false;
        status('Lesson ' + saved.lesson.id + ' saved. Press Play lesson to start.');
        body.scrollTop = 0;
      } catch (err) {
        status(err.message);
      }
    };
  }
  function open(tab) {
    current = tab;
    game.pauseControls();
    status('');
    $('#panel h2').textContent = labels[tab];
    nav.replaceChildren();
    farm.reset();
    const choices = farmTabs.includes(tab) ? farmTabs : tabs;
    if (choices.includes(tab))
      for (const key of choices) {
        const b = action(labels[key], () => open(key));
        if (key === tab) b.className = 'on';
        nav.append(b);
      }
    if (tab === 'guide') guide();
    else if (tab === 'profiles') picker(body, status, game);
    else if (tab === 'players') playersPanel();
    else if (tab === 'lessons') lessons();
    else controls();
    if (!panel.open) panel.showModal();
    body.scrollTop = 0;
  }
  $('#close').onclick = () => panel.close();
  panel.addEventListener('click', (e) => {
    if (e.target === panel) panel.close();
  });
  for (const b of document.querySelectorAll('[data-open]')) b.onclick = () => open(b.dataset.open);
  function refresh() {
    if (panel.open && current === 'players') refreshTrade(game, status);
    if (panel.open && (tabs.includes(current) || current === 'map' || farmTabs.includes(current))) {
      const y = body.scrollTop;
      controls();
      body.scrollTop = y;
    }
  }
  return {
    open,
    playersChanged() {
      if (panel.open && current === 'players') roster();
    },
    refresh,
  };
}
