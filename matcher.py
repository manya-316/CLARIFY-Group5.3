"""Improved keyword matching for CLARIFY.

The original method averaged each recording into one set of numbers, which loses
the order of the sounds. This version compares recordings sound by sound over time
(dynamic time warping, DTW) after trimming the silence before and after the word.

On Russell's 65 recordings (leave-one-out test, December 2026):
    original method  26 of 65 (40%)
    this method      51 of 65 (78%)

Used by clarify_pi.py, nobutton.py and check_accuracy.py.
"""
import os
import re

import librosa
import numpy as np

SR = 16000        # recordings are resampled to 16 kHz, which is enough for speech
TRIM_DB = 30      # anything this many dB below the loudest part counts as silence

_cache = {}       # path -> (time the file was last changed, its features)


def keyword_of(filename):
    """steelers_3.wav -> steelers"""
    return re.sub(r"[_\-\s]*\d+$", "", os.path.splitext(os.path.basename(filename))[0])


def features(path):
    """Turn one recording into MFCCs over time, ready to compare."""
    y, _ = librosa.load(path, sr=SR)
    trimmed, _ = librosa.effects.trim(y, top_db=TRIM_DB)      # cut the silence at both ends
    if len(trimmed) >= SR // 10:                              # keep the trim unless almost nothing is left
        y = trimmed
    mfcc = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=13, n_fft=400, hop_length=160)
    mfcc = mfcc[1:]                                           # drop the loudness coefficient
    # normalise so a louder or quieter take still looks like the same word
    return (mfcc - mfcc.mean(axis=1, keepdims=True)) / (mfcc.std(axis=1, keepdims=True) + 1e-8)


def dtw_distance(a, b):
    """How different two recordings are, allowing one to be spoken faster or slower."""
    cost, path = librosa.sequence.dtw(X=a, Y=b, metric="euclidean")
    return cost[-1, -1] / len(path)


def _reference(path):
    """Features of a saved recording, worked out once and reused until the file changes."""
    changed = os.path.getmtime(path)
    if path not in _cache or _cache[path][0] != changed:
        _cache[path] = (changed, features(path))
    return _cache[path][1]


def reference_files(keywords_dir="keywords"):
    return sorted(os.path.join(keywords_dir, f) for f in os.listdir(keywords_dir) if f.endswith(".wav"))


def match_keyword(recorded_audio_path, keywords_dir="keywords"):
    """Return the keyword whose saved recording is closest to the new recording."""
    try:
        live = features(recorded_audio_path)
    except Exception as error:                                # empty or unreadable recording
        print(f"Could not read the recording: {error}")
        return None

    best_match, min_distance = None, float("inf")
    for path in reference_files(keywords_dir):
        distance = dtw_distance(live, _reference(path))
        if distance < min_distance:
            min_distance, best_match = distance, keyword_of(path)
    return best_match


def warm_up(keywords_dir="keywords"):
    """Load every saved recording and run one comparison, so the first command is not slow.

    Returns the list of keywords found.
    """
    paths = reference_files(keywords_dir)
    for path in paths:
        _reference(path)
    if len(paths) >= 2:
        dtw_distance(_reference(paths[0]), _reference(paths[1]))
    return sorted({keyword_of(p) for p in paths})
