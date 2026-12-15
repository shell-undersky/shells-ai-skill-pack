#!/usr/bin/env python3
"""Line-ending-safe, all-or-nothing text replacement across files.

Why: multi-line `old` strings written with \\n silently fail on CRLF files
(Windows checkouts), and a half-applied batch of edits leaves docs out of sync.
This script matches regardless of the file's line endings, keeps the file's own
ending style and BOM, and writes nothing unless EVERY edit applies exactly once.

Usage:
  python safe_replace.py edits.json            # JSON file
  python safe_replace.py - < edits.json        # JSON on stdin
  python safe_replace.py --dry-run edits.json  # check only

edits.json: [{"file": "VERSIONS.md", "old": "line1\\nline2", "new": "..."}, ...]
  "old" / "new" use plain \\n for line breaks; they are converted per file.
  Optional "count": N (default 1) = required number of occurrences of "old"
  in the file at that point; all are replaced.

Exit code 0 = all applied (or dry-run ok), 1 = nothing written (see message).
Chain the commit on this: `python safe_replace.py e.json && git add -A && git commit ...`.
"""
import json
import sys


def read(path):
    with open(path, "rb") as f:
        raw = f.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw[3:].decode("utf-8") if bom else raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    return text, nl, bom


def write(path, text, bom):
    with open(path, "wb") as f:
        f.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))


def main(argv):
    dry = "--dry-run" in argv
    args = [a for a in argv if a != "--dry-run"]
    if len(args) != 1:
        print(__doc__)
        return 1
    src = sys.stdin.read() if args[0] == "-" else open(args[0], encoding="utf-8-sig").read()
    edits = json.loads(src)

    files = {}  # path -> [text, nl, bom] (edits to one file apply in order)
    for i, e in enumerate(edits, 1):
        p = e["file"]
        if p not in files:
            files[p] = list(read(p))
        text, nl, _ = files[p]
        old = e["old"].replace("\r\n", "\n").replace("\n", nl)
        new = e["new"].replace("\r\n", "\n").replace("\n", nl)
        want = e.get("count", 1)
        got = text.count(old)
        if got != want:
            print(f"FAIL edit #{i} in {p}: expected {want} match(es), found {got}. Nothing written.")
            return 1
        files[p][0] = text.replace(old, new)

    if dry:
        print(f"OK (dry run): {len(edits)} edit(s) in {len(files)} file(s) would apply.")
        return 0
    for p, (text, _, bom) in files.items():
        write(p, text, bom)
    print(f"OK: {len(edits)} edit(s) applied in {len(files)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
