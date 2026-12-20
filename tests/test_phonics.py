"""Exercise pronunciation choices, timed sound groups and the actual offline audio."""

import io
import json
import unittest
import wave
from itertools import pairwise
from unittest.mock import patch

import phonics
import reading
import server


class PhonicsTests(unittest.TestCase):
    def test_sound_depends_on_word_and_spelling(self):
        words = {
            'cat': 'K AE T',
            'cake': 'K EY K -',
            'city': 'S IH T IY',
            'sheep': 'SH IY P',
            'book': 'B UH K',
            'moon': 'M UW N',
            'this': 'DH IH S',
            'thin': 'TH IH N',
            'clock': 'K L AA K',
            'bell': 'B EH L',
            'knee': '- N IY',
            'quick': 'KW IH K',
            'night': 'N AY T',
            'phone': 'F OW N -',
            'read': 'R EH D',
            'live': 'L IH V -',
            'teach': 'T IY CH',
            'car': 'K AR',
            'caught': 'K AO T',
            'action': 'AE K SH AX N',
            'jumped': 'JH AH M P T',
            'fox': 'F AA KS',
            'fizz': 'F IH Z',
        }
        for word, expected in words.items():
            with self.subTest(word=word):
                self.assertEqual(
                    [sound or '-' for _, _, sound in phonics.groups(word)], expected.split()
                )

    def test_bundled_words_use_lexicon_and_cover_every_tile(self):
        catalog = json.loads(server.BUNDLED_CATALOG.read_text())['lessons']
        words = set()
        for lesson in catalog.values():
            words.update(w.lower() for w in lesson['words'] + lesson['hearts'])
            for chain in lesson['chains']:
                words.update(w.lower() for w in chain['steps'])
        phonics.groups.cache_clear()
        with patch.object(
            phonics, 'regular', side_effect=AssertionError('unexpected guessed pronunciation')
        ):
            for word in sorted(words):
                with self.subTest(word=word):
                    parts = phonics.groups(word)
                    self.assertEqual(
                        [i for a, b, _ in parts for i in range(a, b)], list(range(len(word)))
                    )
                    self.assertTrue(any(sound for _, _, sound in parts))
                    for _, _, sound in parts:
                        if sound:
                            for code in sound.split('+'):
                                self.assertGreater(len(phonics.sound(code)), 2000)

    def test_invented_practice_word_has_sounds(self):
        self.assertEqual(
            [sound for _, _, sound in phonics.groups('shremp')], ['SH', 'R', 'EH', 'M', 'P']
        )

    def render(self, word, index, finish):
        spoken = []

        def voice(text, reader):
            self.assertEqual(reader, 'teacher')
            spoken.append(text)
            return (phonics.DATA / 'M.wav').read_bytes()

        audio, cues = phonics.render(word, index, finish, 'teacher', voice)
        with wave.open(io.BytesIO(audio)) as wav:
            self.assertEqual(wav.getframerate(), 22050)
            duration = wav.getnframes() * 1000 / 22050
        self.assertTrue(all(a[0] < b[0] for a, b in pairwise(cues)))
        self.assertLess(cues[-1][0], duration)
        return spoken, [(word[a:b], kind) for _, a, b, kind in cues]

    def test_last_pickup_comes_before_left_to_right_blend(self):
        spoken, cues = self.render('cat', 0, True)
        self.assertEqual(spoken, ['C.', 'Cat.'])
        self.assertEqual(
            cues,
            [
                ('c', 'name'),
                ('c', 'sound'),
                ('c', 'blend'),
                ('a', 'blend'),
                ('t', 'blend'),
                ('cat', 'word'),
            ],
        )

    def test_letter_in_team_silent_letter_and_replay(self):
        self.assertEqual(
            self.render('sheep', 1, False),
            (['H.', 'Together.'], [('h', 'name'), ('sh', 'team'), ('sh', 'sound')]),
        )
        words, cues = self.render('cake', 3, True)
        self.assertEqual(words, ['E.', 'Silent.', 'Cake.'])
        self.assertEqual(cues[1], ('e', 'silent'))
        self.assertNotIn(('e', 'blend'), cues)
        self.assertEqual(
            self.render('sheep', -1, True),
            (['Sheep.'], [('sh', 'blend'), ('ee', 'blend'), ('p', 'blend'), ('sheep', 'word')]),
        )

    def test_short_vowel_override_does_not_change_sentences(self):
        self.assertIn('ɛ', reading.lesson_text('Read. Read.'))
        self.assertIn('ɪ', reading.lesson_text('Spell the word. Live.'))
        self.assertEqual(reading.lesson_text('Read the book.'), 'Read the book.')

    @unittest.skipUnless(reading.available(), 'Full voice runs inside the Docker image')
    def test_actual_reader_returns_audible_names_sounds_and_word(self):
        for word in ['cat', 'sheep', 'cake', 'with', 'lead', 'live']:
            audio, cues = phonics.render(word, len(word) - 1, True, 'clear', server.speak_wav)
            with wave.open(io.BytesIO(audio)) as wav:
                for k, (start, _, _, stage) in enumerate(cues):
                    offset = round(start * wav.getframerate() / 1000)
                    end = (
                        round(cues[k + 1][0] * wav.getframerate() / 1000)
                        if k + 1 < len(cues)
                        else wav.getnframes()
                    )
                    wav.setpos(offset)
                    self.assertGreater(len(set(wav.readframes(end - offset))), 100, (word, stage))
