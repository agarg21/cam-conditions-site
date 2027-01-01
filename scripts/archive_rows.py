#!/usr/bin/env python3
"""Put back table rows another writer added to the archive reports that a `git pull -X ours` merge dropped (archive.yml).

-X ours keeps this run's lines where both sides changed the same spot; both sides append rows at the end of a table,
so a row the operator restored by hand (a 'squashed' or hold row, which decide later squashes, OWNER D67a) could be
dropped silently. For each report this re-inserts every dated row of the given ref's copy that the merged file lacks,
ordered by its first cell only (a stable sort, so a 'squashed' row stays before its 'checked after' row of the same
minute). Prints the files it changed. archive.yml uses it on docs/plan/archive-squash.md only (append-only, one table);
the other reports are rewritten from HF each night and hold several tables or one row per day.

  archive_rows.py <ref> <file>...
"""
import re
import subprocess
import sys

ROW = re.compile(r"^\| \d{4}-\d{2}-\d{2}[ |]")


def merge_rows(merged, theirs):
    """merged text with every dated row of theirs it lacks put back in order; unchanged text when none is missing."""
    have = set(merged.splitlines())
    missing = [l for l in theirs.splitlines() if ROW.match(l) and l not in have]
    if not missing:
        return merged
    lines = merged.rstrip("\n").split("\n")
    idx = [i for i, l in enumerate(lines) if ROW.match(l)]
    if not idx:
        return merged.rstrip("\n") + "\n" + "\n".join(missing) + "\n"
    first, last = idx[0], idx[-1]
    rows = lines[first:last + 1] + missing
    rows.sort(key=lambda l: l.split("|")[1].strip() if ROW.match(l) else "")
    return "\n".join(lines[:first] + rows + lines[last + 1:]) + "\n"


def main(argv):
    ref, files = argv[0], argv[1:]
    for f in files:
        try:
            theirs = subprocess.run(["git", "show", f"{ref}:{f}"], capture_output=True, text=True, check=True).stdout
            merged = open(f).read()
        except (subprocess.CalledProcessError, OSError):
            continue
        out = merge_rows(merged, theirs)
        if out != merged:
            open(f, "w").write(out)
            print(f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
