# Instructions for the AI on the Linux lab PC

## Request from the project owner

Set up this small Computer Organization and Architecture assignment, run it on actual gem5, fix any genuine compatibility/runtime bugs, and return enough evidence for the AI on my Windows computer to verify the result. Work through the task; do not stop after giving me setup commands.

Keep the assignment simple: three memory patterns, each without prefetching and with gem5's built-in Best-Offset prefetcher. Do not add other prefetchers, parameter sweeps, custom simulator instrumentation, dashboards, or research infrastructure.

Group GN24: Aditya Kumar (250101004), Aditya Mishra (250101005), Aditeya Goyal (250101003).

## 1. Identify the correct source

Read README.md, bench.c, config.py, run.py, tests/test_project.py and report/CS2201_C_GN24_X3.md before running anything.

The source was prepared on branch codex/simplify-course-assignment, implementation commit f3a76a3. It may arrive as an extracted ZIP without .git. Do not assume this branch has been pushed to GitHub. Do not clone the default branch and use the old scripts/ project by mistake.

The current source has exactly these main code files at the project root:
- bench.c — benchmark and start/end markers.
- config.py — X86 TimingSimpleCPU, classic L1/L2 caches and RAM.
- run.py — compile, run six simulations and summarize.

Choose absolute paths and keep them consistent:
```bash
PROJECT=/absolute/path/to/extracted/x3-bo
GEM5="$HOME/gem5-x3-lab"
cd "$PROJECT"
mkdir -p lab_return/source_before
cp bench.c config.py run.py lab_return/source_before/
cp report/CS2201_C_GN24_X3.md lab_return/source_before/
```

If lab_return already exists, use a fresh return directory and adapt subsequent commands rather than overwrite evidence. Preserve unrelated user files. Do not push, upload, submit coursework or claim the TA demo is completed.

## 2. Check the machine and dependencies

Record the OS, CPU architecture, available RAM/disk, compiler, Python and SCons versions in lab_return/REPORT.md. Use uname -sm, /etc/os-release, free -h, df -h, gcc --version, python3 --version and scons --version as available. Do not copy environment variables, credentials or SSH keys into logs.

Prefer an x86-64 Linux host. If the host is ARM, do not accidentally compile an ARM workload for X86 gem5; report the architecture issue and either use an available x86-64 environment or deliberately configure an X86 cross-toolchain and document it.

Reuse installed tools where possible. On Debian/Ubuntu, common starting dependencies are build-essential, git, m4, scons, python3-dev, zlib1g-dev and pkg-config. The pinned gem5 checkout's build files determine any additional requirements. A static libc toolchain is needed by the benchmark.

Use package installation only within the user's/lab's permissions. If administrator approval is needed, request the exact packages; do not bypass lab restrictions. Prefer a user virtual environment for Python tooling. Do not install a large unrelated package collection.

References:
- https://www.gem5.org/documentation/general_docs/building
- gem5's util/m5/README.md in the pinned checkout.

The online build page currently describes newer releases too. Do not migrate this assignment to the latest gem5 just to match that page.

## 3. Obtain and build upstream gem5

Use revision f5c5a6e390f55dd5984977815bf9d0bd05da6945. An existing clean checkout at that revision may be reused. Never reset another person's working checkout. Use a fresh directory if the proposed GEM5 path already contains unrelated work.

For a new directory:
```bash
git clone https://github.com/gem5/gem5.git "$GEM5"
git -C "$GEM5" checkout f5c5a6e390f55dd5984977815bf9d0bd05da6945
git -C "$GEM5" rev-parse HEAD
git -C "$GEM5" status --short
```

Record the revision. This project needs no changes to upstream gem5 source. If a simulator change unexpectedly seems necessary, first investigate the project configuration and API usage; document any unavoidable deviation.

Build using modest parallelism on a shared lab computer. Start with two jobs, or one on a memory-constrained machine; do not blindly use all CPU cores. Use tmux if available to survive SSH disconnection.

In Bash, enable pipeline failure propagation when using tee:
```bash
set -o pipefail
cd "$GEM5"
scons build/X86/gem5.opt -j 2 2>&1 | tee "$PROJECT/lab_return/build-gem5.log"
cd "$GEM5/util/m5"
scons build/x86/out/libm5.a 2>&1 | tee "$PROJECT/lab_return/build-libm5.log"
```

Check the exit status of each build before proceeding. The log must not be treated as evidence of success by itself. If a build is killed for memory, retry with one job; keep the failure explanation.

Verify that these exist:
- $GEM5/build/X86/gem5.opt
- $GEM5/util/m5/build/x86/out/libm5.a
- $GEM5/include/gem5/m5ops.h (the pinned checkout; older layouts may use util/m5/include)

## 4. Run the small local tests

```bash
cd "$PROJECT"
python3 -m unittest discover -s tests -v 2>&1 | tee lab_return/tests.log
```

There are currently nine tests. They cover native benchmark checksums/invalid arguments, summary validation, kernel boundaries, checksum equality and simulator failure handling. They do not prove gem5 runtime correctness.

The native test executable is compiled without gem5 markers. The actual simulator workload must be compiled with -DGEM5_ROI and libm5, which run.py handles. Never execute the marker-enabled benchmark directly on the host: its gem5 pseudo-instructions are intended for the simulator.

## 5. Run the six real simulations

Use a fresh output path. If results/run-lab already exists, choose a new name and use it consistently below:
```bash
cd "$PROJECT"
OUT="$PROJECT/results/run-lab"
python3 run.py --gem5 "$GEM5" --output "$OUT" 2>&1 | tee lab_return/run.log
```

The full matrix is:
- seq_none and seq_bop: seq 16 2
- stride3_none and stride3_bop: stride3 16 6
- random_none and random_bop: random 16 16

