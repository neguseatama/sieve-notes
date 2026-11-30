#!/usr/bin/env python3
"""check_release_version.py — verify that the tag version matches the artifacts.

    python tools/check_release_version.py --tag v0.1.0 --dist dist

- The tag has the form `v<version>` (for example, v0.1.0).
- `sieve_notes-<version>-py3-none-any.whl` and `sieve_notes-<version>.tar.gz`
  exist in dist/.
- No other version number is mixed into dist/.

The same check also runs on trial runs.

Exit codes: 0 = match / 1 = mismatch / 2 = usage error
"""

import argparse
import re
import sys
from pathlib import Path


def main(argv: list) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True)
    parser.add_argument("--dist", required=True)
    args = parser.parse_args(argv)

    m = re.fullmatch(r"v(\d+\.\d+\.\d+)", args.tag)
    if not m:
        print(f"tag '{args.tag}' is not in the v<version> form",
              file=sys.stderr)
        return 2
    version = m.group(1)

    dist = Path(args.dist)
    if not dist.is_dir():
        print(f"dist folder not found: {dist}", file=sys.stderr)
        return 2

    wheel = dist / f"sieve_notes-{version}-py3-none-any.whl"
    sdist = dist / f"sieve_notes-{version}.tar.gz"
    missing = [p.name for p in (wheel, sdist) if not p.exists()]
    if missing:
        print("missing artifacts for tag version "
              f"{version}: {', '.join(missing)}", file=sys.stderr)
        return 1

    others = []
    for p in sorted(dist.iterdir()):
        found = re.findall(r"sieve_notes-(\d+\.\d+\.\d+)", p.name)
        for v in found:
            if v != version:
                others.append(p.name)
    if others:
        print(f"unexpected versioned artifacts in dist: {others}",
              file=sys.stderr)
        return 1

    print(f"version match ok: tag v{version} == dist artifacts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
