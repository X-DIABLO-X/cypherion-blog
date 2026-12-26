import argparse
import json
import os
import random
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np


def filtered_retrieval():
    rng = np.random.default_rng(20261226)
    rows = rng.normal(size=(24_000, 48)).astype(np.float32)
    rows /= np.linalg.norm(rows, axis=1, keepdims=True)
    queries = rng.normal(size=(80, 48)).astype(np.float32)
    queries /= np.linalg.norm(queries, axis=1, keepdims=True)
    metadata = rng.random(len(rows))
    scores = queries @ rows.T
    rankings = np.argsort(-scores, axis=1)
    results = []
    for selectivity in [0.01, 0.02, 0.05, 0.10, 0.20, 0.50]:
        masks = {
            "independent": metadata < selectivity,
            # Query-dependent mask: the closest 15% never satisfy the filter.
            "negative_correlation": (metadata < selectivity / .85) & (
                scores <= np.quantile(scores, .85, axis=1)[:, None]
            ),
        }
        for label, mask in masks.items():
            legal = np.broadcast_to(mask, scores.shape)
            check = {}
            live = []
            for cap in [50, 100, 300, 1000]:
                per_query = []
                for ranked, eligible in zip(rankings, legal):
                    truth = ranked[eligible[ranked]][:10]
                    retrieved = ranked[:cap][eligible[ranked[:cap]]][:10]
                    assert np.array_equal(retrieved, truth[:len(retrieved)])
                    per_query.append(len(retrieved) / 10)
                check[str(cap)] = round(statistics.mean(per_query), 4)
            for ranked, eligible in zip(rankings, legal):
                live.append(int(np.flatnonzero(eligible[ranked])[9] + 1))
            results.append({"selectivity": selectivity, "case": label, "recall": check,
                            "p95_candidates": int(np.quantile(live, .95, method="higher"))})
    return results


