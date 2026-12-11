"""RLC Bug Fixes (r1nnit) - loaded by rlc_bug_fixes.pth in RL Career Hub's own Python.

Match text fix: the match launcher (rlbot/start_match.py) prints pros' names and car looks with
Windows' old text encoding (cp1252). A letter it can't show, like the "e" with a dot in some names,
crashed the launcher before the match started (UnicodeEncodeError: 'charmap' codec can't encode
character). This makes every print from this Python, and from the bots it starts, show "?" for such
a letter instead of crashing. Names in the game and the pros' cars are not changed.
"""
VERSION = "1.0.0"

try:
    import os
    import sys
    for _stream in (sys.stdout, sys.stderr):
        if _stream is not None and hasattr(_stream, "reconfigure"):
            _enc = (getattr(_stream, "encoding", "") or "").lower().replace("-", "").replace("_", "")
            if _enc != "utf8":
                _stream.reconfigure(errors="replace")
    # Bots this Python starts (some are their own .exe) get the same setting.
    if "PYTHONIOENCODING" not in os.environ:
        os.environ["PYTHONIOENCODING"] = ":replace"
except Exception:
    pass
