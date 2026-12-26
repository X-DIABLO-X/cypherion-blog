"""Generate the eight research figures with synthetic data and analytical examples.

Run with Python 3.12, NumPy and Matplotlib. Use --covers to regenerate the
matching title artwork. Each figure is exported to the script directory.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent
BLUE = "#1746cc"
RED = "#b83935"
INK = "#12203b"
PAPER = "#f3f0e6"
GRAY = "#48546a"


def sheet(title, subtitle, source):
    fig, ax = plt.subplots(figsize=(8.7, 4.5), facecolor=PAPER)
    fig.subplots_adjust(left=.12, right=.94, top=.77, bottom=.22)
    fig.text(.055, .93, title, size=20, weight="bold", color=INK)
    fig.text(.055, .855, subtitle, size=10.5, color=GRAY)
    fig.text(.055, .048, source, size=9, color=GRAY)
    ax.set_facecolor(PAPER)
    ax.set_axisbelow(True)
    ax.grid(axis="y", linewidth=.6, color="#d0cabe")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=INK, labelsize=9)
    for spine in ax.spines.values():
        spine.set_color(INK)
    return fig, ax


def save(fig, filename):
    png = OUT / f".{filename}.png"
    fig.savefig(png, dpi=150, facecolor=fig.get_facecolor())
    with Image.open(png) as image:
        image.convert("RGB").save(OUT / f"{filename}.webp", lossless=True, method=6)
    png.unlink()
    plt.close(fig)


def attention(rng):
    q, k, v = [rng.normal(size=(96, 16)) for _ in range(3)]
    score = q @ k.T / 4
    weights = np.exp(score - score.max(axis=1, keepdims=True))
    reference = (weights / weights.sum(axis=1, keepdims=True)) @ v
    max_error = np.zeros(3)
    for j, tile in enumerate((8, 16, 32)):
        max_score = np.full((len(q), 1), -np.inf)
        total = np.zeros_like(max_score)
        mix = np.zeros_like(q)
        for i in range(0, len(k), tile):
            block = q @ k[i:i + tile].T / 4
            next_max = np.maximum(max_score, block.max(axis=1, keepdims=True))
            old_mass = np.exp(max_score - next_max)
            new_weights = np.exp(block - next_max)
            total = old_mass * total + new_weights.sum(axis=1, keepdims=True)
            mix = old_mass * mix + new_weights @ v[i:i + tile]
            max_score = next_max
        max_error[j] = np.max(np.abs(reference - mix / total))
    assert max_error.max() < 1e-12
    print("Attention errors (8/16/32)", max_error)
    fig, ax = sheet("One attention matrix, very different scratch",
                    "Logical score storage for one head · BF16 · one 128 × 128 tile",
                    "Calculated tensor sizes. Tile storage excludes Q/K/V, output and accumulators.")
    n = np.array([1024, 2048, 4096, 8192, 16384, 32768])
    ax.loglog(n, 2*n*n/2**20, "o-", color=BLUE, label="Dense score matrix", base=2)
    ax.loglog(n, np.full(len(n), 2*128*128/2**20), "s--", color=RED,
              label="One score tile", base=2)
    ax.set_xticks(n, [f"{i//1024}K" for i in n])
    ax.set_xlabel("Sequence tokens")
    ax.set_ylabel("Logical score storage (MiB)")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "flashattention")


def truncated_scalar(values, bits):
    hi = np.max(np.abs(values), axis=-1, keepdims=True)
    levels = 2**bits-1
    return np.round((values/hi+1)*levels/2)/levels*2*hi-hi


def rotation(rng):
    hadamard = np.ones((1, 1))
    while len(hadamard) < 128:
        hadamard = np.block([[hadamard, hadamard], [hadamard, -hadamard]])
    hadamard /= np.sqrt(128)
    rotation = hadamard * rng.choice([-1, 1], size=(128, 1))
    queries = rng.normal(size=(4096, 128))
    keys = rng.normal(size=(4096, 128))
    keys[:, 0] *= 24
    true = np.sum(queries*keys, axis=-1)
    def relative_rmse(proposed):
        return np.sqrt(np.mean((proposed-true)**2)/np.mean(true**2))
    precision = [2, 3, 4, 8]
    q_rot, k_rot = queries @ rotation, keys @ rotation
    straight = [relative_rmse(np.sum(queries*truncated_scalar(keys,b), axis=-1)) for b in precision]
    mixed = [relative_rmse(np.sum(q_rot*truncated_scalar(k_rot,b), axis=-1)) for b in precision]
    np.testing.assert_allclose(true, np.sum(q_rot*k_rot, axis=-1), atol=1e-10)
    print("Rotation RMSE direct", np.round(straight, 4), "rotated", np.round(mixed, 4))
    fig, ax = sheet("Rotate the outlier before quantizing",
                    "4,096 synthetic query/key pairs · 128 channels · one high-variance key channel",
                    "Local NumPy test of uniform quantization. TurboQuant itself uses a different quantizer.")
    x = np.arange(len(precision))
    ax.bar(x-.16, straight, .32, color=GRAY, label="Direct uniform")
    ax.bar(x+.16, mixed, .32, color=BLUE, label="Rotate, then uniform")
    ax.set_xticks(x, [str(b) for b in precision])
    ax.set_xlabel("Bits per coordinate (scale stored separately)")
    ax.set_ylabel("Relative dot-product RMSE")
    ax.legend(frameon=False)
    save(fig, "turboquant")


def speculative():
    p = np.linspace(0, 1, 201)
    block_sizes = (2, 4, 8)
    fig, ax = sheet("How many draft tokens survive?",
                    "Expected greedy-decoding output per round under an independent-match model",
                    "Analytical example. One target token is emitted even when the first draft token fails.")
    for k, color in zip(block_sizes, (GRAY, BLUE, RED)):
        out = 1 + sum(p**j for j in range(1, k+1))
        ax.plot(p, out, color=color, lw=2, label=f"{k}-token draft")
    rng = np.random.default_rng(81)
    for pi in (.35, .65, .90):
        matched = rng.random((100_000, 8)) < pi
        sim = 1 + np.cumprod(matched, axis=1).sum(axis=1).mean()
        exact = 1 + sum(pi**j for j in range(1,9))
        assert abs(sim - exact) < .03
        print(f"Speculative p={pi:g}, expected={exact:.4f}, simulated={sim:.4f}")
    ax.set_xlabel("Per-position conditional match probability")
    ax.set_ylabel("Emitted tokens per round")
    ax.legend(frameon=False)
    save(fig, "dflash")


def serve(rng):
    arrival = np.cumsum(rng.exponential(.195, 2000))
    prefill = np.where(rng.random(len(arrival)) < .2, .45, .025)
    decode = np.full_like(arrival, .10)
    shared = np.zeros(2)
    common = []
    for a, pre, post in zip(arrival, prefill, decode):
        machine = int(np.argmin(shared))
        ready = max(a, shared[machine])+pre
        common.append(ready+.01-a)
        shared[machine] = ready+post
    transfers = np.array([0, 10, 30, 60, 120, 240])
    tails = []
    for overhead in transfers / 1000:
        p_free, d_free = 0., 0.
        parts = []
        handoffs = []
        for a, pre, post in zip(arrival, prefill, decode):
            p_free = max(a, p_free)+pre
            handoffs.append((p_free+overhead, a, post))
        for ready, a, post in handoffs:
            start = max(ready, d_free)
            parts.append(start+.01-a)
            d_free = start+post
        tails.append(np.percentile(parts, 95)*1000)
    shared_p95 = np.percentile(common, 95)*1000
    print(f"Serving collocated p95 {shared_p95:.1f} ms, split {np.round(tails,1)}")
    fig, ax = sheet("Every handoff lands on the first token",
                    "Synthetic two-worker queue · mixed prefill sizes · p95 time to first token",
                    "Local discrete-event model. Service times are inputs; vLLM was not run.")
    ax.plot(transfers, tails, "o-", color=BLUE, label="One prefill + one decode worker")
    ax.axhline(shared_p95, color=RED, linestyle="--", label="Two colocated workers")
    ax.set_xlabel("Added handoff delay per request (ms)")
    ax.set_ylabel("Simulated p95 TTFT (ms)")
    ax.legend(frameon=False)
    save(fig, "vllm")


def long_context():
    positions = [10, 30, 50, 70, 90]
    success = np.zeros((2, 5), dtype=int)
    for column, p in enumerate(positions):
        n = 1000
        source = ["routine background"] * n
        source[p*n//100] = "ORCHID => B-736"
        source[940] = "B-736 => courier jade"
        for row, scope in enumerate((source, source[-200:])):
            content = "\n".join(scope)
            success[row, column] = ("ORCHID => B-736" in content and
                                    "B-736 => courier jade" in content)
    assert success.tolist() == [[1]*5,[0,0,0,0,1]]
    fig, ax = sheet("A single visible passage can still be insufficient",
                    "Two-hop lookup · second clue fixed near the end · first clue moves",
                    "Local exact-match baselines on generated text. This measures evidence visibility, not an LLM.")
    ax.imshow(success, cmap=matplotlib.colors.ListedColormap(["#e2d9c6", BLUE]),
              vmin=0, vmax=1, aspect="auto")
    ax.grid(False)
    ax.set_yticks([0, 1], ["Full document", "Last 20% only"])
    ax.tick_params(axis="y", labelsize=8)
    ax.set_xticks(range(5), [f"{p}%" for p in positions])
    ax.set_xlabel("Position of the first clue")
    for row in range(2):
        for col in range(5):
            value = success[row,col]
            ax.text(col, row, "both clues" if value else "one clue", ha="center",
                    va="center", color="white" if value else INK, size=10)
    save(fig, "deepseek")


def optimizer():
    values = np.geomspace(1e-3, 1, 24)
    x = values / np.linalg.norm(values)
    fig, ax = sheet("A matrix update can reshape its spectrum",
                    "Singular values of an example gradient · schematic cubic Newton–Schulz",
                    "Local NumPy illustration of polar iteration. Actual Muon implementations use their own coefficients.")
    ax.semilogx(values, x, "o-", lw=1, markersize=3, color=GRAY, label="Initial normalized gradient")
    for i in range(1, 21):
        x = 1.5*x - .5*x*x*x
        if i in (5, 10, 20):
            ax.semilogx(values, x, "-", lw=2, color={5:"#436ed0",10:BLUE,20:RED}[i],
                        label=f"{i} iterations")
            print(f"Polar approximation after {i:2} iterations min/max: {x.min():.4f}, {x.max():.4f}")
    assert np.all(x > .99)
    ax.set_xlabel("Original singular value")
    ax.set_ylabel("Update singular value")
    ax.legend(frameon=False)
    save(fig, "muon")


def hybrid():
    n = np.array([1024, 4096, 16384, 65536, 131072])
    full = (24 * 2 * 4 * 64 * 2 * n)/2**20
    mixed = (6 * 2 * 4 * 64 * 2 * n + 18 * 4 * 64**2 * 4)/2**20
    print("Hybrid toy at 128K MiB", full[-1], mixed[-1])
    fig, ax = sheet("The recurrent state is a fixed charge",
                    "Toy decoder · 24 visits · BF16 keys/values and FP32 recurrent state",
                    "Analytical state payload with matched head shapes. Excludes convolution state and allocator overhead.")
    ax.loglog(n, full, "s-", color=GRAY, label="24 attention visits", base=2)
    ax.loglog(n, mixed, "o-", color=BLUE, label="18 recurrent + 6 attention", base=2)
    ax.set_xticks(n, [f"{x//1024}K" for x in n])
    ax.set_xlabel("Context length")
    ax.set_ylabel("State payload per sequence (MiB)")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "hybrid")


def laptop():
    sizes = [12, 26, 31]
    x = np.arange(len(sizes))
    fig, ax = sheet("Packed weights are the floor, not the total",
                    "Nominal parameter counts of three larger Gemma 4 variants",
                    "Analytical decimal GB; excludes scales, mixed precision, state, vision buffers and runtime.")
    for i, (bits, color) in enumerate(((4,BLUE),(8,GRAY),(16,RED))):
        payload = np.array(sizes)*bits/8
        ax.bar(x+(i-1)*.23, payload, width=.22, color=color, label=f"{bits} bits/weight")
    ax.set_xticks(x, ["12B", "26B A4B", "31B"])
    ax.set_xlabel("Gemma 4 variant")
    ax.set_ylabel("Idealized packed weights (GB)")
    ax.legend(frameon=False)
    save(fig, "gemma")


def cover(key, title, caption, seed):
    rng = np.random.default_rng(seed)
    fig, ax = plt.subplots(figsize=(9, 6), facecolor="#10121c")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set(xlim=(0, 9), ylim=(0, 6), aspect="equal")
    ax.axis("off")
    cx, cy = np.meshgrid(np.linspace(0, 9, 170), np.linspace(0, 6, 110))
    dot_size = rng.uniform(.1, 1.4, cx.size)
    ax.scatter(cx.ravel(), cy.ravel(), s=dot_size, c="#beb8a8", alpha=.23, linewidths=0)
    for j in range(65):
        x, y = rng.uniform(3.1, 9.0), rng.uniform(.5, 5.9)
        width = rng.uniform(.1, .85)
        tone = rng.choice(["#2c3b50","#384b68","#152159","#cfc7b1","#1449ff"])
        ax.add_patch(Rectangle((x,y), width, rng.uniform(.08,.55), facecolor="none",
                               edgecolor=tone, linewidth=rng.uniform(.2, 1.8), angle=-24))
    shapes = {
        "flashattention": [(.0,.5),(.94,1),(.12,.5),(.97,1),(.12,.5),(.90,1),(.19,.5)],
        "turboquant": [(0,.45),(.18,.42),(.2,1),(.38,.2),(.55,.55),(.72,.53),(1,.52)],
        "dflash": [(0,0),(.23,.22),(.39,.22),(.55,.57),(.73,.57),(.82,.9),(1,.9)],
        "vllm": [(0,.2),(.3,.2),(.43,.9),(.63,.9),(.76,.51),(1,.51)],
        "deepseek": [(0,.22),(.12,.75),(.37,.29),(.51,.87),(.66,.48),(.83,.75),(1,.22)],
        "muon": [(0,.08),(.17,.2),(.28,.49),(.40,.74),(.61,.89),(.81,.93),(1,.94)],
        "hybrid": [(0,.1),(.18,.36),(.31,.3),(.48,.56),(.66,.5),(.81,.76),(1,.81)],
        "gemma": [(0,.15),(.26,.15),(.26,.36),(.52,.36),(.52,.63),(.77,.63),(.77,.93),(1,.93)],
    }
    px, py = np.array(shapes[key]).T
    px, py = .1+8.8*px, .5+3.6*py
    ax.plot(px, py, lw=12, color="#1746cc", alpha=.18)
    ax.plot(px, py, lw=2, color="#3368ff")
    ax.scatter(px, py, color="#d2deff", s=12)
    ax.text(.50, 4.93, title, family="DejaVu Sans", weight="bold", size=31, color="#eee8d6")
    ax.text(.55, 4.48, caption, family="DejaVu Sans Mono", size=12, color="#c7cede")
    save(fig, f"cover-{key}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--covers", action="store_true")
    args = cli.parse_args()
    attention(np.random.default_rng(41))
    rotation(np.random.default_rng(71))
    speculative()
    serve(np.random.default_rng(305))
    long_context()
    optimizer()
    hybrid()
    laptop()
    if args.covers:
        for seed, (key, title, caption) in enumerate([
            ("flashattention", "FLASHATTENTION 4", "TILED COMPUTATION"),
            ("turboquant", "TURBOQUANT", "COMPRESSED CACHE"),
            ("dflash", "DFLASH", "PARALLEL DRAFTS"),
            ("vllm", "PREFILL / DECODE", "THE KV HANDOFF"),
            ("deepseek", "MILLION-TOKEN CONTEXT", "FIND THE EVIDENCE"),
            ("muon", "MUON / ADAMW", "THE GRADIENT SPECTRUM"),
            ("hybrid", "XEON-3 / QWEN3.5", "TWO HYBRID DECODERS"),
            ("gemma", "GEMMA 4", "WORKSTATION MEMORY"),
        ]):
            cover(key, title, caption, seed)
