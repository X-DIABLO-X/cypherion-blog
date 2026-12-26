"""Run from any directory with Python 3.10+ and matplotlib.

The fixture experiments use the standard library. Plot rendering uses matplotlib.
Generated figures are saved next to this file. No API or network access is used.
"""
from heapq import heappop, heappush
from pathlib import Path
from random import Random
from statistics import median
from time import perf_counter
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
INK = "#12131a"
PAPER = "#f4f1ea"
BLUE = "#1954e9"
ORANGE = "#a13916"
GRID = "#d9d3c6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "text.color": INK,
    "axes.labelcolor": INK, "axes.edgecolor": INK, "xtick.color": INK,
    "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
    "savefig.facecolor": PAPER, "svg.fonttype": "none"})


def panel(title, caption):
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    fig.suptitle(title, x=.04, ha="left", fontweight="bold", fontsize=18)
    fig.text(.04, .01, caption, fontsize=8.5)
    ax.grid(axis="y", color=GRID, alpha=.75, zorder=0)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, name):
    fig.get_layout_engine().set(rect=(.02, .05, .96, .93))
    fig.savefig(HERE / (name + ".webp"), dpi=145,
                pil_kwargs={"quality": 90, "method": 6})
    plt.close(fig)


def check_surface():
    # Each fixture isolates one failure. Run checks independently, not fail-fast.
    changes = [
        ("wrong sum", 6, "app", "total", int),
        ("wrong sign", -5, "app", "total", int),
        ("dependency crosses layer", 5, "ui", "total", int),
        ("dependency reaches storage", 5, "storage", "total", int),
        ("field renamed", 5, "app", "sum", int),
        ("field encoded as string", "5", "app", "total", str),
    ]
    hits = []
    for name, answer, dependency, field, field_type in changes:
        correct = answer in (5, "5")
        allowed_dependency = dependency == "app"
        public_contract = field == "total" and field_type is int
        hits.append((name, not correct, not allowed_dependency, not public_contract))
    totals = [sum(any(row[1:end]) for row in hits) for end in (2, 3, 4)]
    assert totals == [2, 4, 6]
    fig, ax = panel("Which fixtures get caught?", "Six constructed regressions · cumulative checks · no code-generation agent")
    bars = ax.bar(["Behavior test", "+ Dependency rule", "+ Result schema"],
                  totals, color=[INK, BLUE, ORANGE], width=.56)
    ax.bar_label(bars)
    ax.set(ylim=(0, 6.8), ylabel="Fixtures detected")
    save(fig, "repo-harness")
    return totals


def trace_waterfall():
    before = [("Plan", 0, 300), ("Read A", 300, 220), ("Read B", 520, 180),
              ("Model retry → answer", 700, 340)]
    after = [("Plan", 0, 300), ("Read A", 300, 220), ("Read B", 300, 180),
             ("Model retry → answer", 520, 340)]
    ends = [max(start + duration for _, start, duration in events)
            for events in (before, after)]
    work = [sum(duration for _, _, duration in events) for events in (before, after)]
    assert ends == [1040, 860] and work == [1040, 1040]
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True, layout="constrained")
    fig.suptitle("Trace the critical path", x=.04, ha="left", fontsize=18, fontweight="bold")
    fig.text(.04, .01, "Synthetic schedule · identical work before and after · elapsed intervals, not an SDK benchmark",
             fontsize=8.5)
    for ax, samples, name, end in zip(axes, (before, after), ("Serial reads", "Overlapping reads"), ends):
        for index, (label, start, duration) in enumerate(samples):
            ax.barh(index, duration, left=start, color=[INK, BLUE, BLUE, ORANGE][index], height=.6)
        ax.set_yticks(range(4), [event[0] for event in samples])
        ax.invert_yaxis()
        ax.set_title(f"{name} · {end:,} ms wall time", loc="left", fontsize=11)
        ax.grid(axis="x", color=GRID)
        ax.set_axisbelow(True)
    axes[-1].set(xlabel="Elapsed time (ms)", xlim=(0, 1100))
    save(fig, "agent-traces")
    return ends