def packing():
    import math

    def fit(items, window, bucket, tight):
        # Stable bucket order preserves the seeded shuffle among ties.
        remaining = []
        for start in range(0, len(items), window):
            chunk = sorted(items[start:start + window], key=lambda x: -(x // bucket))
            for size in chunk:
                choices = [i for i, space in enumerate(remaining) if space >= size]
                if not choices:
                    remaining.append(100 - size)
                else:
                    target = min(choices, key=remaining.__getitem__) if tight else choices[0]
                    remaining[target] -= size
        return len(remaining)

    def cases(seed, mix):
        rng = random.Random(seed)
        for _ in range(32):
            items = [rng.randint(*rng.choice(mix)) for _ in range(160)]
            rng.shuffle(items)
            yield items

    train = list(cases(3101, [(12, 35), (45, 75)]))
    test = list(cases(3102, [(12, 35), (45, 75)]))
    shift = list(cases(3103, [(15, 26), (69, 84)]))
    design = [(w, b, t) for w in [8, 16, 32, 64, 160] for b in [1, 4, 8, 12, 20]
              for t in [False, True]]
    rng = random.Random(20261226)
    random_order = rng.sample(design, 16)
    base = (160, 1, False)
    # A deterministic parent-and-neighbors search over the exact same design.
    def neighbors(c):
        return [x for x in design if sum(a != b for a, b in zip(c, x)) == 1]

    def score(dataset, c):
        return statistics.mean(fit(items, *c) for items in dataset)

    def evaluate(order):
        tested = []
        for c in order:
            tested.append((score(train, c), c))
        return min(tested)[1], [min(x[0] for x in tested[:i]) for i in range(1, 17)]

    explored = [base]
    while len(explored) < 16:
        parent = min(explored, key=lambda c: (score(train, c), c))
        candidates = [x for x in neighbors(parent) if x not in explored]
        explored.append(rng.choice(candidates or [x for x in design if x not in explored]))
    random_winner, random_curve = evaluate(random_order)
    local_winner, local_curve = evaluate(explored)
    return {
        "curves": {"Random sample": random_curve, "Parent + neighbors": local_curve},
        "results": [
            {"name": name, "settings": settings, "train": score(train, settings),
             "test": score(test, settings), "shifted": score(shift, settings)}
            for name, settings in [("First fit decreasing", base), ("Random sample", random_winner),
                                   ("Parent + neighbors", local_winner)]
        ],
        "lower_bounds": [statistics.mean(math.ceil(sum(items) / 100) for items in dataset)
                         for dataset in (train, test, shift)]
    }


def tooling(root):
    env_dir = root / "tooling" / "node_modules"
    with tempfile.TemporaryDirectory(prefix="cypherion-tooling-") as temp:
        fixture = Path(temp)
        (fixture / "src").mkdir()
        (fixture / "tsconfig.json").write_text(json.dumps({"compilerOptions": {
            "target": "ES2022", "module": "ESNext", "moduleResolution": "Bundler",
            "strict": True, "noEmit": True}, "include": ["src"]}), encoding="utf-8")
        (fixture / "index.html").write_text(
            '<!doctype html><div id="result"></div><script type="module" src="/src/main.ts"></script>',
            encoding="utf-8")
        module_count = 360
        for i in range(module_count):
            lines = []
            if i:
                lines.append(f'import {{ make{i-1} }} from "./mod{i-1}";')
            lines += [
                f"export type Row{i}<T> = {{ value: T; label: string; bucket: number }};",
                f"export const make{i} = <T>(x: T): Row{i}<T> => "
                f'({{ value: x, label: "{i}", bucket: {i % 17} }});',
            ]
            # Preserve a broad graph without creating a pathological recursive chain.
            for j in range(12):
                lines.append(f"export const item{j} = make{i}({j} + {i});")
            (fixture / "src" / f"mod{i}.ts").write_text("\n".join(lines), encoding="utf-8")
        imports = '\n'.join(f'import {{ item{i % 12} as v{i} }} from "./mod{i}";' for i in range(module_count))
        total = '[\n' + ',\n'.join(f'v{i}.value' for i in range(module_count)) + '\n]'
        (fixture / "src" / "main.ts").write_text(
            imports + '\nconst values = ' + total
            + '\ndocument.getElementById("result")!.textContent = JSON.stringify(values);',
            encoding="utf-8")
        jobs = {
            "TypeScript 6": [env_dir / "ts6/bin/tsc", "--project", "tsconfig.json"],
            "TypeScript 7": [env_dir / "ts7/bin/tsc", "--project", "tsconfig.json"],
            "Vite 7": [env_dir / "vite7/bin/vite.js", "build", "--outDir", "out7"],
            "Vite 8": [env_dir / "vite8/bin/vite.js", "build", "--outDir", "out8"],
        }
        samples = {k: [] for k in jobs}
        environment = {**os.environ, "GOMAXPROCS": "4", "RAYON_NUM_THREADS": "4"}
        for cycle in range(6):
            for name in (list(jobs) if cycle % 2 == 0 else reversed(jobs)):
                start = time.perf_counter()
                process = subprocess.run(["node", *map(str, jobs[name])], cwd=fixture,
                                         text=True, capture_output=True, env=environment)
                elapsed = time.perf_counter() - start
                if process.returncode:
                    raise RuntimeError(f"{name}: {process.stdout[-2000:]}\n{process.stderr[-4000:]}")
                if cycle:
                    samples[name].append(round(elapsed, 4))
        output_bytes = {name: sum(p.stat().st_size for p in (fixture / dest / "assets").glob("*.js"))
                        for name, dest in [("Vite 7", "out7"), ("Vite 8", "out8")]}
        return {"wall_seconds": samples, "bundle_js_bytes": output_bytes}


def duckdb_lab():
    import duckdb

    query = """
        SELECT region, count(*) AS plays,
               quantile_cont(startup_ms, .95) AS startup_p95,
               round(100.0 * count(*) FILTER (WHERE stalled) / count(*), 2) AS stalled_pct
        FROM events WHERE day BETWEEN 7 AND 13
        GROUP BY region ORDER BY region
    """
    server = duckdb.connect(config={"threads": 4})
    client = duckdb.connect(config={"threads": 4})
    with tempfile.TemporaryDirectory(prefix="cypherion-playback-") as directory:
        parquet = Path(directory, "events.parquet").as_posix()
        server.execute(f"""
            COPY (SELECT (i // 100000)::INTEGER AS day,
              ['in', 'us', 'eu', 'apac'][1 + i % 4] AS region,
              (200 + ((i * 137) % 1901) + (i % 37 = 0)::INTEGER * 2100)::INTEGER AS startup_ms,
              (i % 39 = 0 OR (i % 7 = 0 AND i % 89 = 0)) AS stalled,
              concat('video-', i % 10000) AS video_id
              FROM range(2000000) t(i)) TO '{parquet}' (FORMAT PARQUET)
        """)
        for connection in (server, client):
            connection.execute("INSTALL quack")
            connection.execute("LOAD quack")
        server.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{parquet}')")
        loaded = server.execute("SELECT * FROM quack_serve()").fetchone()
        listen_uri, _, token = loaded[:3]
        try:
            client.execute(f"CREATE VIEW events AS SELECT * FROM read_parquet('{parquet}')")
            local = lambda: client.execute(query).fetchall()
            remote = lambda: client.execute(
                "SELECT * FROM quack_query(?, ?, token = ?)", [listen_uri, query, token]
            ).fetchall()
            baseline = local()
            assert baseline == remote()
            samples = {"Local Parquet": [], "Quack loopback": []}
            for run in range(9):
                tests = [("Local Parquet", local), ("Quack loopback", remote)]
                for label, fn in (tests if run % 2 == 0 else reversed(tests)):
                    start = time.perf_counter()
                    assert fn() == baseline
                    samples[label].append(round((time.perf_counter() - start) * 1000, 3))
            return {"version": duckdb.__version__, "rows": baseline, "wall_ms": samples,
                    "parquet_size_bytes": Path(parquet).stat().st_size}
        finally:
            server.execute("SELECT * FROM quack_stop(?)", [listen_uri])
            client.close()
            server.close()


def main():
    parser = argparse.ArgumentParser(description="Run the 2026 article experiments separately.")
    parser.add_argument("experiment", choices=["retrieval", "packing", "tooling", "duckdb"])
    parser.add_argument("--tool-root", type=Path)
    args = parser.parse_args()
    if args.experiment == "retrieval":
        result = filtered_retrieval()
    elif args.experiment == "packing":
        result = packing()
    elif args.experiment == "tooling":
        if not args.tool_root:
            parser.error("--tool-root must contain tooling/node_modules for the pinned package aliases")
        result = tooling(args.tool_root)
    else:
        result = duckdb_lab()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