Do not shorten these main workloads or change settings to produce favorable results. BOP need not win every experiment. Simulation seconds and host wall-clock runtime are different quantities.

On failure, inspect the failing run's run.log. Fix the smallest actual defect and rerun in a new output directory; preserve failed evidence. Never weaken checks, invent missing statistics, substitute historical data, or claim success because unit tests passed.

Likely areas to inspect if necessary: the pinned gem5 Python APIs; X86 interrupt/page-walker connections; workbegin/workend exit behavior; statistics reset/dump timing and flushing; actual statistics names; static linking; and final program exit. These are diagnostic suggestions, not assumed bugs.

Keep project fixes understandable. Rerun local tests after source fixes and use the final source consistently for all six reported simulations.

## 6. Verify independently before declaring success

Re-run the supplied summary validation:
```bash
python3 run.py --summarize --output "$OUT"
cat "$OUT/summary.csv"
file "$PROJECT/bench"
```

Then inspect the raw evidence, rather than trusting only the CSV:

1. Exactly the six expected run directories completed. Each has config.ini, run.log, stats.txt and roi_stats.txt.
2. Each run.log has one ROI_BEGIN, one later ROI_END, one checksum and BENCHMARK_OK. Record the start/end ticks and checksum for all six runs.
3. roi_stats.txt has one complete statistics block. simTicks equals ROI_END minus ROI_BEGIN. Check that the saved statistics were dumped at kernel end, before the program resumes for checksum printing and exit.
4. The three baseline/BOP checksum pairs agree. Additionally compare them with independently computed expected checksums (formula below), not just each other.
5. config.ini confirms timing mode, one TimingSimpleCPU, a 2 GHz clock (500 ticks/cycle for the usual 1 THz gem5 tick rate), 64-byte lines, 32 KiB/2-way L1I, 64 KiB/2-way L1D, 2 MiB/8-way L2 and DDR3 memory. Follow object references instead of assuming clock section names.
6. Baselines have no L2 prefetcher; the BOP runs have BOPPrefetcher with upstream defaults. The L1 caches have no prefetcher. Aside from BOP and workload/output paths, the hardware configuration is the same.
7. Recalculate speedup as the same workload's baseline time / BOP time. Recalculate accuracy as useful/issued where issued is nonzero. Explain NA when undefined.
8. Inspect warnings. Explain whether each is benign or affects validity; do not silently suppress it. A DRAM device-capacity/address-range warning, for example, needs an explanation rather than an automatic failure or an ignored log.
9. Remember: resetting counters does not clear caches or learned prefetcher state. Initialization is outside the measured interval but its state is retained. Useful-prefetch counts can include lines prefetched before the interval. If accuracy is anomalous, investigate boundary effects and explain them; do not clip or fabricate it.
10. Keep issued prefetch counts distinct from DRAM traffic. Do not claim multicore benefits from this single-core experiment.

Independent expected checksums can be calculated using ordinary Python, without executing the gem5 benchmark natively:
```python
n = 16 * 1024 * 1024 // 8
print("seq", 2 * n * (n - 1) // 2)
print("stride3", 6 * sum(range(0, n, 24)))
x = 12345
total = 0
for _ in range(16 * (n // 8)):
    x = (x * 6364136223846793005 + 1442695040888963407) & ((1 << 64) - 1)
    total += (x >> 20) % n
print("random", total & ((1 << 64) - 1))
```

If a check fails, report it as failed until genuinely resolved. If blocked by unavailable packages/network/permissions/resources, stop only the dependent work, preserve diagnostics and report the precise blocker.

## 7. Update the short assignment report after successful verification

Only after all six fresh runs pass:
- Update report/CS2201_C_GN24_X3.md with the measured kernel-only results and a short interpretation.
- Clearly distinguish or remove the old historical table from the main discussion. Do not relabel old whole-program results.
- State exactly what was run, the warm-state measurement policy, and any actual limitations.
- Keep the report undergraduate-level: aim, brief BOP explanation, configuration, six-row table and discussion.
- Do not add experiments, promise full marks, invent individual contributions, or mark the TA demo/form upload complete.

If execution remains blocked, leave the report's fresh-results status pending and explain why.

## 8. Return these files and a plain-text answer

Create lab_return/REPORT.md containing:
- Overall status: VERIFIED / FAILED / BLOCKED, with the exact reason.
- Machine OS/architecture, tool versions, gem5 revision and absolute project/gem5/output paths.
- Exact successful setup/build/run/test commands and test outcomes.
- The six-row summary.csv reproduced as a readable table (or the available rows clearly labeled incomplete).
- Six ROI intervals/checksums, independent expected checksum comparison, and configuration/metric verification outcomes.
- Warnings and their explanations.
- Every source fix: file, problem, change and verification.
- Remaining issues. Separate simulation completion from course demo/submission.
- Whether the corrected report was updated.

Copy the FINAL source files and report to lab_return/source_after/. Include updated tests if modified. Provide a patch if a Git checkout is available; otherwise the before/after source copies are sufficient. Do not rely on Git diff alone for untracked files.

Copy the final run's six config.ini/run.log/roi_stats.txt/stats.txt files, summary.csv, commands.txt and environment.txt into lab_return/results/. Keep the build/test/driver logs too. Do not include gem5 binaries/build trees, the marker-enabled benchmark binary, virtual environments, secrets or unrelated lab files.

Finally, from the project directory:
```bash
tar -czf lab_return.tar.gz lab_return
```

Tell the user where lab_return/REPORT.md and lab_return.tar.gz are. Paste the concise status and six-row table into your final response so they can send it back immediately. If blocked, return REPORT.md and relevant failure logs anyway.

Do not wait for a further request merely to finish the return package.
