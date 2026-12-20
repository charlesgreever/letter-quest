"""Local reading voice. Load once and reuse the model between spelling prompts."""

import io
import os
import re
import threading
import wave
from functools import lru_cache
from pathlib import Path

MODEL = os.environ.get("LETTER_QUEST_VOICE")
_lock = threading.Lock()
_voice = None
_failed = False

# The short-e, silent-e exception and unvoiced-th lessons have specific readings.
# Leave connected speech (including practice sentences) to the normal reader.
_LESSON_IPA = {'lead': 'lˈɛd', 'read': 'ɹˈɛd', 'live': 'lˈɪv', 'with': 'wˈɪθ'}


def lesson_text(text):
    prompt = re.fullmatch(
        r'(?:Spell the word\. |Change [a-z], to [a-z]\. |Find the heart\. )?'
        r'(Lead|Read|Live|With)\.(?: \1\.)?',
        text,
    )
    if not prompt:
        return text
    word = prompt.group(1)
    return text.replace(word + '.', '[[' + _LESSON_IPA[word.lower()] + ']].')


def available():
    return bool(MODEL and not _failed and Path(MODEL).is_file() and Path(MODEL + '.json').is_file())


@lru_cache(maxsize=64)
def synthesize(text):
    global _voice, _failed
    with _lock:
        if not available():
            return None
        try:
            from piper_tts import PiperVoice, SynthesisConfig

            if _voice is None:
                _voice = PiperVoice.load(MODEL)
            output = io.BytesIO()
            with wave.open(output, 'wb') as wav:
                _voice.synthesize_wav(
                    lesson_text(text),
                    wav,
                    syn_config=SynthesisConfig(
                        length_scale=1.14, noise_scale=0.45, noise_w_scale=0.45, sentence_silence=0.35
                    ),
                )
            return output.getvalue()
        except Exception as exc:  # noqa: BLE001 - native inference errors vary by backend
            # A faulty optional speech backend must not interrupt the lesson.
            if _voice is None:
                _failed = True
            print("Reading voice unavailable:", type(exc).__name__, flush=True)
            return None
