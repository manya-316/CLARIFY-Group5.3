"""No-button version of CLARIFY: the ENTER key starts and stops each recording.

  py nobutton.py record chicago    saves keywords/chicago_1.wav ... chicago_5.wav
  py nobutton.py run               live matching, speaks the phrase

Works on a Windows laptop (py) and on the Pi (python3).
Keep this file in the same folder as matcher.py, phrases.txt and the keywords folder.

Matching is done by matcher.py (sound-by-sound comparison), the same as clarify_pi.py.
"""
import os
import subprocess
import sys
import time

import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write

from matcher import match_keyword, warm_up   # sound-by-sound matching shared with clarify_pi.py

# CHANGED: paths now start from this file's folder, so it works from any PowerShell location
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEYWORDS_DIR = os.path.join(BASE_DIR, "keywords")
PHRASES_FILE = os.path.join(BASE_DIR, "phrases.txt")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "NEW_RECORDING")

RATE = 48000                 # the Pi's USB mic records at 48000, not 44100
TAKES = 5
last_command = {}            # remembers the last phrase used, for "on | off" toggles


def mic_rate():
    """ADDED: use 48000 if this computer's microphone accepts it, otherwise the microphone's own rate."""
    try:
        sd.check_input_settings(samplerate=RATE, channels=1, dtype="int16")
        return RATE
    except Exception:
        return int(sd.query_devices(kind="input")["default_samplerate"])


def record_clip(path):
    """Record from now until ENTER is pressed, then save to path."""
    chunks = []
    rate = mic_rate()

    def grab(indata, frames, when, status):
        chunks.append(indata.copy())

    with sd.InputStream(samplerate=rate, channels=1, dtype="int16", callback=grab):
        input("    Recording... press ENTER to stop ")
    if not chunks:
        return False
    write(path, rate, np.concatenate(chunks))
    return True


def record(keyword):
    os.makedirs(KEYWORDS_DIR, exist_ok=True)
    # ADDED: ask before replacing recordings that are already saved for this keyword
    if os.path.exists(os.path.join(KEYWORDS_DIR, f"{keyword}_1.wav")):
        answer = input(f"'{keyword}' already has recordings in the keywords folder. Replace them? (yes/no) ")
        if answer.strip().lower() != "yes":
            print("Nothing was changed.")
            return
    take = 1
    while take <= TAKES:
        input(f"[{take}/{TAKES}] Press ENTER, then say '{keyword}' ")
        path = os.path.join(KEYWORDS_DIR, f"{keyword}_{take}.wav")
        if record_clip(path):
            print(f"    Saved {path}")
            take += 1
    print(f"Done. Check that phrases.txt has a line starting with '{keyword}:'")


def load_phrases():
    phrases = {}
    if os.path.exists(PHRASES_FILE):
        with open(PHRASES_FILE) as f:
            for line in f:
                if ":" in line:
                    key, text = line.strip().split(":", 1)
                    phrases[key.strip().lower()] = text.strip()
    return phrases


def speak(text):
    """Windows text-to-speech on a laptop, eSpeak on the Pi, otherwise screen only."""
    try:
        if os.name == "nt":
            safe = text.replace("'", "''")
            subprocess.run(["PowerShell", "-Command",
                            "Add-Type -AssemblyName System.Speech; "
                            f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')"])
        else:
            subprocess.run(["espeak", text])
    except FileNotFoundError:
        print("    (No speech program found, so the phrase is shown on screen only.)")


def run():
    if not os.path.isdir(KEYWORDS_DIR):
        raise SystemExit(f"There is no keywords folder at {KEYWORDS_DIR}. Record some keywords first.")
    print("Loading reference recordings (the first time can take up to a minute)...")
    keywords = warm_up(KEYWORDS_DIR)
    if not keywords:
        raise SystemExit(f"No .wav files in {KEYWORDS_DIR}. Record some keywords first.")
    print(f"Loaded keywords: {', '.join(keywords)}")

    os.makedirs(OUTPUT_FOLDER, exist_ok=True)
    temp_path = os.path.join(OUTPUT_FOLDER, "temp_recording.wav")
    while True:
        input("\nPress ENTER, then say the word (Ctrl+C to quit) ")
        if not record_clip(temp_path):
            continue
        start = time.perf_counter()
        keyword = match_keyword(temp_path, KEYWORDS_DIR)
        if keyword is None:
            print("No matching keyword found.")
            continue

        text = load_phrases().get(keyword, "Command not recognized.")
        if "|" in text:
            options = [o.strip() for o in text.split("|")]
            index = (last_command.get(keyword, -1) + 1) % len(options)
            last_command[keyword] = index
            text = options[index]
        print(f"TIMING stop to speech: {time.perf_counter() - start:.2f} s")
        print(f"Matched Keyword: '{keyword}' -> Output Phrase: '{text}'")
        speak(text)


if __name__ == "__main__":
    try:
        if len(sys.argv) == 3 and sys.argv[1] == "record":
            record(sys.argv[2].strip().lower())
        elif len(sys.argv) == 2 and sys.argv[1] == "run":
            run()
        else:
            print("Usage:  py nobutton.py record <keyword>")
            print("        py nobutton.py run")
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")