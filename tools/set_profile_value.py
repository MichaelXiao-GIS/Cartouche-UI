"""Set key=value inside [section] of a QGIS profile INI (test profile only).

    python3 tools/set_profile_value.py <ini> <section> <key> <value>

A line edit, not a full INI rewrite, so QSettings' own encodings stay untouched.
"""
import sys

ini, section, key, value = sys.argv[1:5]
lines = open(ini, encoding="utf-8").read().splitlines()
header = f"[{section}]"
out, in_section, done = [], False, False
for line in lines:
    if line.startswith("["):
        if in_section and not done:
            out.append(f"{key}={value}")
            done = True
        in_section = line.strip() == header
    elif in_section and line.split("=", 1)[0] == key:
        line, done = f"{key}={value}", True
    out.append(line)
if in_section and not done:
    out.append(f"{key}={value}")
    done = True
if not done:
    out += ["", header, f"{key}={value}"]
open(ini, "w", encoding="utf-8").write("\n".join(out) + "\n")
