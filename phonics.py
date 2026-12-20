"""Match spellings to US English sounds and build timed phonics audio."""

import gzip
import io
import wave
from array import array
from functools import cache, lru_cache
from pathlib import Path

DATA = Path(__file__).with_name('phonics_data')

# Use the lesson's reading for words with multiple pronunciations. Preserve the
# vowel in unstressed compound words when the two parts are read separately.
LESSON = {
    'with': 'W IH TH',
    'live': 'L IH V',
    'dove': 'D AH V',
    'monday': 'M AH N D EY',
    'furl': 'F ER L',
    'stepdad': 'S T EH P D AE D',
    'kickball': 'K IH K B AO L',
    'flattest': 'F L AE T IH S T',
    'bathtub': 'B AE TH T AH B',
    'the': 'DH AX',
    'february': 'F EH B R UW EH R IY',
    'wednesday': 'W EH N Z D EY',
    'dog': 'D AA G',
    'hotdog': 'HH AA T D AA G',
    'moth': 'M AA TH',
    'hoppy': 'HH AA P IY',
    'raw': 'R AO',
    'cost': 'K AO S T',
    'floss': 'F L AO S',
    'soft': 'S AO F T',
    'want': 'W AO N T',
    'because': 'B IH K AH Z',
    'was': 'W AH Z',
    'your': 'Y UH R',
    'poor': 'P UH R',
    'into': 'IH N T UH',
    'minute': 'M IH N IH T',
    'orange': 'AO R IH N JH',
    'target': 'T AA R G IH T',
    'rocket': 'R AA K IH T',
    'secret': 'S IY K R IH T',
    'honest': 'AA N IH S T',
    'women': 'W IH M IH N',
    'dentist': 'D EH N T IH S T',
    'unkind': 'AH NG K AY N D',
    'caught': 'K AO T',
    'bought': 'B AO T',
    'cough': 'K AO F',
    'chocolate': 'CH AA K L AX T',
}

# ARPAbet phones. The first choice also provides a simple reading for invented words.
SPELLINGS = {
    'a': 'AE EY AX AA AO EH IH AH',
    'b': 'B',
    'c': 'K S SH',
    'd': 'D T JH',
    'e': 'EH IY IH AX EY AH',
    'f': 'F V',
    'g': 'G JH ZH',
    'h': 'HH',
    'i': 'IH AY IY AX Y',
    'j': 'JH',
    'k': 'K',
    'l': 'L',
    'm': 'M',
    'n': 'N NG',
    'o': 'AA OW AO AH AX UW UH IH W+AH W+AX',
    'p': 'P',
    'q': 'K',
    'r': 'R',
    's': 'S Z SH ZH',
    't': 'T SH CH',
    'u': 'AH Y+UW UW UH IH AX W EH',
    'v': 'V',
    'w': 'W',
    'x': 'K+S G+Z Z K+SH',
    'y': 'Y IY AY IH AX',
    'z': 'Z ZH',
    'ch': 'CH K SH',
    'ck': 'K',
    'sh': 'SH',
    'th': 'TH DH',
    'ph': 'F',
    'wh': 'W',
    'tch': 'CH',
    'dg': 'JH',
    'ng': 'NG',
    'qu': 'K+W K',
    'gh': 'F G',
    'sc': 'S',
    'ti': 'SH CH',
    'ci': 'SH',
    'si': 'SH ZH',
    'ce': 'SH',
    'tu': 'CH',
    'ee': 'IY IH',
    'ea': 'IY EH EY AX',
    'ey': 'IY EY',
    'ie': 'IY AY EH',
    'ei': 'EY IY EH',
    'ai': 'EY EH AX IH',
    'ay': 'EY EH',
    'au': 'AO AE AA AH',
    'aw': 'AO AA',
    'ew': 'UW Y+UW',
    'oe': 'OW AH UW',
    'oa': 'OW AO',
    'ow': 'OW AW',
    'ou': 'AW AH UW UH AX OW AO',
    'oi': 'OY',
    'oy': 'OY',
    'ue': 'UW Y+UW',
    'ui': 'UW IH',
    'eo': 'IY EH',
    'igh': 'AY',
    'eigh': 'EY',
    'ough': 'OW AO UW AW AA',
    'augh': 'AO AA',
    'ar': 'AA+R ER',
    'ae': 'EH IY EY',
    'oo': 'UW UH AH AO',
    'or': 'AO+R ER',
    'er': 'ER',
    'ir': 'ER',
    'ur': 'ER',
    'ear': 'IH+R IY+R ER EH+R AA+R',
    'eir': 'EH+R',
    'oor': 'AO+R',
    'our': 'AO+R ER AW+ER',
    'le': 'AX+L',
    'eye': 'AY',
    'dge': 'JH',
    'ed': 'T D',
    'air': 'EH+R',
}
for letter in 'bcdfgklmnprstz':
    SPELLINGS[letter * 2] = SPELLINGS[letter]
SPELLINGS['zz'] += ' T+S'
LONG_VOWELS = {'a': 'EY', 'e': 'IY', 'i': 'AY', 'o': 'OW', 'u': 'Y+UW'}

