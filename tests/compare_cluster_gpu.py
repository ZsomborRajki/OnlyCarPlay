"""Replay the rejected #71 prototype in Unicorn only. Never deploy it to hardware."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from test_speed import measurements, within_budget

ROOT = Path(__file__).resolve().parents[1]
PROTOTYPE = "f8597580e19d13eda350d26973c39d49e79034df"


def replay(directory, gpu):
    env = {k: v for k, v in os.environ.items() if not k.startswith("IPLAYVIEW_")}
    env["IPLAYVIEW_GPU_CLUSTER"] = str(int(gpu))
    subprocess.check_call([sys.executable, "build.py"], cwd=directory, env=env)
    output = "".join(subprocess.check_output(
        [sys.executable, "tests/test_unit.py", story], cwd=directory, env=env, text=True
    ) for story in ("speed", "speed8"))
    # Validate cadence, alternating buffers and the 8-inch bypass with today's checks.
    measurements(output)
    for line in output.splitlines():
        if line.startswith("count full view "):
            label, _, payload = line.partition("{")
            counts = json.loads("{" + payload)
            print(label.strip(), {k: counts[k] for k in (
                "drawn", "cluster_writes", "mirror_row_copies", "mirror_gpu_draws",
                "code", "written", "gl", "wakes",
            )})
            if label.strip() == "count full view":
                full = counts
    return full


def main():
    print("Unicorn only. The historical GPU build is unsafe on hardware.", flush=True)
    archive = subprocess.check_output(["git", "archive", "--format=zip", PROTOTYPE], cwd=ROOT)
    with tempfile.TemporaryDirectory() as directory:
        with zipfile.ZipFile(io.BytesIO(archive)) as source:
            source.extractall(directory)
        print("NEON", flush=True)
        neon = replay(directory, False)
        print("GPU prototype", flush=True)
        gpu = replay(directory, True)
    if (neon["cluster_writes"] != gpu["cluster_writes"] or
            neon["mirror_row_copies"] != 240 * neon["cluster_writes"] or
            neon["mirror_gpu_draws"] or gpu["mirror_row_copies"] or not gpu["mirror_gpu_draws"]):
        raise SystemExit("Unexpected conversion path or mismatched flip counts")
    delta = (gpu["gl"] / neon["gl"] - 1) * 100
    print(f'GLES calls {delta:+.1f}%, within budget: {within_budget("gl", gpu["gl"], neon["gl"])}')


if __name__ == "__main__":
    main()
