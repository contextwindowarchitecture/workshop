"""The committed records: the triage briefing and the three security-review attempts as the solution builds them now.
Each is a snapshot, its trace and, when assembled, its payload. Lab 1 is checked against the first; Labs 2 and 3 read the other three.

    uv run scenarios.py --check
    uv run scenarios.py --write
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import after
import briefing
from solution import producers

SCENARIOS = Path(__file__).parent / "scenarios"
REVIEWS = {"review-7820-tight-v1": ("repo-agent-review-security/v1", 840),
           "review-7820-tight-v2": ("repo-agent-review-security/v2", 840),
           "review-7820-starved-v2": ("repo-agent-review-security/v2", 760)}


def names() -> list[str]:
    return ["triage-7811", *REVIEWS]


def _json(value) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def review_build(name: str) -> tuple[dict, object]:
    version, budget = REVIEWS[name]
    route, profile = briefing.registry(version)
    document = producers.review(briefing.read("pr-7820"), route, profile, budget)
    return document, briefing.assemble(document)


def build(name: str) -> dict[str, bytes | None]:
    document, result = after.build("solution") if name == "triage-7811" else review_build(name)
    trace = {k: v for k, v in result.trace.items() if k not in ("trace_id", "timings")}
    return {"snapshot.json": _json(document), "trace.json": _json(trace), "payload.json": result.payload}


def stale(name: str) -> list[str]:
    return [f"{name}/{f}" for f, c in build(name).items() if ((SCENARIOS / name / f).read_bytes() if (SCENARIOS / name / f).exists() else None) != c]


def write(name: str) -> list[str]:
    out = []
    for f, c in build(name).items():
        path = SCENARIOS / name / f
        path.parent.mkdir(parents=True, exist_ok=True)
        if c is None:
            if path.exists():
                path.unlink()
                out.append(f"removed {name}/{f}")
        elif not path.exists() or path.read_bytes() != c:
            path.write_bytes(c)
            out.append(f"wrote {name}/{f}")
    return out


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = p.parse_args(argv)
    if args.write:
        for n in names():
            for line in write(n):
                print(line)
        return 0
    differing = [f for n in names() for f in stale(n)]
    if differing:
        print("stale (run uv run scenarios.py --write, then review the diff):\n  " + "\n  ".join(differing), file=sys.stderr)
        return 1
    print(f"{len(names())} scenario(s) are current")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
