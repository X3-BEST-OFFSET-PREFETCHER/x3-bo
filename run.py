#!/usr/bin/env python3
"""Run the six cache experiments and collect their results in one CSV."""

import argparse
import configparser
import csv
import math
from pathlib import Path
import re
import shlex
import subprocess


ROOT = Path(__file__).resolve().parent

# Each string is passed to bench as: pattern, array size in MiB, passes.
WORKLOADS = {
    "seq": "seq 16 2",
    "stride3": "stride3 16 6",
    "random": "random 16 16",
}
PREFETCHERS = ("none", "bop")


def number(stats, key):
    """Read a numeric statistic and reject missing or invalid measurements."""
    value = float(stats[key])

    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid statistic: " + key)

    return value


def read_run(path, prefetcher):
    """Check one completed run, then extract the fields needed by the table."""
    log = (path / "run.log").read_text(encoding="utf-8")

    begin = re.findall(r"^ROI_BEGIN tick=(\d+)$", log, re.MULTILINE)
    end = re.findall(r"^ROI_END tick=(\d+)$", log, re.MULTILINE)
    checksum = re.findall(r"^checksum=(\d+)$", log, re.MULTILINE)

    if (
        len(begin) != 1
        or len(end) != 1
        or len(checksum) != 1
        or "BENCHMARK_OK" not in log
    ):
        raise ValueError(
            f"{path}: missing kernel boundaries, checksum or successful exit"
        )

    ticks = int(end[0]) - int(begin[0])

    # Use the saved kernel dump, not the later whole-program exit dump.
    text = (path / "roi_stats.txt").read_text(encoding="utf-8")

    if (
        text.count("Begin Simulation Statistics") != 1
        or text.count("End Simulation Statistics") != 1
    ):
        raise ValueError(f"{path}: incomplete or ambiguous statistics")

    stats = {}
    for line in text.splitlines():
        parts = line.split()

        if len(parts) >= 2 and not line.startswith("#"):
            stats[parts[0]] = parts[1]

    if ticks <= 0 or number(stats, "simTicks") != ticks:
        raise ValueError(f"{path}: statistics do not match kernel duration")

    # Check what gem5 actually configured, rather than trusting the run's name.
    cfg = configparser.ConfigParser()
    cfg.read(path / "config.ini")
    pf = cfg["system.l2"]["prefetcher"]

    if prefetcher == "none":
        if pf.lower() != "null":
            raise ValueError(f"{path}: baseline has a prefetcher")

    elif cfg[pf]["type"] != "BOPPrefetcher":
        raise ValueError(f"{path}: expected BOPPrefetcher")

    seconds = number(stats, "simSeconds")
    if seconds <= 0:
        raise ValueError(f"{path}: nonpositive execution time")

    row = {
        "seconds": seconds,
        "l2_misses": int(number(stats, "system.l2.demandMisses::total")),
        "l2_miss_rate": number(stats, "system.l2.demandMissRate::total"),
        "prefetches_issued": "NA",
        "useful_prefetches": "NA",
        "accuracy": "NA",
    }

    if prefetcher == "bop":
        row["prefetches_issued"] = int(
            number(stats, "system.l2.prefetcher.pfIssued")
        )
        row["useful_prefetches"] = int(
            number(stats, "system.l2.prefetcher.pfUseful")
        )

        # Accuracy is undefined if no requests were issued in this interval.
        if row["prefetches_issued"]:
            row["accuracy"] = number(stats, "system.l2.prefetcher.accuracy")

    return row, checksum[0]


def summarize(output):
    rows = []

    for workload in WORKLOADS:
        baseline_time = None
        baseline_checksum = None

        # "none" runs first so BOP can be compared with the same workload.
        for pf in PREFETCHERS:
            row, checksum = read_run(output / f"{workload}_{pf}", pf)

            if pf == "none":
                baseline_time, baseline_checksum = row["seconds"], checksum

            elif checksum != baseline_checksum:
                raise ValueError(workload + ": baseline/BOP checksums differ")

            rows.append({
                "workload": workload,
                "prefetcher": pf,
                "speedup": round(baseline_time / row["seconds"], 3),
                **row,
            })

    return rows


def save_summary(output):
    # Validate every run before touching an existing summary.
    rows = summarize(output)
    temporary = output / "summary.csv.tmp"

    with temporary.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    temporary.replace(output / "summary.csv")


def simulate(gem5, output):
    binary = gem5 / "build/X86/gem5.opt"
    library = gem5 / "util/m5/build/x86/out/libm5.a"

    for path in (binary, library):
        if not path.is_file():
            raise ValueError(f"Missing {path}; follow README build instructions")

    if output.exists():
        raise ValueError("Output already exists; choose a new --output directory")

    # The pinned gem5 checkout uses include/. Older layouts used util/m5/include.
    bench = ROOT / "bench"

    if (gem5 / "include" / "gem5" / "m5ops.h").exists():
        inc_dir = gem5 / "include"
    else:
        inc_dir = gem5 / "util/m5/include"

    compile_cmd = [
        "gcc",
        "-O2", "-static",
        "-Wall", "-Wextra", "-Werror",
        "-DGEM5_ROI",
        "-I", str(inc_dir),
        str(ROOT / "bench.c"),
        str(library),
        "-o", str(bench),
    ]
    subprocess.run(compile_cmd, check=True)

    output.mkdir(parents=True)

    # Record the simulator/compiler details alongside the measurements.
    try:
        version = subprocess.check_output([str(binary), "--build-info"], text=True)
    except subprocess.CalledProcessError:
        version = subprocess.check_output([str(binary), "--version"], text=True)

    (output / "environment.txt").write_text(
        version + subprocess.check_output(["gcc", "--version"], text=True),
        encoding="utf-8",
    )

    commands = ["Build: " + shlex.join(compile_cmd)]

    for workload, options in WORKLOADS.items():
        for pf in PREFETCHERS:
            path = output / f"{workload}_{pf}"
            path.mkdir()

            cmd = [
                str(binary),
                "--outdir=" + str(path),
                str(ROOT / "config.py"),
                "--cmd=" + str(bench),
                "--options=" + options,
                "--l2-hwp-type=" + pf,
            ]

            commands.append(shlex.join(cmd))
            (output / "commands.txt").write_text(
                "\n".join(commands) + "\n",
                encoding="utf-8",
            )

            print(f"Running {workload} with {pf}", flush=True)

            with (path / "run.log").open("w", encoding="utf-8") as log:
                subprocess.run(
                    cmd,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )

            # Stop here if this run failed, instead of building a partial table.
            read_run(path, pf)

    save_summary(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gem5", type=Path, help="Built X86 gem5 source directory")
    parser.add_argument("--output", type=Path, default=ROOT / "results/run")
    parser.add_argument(
        "--summarize",
        action="store_true",
        help="Validate and summarize six existing kernel runs",
    )
    args = parser.parse_args()

    try:
        if args.summarize:
            save_summary(args.output.resolve())
        else:
            if args.gem5 is None:
                parser.error("--gem5 is required for simulations")

            simulate(args.gem5.resolve(), args.output.resolve())

        print("Validated six runs: " + str(args.output / "summary.csv"))

    except (
        OSError,
        ValueError,
        KeyError,
        configparser.Error,
        subprocess.CalledProcessError,
    ) as error:
        parser.exit(1, f"Failed: {error}\n")


if __name__ == "__main__":
    main()
