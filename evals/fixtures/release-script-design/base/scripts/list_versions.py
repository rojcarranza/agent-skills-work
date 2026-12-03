#!/usr/bin/env python3
"""Print the released versions, oldest first, one per line."""
import sys

RELEASED = [("1.0.0", "2026-01-12"), ("1.1.0", "2026-03-02"), ("1.2.0", "2026-05-20")]


def main():
    for version, _date in RELEASED:
        print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
