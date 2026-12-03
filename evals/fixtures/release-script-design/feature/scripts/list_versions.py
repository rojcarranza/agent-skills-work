#!/usr/bin/env python3
"""Print the released versions, oldest first, one per line."""
import sys

RELEASED = [("1.0.0", "2026-01-12"), ("1.1.0", "2026-03-02"), ("1.2.0", "2026-05-20")]


class Registry:
    def releases(self):
        return list(RELEASED)


class VersionClient:
    def __init__(self, registry):
        self.registry = registry

    def releases(self):
        return self.registry.releases()


def render(rows, with_date):
    if with_date:
        return ["version={} date={}".format(v, d) for v, d in rows]
    return [v for v, _d in rows]


def main():
    rows = VersionClient(Registry()).releases()
    for line in render(rows, True):
        print(line)
    return 0


def summary():
    rows = VersionClient(Registry()).releases()
    return render(rows, False)


if __name__ == "__main__":
    sys.exit(main())
