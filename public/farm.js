import { icon, itemIcon } from './icons.js';

export const farmTabs = ['crops', 'animals', 'villages'];

// Prefer the outlined block. If it isn't soil, find the nearest clear patch in front of you.
export function plantingSite(map, p, target, plots, words) {
  const open = (x, y, z) => {
    if (![1, 2].includes(map.get(x, y, z)) || map.top(x, z) !== y || plots[map.idx(x, y, z)])
      return false;
    return map.rules.regions.some(
      (r) => x >= r.start && x < r.end && z >= r.north && z < r.south && r.words <= words,
    );
  };
  if (
    target &&
    open(target.x, target.y, target.z) &&
    Math.hypot(target.x + 0.5 - p.x, target.y + 1 - p.y, target.z + 0.5 - p.z) <= map.rules.farm.reach
  )
    return { x: target.x, y: target.y, z: target.z };
  const tx = p.x + 2.5 * Math.sin(p.yaw),
    tz = p.z + 2.5 * Math.cos(p.yaw);
  let best,
    score = Infinity;
  for (let i = -5; i <= 5; i++)
    for (let j = -5; j <= 5; j++) {
      const x = Math.floor(p.x) + i,
        z = Math.floor(p.z) + j;
      if (x < 0 || z < 0 || x >= map.size || z >= map.size) continue;
      const y = map.top(x, z),
        d = Math.hypot(x + 0.5 - tx, z + 0.5 - tz);
      if (
        d >= score ||
        Math.abs(y + 1 - p.y) > 2 ||
        Math.hypot(x + 0.5 - p.x, z + 0.5 - p.z) > 5 ||
        !open(x, y, z)
      )
        continue;
      best = { x, y, z };
      score = d;
    }
  return best;
}

