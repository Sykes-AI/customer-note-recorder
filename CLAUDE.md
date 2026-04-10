# Customer Note Recorder — Claude Code Instructions

## What this is
Voice-triggered note recorder for small business owners. Press F9 (or USB foot pedal) to start/stop recording. Transcribes locally via Whisper, auto-detects customer name, saves to SQLite.

## Structure
```
customer-note-recorder/
  recorder.py       # Main script — hotkey listener, audio capture, transcription
  view_notes.py     # CLI viewer for saved notes
  notes.db          # Auto-created SQLite database (gitignored)
  audio/            # Timestamped .wav recordings (gitignored)
  README.md
```

## Stack
- Python 3, requires admin privileges on Windows (global hotkey)
- `keyboard` — global hotkey listener (F9 default)
- `sounddevice` + `scipy` — audio capture and WAV file I/O
- OpenAI Whisper (local) — transcription (base model, ~145 MB first-run download)
- SQLite3 — note storage

## Rules
1. **Runs locally only.** No web server, no cloud dependency. Whisper runs on-device.
2. **Config via environment variables.** Hotkey, Whisper model size, audio directory all configurable via `os.environ.get()`.
3. **Customer name extraction** uses regex patterns on the transcript. Keep patterns simple.
4. **Database schema is fixed:** id, timestamp, duration_seconds, raw_transcript, customer_name, audio_file.
5. **Audio files are large.** Never commit .wav files to git.

## Notes
- First run downloads the Whisper model — warn the user
- Foot pedal maps to F9 by default; users can remap via env var
- This is a portfolio project demonstrating local AI for small business use
