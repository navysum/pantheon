#!/usr/bin/env python3
"""Checks run on every push: nothing private in the files, and no broken links between them. Standard library only.

  python3 tools/check_repo.py [--words FILE]

FILE is an optional private list, one word or phrase a line, that must not appear anywhere. It lives outside the repository on purpose: a list of
the things I do not want published is itself something I do not want published.
"""
import argparse
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".md", ".py", ".html", ".json", ".svg", ".yml", ".yaml", ".txt", ""}
OURS = "tools/check_repo.py"       # holds the patterns, so it would match itself
PATTERNS = {
    "an email address": r"\b[\w.+-]+@(?!example\.(?:com|net|org)\b)[\w-]+(?:\.[\w-]+)+\b",
    "a home folder": r"/(?:Users|home)/\w+",
    "a private network address": r"\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d+\.?\d*\b",
    "a private network name": r"\b[\w-]+\.ts\.net\b",
    "a key or token": r"\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|xox[abp]-[\w-]+|AKIA[0-9A-Z]{16}|\d{8,10}:[\w-]{30,}|eyJ[\w-]{20,})|-----BEGIN [A-Z ]*PRIVATE KEY",
    "a phone number": r"(?<![\w.])\+?44[\d ]{9,12}\d\b|\b07\d{3} ?\d{6}\b",
}


def tracked():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / line for line in out.splitlines() if (ROOT / line).is_file()]


def private(files, words):
    patterns = [(what, re.compile(pattern)) for what, pattern in PATTERNS.items()]
    listed = [(f"word {i} of the private list", re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)", re.I)) for i, word in enumerate(words, 1)]
    for f in files:
        name = str(f.relative_to(ROOT))
        if name == OURS or f.suffix not in TEXT:
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for what, pattern in patterns + listed:
                if pattern.search(line):
                    yield f"{name}:{n}: {what}"


def anchor(heading):
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


@lru_cache(maxsize=None)
def anchors(path):
    """The heading links a Markdown file offers; read once, however many links point into it."""
    return {anchor(h) for h in re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)}


def broken(files):
    known = {f.resolve() for f in files} | {p.resolve() for f in files for p in f.parents}
    for f in files:
        if f.suffix != ".md":
            continue
        body = re.sub(r"```.*?```", "", f.read_text(encoding="utf-8"), flags=re.S)
        for link in re.findall(r"\]\(([^)\s]+)\)", body) + re.findall(r'(?:src|href|srcset)="([^"]+)"', body):
            if re.match(r"https?:", link):
                continue
            path, _, part = link.partition("#")
            target = (f.parent / path).resolve() if path else f
            if target not in known:
                yield f"{f.relative_to(ROOT)}: broken link {link}"
            elif part and target.suffix == ".md":
                if part not in anchors(target):
                    yield f"{f.relative_to(ROOT)}: no heading for {link}"


def main():
    args = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args.add_argument("--words", type=Path)
    chosen = args.parse_args()
    words = [w.strip() for w in chosen.words.read_text().splitlines() if w.strip()] if chosen.words else []
    files = tracked()
    found = [*private(files, words), *broken(files)]
    print("\n".join(found) or f"{len(files)} files: nothing private, no broken links")
    return bool(found)


if __name__ == "__main__":
    sys.exit(main())
