# X3: Best-Offset Prefetching (BO) on gem5

This repository contains the complete implementation, benchmark workloads, execution and analysis scripts, simulation results, and report for evaluating the **Best-Offset (BO) Hardware Prefetcher** on the gem5 architectural simulator against standard L2 hardware prefetchers (None, Tagged, Stride).

---

## 1. Environment & gem5 Information

- **gem5 Upstream Commit**: `f5c5a6e390f55dd5984977815bf9d0bd05da6945`
- **Host OS**: Ubuntu 24.04.4 LTS (Noble Numbat), Linux Kernel 7.0.0-31-generic x86_64
- **Docker Environment**: `ghcr.io/gem5/ubuntu-24.04_all-dependencies:latest` (tagged as `gem5`)
- **Target Architecture**: X86 (`build/X86/gem5.opt`)
- **CPU Model**: `TimingSimpleCPU` (timing-accurate core model essential for evaluating prefetch timeliness)
- **Memory/Cache Hierarchy**: Classic cache hierarchy, 2-level caches (`--caches --l2cache`)

---

## 2. Repository Layout

```text
x3-bo/
├── README.md               # Build, run, and experiment guide (this document)
├── .gitignore              # Ignores build artifacts and binaries
├── bench/
│   ├── bench.c             # Synthetic benchmark with seq, stride3, and random patterns
│   └── bench               # Statically linked x86-64 binary
├── scripts/
│   ├── run_all.sh          # Orchestrates E2 (12 simulation runs)
│   ├── parse_stats.py      # Parses gem5 stats.txt into CSV with speedups and prefetch metrics
│   ├── run_e4_debug.sh     # Runs E4 with HWPrefetch debug flags to log chosen offsets
│   ├── run_e5_sweep.sh     # Sweeps BO parameters (bad_score, rr_size) and paper-like settings
│   └── my_se.py            # Patched se.py with environment variable control for BOP parameters
├── results/                # Raw simulation outputs (stats.txt, config.ini, logs) for all experiments
└── report/
    └── REPORT.md           # Comprehensive evaluation report
```

---

## 3. Quick Start: How to Build & Run

### Step 3.1: Build gem5 for X86

Using Docker:
```bash
# Start container mounting gem5 and project directory
docker run --rm -v /path/to/gem5:/gem5 -v /path/to/x3-bo:/work gem5 \
  bash -c "cd /gem5 && scons build/X86/gem5.opt -j $(nproc)"
```

Alternatively, if native dependencies are installed:
```bash
cd /path/to/gem5
scons build/X86/gem5.opt -j $(nproc)
```

### Step 3.2: Compile the Benchmark
```bash
gcc -O2 -static -o bench/bench bench/bench.c
```

### Step 3.3: Run Experiments

- **Experiment 1 (Smoke Test)**:
  ```bash
  docker run --rm -v /path/to/gem5:/gem5 -v /path/to/x3-bo:/work gem5 \
    /gem5/build/X86/gem5.opt --outdir=/work/results/seq_none \
    /gem5/configs/deprecated/example/se.py \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd=/work/bench/bench --options="seq 16 2"
  ```

- **Experiment 2 (Full 12-Run Comparison)**:
  ```bash
  docker run --rm -v /path/to/gem5:/gem5 -v /path/to/x3-bo:/work gem5 \
    bash /work/scripts/run_all.sh
  ```

- **Experiment 4 (Offset Choice Tracking)**:
  ```bash
  docker run --rm -v /path/to/gem5:/gem5 -v /path/to/x3-bo:/work gem5 \
    bash /work/scripts/run_e4_debug.sh
  ```

- **Experiment 5 (BO Parameter Study & Paper-like Configuration)**:
  ```bash
  docker run --rm -v /path/to/gem5:/gem5 -v /path/to/x3-bo:/work gem5 \
    bash /work/scripts/run_e5_sweep.sh
  ```

### Step 3.4: Parse Results
```bash
python3 scripts/parse_stats.py results > results/summary.csv
```
The resulting `results/summary.csv` can be directly imported into Google Sheets or Excel to generate clustered column charts and sensitivity curves.