def tool_catalog():
    domains = ("billing", "catalog", "docs", "media", "tickets", "releases", "reports", "jobs")
    actions = ("list", "get", "find", "count", "summarize", "export", "history", "status",
               "describe", "preview", "stats", "schema", "latest", "examples", "usage", "verify")
    items = [
        {"name": f"{action}_{domain}", "description": f"{action} entries from {domain}",
         "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}}}
        for domain in domains for action in actions
    ]
    search = {"name": "search_catalog", "description": "Search public fixture tool names",
              "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}}}
    run = {"name": "read_catalog", "description": "Read fixture data with a matched tool name",
           "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}}}

    def encoded(items):
        return len(json.dumps(items, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))

    sizes = [8, 16, 32, 64, 128]
    eager = [encoded(items[:size]) for size in sizes]
    compact = [encoded([search, run]) + encoded(items[:3]) for _ in sizes]
    assert all(a < b for a, b in zip(eager, eager[1:]))
    fig, ax = panel("A catalog can grow without filling the prompt",
                    "Compact UTF-8 JSON bytes · initial definitions plus 3 returned schemas · no model tokenizer")
    ax.plot(sizes, eager, "o-", color=INK, label="Load all definitions", linewidth=2.5)
    ax.plot(sizes, compact, "s-", color=BLUE, label="Two fixed tools + 3 candidates", linewidth=2.5)
    ax.set(xlabel="Available definitions", ylabel="Schema bytes")
    ax.set_xticks(sizes)
    ax.legend()
    save(fig, "mcp-catalog")
    return dict(zip(sizes, zip(eager, compact)))


def pr_time():
    no_ai = [(29, 16), (24, 22), (48, 17), (35, 9), (23, 11), (44, 20), (32, 18), (19, 12)]
    ai = [(17, 34), (16, 19), (20, 30), (16, 32), (19, 15), (28, 36), (20, 32), (10, 16)]
    deltas = [(b[0] - a[0], sum(b) - sum(a)) for a, b in zip(no_ai, ai)]
    medians = [median(col) for col in zip(*deltas)]
    assert medians == [-12, 0]
    fig, ax = panel("Time to first patch can hide review work",
                    "Eight synthetic matched pairs · assisted minus unassisted · negative means faster")
    for i, (patch, accepted) in enumerate(deltas, 1):
        ax.plot((patch, accepted), (i, i), color=GRID, linewidth=2)
        ax.scatter(patch, i, color=BLUE, s=50, label="First patch" if i == 1 else None)
        ax.scatter(accepted, i, color=ORANGE, s=50, label="Accepted" if i == 1 else None)
    ax.axvline(0, color=INK, alpha=.6)
    ax.set(xlabel="Difference (minutes)", ylabel="Matched task pair", yticks=range(1, 9))
    ax.legend(loc="lower right")
    save(fig, "pr-productivity")
    return medians


def heap_distances(graph, start=0):
    distance = [math.inf] * len(graph)
    distance[start] = 0
    queue = [(0, start)]
    pops = stale = scanned = 0
    while queue:
        candidate, src = heappop(queue)
        pops += 1
        if candidate != distance[src]:
            stale += 1
            continue
        for dst, weight in graph[src]:
            scanned += 1
            new = candidate + weight
            if new < distance[dst]:
                distance[dst] = new
                heappush(queue, (new, dst))
    return distance, pops, stale, scanned


def sparse_baseline():
    counts = []
    for size in (256, 512, 1024, 2048):
        rng = Random(828 + size)
        graph = []
        for src in range(size):
            # Force connectivity and add exactly three distinct outgoing arcs.
            next_vertex = (src + 1) % size
            other = rng.sample([dst for dst in range(size) if dst not in (src, next_vertex)], 3)
            graph.append([(dst, rng.randint(1, 20)) for dst in [next_vertex, *other]])
        distance, pops, stale, scanned = heap_distances(graph)
        assert scanned == 4 * size and all(value < math.inf for value in distance)
        assert pops - stale == size
        counts.append((size, pops, stale, scanned))
    fig, ax = panel("Work inside a practical Dijkstra baseline",
                    "Seeded sparse directed graphs · 4 edges per vertex · instrumented heapq · counts, not seconds")
    xs, pops, stale, scanned = zip(*counts)
    ax.plot(xs, scanned, "o-", color=INK, linewidth=2, label="Edges scanned")
    ax.plot(xs, pops, "s-", color=BLUE, linewidth=2, label="Heap pops")
    ax.plot(xs, stale, "^-", color=ORANGE, linewidth=2, label="Stale pops (subset)")
    ax.set(xlabel="Vertices", ylabel="Operations")
    ax.set_xticks(xs)
    ax.legend()
    save(fig, "directed-shortest-paths")
    return counts


def bellman_ford(size, edges):
    dist = [math.inf] * size
    dist[0] = 0
    for _ in range(size - 1):
        changed = False
        for src, dst, weight in edges:
            candidate = dist[src] + weight
            if candidate < dist[dst]:
                dist[dst] = candidate
                changed = True
        if not changed:
            break
    return dist


def negative_weights():
    rng = Random(71)
    rows = []
    for size in (16, 32, 64, 128):
        potential = [rng.randint(-30, 30) for _ in range(size)]
        # Guarantee a negative edge 0 -> 1, while all cycle sums stay positive.
        potential[0], potential[1] = 30, -30
        nonnegative = [[(v, rng.randint(1, 25)) for v in range(size) if u != v]
                       for u in range(size)]
        original = [(u, v, weight - potential[u] + potential[v])
                    for u, neighbors in enumerate(nonnegative) for v, weight in neighbors]
        result = bellman_ford(size, original)
        distance, *_ = heap_distances(nonnegative)
        assert result == [d - potential[0] + potential[v] for v, d in enumerate(distance)]
        rows.append((size, len(original), sum(weight < 0 for _, _, weight in original)))
    fig, ax = panel("Potential reweighting preserves distances",
                    "Complete directed graphs · potential supplied by the generator · all recovered distances matched Bellman–Ford")
    xs, edges, negative = zip(*rows)
    ax.plot(xs, edges, "o-", color=INK, linewidth=2, label="Original edges")
    ax.plot(xs, negative, "s-", color=ORANGE, linewidth=2, label="Original negative edges")
    ax.plot(xs, [0] * len(xs), "^-", color=BLUE, label="Reweighted negative edges")
    ax.set(xlabel="Vertices", ylabel="Edge count")
    ax.set_xticks(xs)
    ax.legend()
    save(fig, "negative-shortest-paths")
    return rows


def row_plan(width, mandatory, supports, price):
    cost = [math.inf] * (width + 1)
    next_choice = [None] * width
    cost[width] = 0
    for x in range(width - 1, -1, -1):
        if x not in mandatory:
            cost[x] = cost[x + 1]
            next_choice[x] = (x + 1, None)
        for length, value in price.items():
            end = x + length
            if end <= width and x + length // 2 in supports and value + cost[end] < cost[x]:
                cost[x] = value + cost[end]
                next_choice[x] = (end, (x, length))
    if math.isinf(cost[0]):
        raise ValueError("infeasible row")
    placed = []
    index = 0
    while index < width:
        index, placement = next_choice[index]
        if placement is not None:
            placed.append(placement)
    return placed


def occupied(bricks):
    return {cell for x, length in bricks for cell in range(x, x + length)}


def centers(bricks):
    return {x + length // 2 for x, length in bricks}


def brick_experiment():
    rng = Random(71)
    width, height = 60, 40
    holes = [set() for _ in range(height)]
    for idx in rng.sample(range(width * height), 120):
        holes[idx // width].add(idx % width)
    price = {1: 5, 3: 7, 5: 12, 7: 17, 9: 19}
    all_cells = set(range(width))
    columns = [[] for _ in holes]
    for x in all_cells:
        ys = [y for y, row in enumerate(holes) if x in row]
        for y in range(max(ys, default=-1) + 1):
            columns[y].append((x, 1))

    def checked_cost(plan):
        below = all_cells
        for y, bricks in enumerate(plan):
            covered = occupied(bricks)
            assert len(covered) == sum(length for _, length in bricks)
            assert covered <= all_cells and centers(bricks) <= below and holes[y] <= covered
            below = covered
        return sum(price[length] for row in plan for _, length in row)

    plan = [row_plan(width, all_cells, all_cells, price) for _ in holes]
    history = [("Full rows", checked_cost(plan), 0.0)]
    start = perf_counter()
    for sweep in range(1, 7):
        order = (range(height - 1, -1, -1) if sweep % 2 else range(height))
        for y in order:
            mandatory = holes[y] | (centers(plan[y + 1]) if y + 1 < height else set())
            supports = occupied(plan[y - 1]) if y else all_cells
            replacement = row_plan(width, mandatory, supports, price)
            if sum(price[length] for _, length in replacement) < sum(price[length] for _, length in plan[y]):
                plan[y] = replacement
        history.append((str(sweep), checked_cost(plan), perf_counter() - start))
    assert all(a[1] >= b[1] for a, b in zip(history, history[1:]))
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.3), layout="constrained",
                             gridspec_kw={"width_ratios": [1, 1.48]})
    fig.suptitle("A cheaper wall, one valid row at a time", x=.04, ha="left", fontsize=18, fontweight="bold")
    fig.text(.04, .01, "AHC071-style synthetic instance · seed 71 · red dots mark holes · gold dashed line is the vertical-column baseline",
             fontsize=8.5)
    chart, wall = axes
    chart.plot(range(len(history)), [value for _, value, _ in history], "o-", color=BLUE, linewidth=2)
    chart.axhline(checked_cost(columns), linestyle="--", color=ORANGE)
    chart.set(xlabel="Repair sweeps", ylabel="Brick cost")
    chart.grid(axis="y", color=GRID)
    wall.set(xlim=(0, width), ylim=(0, height), aspect="equal", xlabel="Column", ylabel="Row")
    wall.spines["top"].set_visible(True)
    wall.spines["right"].set_visible(True)
    for y, row in enumerate(plan):
        for x, length in row:
            wall.add_patch(Rectangle((x, y), length, 1, facecolor="#93b0fb", edgecolor=INK, linewidth=.35))
    wall.scatter([x + .5 for y, row in enumerate(holes) for x in row],
                 [y + .5 for y, row in enumerate(holes) for x in row], c=ORANGE, marker=".", s=9)
    save(fig, "brick-cover")
    return checked_cost(columns), history


if __name__ == "__main__":
    results = {"repository": check_surface(), "waterfall_ms": trace_waterfall(),
               "catalog_bytes": tool_catalog(), "paired_minutes": pr_time(),
               "dijkstra": sparse_baseline(), "negative_weights": negative_weights(),
               "bricks": brick_experiment()}
    print(json.dumps(results, indent=2))
