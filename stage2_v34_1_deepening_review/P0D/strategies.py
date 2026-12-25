import random, math

NAMES = [
    "S1_Random",
    "S2_FixedStep",
    "S3_DepGraph",
    "S4_DepMultiAxis",
    "S5_BoundaryAware",
]
K = (4, 6, 12, 24)


def closure(graph):
    seen = set()

    def visit(k):
        if k in seen:
            return
        seen.add(k)
        for x in graph.get(k, []):
            visit(x)

    visit("target")
    return seen


def points(name, k, base, bounds, graph, cuts):
    s = NAMES.index(name) + 1
    rng = random.Random(repr(base))
    axes = [i for i in range(len(base)) if s <= 2 or i in closure(graph)]
    assert axes
    result = []
    for t in range(10000):
        j = axes[t % len(axes)]
        cycle = t // len(axes)
        row = list(base)
        for i in axes:
            x = base[i]
            lo, hi, unit = bounds[i]
            scale = max(abs(x), unit)
            if s == 1:
                v = rng.uniform(lo, hi)
            elif s in (2, 3):
                if i != j:
                    continue
                v = x + (-1) ** cycle * (cycle // 2 + 1) * unit
            else:
                sign = (-1) ** (i + t)
                v = x + sign * unit * (1 + (t + 1) * math.sqrt(i + 2))
                if s == 5:
                    phase = t % 6
                    if phase in (0, 1):
                        v = x + sign * scale * (0.5 + 0.125 * (t // 6))
                    elif phase in (2, 3):
                        edge = cuts.get(i, 0 if lo <= 0 else lo)
                        v = edge + sign * unit * 2 ** (-1 - t // 6)
                    elif phase == 4:
                        v = lo if (i + t // 6) % 2 else hi
                    else:
                        v = x + sign * unit * (t + 1.5)
            row[i] = min(hi, max(lo, float(format(v, ".15g"))))
        if row != base and row not in result:
            result.append(row)
        if len(result) == k:
            return result
    raise ValueError((base, bounds))
