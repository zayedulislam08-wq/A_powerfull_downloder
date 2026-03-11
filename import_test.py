"""
import_test.py — tests only imports without starting any GUI event loop.
Writes results to import_test_result.txt
"""
import sys
results = []

mods = [
    ("ast (stdlib)", "ast"),
    ("os (stdlib)", "os"),
    ("re (stdlib)", "re"),
    ("time (stdlib)", "time"),
    ("winreg (stdlib)", "winreg"),
    ("requests", "requests"),
    ("yt_dlp", "yt_dlp"),
    ("plyer", "plyer"),
    ("mutagen", "mutagen"),
    ("mutagen.id3", "mutagen.id3"),
    ("database (local)", "database"),
    ("audio_tagger (local)", "audio_tagger"),
]

for label, mod in mods:
    try:
        __import__(mod)
        results.append(f"OK   {label}")
    except Exception as e:
        results.append(f"FAIL {label}: {e}")

# Syntax-only check of main files
import ast
for fn in ["main.py", "core_engine.py"]:
    try:
        ast.parse(open(fn, encoding="utf-8").read())
        results.append(f"OK   syntax:{fn}")
    except SyntaxError as e:
        results.append(f"FAIL syntax:{fn} -> line {e.lineno}: {e.msg}")

output = "\n".join(results)
with open("import_test_result.txt", "w", encoding="utf-8") as f:
    f.write(output)

# Also print to stdout
print(output)
