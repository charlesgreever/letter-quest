export function words(text) {
  return [
    ...new Set(
      text
        .toLowerCase()
        .split(/[^a-z]+/)
        .filter((w) => w.length >= 2 && w.length <= 12),
    ),
  ];
}

export function chains(text) {
  return text
    .split(/\n+/)
    .map((line) => ({
      steps: line
        .toLowerCase()
        .split(/[^a-z]+/)
        .filter((w) => w.length >= 2 && w.length <= 12),
    }))
    .filter((c) => c.steps.length > 1);
}

// A single substitution can be mined as a swap. For insertions, removals and
// multi-letter changes the reader gets to spell the entire new word.
export function spell(word, previous = '') {
  word = word.toLowerCase();
  const differences = [...word].map((c, i) => (c === previous[i] ? -1 : i)).filter((i) => i >= 0);
  const swap = previous.length === word.length && differences.length === 1;
  return {
    word,
    remaining: swap ? [word[differences[0]]] : [...word],
    prompt: swap
      ? 'Change ' + previous[differences[0]] + ' to ' + word[differences[0]]
      : 'Spell the word',
    index: swap ? differences[0] : -1,
  };
}

export function readingPrompt(quest, repeat = false) {
  if (quest.sentence) return quest.sentence;
  // Start a new sentence so the reader pauses between the cue and each whole word.
  const word = quest.word[0].toUpperCase() + quest.word.slice(1) + '.';
  if (repeat) return word + ' ' + word;
  // Without this pause the reader pronounces "a" in "Change a to e" as an article.
  return quest.prompt.replace(' to ', ', to ') + '. ' + word;
}

// Pick the leftmost unclaimed copy of each letter. A chain swap always
// belongs to its changed position, even when that letter appears twice.
export function remainingTiles(quest) {
  if (quest.index >= 0) return quest.remaining.length ? [quest.index] : [];
  const counts = {};
  for (const ch of quest.remaining) counts[ch] = (counts[ch] || 0) + 1;
  const tiles = [];
  for (let i = quest.word.length - 1; i >= 0; i--) {
    const ch = quest.word[i];
    if (counts[ch] > 0) {
      counts[ch]--;
      tiles.unshift(i);
    }
  }
  return tiles;
}

export function quests(lesson) {
  const result = [];
  for (
    let i = 0;
    i < Math.max(lesson.chains.length, lesson.hearts.length, lesson.sentences.length);
    i++
  ) {
    const steps = lesson.chains[i]?.steps || [];
    steps.forEach((w, j) => result.push(spell(w, steps[j - 1])));
    if (lesson.hearts[i])
      result.push({
        word: lesson.hearts[i].toLowerCase(),
        prompt: 'Find the heart',
        remaining: ['♥'],
        index: -1,
      });
    if (lesson.sentences[i]) result.push({ sentence: lesson.sentences[i] });
  }
  return result.concat(lesson.words.map((w) => spell(w)));
}

export function shuffled(list) {
  const deck = list.slice();
  for (let i = deck.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [deck[i], deck[j]] = [deck[j], deck[i]];
  }
  return deck;
}

export function hunt(quest) {
  if (quest.remaining.includes('♥')) return ['♥'];
  const extras = shuffled([...'abcdefghijklmnopqrstuvwxyz'].filter((c) => !quest.word.includes(c)));
  return [...quest.remaining, ...extras.slice(0, 2)];
}

// prettier-ignore
export const freeWords = {
    3: ['cat','dog','sun','hat','cup','bed','big','red','box','pen','pig','fox','jam','map','bat','car','bug','egg','fan','log','net','owl','van','zip','run','hop','sit','hen','bus','mom','dad'],
    4: ['fish','frog','bird','cake','milk','boat','tree','star','moon','rain','jump','rope','lion','wolf','duck','nest','bell','corn','hand','kite','lamp','play','look','come','like','this','that','with','they','have','said','went','blue'],
    5: ['house','apple','snake','horse','cloud','train','bread','sheep','light','water','plant','happy','night','green','chair','table','mouse','lemon','peach','tiger','grape','again','great','under','where','after'],
    6: ['school','friend','summer','winter','orange','purple','yellow','monkey','dinner','garden','pencil','little','sister','brother']
  };
