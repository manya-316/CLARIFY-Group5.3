"""Accuracy check using only the saved keyword recordings (no extra test clips needed).

Each recording is taken out in turn and matched against all the others, using the
same method as clarify_pi.py (mean of 13 MFCCs, closest recording wins). This is
called a leave-one-out test.

Run from the folder that contains 'keywords':   py check_accuracy.py
"""
import os
import re

import librosa
import numpy as np

KEYWORDS_DIR = "keywords"


def keyword_of(filename):
    """steelers_3.wav -> steelers"""
    return re.sub(r"[_\-\s]*\d+$", "", os.path.splitext(filename)[0])


def fingerprint(path):
    y, sr = librosa.load(path, sr=None)
    return np.mean(librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13), axis=1)


files = sorted(f for f in os.listdir(KEYWORDS_DIR) if f.endswith(".wav"))
if len(files) < 2:
    raise SystemExit(f"Need at least two .wav files in '{KEYWORDS_DIR}'.")

print(f"Reading {len(files)} recordings...")
prints = {f: fingerprint(os.path.join(KEYWORDS_DIR, f)) for f in files}

per_word = {}      # keyword -> [correct, total]
mistakes = []      # (file, expected, matched)
for f in files:
    others = [g for g in files if g != f]
    closest = min(others, key=lambda g: np.linalg.norm(prints[f] - prints[g]))
    expected, matched = keyword_of(f), keyword_of(closest)
    score = per_word.setdefault(expected, [0, 0])
    score[1] += 1
    if matched == expected:
        score[0] += 1
    else:
        mistakes.append((f, expected, matched))

print()
print(f"{'Keyword':<14}{'Correct':<10}Result")
for word in sorted(per_word):
    right, total = per_word[word]
    print(f"{word:<14}{f'{right} of {total}':<10}{'OK' if right == total else 'check'}")

total = len(files)
correct = total - len(mistakes)
print()
print(f"Overall accuracy: {correct} of {total} ({100 * correct / total:.0f}%)")

if mistakes:
    print()
    print("Recordings matched to the wrong keyword:")
    for f, expected, matched in mistakes:
        print(f"  {f:<22} expected '{expected}', matched '{matched}'")
