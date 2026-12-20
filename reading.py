"""Local reading voice. Load once and reuse the model between spelling prompts."""

import io
import os
import threading
import wave
from functools import lru_cache
from pathlib import Path

MODEL = os.environ.get("LETTER_QUEST_VOICE")
_lock = threading.Lock()
_voice = None
_failed = False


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
                    text,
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
