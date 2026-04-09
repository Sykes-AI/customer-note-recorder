#!/usr/bin/env python3
"""
Customer Note Recorder
======================
Press the hotkey (default: F9) once to start recording, again to stop.
The note is transcribed locally via Whisper and saved to notes.db.

Run with:
    python recorder.py

Override hotkey or model via environment variables:
    NOTE_HOTKEY=f8 python recorder.py
    WHISPER_MODEL=small python recorder.py
"""

import os
import re
import time
import threading
import sqlite3
from datetime import datetime
from pathlib import Path

import keyboard
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
import whisper

# ── Configuration ──────────────────────────────────────────────────────────────
HOTKEY       = os.environ.get("NOTE_HOTKEY", "f9")
SAMPLE_RATE  = 16000   # Hz — Whisper expects 16 kHz
CHANNELS     = 1
MODEL_SIZE   = os.environ.get("WHISPER_MODEL", "base")   # tiny | base | small | medium | large
SUPPRESS_KEY = os.environ.get("SUPPRESS_HOTKEY", "0") == "1"  # set to 1 to block F9 from other apps

BASE_DIR  = Path(__file__).parent
DB_PATH   = BASE_DIR / "notes.db"
AUDIO_DIR = BASE_DIR / "audio"

# ── Customer name extraction ───────────────────────────────────────────────────
# Matches spoken patterns like "customer John", "talked to Sarah", "for Mike", etc.
_NAME_PATTERNS = [
    r"\bcustomer\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
    r"\bclient\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
    r"\bfor\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
    r"\btalked?\s+(?:to|with)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
    r"\bmet\s+with\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)'s\s+(?:order|account|appointment|visit|item)\b",
    r"\bnote\s+for\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
]


def _extract_customer_name(text: str) -> str | None:
    for pattern in _NAME_PATTERNS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).title()
    return None


# ── Database ───────────────────────────────────────────────────────────────────

def _init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp        TEXT    NOT NULL,
            duration_seconds REAL    NOT NULL,
            raw_transcript   TEXT    NOT NULL,
            customer_name    TEXT,
            audio_file       TEXT    NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def _save_note(timestamp: str, duration: float, transcript: str,
               customer_name: str | None, audio_file: str):
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO notes
           (timestamp, duration_seconds, raw_transcript, customer_name, audio_file)
           VALUES (?, ?, ?, ?, ?)""",
        (timestamp, duration, transcript, customer_name, audio_file),
    )
    conn.commit()
    conn.close()


# ── Recorder ───────────────────────────────────────────────────────────────────

class NoteRecorder:
    def __init__(self):
        self._recording  = False
        self._chunks: list[np.ndarray] = []
        self._start_time: float = 0.0
        self._stream: sd.InputStream | None = None
        self._lock = threading.Lock()
        self._model = None

        AUDIO_DIR.mkdir(exist_ok=True)
        _init_db()

        print(f"  Loading Whisper '{MODEL_SIZE}' model "
              f"(first run downloads ~{_model_size_hint(MODEL_SIZE)})...")
        self._model = whisper.load_model(MODEL_SIZE)
        print(f"  Model ready.\n")
        print(f"  Hotkey : [{HOTKEY.upper()}]  — press once to start, again to stop")
        print(f"  Notes  : {DB_PATH}")
        print(f"  Audio  : {AUDIO_DIR}\n")
        print("─" * 60)
        print("  Waiting for hotkey...  (Ctrl+C to quit)")
        print("─" * 60 + "\n")

    # Called from the keyboard hook thread — must return quickly
    def toggle(self):
        with self._lock:
            if not self._recording:
                self._start()
            else:
                threading.Thread(target=self._stop_and_transcribe, daemon=True).start()

    def _audio_callback(self, indata, frames, time_info, status):
        if self._recording:
            self._chunks.append(indata.copy())

    def _start(self):
        self._chunks = []
        self._start_time = time.time()
        self._recording = True
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            callback=self._audio_callback,
        )
        self._stream.start()
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}]  Recording...  press [{HOTKEY.upper()}] to stop\n")

    def _stop_and_transcribe(self):
        self._recording = False
        duration = time.time() - self._start_time

        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

        if not self._chunks:
            print("  (no audio captured — is the microphone available?)\n")
            return

        now        = datetime.now()
        file_ts    = now.strftime("%Y-%m-%d_%H-%M-%S")
        display_ts = now.strftime("%Y-%m-%d %H:%M:%S")

        # Save WAV
        audio_data  = np.concatenate(self._chunks, axis=0)
        audio_int16 = (audio_data * 32767).clip(-32768, 32767).astype(np.int16)
        audio_path  = AUDIO_DIR / f"note_{file_ts}.wav"
        wavfile.write(str(audio_path), SAMPLE_RATE, audio_int16)

        print(f"  Stopped ({duration:.1f}s). Transcribing...\n")

        result     = self._model.transcribe(str(audio_path), language="en", fp16=False)
        transcript = result["text"].strip()

        customer_name = _extract_customer_name(transcript)
        _save_note(display_ts, round(duration, 2), transcript, customer_name, str(audio_path))

        preview = (transcript[:100] + "...") if len(transcript) > 100 else transcript

        print("┌" + "─" * 58 + "┐")
        print(f"│  Saved    {display_ts:<46}│")
        print(f"│  Duration {duration:.1f}s{'':<53}│"[:61] + "│")
        if customer_name:
            cname_line = f"│  Customer {customer_name:<46}│"
            print(cname_line[:61] + "│")
        print(f"│  Note     {preview:<46}│"[:61] + "│")
        print("└" + "─" * 58 + "┘\n")
        print(f"  Press [{HOTKEY.upper()}] to record another note.\n")


def _model_size_hint(size: str) -> str:
    return {"tiny": "75 MB", "base": "145 MB", "small": "465 MB",
            "medium": "1.4 GB", "large": "2.9 GB"}.get(size, "?")


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    print("\n  Customer Note Recorder\n")
    recorder = NoteRecorder()
    keyboard.add_hotkey(HOTKEY, recorder.toggle, suppress=SUPPRESS_KEY)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n  Exiting. Notes saved to:", DB_PATH)


if __name__ == "__main__":
    main()
