#!/usr/bin/env python3
"""check_release_assets.py — verify that the Release assets are complete.

    python tools/check_release_assets.py --assets-dir release-assets

- `sieve_notes-*.whl` is present exactly once in the assets folder.
- `sieve_notes-*.tar.gz` is present exactly once.
- `SHA256SUMS.txt` is present.
- No other `sieve_notes-*` artifact is mixed in.

Right after the GitHub Release is created, release.yml compares the names of
the attached assets with `gh release view` and fails when the wheel or the
sdist is not attached. The same check also runs on trial runs.

Exit codes: 0 = complete / 1 = missing or extra files / 2 = usage error
"""

import argparse
import re
import sys
from pathlib import Path


def main(argv: list) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets-dir", required=True)
    args = parser.parse_args(argv)

    assets = Path(args.assets_dir)
    if not assets.is_dir():
        print(f"assets folder not found: {assets}", file=sys.stderr)
        return 2

    wheels = sorted(p.name for p in assets.glob("sieve_notes-*.whl"))
    sdists = sorted(p.name for p in assets.glob("sieve_notes-*.tar.gz"))
    sums = assets / "SHA256SUMS.txt"

    problems = []
    if len(wheels) != 1:
        problems.append(
            f"wheel is missing or duplicated (found {len(wheels)}): "
            + ", ".join(wheels))
    if len(sdists) != 1:
        problems.append(
            f"sdist is missing or duplicated (found {len(sdists)}): "
            + ", ".join(sdists))
    if not sums.exists():
        problems.append("SHA256SUMS.txt is missing")

    unexpected = []
    for p in sorted(assets.iterdir()):
        if p.name.startswith("sieve_notes-") and \
                not re.search(r"\.(whl|tar\.gz)$", p.name):
            unexpected.append(p.name)
    if unexpected:
        problems.append(f"unexpected artifacts: {', '.join(unexpected)}")

    if problems:
        for line in problems:
            print(f"release assets problem: {line}", file=sys.stderr)
        return 1

    print(f"release assets ok: {wheels[0]} + {sdists[0]} + SHA256SUMS.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
