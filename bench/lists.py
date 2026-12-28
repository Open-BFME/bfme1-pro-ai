#!/usr/bin/env python3
"""lists.py TRACE...: what native/check.cpp found in games played with BFME_LISTS=1 (.jsonl or .jsonl.gz). Exit 1 if a container ever listed a
man who was dead, deleted or held by somebody else, if a building remembered a deleted team, if a troll or Mumak was
immortal without being in his last rage, or if the check did not run."""
import collections, gzip, json, sys

CASES = {'nested', 'last rage', 'a destroyed man taken in', 'asked to combine with a destroyed one', 'ordered to guard nobody'}   # what used to lead to a fault; no fault itself


def read(path):
    """({fault: times}, {case: times}, frames looked at)"""
    faults, cases, frames = collections.Counter(), collections.Counter(), 0
    with (gzip.open if str(path).endswith('.gz') else open)(path, 'rt', errors='replace') as lines:
        for line in lines:
            if not line.startswith('{"ev":"lists"') or not line.endswith('}\n'):
                continue
            event = json.loads(line)
            if 'why' in event:
                (cases if event['why'] in CASES else faults)[event['why']] += 1
            frames = max(frames, event.get('frames', 0))
    return faults, cases, frames


if __name__ == '__main__':
    bad = 0
    for path in sys.argv[1:] or sys.exit(__doc__):
        faults, cases, frames = read(path)
        bad |= bool(faults) or not frames
        print(path, 'FAULTS' if faults else 'sound' if frames else 'NOT CHECKED', dict(faults), 'cases', dict(cases), 'frames', frames)
    sys.exit(bad)
