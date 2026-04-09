# Customer Note Recorder

A voice-triggered note recorder for small business owners. Tap a foot pedal (or any hotkey) after a customer leaves, speak your note, tap again — it transcribes locally and saves to a searchable database.

---

## What it does

- **First hotkey press** → starts recording from your default microphone
- **Second hotkey press** → stops, transcribes via local Whisper, saves to SQLite
- Each note stores: timestamp, duration, full transcript, detected customer name, audio file path
- Audio files saved to `./audio/` as timestamped `.wav` files
- `view_notes.py` lets you browse and search saved notes

---

## Setup

### 1. Install Python dependencies

```bash
pip install keyboard sounddevice scipy openai-whisper
```

> **Note:** `openai-whisper` is the local Whisper package (runs on your machine — no API key needed). It may also pull in `torch` automatically.

### 2. Run as Administrator (Windows requirement)

The `keyboard` library needs elevated privileges to listen for global hotkeys. Right-click your terminal and choose **"Run as administrator"**, then:

```bash
python recorder.py
```

### 3. First-run model download

On first launch, Whisper downloads the model weights (~145 MB for `base`). This happens once; subsequent starts are instant.

---

## Files created at runtime

```
customer-note-recorder/
├── recorder.py        # main recorder script
├── view_notes.py      # companion viewer
├── notes.db           # SQLite database (auto-created)
└── audio/
    ├── note_2026-04-09_14-32-01.wav
    └── ...
```

---

## Remapping the hotkey

### Option A: Environment variable (simplest)

```bash
NOTE_HOTKEY=f8 python recorder.py
```

### Option B: Edit the script

Open `recorder.py` and change line:

```python
HOTKEY = os.environ.get("NOTE_HOTKEY", "f9")
```

Replace `"f9"` with any key name supported by the `keyboard` library:
- Single keys: `"f8"`, `"f10"`, `"insert"`, `"scroll lock"`, `"pause"`
- Combos: `"ctrl+shift+n"`, `"alt+r"`

Key names: https://github.com/boppreh/keyboard#api

---

## Connecting a USB foot pedal

Most USB foot pedals appear as standard HID keyboards and send a configurable keypress when triggered. Common setup:

1. **Plug in the pedal** — Windows should auto-install drivers (no software needed for basic HID pedals)
2. **Configure the pedal** using its companion software (e.g., Olympus DSS Player, VEC Infinity IN-USB-2 software, or generic HID configurator) to send a key that won't conflict with normal typing, like:
   - `F9` (default in this script)
   - `F13`–`F24` (extended keys, rare on regular keyboards)
   - `Scroll Lock` or `Pause/Break`
3. **Test it** by opening Notepad and pressing the pedal — you should see the key appear
4. Set `NOTE_HOTKEY` to match whatever key the pedal sends

### Recommended pedals

| Pedal | Notes |
|---|---|
| VEC Infinity IN-USB-2 | Widely used, configurable keys |
| Olympus RS-31H | Comes with configuration software |
| SCYTHE Genos USB | Simple 1-key pedal, cheap |
| Generic "USB foot switch" | Search Amazon — most work out of the box |

---

## Whisper model sizes

Trade off speed vs. accuracy by setting `WHISPER_MODEL`:

```bash
WHISPER_MODEL=small python recorder.py
```

| Model | Download | Speed | Accuracy |
|---|---|---|---|
| `tiny` | 75 MB | Very fast | Lower |
| `base` | 145 MB | Fast | Good ✓ (default) |
| `small` | 465 MB | Moderate | Better |
| `medium` | 1.4 GB | Slow | Very good |
| `large` | 2.9 GB | Very slow | Best |

For most short notes (< 60 seconds), `base` or `small` is the sweet spot.

---

## Blocking the hotkey from other apps

By default F9 still reaches other applications. To suppress it:

```bash
SUPPRESS_HOTKEY=1 python recorder.py
```

---

## Viewing saved notes

```bash
# All notes
python view_notes.py

# Notes from a specific date
python view_notes.py --date 2026-04-09

# Filter by customer name
python view_notes.py --customer Sarah

# Last 10 notes
python view_notes.py --last 10

# Search transcript text
python view_notes.py --search "refund"

# Full transcript + audio path for note #42
python view_notes.py --detail 42

# Summary stats
python view_notes.py --stats
```

---

## Customer name detection

The script looks for spoken patterns like:

- *"Note for **Sarah**..."*
- *"Customer **John Smith** came in about..."*
- *"Talked to **Mike** today..."*
- *"**Emily**'s order needs to be..."*

Detected names appear in the terminal confirmation and are saved to the database for filtering. If no name is detected the field is left blank — you can still search by transcript keyword.

---

## Running on Windows startup (optional)

To have the recorder start automatically:

1. Press `Win+R`, type `shell:startup`, press Enter
2. Create a shortcut to a `.bat` file containing:

```bat
@echo off
cd /d "C:\path\to\customer-note-recorder"
python recorder.py
```

Or use Task Scheduler with "Run with highest privileges" checked (required for the `keyboard` library).

---

## Database schema

```sql
CREATE TABLE notes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp        TEXT,     -- "2026-04-09 14:32:01"
    duration_seconds REAL,     -- 12.4
    raw_transcript   TEXT,     -- full Whisper output
    customer_name    TEXT,     -- extracted name or NULL
    audio_file       TEXT      -- path to .wav file
);
```

Access directly with any SQLite browser (e.g., [DB Browser for SQLite](https://sqlitebrowser.org/)).