export function farmPanel(game, { body, panel, line, action, status, refresh }) {
  const rules = game.rules.farm;
  let trader,
    busy = false;
  const name = (id) => (id === 'coins' ? 'Coins' : game.rules.materials[id][0]);
  const tile = (id) => (id === 'coins' ? icon('coin') : itemIcon(game.rules, id));
  const count = (id) => (id === 'coins' ? game.state.coins : game.state.inventory[id] || 0);
  const distance = ({ x, y, z }) =>
    Math.hypot(x + 0.5 - game.p.x, (y ?? game.land.top(x, z)) + 1 - game.p.y, z + 0.5 - game.p.z);
  const near = (a) => distance(a) <= rules.reach;
  const details = (a) => 'X ' + a.x + ' · Z ' + a.z;
  const delay = (until) =>
    '<span data-until="' + until + '">' + Math.max(0, Math.ceil(until - game.now())) + 's</span>';
  function text(html, tag = 'p') {
    const el = document.createElement(tag);
    el.innerHTML = html;
    body.append(el);
  }
  function doIt(label, data, success, disabled = false) {
    return action(
      label,
      async (e) => {
        if (busy) return;
        if (data.task === 'release' && !confirm('Release this animal from your herd?')) return;
        busy = true;
        e.currentTarget.disabled = true;
        try {
          await game.live.farm(data);
          game.chime(410);
          status(success);
        } catch (err) {
          status(err.message);
        } finally {
          busy = false;
          refresh();
        }
      },
      disabled,
    );
  }
  function starter() {
    if (game.state.farm.starter) {
      line(
        icon('sprout'),
        'Free starter pack',
        '2 of each seed and 2 wheat for taming sheep',
        doIt('Claim', { task: 'starter' }, 'Seeds and wheat added to your bag.'),
      );
    }
  }
  function crops(farm, now) {
    starter();
    const site = plantingSite(game.land, game.p, game.target(), farm.plots, game.state.words);
    text(
      site
        ? 'Plant on open soil at ' + details(site) + '. Aim at grass or dirt to choose another spot.'
        : 'Stand near open grass or place a dirt block in the sun.',
    );
    for (const [kind, crop] of Object.entries(rules.crops)) {
      line(
        tile(crop.food),
        name(crop.food),
        count(crop.seed) + ' seeds · ' + crop.seconds + 's to grow',
        doIt(
          'Plant',
          { task: 'plant', kind, ...site },
          name(crop.food) + ' planted. Water it to grow faster.',
          !site || !count(crop.seed),
        ),
      );
    }
    const rows = Object.entries(farm.plots)
      .filter(([, p]) => p.mine || near(p))
      .sort((a, b) => distance(a[1]) - distance(b[1]));
    if (rows.length) text('Garden', 'h3');
    for (const [id, plot] of rows) {
      const crop = rules.crops[plot.kind],
        ready = plot.ready <= now;
      const title = name(crop.food) + (plot.mine ? '' : ' · Friend’s plot');
      const desc =
        details(plot) +
        ' · ' +
        (ready ? 'Ripe' : delay(plot.ready) + (plot.watered ? ' · Watered' : ''));
      const button = ready
        ? doIt(
            'Harvest',
            { task: 'harvest', id },
            'Picked ' + rules.yieldCount + ' ' + name(crop.food).toLowerCase() + ' and saved a seed.',
            !plot.mine,
          )
        : doIt(
            plot.watered ? 'Watered' : 'Water',
            { task: 'water', id },
            'Watered! Remaining time cut in half.',
            plot.watered,
          );
      line(tile(crop.food), title, desc, near(plot) ? button : action('Too far', null, true));
    }
    text(
      'Water once to halve the wait. Help water a friend’s crop or harvest your own for four items and a seed.',
    );
  }
  function animals(farm, now) {
    starter();
    const owned = Object.entries(farm.animals).filter(([, a]) => a.mine);
    const ready = (a) => a.grown <= now && a.breed <= now && near(a);
    text(
      'Feed a nearby animal to tame it. Two grown animals of the same kind need two more treats to have a baby.',
    );
    if (owned.length) text('My herd · ' + owned.length + ' / ' + rules.pets, 'h3');
    for (const [id, a] of owned) {
      const spec = rules.species[a.kind];
      const baby = now < a.grown;
      const title = (baby ? spec.baby : spec.name) + ' #' + id;
      const buttons = [];
      let desc = details(a);
      if (baby) desc += ' · Grown in ' + delay(a.grown);
      if (!near(a)) buttons.push(doIt('Call', { task: 'call', id }, 'Your animal is grazing nearby.'));
      else if (!baby) {
        desc += ' · ' + name(spec.product) + (a.collect > now ? ' in ' + delay(a.collect) : ' ready');
        buttons.push(
          doIt(
            spec.verb,
            { task: 'collect', id },
            'Collected ' + name(spec.product).toLowerCase() + '.',
            a.collect > now,
          ),
        );
      }
      line(icon(a.kind), title, desc, ...buttons);
      const mate = owned.find(([other, b]) => other !== id && b.kind === a.kind && ready(b));
      if (near(a) && !baby && a.breed > now) text('Resting for ' + delay(a.breed), 'small');
      if (ready(a) && mate && Number(id) < Number(mate[0])) {
        line(
          tile(spec.food),
          'Pair #' + id + ' and #' + mate[0],
          name(spec.food) + ' ' + count(spec.food) + '/2',
          doIt(
            'Breed',
            { task: 'breed', id, mate: mate[0] },
            'A new ' + spec.baby.toLowerCase() + ' joined your herd!',
            count(spec.food) < 2 || owned.length >= rules.pets,
          ),
        );
      }
    }
    text('Wild animals', 'h3');
    const nearby = rules.wild.map((a, id) => ({ ...a, id })).filter(near);
    if (!nearby.length) text('Visit Willow Vale on the map to find all three kinds.');
    for (const a of nearby) {
      const spec = rules.species[a.kind],
        back = farm.respawn[a.id];
      const food = spec.food;
      line(
        icon(a.kind),
        spec.name + ' · ' + Math.ceil(distance(a)) + ' away',
        back > now
          ? 'Returns in ' + delay(back)
          : 'Needs 1 ' + name(food).toLowerCase() + ' · You have ' + count(food),
        doIt(
          back > now ? 'Away' : 'Tame',
          { task: 'tame', id: a.id },
          spec.name + ' tamed! Look for the teal collar.',
          !count(food) || back > now || owned.length >= rules.pets,
        ),
      );
    }
    if (owned.length) {
      const more = document.createElement('details');
      more.innerHTML = '<summary>Manage herd</summary><p>Release animals near you to make space.</p>';
      const row = document.createElement('div');
      row.className = 'row';
      for (const [id, a] of owned)
        row.append(doIt('Release #' + id, { task: 'release', id }, 'Animal released.', !near(a)));
      more.append(row);
      body.append(more);
    }
  }
  function villages() {
    const person = rules.traders[trader];
    if (person && near(person)) {
      const heading = document.createElement('div');
      heading.className = 'trader';
      heading.innerHTML =
        '<h3>' + person.name + ' · ' + person.role + '</h3><p>' + person.greeting + '</p>';
      heading.style.borderLeftColor = '#' + person.color;
      heading.append(
        action('Back', () => {
          trader = null;
          status('');
          refresh();
        }),
        action('Listen', () => game.speak(person.greeting)),
      );
      body.append(heading);
      person.deals.forEach(({ cost, price, reward, amount }, deal) => {
        line(
          tile(reward),
          amount + ' × ' + name(reward),
          'Give ' + price + ' ' + name(cost).toLowerCase() + ' · You have ' + count(cost),
          doIt(
            'Trade',
            { task: 'barter', trader, deal },
            'Received ' + amount + ' × ' + name(reward) + '.',
            count(cost) < price,
          ),
        );
      });
      return;
    }
    trader = null;
    const sorted = [...rules.villages].sort((a, b) => distance(a) - distance(b));
    text(
      'Travel to a village and talk to a trader. Sell your harvest or swap farm goods for building supplies.',
    );
    for (const v of sorted) {
      const locked = game.state.words < v.words;
      line(
        icon('shop'),
        v.name,
        v.traders.map((id) => rules.traders[id].name).join(' and '),
        action(
          locked ? v.words + ' words' : 'Visit',
          () => {
            panel.close();
            game.travel(v);
          },
          locked,
        ),
      );
      if (!locked)
        for (const id of v.traders) {
          const npc = rules.traders[id];
          if (near(npc))
            line(
              icon('players'),
              npc.name,
              npc.role,
              action('Talk', () => {
                trader = id;
                status('');
                refresh();
                body.scrollTop = 0;
              }),
            );
        }
    }
  }
  return {
    reset() {
      trader = null;
    },
    render(tab) {
      body.replaceChildren();
      ({ crops, animals, villages })[tab](game.state.farm, game.now());
    },
    tick() {
      for (const node of body.querySelectorAll('[data-until]')) {
        const left = Math.ceil(Number(node.dataset.until) - game.now());
        if (left <= 0) {
          refresh();
          return;
        }
        node.textContent = left + 's';
      }
    },
  };
}
