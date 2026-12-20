"""Exercise the spelling reader with and without the installed Docker voice."""

import io
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import reading
import server


class ReaderTests(unittest.TestCase):
    def test_reader_default_and_classic_voices(self):
        with patch.object(reading, 'available', return_value=False):
            classic = server.list_voices()
            self.assertEqual(classic[0]['id'], 'teacher')
        with patch.object(reading, 'available', return_value=True):
            self.assertEqual(server.list_voices()[0]['id'], 'clear')
            self.assertEqual(server.list_voices()[1:], classic)

    def test_reader_uses_bounded_clean_lesson_text(self):
        with (
            patch.object(reading, 'available', return_value=True),
            patch.object(reading, 'synthesize', return_value=b'voice') as speak,
        ):
            self.assertIsNone(server.speak_wav('♥', 'clear'))
            self.assertEqual(server.speak_wav(' ♥Sheep. ' + 'x' * 200, 'clear'), b'voice')
            speak.assert_called_once_with('Sheep. ' + 'x' * 173)

    def test_classic_voice_still_works_when_the_model_fails(self):
        def classic(command, input, **kwargs):
            self.assertEqual(command[-1], '--stdin')
            self.assertEqual(input, b'Sheep.')
            self.assertIn(server.resolve_voice('teacher'), command)
            Path(command[2]).write_bytes(b'a' * 50)
            return server.subprocess.CompletedProcess(command, 0)

        with (
            patch.object(reading, 'available', return_value=True),
            patch.object(reading, 'synthesize', return_value=None),
            patch.object(server, 'ESPEAK', 'espeak-ng'),
            patch.object(server.subprocess, 'run', side_effect=classic),
        ):
            self.assertEqual(server.speak_wav('Sheep.', 'clear'), b'a' * 50)

    @unittest.skipUnless(reading.available(), 'Full voice runs inside the Docker image')
    def test_offline_reader_generates_and_reuses_playable_speech(self):
        phrase = 'Spell the word. Sheep.'
        audio = reading.synthesize(phrase)
        with wave.open(io.BytesIO(audio)) as clip:
            self.assertEqual(clip.getframerate(), 22050)
            self.assertGreater(clip.getnframes(), clip.getframerate())
            self.assertGreater(len(set(clip.readframes(clip.getnframes()))), 100)
        self.assertEqual(reading.synthesize(phrase), audio)