# One recording for each of these common combinations.
COMBINED = {
    'K+W': 'KW',
    'K+S': 'KS',
    'Y+UW': 'YU',
    'AA+R': 'AR',
    'AO+R': 'OR',
    'EH+R': 'AIR',
    'IH+R': 'EAR',
    'IY+R': 'EAR',
}


@cache
def lexicon():
    with gzip.open(DATA / 'english.txt.gz', 'rt', encoding='ascii') as source:
        return dict(line.strip().split(' ', 1) for line in source)


def align(word, phones):
    """Longest spelling first, backtracking only if the remaining sounds cannot fit."""

    @cache
    def match(i, j):
        if i == len(word):
            return () if j == len(phones) else None
        for end in range(min(len(word), i + 4), i, -1):
            spelling = word[i:end]
            for sound in SPELLINGS.get(spelling, '').split():
                parts = sound.split('+')
                if phones[j : j + len(parts)] == parts:
                    rest = match(end, j + len(parts))
                    if rest is not None:
                        return ((i, end, COMBINED.get(sound, sound)), *rest)
        # Silent letters still get an individual spoken cue when picked up.
        if word[i] in 'bdeghklmnoprstuw':
            rest = match(i + 1, j)
            if rest is not None:
                return ((i, i + 1, ''), *rest)
        return None

    return match(0, 0)


def regular(word):
    i = 0
    while i < len(word):
        end = next(
            j
            for j in range(min(len(word), i + 4), i, -1)
            if word[i:j] in SPELLINGS and word[i:j] not in ('ti', 'ci', 'si', 'ce', 'tu', 'ed')
        )
        part = word[i:end]
        phone = SPELLINGS[part].split()[0]
        if part == 'e' and end == len(word) and i >= 2 and word[i - 1] not in 'aeiou':
            phone = ''
        elif (
            part in LONG_VOWELS
            and end == len(word) - 2
            and word.endswith('e')
            and word[end] not in 'aeiou'
        ):
            phone = LONG_VOWELS[part]
        elif part in ('c', 'g') and word[end : end + 1] in ('e', 'i', 'y'):
            phone = 'S' if part == 'c' else 'JH'
        yield i, end, COMBINED.get(phone, phone)
        i = end


@lru_cache(maxsize=512)
def groups(word):
    phones = LESSON.get(word) or lexicon().get(word)
    if phones and word.endswith(('est', 'es', 'ed')):
        phones = phones.replace(' AX S T', ' IH S T').replace(' AX Z', ' IH Z').replace(' AX D', ' IH D')
    if phones and word.startswith('un') and phones.startswith('AX N '):
        phones = 'AH' + phones[2:]
    return (phones and align(word, phones.split())) or tuple(regular(word))


RATE = 22050


def pcm(source):
    with wave.open(source, 'rb') as wav:
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
            raise ValueError('Expected 22.05 kHz mono speech')
        return wav.readframes(wav.getnframes())


@cache
def sound(code):
    return pcm(str(DATA / (code + '.wav')))


@lru_cache(maxsize=128)
def spoken(speak, voice, phrase):
    clip = speak(phrase, voice)
    if not clip:
        raise ValueError('Speech unavailable')
    # Remove the long end pause from single-letter TTS clips, retaining quiet
    # consonants. Use the same headroom and approximate level as the sound bank.
    samples = array('h', pcm(io.BytesIO(clip)))
    last = next((i for i, v in enumerate(reversed(samples)) if abs(v) > 120), len(samples))
    if last == len(samples):
        raise ValueError('Empty speech')
    samples = samples[: len(samples) - max(0, last - RATE // 20)]
    rms = (sum(x * x for x in samples) / len(samples)) ** 0.5
    gain = min(28000 / max(map(abs, samples)), 3800 / rms)
    return array('h', (round(v * gain) for v in samples)).tobytes()


def render(word, index, finish, voice, speak):
    """Render one pickup, optionally followed by a left-to-right blend.

    Cues use audio time so slow playback and pauses stay in sync. Index -1
    means a heart or a replay, where there is no single letter to name.
    """
    parts = groups(word)
    data = bytearray()
    cues = []

    def add(start, end, kind, clip, pause):
        data.extend(b'\0\0' * (RATE * pause // 1000))
        cues.append([round(len(data) * 500 / RATE), start, end, kind])
        data.extend(clip)

    def play_sounds(start, end, codes, kind, pause):
        for code in codes.split('+'):
            add(start, end, kind, sound(code), pause)
            pause = 65

    if index >= 0:
        start, end, codes = next(p for p in parts if p[0] <= index < p[1])
        name = word[index].upper()
        add(index, index + 1, 'name', spoken(speak, voice, name + '.'), 70)
        if not codes:
            add(index, index + 1, 'silent', spoken(speak, voice, 'Silent.'), 90)
        else:
            if end - start > 1:
                add(start, end, 'team', spoken(speak, voice, 'Together.'), 60)
            play_sounds(start, end, codes, 'sound', 120)
    if finish:
        pause = 390 if index >= 0 else 65
        for start, end, codes in parts:
            if codes:
                play_sounds(start, end, codes, 'blend', pause)
                pause = 155
        add(0, len(word), 'word', spoken(speak, voice, word.capitalize() + '.'), 340)
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, RATE, 0, 'NONE', ''))
        wav.writeframes(data)
    return output.getvalue(), cues
