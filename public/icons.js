const drawings = {
  sprout:
    '<path d="M12 21V10" stroke="#226447" stroke-width="3"/><path d="M12 13Q0 13 2 4Q12 4 12 13" fill="#90df50"/><path d="M12 15Q12 4 22 6Q22 15 12 15" fill="#4db753"/><path d="M3 22Q12 13 21 22Z" fill="#cc8241"/>',
  sheep:
    '<path fill="#fffce5" d="M4 13Q0 6 6 6Q8 0 12 4Q17 0 19 6Q25 6 20 14Q22 23 12 21Q2 23 4 13Z"/><path fill="#875034" d="M3 10H21L17 14L15 19H9L7 14Z"/><path stroke="white" d="M10 12V13M14 12V13"/>',
  cow: '<path d="M5 8L1 3L9 6H15L23 3L19 8" fill="#ffc24e"/><rect x="4" y="5" width="16" height="16" rx="5" fill="#fff5da"/><path d="M5 6H12V12H5Z" fill="#95603e" stroke="none"/><path d="M9 10V11M15 10V11"/><rect x="5" y="14" width="14" height="8" rx="4" fill="#ff9d8a"/><path d="M9 17V18M15 17V18"/>',
  hen: '<path fill="#f74a3d" d="M8 10Q5 1 10 4Q14 -1 14 5Q21 2 16 11"/><rect x="4" y="7" width="16" height="15" rx="6" fill="#fff6d3"/><path d="M8 12V13M16 12V13"/><path d="M8 16L12 14L16 16L12 19Z" fill="#ffb21f"/>',
  wheat:
    '<path d="M12 22V6"/><path fill="#ffbf33" d="M12 9L9 5L12 1L15 5Z M12 14Q5 14 5 7Q12 7 12 14Q12 7 19 7Q19 14 12 14 M12 20Q5 20 5 14Q12 14 12 20Q12 14 19 14Q19 20 12 20"/>',
  carrot:
    '<path d="M15 10L12 2L16 4L20 1L19 6L23 8Z" fill="#73cf43"/><path fill="#ff8822" d="M2 22Q6 3 14 8Q23 14 2 22Z"/><path d="M7 12L10 14M13 17L11 16"/>',
  corn: '<rect x="6" y="2" width="12" height="19" rx="6" fill="#ffc83b"/><path d="M7 7H17M7 11H17M12 2V16"/><path d="M12 22Q3 22 2 10L12 17L22 10Q20 22 12 22" fill="#6bbf43"/>',
  wool: '<path fill="#fffceb" d="M4 15Q0 6 7 7Q8 1 14 5Q21 1 21 11Q25 20 16 20Q7 24 4 15Z"/><path fill="none" d="M7 12Q10 7 14 12Q19 10 18 15"/>',
  milk: '<path fill="#f7ffff" d="M8 3H16V8L19 11V22H5V11L8 8Z"/><path fill="#51c7ed" d="M7 2H17V6H7ZM5 13H19V18H5Z"/>',
  egg: '<path d="M12 2C6 2 2 14 6 19Q12 25 18 19C22 14 18 2 12 2" fill="#ffdfbc"/><path d="M9 8L8 12" stroke="white"/>',
  players:
    '<path fill="#d999ff" d="M10 20v-4q1-5 6-5t7 5v4z"/><circle fill="#fcc593" cx="17" cy="7" r="4"/><path fill="#59dae8" d="M1 21v-5q1-5 7-5t7 5v5z"/><circle fill="#ffd9ad" cx="8" cy="6.5" r="5"/>',
  coin: '<circle fill="#ffb415" cx="12" cy="12" r="10"/><circle fill="#f58c19" stroke="#ffdc44" cx="12" cy="12" r="7"/><path fill="#fff489" stroke="none" d="M12 5l4 7-4 7-4-7z"/>',
  star: '<path fill="#ffe063" d="M12 1l3 7 8 1-6 6 2 7-7-4-7 4 2-7-6-6 8-1z"/>',
  book: '<path fill="#ef6646" d="M2 4h7l3 2 3-2h7v16h-7l-3 2-3-2H2z"/><path fill="#ffedb8" d="M4 2h5l3 2 3-2h5v15h-5l-3 2-3-2H4zM12 4v15M6 7h3m6 0h3M6 11h3m6 0h3"/>',
  sound:
    '<path fill="#6dd7fe" d="M2 9h4l6-6v18l-6-6H2z"/><path fill="none" d="M15 8q4 4 0 8m3-11q7 7 0 14"/>',
  view: '<path d="M1 12q11-16 22 0-11 16-22 0" fill="#fff"/><circle cx="12" cy="12" r="5" fill="#61bcf1"/><circle cx="12" cy="12" r="2"/>',
  play: '<path d="M5 2l16 10L5 22z" fill="#fffbe3"/>',
  bulb: '<path fill="#ffee5f" d="M9 17C9 14 4 13 4 9a8 8 0 1116 0c0 4-5 5-5 8z"/><path fill="#a3b5ca" d="M8 17h8v4H8zM10 23h4M9 9l3 3 3-3m-3 3v5"/>',
  help: '<circle cx="12" cy="12" r="10" fill="#67c3fb"/><path d="M8 9a4 4 0 118 0c0 3-4 3-4 6m0 3v.2" stroke-width="2.5" fill="none"/>',
  menu: '<path d="M3 5h18M3 12h18M3 19h18" stroke-width="3.5"/>',
  map: '<path d="M1 5l7-3 8 3 7-3v17l-7 3-8-3-7 3z" fill="#8fda56"/><path d="M8 2v17l8 3V5z" fill="#ffda89"/><path d="M3 10l5 3 9-3 4 3" stroke="#3e95df" fill="none"/><path d="M12 11C2 1 22 1 12 11" fill="#ff6047"/>',
  jump: '<path fill="#fffbea" d="M2 12L12 2l10 10h-6v6H8v-6zM7 22h10"/>',
  pick: '<path fill="#cb7b33" d="M2 20L16 6l3 3L5 23z"/><path fill="#c6edfd" d="M4 3q8-3 14 3t3 14l-4-7-6-6z"/><path fill="#996341" d="M12 8l5-5 4 4-5 5z"/>',
  boots:
    '<path fill="#ba6932" d="M4 2h11v10l6 3v6H3z"/><path d="M3 16h18v5H3zM3 2h13v4H3z" fill="#804630"/><path d="M9 9h5m-5 3h5" stroke="#f5d45b"/>',
  shop: '<path fill="#ecac6b" d="M4 9h16v13H4z"/><path fill="#81452a" d="M9 14h6v8H9z"/><path fill="#ff684d" d="M4 2h16l3 8q-2 4-5 1-3 3-6 0-3 3-6 0-3 3-5-1z"/><path d="M8 3L7 10h4V3m3 0v7h4l-2-7" fill="#fffae1" stroke="none"/>',
  bag: '<path d="M9 6V2h6v4"/><rect x="3" y="5" width="18" height="17" rx="4" fill="#bb6b39"/><path fill="#f5a84e" d="M3 7h18v6H3zM7 16h10v5H7z"/><path fill="#ffd458" d="M10 11h4v4h-4z"/>',
};
function svg(body) {
  return (
    '<svg viewBox="0 0 24 24" aria-hidden="true" stroke="#203043" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' +
    body +
    '</svg>'
  );
}
export function block(color) {
  return svg(
    '<path fill="#' +
      color +
      '" d="M12 1L23 6.5V18l-11 5-11-5V6.5z"/><path fill="#fff4" d="M1 6.5L12 1l11 5.5-11 5.5z"/><path d="M12 12l11-5.5V18l-11 5z" fill="#0003"/><path fill="#fff6" stroke="none" d="M3 10l3 1.5v3L3 13zm4 5 3 1.5v2L7 17z"/>',
  );
}
export function icon(name) {
  return name === 'block' ? block('df9151') : svg(drawings[name]);
}

export function itemIcon(rules, id) {
  if (id < rules.blockCount) return block(rules.materials[id][1]);
  return icon(
    ['sprout', 'sprout', 'sprout', 'wheat', 'carrot', 'corn', 'wool', 'milk', 'egg'][
      id - rules.blockCount
    ],
  );
}
