import argparse
import json
import math
import re
import subprocess
import tempfile
import time
from pathlib import Path

WIDTH, HEIGHT, FPS, FRAMES = 320, 180, 24, 48


def run(*command, cwd):
    completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    if completed.returncode:
        raise RuntimeError(completed.stderr[-2400:] or completed.stdout[-2400:])
    return completed.stderr


def evaluate(directory, ffmpeg, encoder, decoder):
    reference = "reference.y4m"
    raw = "decoded.yuv"
    run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc2=size={WIDTH}x{HEIGHT}:rate={FPS}",
        "-frames:v", str(FRAMES), "-pix_fmt", "yuv420p", reference, cwd=directory)
    measurements = []
    for codec, points in (("AV1", (28, 40, 52)), ("AV2", (105, 155, 205))):
        for point in points:
            encoded = f"{codec.lower()}-{point}.ivf"
            if codec == "AV1":
                command = (ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", reference,
                           "-c:v", "libaom-av1", "-threads", "4", "-cpu-used", "6", "-crf", str(point),
                           "-b:v", "0", "-g", str(FRAMES), encoded)
            else:
                command = (encoder, "--preset", "5", "--crf", str(point), "--keyint",
                           str(FRAMES), "-n", str(FRAMES), "-i", reference, "-b", encoded)
            start = time.perf_counter()
            run(*command, cwd=directory)
            elapsed = time.perf_counter() - start
            if codec == "AV1":
                run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", encoded,
                    "-f", "rawvideo", "-pix_fmt", "yuv420p", raw, cwd=directory)
            else:
                run(decoder, "--rawvideo", "--i420", "--output-bit-depth=8", "-o", raw, encoded,
                    cwd=directory)
            assert (directory / raw).stat().st_size == WIDTH * HEIGHT * 3 // 2 * FRAMES
            comparison = run(
                ffmpeg, "-hide_banner", "-f", "rawvideo", "-pixel_format", "yuv420p",
                "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", raw,
                "-i", reference, "-lavfi", "psnr", "-f", "null", "-", cwd=directory)
            measured = re.search(r"\baverage:([0-9.]+)", comparison)
            if not measured or not math.isfinite(float(measured[1])):
                raise RuntimeError(f"PSNR summary missing for {encoded}")
            size = (directory / encoded).stat().st_size
            measurements.append({
                "codec": codec, "crf": point, "bytes": size, "frames": FRAMES,
                "kbps": size * 8 / (FRAMES / FPS) / 1000, "seconds": round(elapsed, 3),
                "psnr": round(float(measured[1]), 3),
            })
    return measurements


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measure AV1 and AV2 on a generated test clip.")
    parser.add_argument("--encoder", required=True, type=Path, help="Path to the SVT-AV2 executable")
    parser.add_argument("--decoder", required=True, type=Path, help="Path to the AVM decoder executable")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="cypherion-codecs-") as folder:
        output = evaluate(Path(folder), options.ffmpeg, str(options.encoder.resolve()),
                          str(options.decoder.resolve()))
        print(json.dumps(output, indent=2))
