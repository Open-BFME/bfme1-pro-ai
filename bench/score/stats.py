"""The arithmetic of the scorecard, without packages."""
import math, random


def level_for_half(groups):
    """At which share of EA's bonus does it win half? `groups`: {name: [(share, points), ...]}, a win 1 and everything else 0 (or ½ for alive,
    for the softer number). A logistic curve per group; how steep it is, all groups decide together. The place of the half is taken to be
    anywhere from -100% to 200% at first, so a group that never wins gets "below", not a made-up number. Returns {name: (5%, middle, 95%)}."""
    halves, steeps = [-1 + i / 40 for i in range(121)], [0.05 * 1.25 ** i for i in range(14)]
    log = {}
    for name, games in groups.items():
        for s in steeps:
            row = []
            for h in halves:
                total = 0
                for share, points in games:
                    x = (share - h) / s                       # log(1 + e^x) without overflow
                    loss, win = (x + math.log1p(math.exp(-x)), math.log1p(math.exp(-x))) if x > 0 else (math.log1p(math.exp(x)), -x + math.log1p(math.exp(x)))
                    total -= points * loss + (1 - points) * win
                row.append(total)
            log[name, s] = row
    top = {name: max(max(log[name, s]) for s in steeps) for name in groups}
    evidence = {(name, s): sum(math.exp(v - top[name]) for v in log[name, s]) for name, s in log}
    weight = {s: math.prod(evidence[name, s] for name in groups) for s in steeps}
    out = {}
    for name in groups:
        chance = [sum(weight[s] * math.exp(log[name, s][i] - top[name]) / evidence[name, s] for s in steeps if evidence[name, s]) for i in range(len(halves))]
        total, run, found = sum(chance), 0, []
        for h, c in zip(halves, chance):
            run += c / total
            while len(found) < 3 and run >= (0.05, 0.5, 0.95)[len(found)]:
                found.append(h)
        out[name] = tuple(found)
    return out


def share_range(k, n, z=1.645):
    """Wilson's 90% range for k of n."""
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, (p + z * z / (2 * n)) / d - half), min(1.0, (p + z * z / (2 * n)) / d + half)


def sign_test(more, fewer):
    """The chance of a split at least this uneven if neither side were better."""
    n = more + fewer
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(max(more, fewer), n + 1)) / 2 ** n)


def mean_range(values, draws=2000, seed=1):
    """90% range of the mean by drawing the games again."""
    if not values:
        return None
    r = random.Random(seed)
    means = sorted(sum(r.choices(values, k=len(values))) / len(values) for _ in range(draws))
    return sum(values) / len(values), means[int(0.05 * draws)], means[int(0.95 * draws)]


def quantile(values, p):
    v = sorted(values)
    i = p * (len(v) - 1)
    return v[int(i)] + (v[min(int(i) + 1, len(v) - 1)] - v[int(i)]) * (i - int(i))
