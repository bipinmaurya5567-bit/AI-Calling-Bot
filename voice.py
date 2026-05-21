"""
voice.py
--------
Voice I/O layer for the AI Calling Bot (Stage 2).
Uses sounddevice (no C++ compile needed on Windows) + SpeechRecognition.

Provides:
  listen()  — capture microphone input → text
  speak()   — convert text → speech via pyttsx3
"""

import numpy as np
import sounddevice as sd
import speech_recognition as sr
import pyttsx3

# ── TTS Engine (singleton) ────────────────────────────────────────────────────
_engine = pyttsx3.init()
_engine.setProperty("rate",   150)    # words per minute
_engine.setProperty("volume", 1.0)    # 0.0 – 1.0

# Optional: prefer a female / clearer voice if available
_voices = _engine.getProperty("voices")
for _v in _voices:
    if "zira" in _v.name.lower() or "female" in _v.name.lower():
        _engine.setProperty("voice", _v.id)
        break

# ── Recogniser (singleton) ────────────────────────────────────────────────────
_recogniser = sr.Recognizer()

# ── Audio constants ───────────────────────────────────────────────────────────
SAMPLE_RATE      = 16_000   # Hz  (16 kHz — ideal for speech)
SAMPLE_WIDTH     = 2        # bytes per sample (int16)
CHANNELS         = 1
CHUNK_SEC        = 0.1      # seconds per recording chunk (100 ms)
CHUNK_FRAMES     = int(SAMPLE_RATE * CHUNK_SEC)
SILENCE_RMS      = 400      # RMS below this → silence
SILENCE_CHUNKS   = 15       # ~1.5 s silence → end of phrase


# ── Public API ────────────────────────────────────────────────────────────────

def speak(text: str) -> None:
    """
    Convert *text* to speech and block until playback finishes.
    Echoes the bot line to the terminal.
    """
    print(f"\n🤖 Bot  : {text}")
    _engine.say(text)
    _engine.runAndWait()


def listen(timeout: int = 5, phrase_limit: int = 15) -> str | None:
    """
    Listen on the default microphone and return recognised text.

    Args:
        timeout:      Max seconds to wait for speech to *begin*.
        phrase_limit: Max seconds to record *after* speech begins.

    Returns:
        Recognised text string, or None on silence / failure.
    """
    print("\n🎤 Listening …  (speak now)")

    max_timeout_chunks  = int(timeout      / CHUNK_SEC)
    max_phrase_chunks   = int(phrase_limit / CHUNK_SEC)

    audio_chunks:  list[np.ndarray] = []
    speech_started = False
    silence_count  = 0

    try:
        for i in range(max_timeout_chunks + max_phrase_chunks):

            chunk = sd.rec(
                CHUNK_FRAMES,
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocking=True,
            )
            rms = _rms(chunk)

            # ── Waiting for speech to start (timeout window) ──────────────
            if not speech_started:
                if rms > SILENCE_RMS:
                    speech_started = True
                    audio_chunks.append(chunk)
                elif i >= max_timeout_chunks - 1:
                    print("⏱️  No speech detected (timeout).")
                    return None

            # ── Recording the phrase ──────────────────────────────────────
            else:
                audio_chunks.append(chunk)

                if rms < SILENCE_RMS:
                    silence_count += 1
                    if silence_count >= SILENCE_CHUNKS:
                        break          # natural end of phrase
                else:
                    silence_count = 0  # reset on voice activity

    except Exception as exc:
        print(f"❌ Microphone error: {exc}")
        return None

    if not audio_chunks:
        print("🔇 No audio captured.")
        return None

    # ── Convert numpy arrays → SpeechRecognition AudioData ────────────────
    raw_bytes = np.concatenate(audio_chunks, axis=0).tobytes()
    audio_data = sr.AudioData(raw_bytes, SAMPLE_RATE, SAMPLE_WIDTH)

    # ── Recognise via Google free API ─────────────────────────────────────
    try:
        text = _recogniser.recognize_google(audio_data)
        print(f"👤 You   : {text}")
        return text.strip()
    except sr.UnknownValueError:
        print("🔇 Could not understand audio.")
        return None
    except sr.RequestError as exc:
        print(f"❌ Speech recognition service error: {exc}")
        return None


# ── Utility ───────────────────────────────────────────────────────────────────

def _rms(chunk: np.ndarray) -> float:
    """Return the Root-Mean-Square amplitude of a numpy audio chunk."""
    return float(np.sqrt(np.mean(chunk.astype(np.float64) ** 2)))
