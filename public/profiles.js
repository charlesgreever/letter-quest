// Each tab can sign in independently. A local player keeps the original key
// until the server binds that bag to a name and PIN.
function list() {
  return JSON.parse(localStorage.getItem('lq_profiles') || '[]');
}

function create(name) {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const key = Array.from(bytes, (n) => n.toString(16).padStart(2, '0')).join('');
  localStorage.setItem('lq_profiles', JSON.stringify([...list(), { key, name }]));
  return key;
}

let key, account;
export const playerHeaders = {};
export function startProfile() {
  const selected = sessionStorage.getItem('lq_active') || localStorage.getItem('lq_active');
  key =
    sessionStorage.getItem('lq_session') ||
    list().find((p) => p.key === selected)?.key ||
    list()[0]?.key ||
    create(localStorage.getItem('lq_nickname') || '');
  if (!sessionStorage.getItem('lq_session')) {
    sessionStorage.setItem('lq_active', key);
    localStorage.setItem('lq_active', key);
  }
  playerHeaders['X-Letter-Quest-Player'] = key;
}

function forgetLocal() {
  localStorage.setItem('lq_profiles', JSON.stringify(list().filter((p) => p.key !== key)));
  if (localStorage.getItem('lq_active') === key) localStorage.removeItem('lq_active');
  sessionStorage.removeItem('lq_active');
}

export function expired() {
  // Ignore late replies if this tab is already switching accounts.
  if ((sessionStorage.getItem('lq_session') || sessionStorage.getItem('lq_active')) !== key) return;
  if (!sessionStorage.getItem('lq_session')) forgetLocal();
  sessionStorage.removeItem('lq_session');
  sessionStorage.setItem('lq_signin', '1');
  location.reload();
}

function localName() {
  const i = list().findIndex((p) => p.key === key);
  return list()[i]?.name || 'Player ' + (i + 1);
}

export function showProfile(saved) {
  account = saved;
  document.querySelector('#profile span').textContent = account
    ? account.name
    : 'Log in · ' + localName();
}

export const profile = {
  get name() {
    return account?.name || list().find((p) => p.key === key)?.name || '';
  },
  get signedIn() {
    return !!account;
  },
  async rename(name, game) {
    if (account) {
      const result = await game.write('/api/profile', 'POST', { type: 'rename', name });
      showProfile(result.account);
    } else {
      const profiles = list();
      profiles.find((p) => p.key === key).name = name;
      localStorage.setItem('lq_profiles', JSON.stringify(profiles));
      showProfile(null);
    }
  },
};

function choose(id) {
  localStorage.setItem('lq_active', id);
  sessionStorage.setItem('lq_active', id);
  location.reload();
}

function locals(body, status) {
  const details = document.createElement('details');
  details.innerHTML =
    '<summary>Players on this device</summary><div id="profiles"></div>' +
    '<form id="newPlayer"><label>New local player<input required maxlength="16" autocomplete="off" placeholder="Nickname"></label><button>Add player</button></form>';
  list().forEach(({ key: id, name }, i) => {
    const row = document.createElement('div');
    row.className = 'item';
    const label = document.createElement('div');
    label.textContent = name || 'Player ' + (i + 1);
    const button = document.createElement('button');
    button.disabled = id === key;
    button.textContent = button.disabled ? 'Selected' : 'Choose';
    button.onclick = () => choose(id);
    row.append(label, button);
    details.querySelector('#profiles').append(row);
  });
  details.querySelector('form').onsubmit = (event) => {
    event.preventDefault();
    const name = details.querySelector('input').value.trim();
    if (!/^[\p{L}\p{N} -]+$/u.test(name)) return status('Use letters, numbers, spaces or dashes.');
    if (list().some((p) => p.name.toLowerCase() === name.toLowerCase()))
      return status('Choose a different nickname.');
    choose(create(name));
  };
  body.append(details);
}

export function picker(body, status, game, register = false) {
  const submit = async (button, data) => {
    button.disabled = true;
    try {
      const result = await game.write('/api/profile', 'POST', data);
      if (data.type === 'register') forgetLocal();
      if (result.session) sessionStorage.setItem('lq_session', result.session);
      else sessionStorage.removeItem('lq_session');
      location.reload();
    } catch (err) {
      status(err.message);
      button.disabled = false;
    }
  };
  if (account) {
    body.innerHTML =
      '<h3></h3><p>Your bag and coins are saved on the home server. Log in with this name and your player PIN on any device.</p><button>Log out</button>';
    body.querySelector('h3').textContent =
      'Signed in as ' + account.login + ' · ' + game.state.coins + ' coins';
    const out = body.querySelector('button');
    out.onclick = () => submit(out, { type: 'logout' });
    return;
  }
  body.innerHTML =
    '<div class="row" id="loginTabs"><button>Log in</button><button>Create login</button></div>' +
    '<p id="loginHelp"></p><form id="signIn"><label>Player name<input name="login" required maxlength="16" autocomplete="username" spellcheck="false"></label>' +
    '<label>Player PIN · 4 to 8 digits<input name="pin" type="password" inputmode="numeric" required pattern="[0-9]{4,8}" maxlength="8"></label>' +
    '<button class="green"></button></form>';
  body.querySelectorAll('#loginTabs button').forEach((b, i) => {
    b.classList.toggle('on', Boolean(i) === register);
    b.onclick = () => {
      status('');
      picker(body, status, game, Boolean(i));
    };
  });
  body.querySelector('#loginHelp').textContent = register
    ? 'Keep ' +
      localName() +
      '’s bag and ' +
      game.state.coins +
      ' coins. Choose a name and a PIN just for this game.'
    : 'Open your saved bag and coins from the home server. First time here? Create a login on the device with your bag.';
  const form = body.querySelector('#signIn');
  const button = form.querySelector('button');
  button.textContent = register ? 'Save this player' : 'Log in to play';
  form.elements.pin.autocomplete = register ? 'new-password' : 'current-password';
  if (register) {
    form.elements.login.value = profile.name;
    button.insertAdjacentHTML(
      'beforebegin',
      '<label>Repeat player PIN<input name="confirm" type="password" inputmode="numeric" required maxlength="8" autocomplete="new-password"></label>',
    );
  }
  form.onsubmit = (e) => {
    e.preventDefault();
    if (register && form.elements.confirm.value !== form.elements.pin.value) {
      status('The two PINs need to match.');
      form.elements.confirm.focus();
      return;
    }
    submit(button, {
      type: register ? 'register' : 'login',
      login: form.elements.login.value.trim(),
      pin: form.elements.pin.value,
    });
  };
  locals(body, status);
}
