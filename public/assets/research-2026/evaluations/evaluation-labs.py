"""Run the seven CPU-only illustrations accompanying the evaluation posts."""
from collections import Counter
from itertools import product
from math import comb
import argparse
import json
import random


def weights():
    return {str(bits): round(27_000_000_000 * bits / 8 / 2**30, 2)
            for bits in (4, 8, 16)}


def budget():
    # Synthetic harness outcomes and example prices per million tokens.
    trials = {
        "quick": [(14, 1.5, 0), (16, 2, 1), (19, 2, 0), (22, 3, 1),
                  (24, 2.5, 0), (25, 2, 1), (29, 3, 1), (34, 3, 0)],
        "deliberate": [(36, 6, 1), (30, 7, 1), (44, 8, 0), (48, 7, 1),
                       (31, 6, 1), (28, 5, 1), (40, 8, 1), (64, 9, 1)],
    }
    output = {}
    for name, rows in trials.items():
        costs = [round((tokens_in * 8 + tokens_out * 40) / 1000, 3)
                 for tokens_in, tokens_out, _ in rows]
        marginal = []
        for cap in (0.2, 0.4, 0.6, 0.8, 1.0):
            count = sum(ok and price <= cap for price, (_, _, ok) in zip(costs, rows))
            marginal.append(count / len(rows))
        output[name] = {"costs_usd": costs, "success_under_caps": marginal}
    return output


def discovery():
    # Local toy. A lock accepts exactly one ordering of three switches.
    secret = ("blue", "white", "orange")
    candidates = list(product(("orange", "white", "blue"), repeat=3))
    candidates = [row for row in candidates if len(set(row)) == len(row)]

    def test(candidate):
        return all(left == right for left, right in zip(candidate, secret))

    # With this model, one attempt costs three button presses.
    hypotheses = next(i for i, row in enumerate(candidates, 1) if test(row))
    personal_best = 3
    enumerated = hypotheses * 3
    # The sign explicitly identifies the first switch; the remaining choices are fixed.
    hint_candidates = [row for row in candidates if row[0] == "blue"]
    narrowed = (next(i for i, row in enumerate(hint_candidates, 1) if test(row))
                * 3 + 1)
    return {"oracle": personal_best, "enumerate": enumerated,
            "inspect_then_enumerate": narrowed,
            "relative_scores": [round((personal_best / n) ** 2, 4)
                                for n in (personal_best, enumerated, narrowed)]}


def regressions():
    def baseline(words):
        return sorted(words)

    def lower_key(words):
        return sorted(words, key=str.casefold)

    def decorated(words):
        decorated_words = [(word.casefold(), i, word) for i, word in enumerate(words)]
        return [word for _, _, word in sorted(decorated_words)]

    def mutates(words):
        words.sort(key=str.casefold)
        return words

    def semantic(fn):
        words = ["bee", "Ant", "ant", "BAT"]
        result = fn(words)
        return (result == ["Ant", "ant", "BAT", "bee"]
                and words == ["bee", "Ant", "ant", "BAT"]
                and fn([]) == [])

    def specific(fn):
        return semantic(fn) and fn is lower_key

    def narrow(fn):
        return fn(["ant", "Bee"]) == ["ant", "Bee"]

    return {fn.__name__: [probe(fn) for probe in (narrow, specific, semantic)]
            for fn in (baseline, lower_key, decorated, mutates)}


def terminal():
    # Each scripted wrapper reads the same generated fixture. A is unable to
    # recover a full report from its initial view. B can request an artifact.
    report = "\n".join(f"clip-{i:02d}\t{i * i}" for i in range(20))
    display = "\n".join(report.splitlines()[:8])
    reference = sum(i * i for i in range(20))

    def aggregate(tsv):
        return sum(int(line.split("\t")[1]) for line in tsv.splitlines())

    return {"display_rows": len(display.splitlines()), "report_rows": 20,
            "inline": aggregate(display), "artifact": aggregate(report),
            "expected": reference}


def routing():
    # Transparent heuristic toy, not a model or a reproduction of Vercel's eval.
    cases = [
        ("date", "Keep all timestamps in UTC"),
        ("rss", "Keep all timestamps in UTC"),
        ("sitemap", "Emit only canonical routes"),
        ("canonical", "Emit only canonical routes"),
        ("image", "Keep artwork local"),
        ("cover", "Keep artwork local"),
    ]
    aliases = {task: rule for task, rule in cases}
    ids_from_skill_names = {"date", "sitemap", "image"}
    return {
        "no_docs": 0,
        "exact_name_router": sum(task in ids_from_skill_names for task, _ in cases),
        "startup_alias_index": sum(aliases.get(task) == rule for task, rule in cases),
        "case_count": len(cases),
    }


def reliability():
    k, rate, n, correct = 5, 0.8, 12, 9
    rng = random.Random(20261226)
    counts = Counter(sum(rng.random() < rate for _ in range(k))
                     for _ in range(10_000))
    return {"any_theory": 1 - (1 - rate) ** k, "all_theory": rate ** k,
            "any_seeded": 1 - counts[0] / 10_000,
            "all_seeded": counts[k] / 10_000,
            "finite_any": 1 - (comb(n - correct, k) if n - correct >= k else 0) / comb(n, k),
            "finite_all": comb(correct, k) / comb(n, k)}


LABS = {"weights": weights, "budget": budget, "discovery": discovery,
        "regressions": regressions, "terminal": terminal, "routing": routing,
        "reliability": reliability}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", choices=(*LABS, "all"), default="all", nargs="?")
    choice = parser.parse_args().lab
    output = {name: lab() for name, lab in LABS.items()} if choice == "all" else LABS[choice]()
    print(json.dumps(output, indent=2))
