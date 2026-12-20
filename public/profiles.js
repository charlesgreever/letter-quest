// Keep the selected profile fixed for this tab, including in-flight world writes.
// Nicknames can change freely and are never used as credentials.
function create(name) {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const key = Array.from(bytes, (n) => n.toString(16).padStart(2, '0')).join('');
  const profiles = list();
  profiles.push({ key, name });
  localStorage.setItem('lq_profiles', JSON.stringify(profiles));
  return key;
}

function list() {
  return JSON.parse(localStorage.getItem('lq_profiles') || '[]');
}

let key;
export const playerHeaders = {};
export function startProfile() {
  const selected = sessionStorage.getItem('lq_active') || localStorage.getItem('lq_active');
  key =
    list().find((p) => p.key === selected)?.key ||
    list()[0]?.key ||
    create(localStorage.getItem('lq_nickname') || '');
  sessionStorage.setItem('lq_active', key);
  if (!localStorage.getItem('lq_active')) localStorage.setItem('lq_active', key);

  playerHeaders['X-Letter-Quest-Player'] = key;
  showProfile();
}

export const profile = {
  get name() {
    return list().find((p) => p.key === key)?.name || '';
  },
  rename(name) {
    const profiles = list();
    profiles.find((p) => p.key === key).name = name;
    localStorage.setItem('lq_profiles', JSON.stringify(profiles));
    showProfile();
  },
};

function choose(id) {
  localStorage.setItem('lq_active', id);
  sessionStorage.setItem('lq_active', id);
  location.reload();
}

function showProfile() {
  const profiles = list();
  const index = profiles.findIndex((p) => p.key === key);
  document.querySelector('#profile span').textContent = profiles[index].name || 'Player ' + (index + 1);
}

export function picker(body, status) {
  body.innerHTML =
    '<p>Each player has a bag and coins. Choose who’s playing on this device.</p><div id="profiles"></div>' +
    '<form id="newPlayer"><label>New player<input required maxlength="16" autocomplete="off" placeholder="Nickname"></label><button class="green">Add player</button></form>';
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
    body.querySelector('#profiles').append(row);
  });
  body.querySelector('form').onsubmit = (event) => {
    event.preventDefault();
    const name = body.querySelector('input').value.trim();
    if (!/^[\p{L}\p{N} -]+$/u.test(name)) return status('Use letters, numbers, spaces or dashes.');
    if (list().some((p) => p.name.toLowerCase() === name.toLowerCase()))
      return status('Choose a different nickname.');
    choose(create(name));
  };
}
