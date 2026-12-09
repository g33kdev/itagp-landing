#!/usr/bin/env python3
"""Add app releases missing from _pages/changelog.md, using tagged release notes in g33kdev/itagp.

Reads every `mobile_offline-vX.Y.Z` tag newer than the newest version in the changelog, takes the
en-US text from mobile_offline/release_notes.json at that tag, checks pubspec.yaml reports the same
version, and inserts the entries under the "## Changelog" heading, newest first. Tags with no
mobile_offline/pubspec.yaml or release_notes.json are skipped with a warning.

Exit codes: 0 = changelog updated or already up to date, 1 = error (nothing written).
Requires an authenticated `gh` CLI.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = "g33kdev/itagp"
APP_DIR = "mobile_offline"
NOTES_PATH = f"{APP_DIR}/release_notes.json"
PUBSPEC_PATH = f"{APP_DIR}/pubspec.yaml"
TAG_PREFIX = f"{APP_DIR}-v"
LANGUAGE = "en-US"
TAG_RE = re.compile(rf"^{re.escape(TAG_PREFIX)}(\d+)\.(\d+)\.(\d+)$")
ENTRY_RE = re.compile(r"^### \*\*Version (\d+)\.(\d+)\.(\d+)\*\*[ \t]*$", re.MULTILINE)
HEADING_RE = re.compile(r"^##\s+Changelog[ \t]*$", re.MULTILINE)
DEFAULT_CHANGELOG = Path(__file__).resolve().parents[3] / "_pages" / "changelog.md"


class Error(Exception):
    pass


class NotFound(Error):
    pass


def gh_api(path, raw=False):
    cmd = ["gh", "api", path]
    if raw:
        cmd += ["-H", "Accept: application/vnd.github.raw"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        cls = NotFound if "HTTP 404" in result.stderr else Error
        raise cls(f"gh api {path} failed: {result.stderr.strip()}")
    return result.stdout


def list_tag_versions():
    out = subprocess.run(
        ["gh", "api", "--paginate", f"repos/{REPO}/tags?per_page=100", "--jq", ".[].name"],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise Error(f"listing tags failed: {out.stderr.strip()}")
    versions = []
    for name in out.stdout.split():
        m = TAG_RE.match(name)
        if m:
            versions.append(tuple(int(x) for x in m.groups()))
    return sorted(versions)


def fmt(version):
    return ".".join(map(str, version))


def tag(version):
    return f"{TAG_PREFIX}{fmt(version)}"


def notes_text(ref):
    data = json.loads(gh_api(f"repos/{REPO}/contents/{NOTES_PATH}?ref={ref}", raw=True))
    texts = [item.get("text", "") for item in data if item.get("language") == LANGUAGE]
    if len(texts) != 1 or not texts[0].strip():
        raise Error(f"{NOTES_PATH} at {ref} has no single {LANGUAGE} entry with text")
    return texts[0]


def pubspec_version(ref):
    pubspec = gh_api(f"repos/{REPO}/contents/{PUBSPEC_PATH}?ref={ref}", raw=True)
    m = re.search(r"^version:\s*(\d+)\.(\d+)\.(\d+)", pubspec, re.MULTILINE)
    if not m:
        raise Error(f"no version line in {PUBSPEC_PATH} at {ref}")
    return tuple(int(x) for x in m.groups())


def to_bullets(text, ref):
    bullets = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith(("* ", "- ")):
            raise Error(f"unexpected non-bullet line in release notes at {ref}: {line!r}")
        bullets.append("- " + line[2:].strip())
    return bullets


def build_entry(version, bullets):
    return f"### **Version {fmt(version)}**\n\nWhat's New:\n\n" + "\n".join(bullets)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print new entries without writing")
    parser.add_argument("--changelog", type=Path, default=DEFAULT_CHANGELOG)
    args = parser.parse_args()

    text = args.changelog.read_text()
    heading = HEADING_RE.search(text)
    if not heading:
        raise Error(f"no '## Changelog' heading in {args.changelog}")

    listed = [tuple(int(x) for x in m) for m in ENTRY_RE.findall(text)]
    if not listed:
        raise Error(f"no '### **Version X.Y.Z**' entries found in {args.changelog}")
    newest_listed = max(listed)

    tags = list_tag_versions()
    if not tags:
        raise Error(f"no {TAG_PREFIX}X.Y.Z tags found in {REPO}")
    missing = [v for v in tags if v > newest_listed]

    entries = []
    notes_by_version = {}
    for version in sorted(missing, reverse=True):
        ref = tag(version)
        try:
            actual = pubspec_version(ref)
            notes = notes_text(ref)
        except NotFound:
            # Tags from before the app moved into APP_DIR, or before release_notes.json existed.
            print(
                f"warning: skipped {fmt(version)}: {ref} has no {PUBSPEC_PATH} or {NOTES_PATH}",
                file=sys.stderr,
            )
            continue
        if actual != version:
            raise Error(f"{ref}: pubspec.yaml says {fmt(actual)}, expected {fmt(version)}")
        notes_by_version[version] = notes
        entries.append(build_entry(version, to_bullets(notes_by_version[version], ref)))
        print(f"added {fmt(version)} from {ref}", file=sys.stderr)

    # Release notes left over from the previous tag usually mean they weren't updated for the release.
    for version in notes_by_version:
        older = [v for v in tags if v < version]
        if not older:
            continue
        prev = older[-1]
        try:
            prev_notes = notes_by_version.get(prev) or notes_text(tag(prev))
        except Error:
            continue  # tags before release_notes.json existed have nothing to compare against
        if notes_by_version[version] == prev_notes:
            print(
                f"warning: release notes at {tag(version)} are the same as at {tag(prev)}; "
                "they may not have been updated for this release",
                file=sys.stderr,
            )

    try:
        untagged = notes_text("HEAD") != notes_text(tag(tags[-1]))
    except NotFound:
        untagged = False  # nothing to compare if either side has no release notes
    if untagged:
        print(
            f"warning: {NOTES_PATH} on the default branch differs from {tag(tags[-1])}; "
            "those notes are not tagged yet and were not added",
            file=sys.stderr,
        )

    if not entries:
        print(f"changelog is up to date (newest: {fmt(newest_listed)})", file=sys.stderr)
        return 0

    block = "\n\n".join(entries)
    if args.dry_run:
        print(block)
        return 0

    rest = text[heading.end():].lstrip("\n")
    args.changelog.write_text(text[: heading.end()] + "\n\n" + block + "\n\n" + rest)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Error as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
