import { block, icon } from './icons.js';

const materials = (bag) =>
  ['coins', ...Object.keys(bag.inventory).map(Number)].filter((id) => balance(bag, id) > 0);
const balance = (bag, id) => (id === 'coins' ? bag.coins : bag.inventory[id] || 0);
const name = (rules, id) => (id === 'coins' ? 'Coins' : rules.materials[id][0]);
const image = (rules, id) => (id === 'coins' ? icon('coin') : block(rules.materials[id][1]));

function amountField(max) {
  const input = document.createElement('input');
  input.type = 'number';
  input.inputMode = 'numeric';
  input.min = 1;
  input.max = Math.min(9999, max);
  input.value = 1;
  input.required = true;
  return input;
}

export function sharedChest(game, body, status) {
  const { chest } = game.state;
  if (!chest || !materials(chest).length) return;
  const box = document.createElement('div');
  box.className = 'chest';
  box.innerHTML =
    '<h3>Shared chest</h3><p>Split the old island supplies. Take your share to put it in your bag.</p>';
  for (const item of materials(chest)) {
    const row = document.createElement('form');
    row.className = 'item';
    const label = name(game.rules, item);
    const available = balance(chest, item);
    row.innerHTML = image(game.rules, item) + '<div>' + label + ' × ' + available + '</div>';
    const input = amountField(available);
    input.setAttribute('aria-label', label + ' to take');
    const take = document.createElement('button');
    take.textContent = 'Take';
    row.append(input, take);
    row.onsubmit = async (e) => {
      e.preventDefault();
      take.disabled = true;
      const amount = input.valueAsNumber;
      try {
        await game.change({ type: 'withdraw', item, amount });
        status('Added ' + amount + ' × ' + label + ' to your bag.');
      } catch (err) {
        status(err.message);
        take.disabled = false;
      }
    };
    box.append(row);
  }
  body.append(box);
}

function terms(game, form, give) {
  const row = document.createElement('div');
  row.className = 'terms';
  row.innerHTML =
    '<label>' +
    (give ? 'You give' : 'You ask for') +
    '<span class="resource"><span></span><select></select></span></label><label>Amount</label><small></small>';
  const select = row.querySelector('select');
  const amount = amountField(9999);
  row.querySelector('label:last-of-type').append(amount);
  const ids = give ? materials(game.state) : ['coins', ...game.rules.collectibles];
  for (const id of ids) select.add(new Option(name(game.rules, id), id));
  if (!give) select.add(new Option('Nothing · gift', 'gift'));
  const read = () => {
    if (select.value === 'gift') return null;
    const item = select.value === 'coins' ? 'coins' : Number(select.value);
    return { item, amount: amount.valueAsNumber };
  };
  function update() {
    const term = read();
    amount.disabled = !term;
    amount.parentElement.hidden = !term;
    row.classList.toggle('gift', !term);
    const available = term && balance(game.state, term.item);
    row.querySelector('.resource span').innerHTML = term ? image(game.rules, term.item) : icon('star');
    row.querySelector('small').textContent = give
      ? 'You have ' + available
      : term
        ? 'Your friend can accept or decline.'
        : 'You’ll get nothing in return.';
    if (give) amount.max = Math.min(9999, available);
    return term;
  }
  form.append(row);
  return update;
}

export function compose(game, peer, status) {
  const box = document.querySelector('#exchange');
  status('');
  if (!materials(game.state).length) return status('Collect a block or earn coins to trade.');
  box.innerHTML = '<h3></h3><form id="offer"></form>';
  const form = box.querySelector('form');
  form.dataset.peer = peer.id;
  const give = terms(game, form, true);
  const want = terms(game, form, false);
  const buttons = document.createElement('div');
  buttons.className = 'row';
  buttons.innerHTML = '<button type="button">Back</button><button class="green">Send offer</button>';
  buttons.firstChild.onclick = () => box.replaceChildren();
  const send = buttons.lastChild;
  form.append(buttons);
  const ask = form.querySelectorAll('select')[1];
  form.oninput = () => {
    const a = give();
    const same = a.item === want()?.item;
    if (same) {
      ask.value = a.item === 'coins' ? String(game.rules.collectibles[0]) : 'coins';
      want();
    }
    for (const option of ask.options) option.disabled = option.value === String(a.item);
    send.disabled = !form.checkValidity();
    send.textContent = ask.value === 'gift' ? 'Send gift offer' : 'Send offer';
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    send.disabled = true;
    try {
      await game.live.trade({ type: 'offer', to: peer.id, give: give(), want: want() });
    } catch (err) {
      status(err.message);
      form.oninput();
    }
  };
  refreshTrade(game, status);
  box.parentElement.scrollTop = 0;
}

export function refreshTrade(game, status) {
  const { offer, me, players } = game.live;
  const box = document.querySelector('#exchange');
  const form = box.querySelector('#offer');
  if (!offer) {
    const peer = form && players.find((p) => p.id === Number(form.dataset.peer));
    if (peer) {
      box.querySelector('h3').textContent = 'Trade with ' + peer.name;
      form.oninput();
    } else {
      if (form) status('That player has left.');
      box.replaceChildren();
    }
    return;
  }
  const incoming = offer.recipient === me.id;
  const peer = players.find((p) => p.id === (incoming ? offer.sender : offer.recipient));
  const give = incoming ? offer.want : offer.give;
  const get = incoming ? offer.give : offer.want;
  box.innerHTML = '<h3></h3>';
  box.firstChild.textContent = (incoming ? 'Offer from ' : 'Waiting for ') + peer.name;
  for (const [label, term] of [
    ['You give', give],
    ['You get', get],
  ]) {
    const line = document.createElement('div');
    line.className = 'item';
    line.innerHTML =
      '<div>' +
      label +
      '</div>' +
      (term
        ? image(game.rules, term.item) + term.amount + ' × ' + name(game.rules, term.item)
        : 'Nothing · gift');
    box.append(line);
  }
  const short = give && balance(game.state, give.item) < give.amount;
  if (short) {
    const note = document.createElement('p');
    note.textContent =
      'You only have ' + balance(game.state, give.item) + ' × ' + name(game.rules, give.item) + '.';
    box.append(note);
  }
  const buttons = document.createElement('div');
  buttons.className = 'row';
  for (const type of incoming ? ['decline', 'accept'] : ['cancel']) {
    const button = document.createElement('button');
    button.textContent = { accept: 'Accept', decline: 'Decline', cancel: 'Cancel offer' }[type];
    if (type === 'accept') {
      button.className = 'green';
      button.disabled = !!short;
    }
    button.onclick = async () => {
      for (const b of buttons.children) b.disabled = true;
      try {
        await game.live.trade({ type, id: offer.id });
      } catch (err) {
        status(err.message);
        if (box.isConnected) refreshTrade(game, status);
      }
    };
    buttons.append(button);
  }
  box.append(buttons);
}
