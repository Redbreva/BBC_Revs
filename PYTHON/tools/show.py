"""
Prints the original code of one or more routines, without the long
commentary, for converting:   ../.venv/bin/python tools/show.py Name [Name...]
(-c keeps the inline comments)
"""
import re
import sys
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent.parent / "REFERENCE" / "revs-source-code-bbc-micro"
       / "1-source-files" / "main-sources" / "revs-source.asm").read_text().splitlines()
keep = "-c" in sys.argv
for want in [a for a in sys.argv[1:] if a != "-c"]:
    i = 0
    while i < len(SRC):
        m = re.match(r"\\       Name: (\w+)(.*)", SRC[i])
        if not (m and m.group(1) == want):
            i += 1
            continue
        print(f"==== {want}{m.group(2)}  (line {i + 1})")
        i += 1
        in_header = True
        while i < len(SRC) and not re.match(r"\\       Name: ", SRC[i]):
            line = SRC[i]
            i += 1
            if line.startswith("\\ ****"):
                in_header = not in_header if False else in_header
                continue
            if line.startswith("\\"):
                t = line[1:].strip()
                if t and not t.startswith(("---", "Type:", "Category:", "Deep dive:")):
                    print("  ;", t)
                continue
            code = line if keep else line.split("\\")[0].rstrip()
            if code.strip():
                print(code)
        nxt = re.match(r"\\       Name: (\w+)", SRC[i]) if i < len(SRC) else None
        if nxt:
            print(f"  ; (next in memory: {nxt.group(1)})")
