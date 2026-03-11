"""
Error checker — runs import and syntax checks, writes results to check_log.txt
"""
import sys
import traceback

log_lines = []

def chk(label, fn):
    try:
        fn()
        log_lines.append(f"OK   {label}")
    except Exception as e:
        log_lines.append(f"FAIL {label}: {e}")
        log_lines.append(traceback.format_exc())

# 1. Syntax check
import ast
chk("Syntax: main.py",       lambda: ast.parse(open("main.py", encoding="utf-8").read()))
chk("Syntax: core_engine.py",lambda: ast.parse(open("core_engine.py", encoding="utf-8").read()))
chk("Syntax: database.py",   lambda: ast.parse(open("database.py", encoding="utf-8").read()))
chk("Syntax: audio_tagger.py",lambda:ast.parse(open("audio_tagger.py", encoding="utf-8").read()))

# 2. Import checks (no GUI)
chk("Import: requests",  lambda: __import__("requests"))
chk("Import: yt_dlp",    lambda: __import__("yt_dlp"))
chk("Import: plyer",     lambda: __import__("plyer"))
chk("Import: mutagen",   lambda: __import__("mutagen"))
chk("Import: database",  lambda: __import__("database"))
chk("Import: audio_tagger", lambda: __import__("audio_tagger"))

# 3. Write log
with open("check_log.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(log_lines))

print("CHECK DONE — see check_log.txt")
