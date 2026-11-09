# gem5 Best-Offset experiment: setup and results workflow

This guide covers downloading the project, viewing the included results, building gem5, generating new results, running checks and using an optional AI helper.

## 1. Download and open the project

Clone into a new workspace:

```bash
mkdir -p "$HOME/coa-x3"
cd "$HOME/coa-x3"
git clone https://github.com/X3-BEST-OFFSET-PREFETCHER/x3-bo.git
cd x3-bo
PROJECT="$PWD"
```

If you downloaded a ZIP instead, extract it, open a terminal in the extracted project directory and set `PROJECT="$PWD"`. Run project commands from this directory. Existing folders should be reused deliberately rather than overwritten.

## 2. View or validate the included results immediately

Open `results/verified-lab/summary.csv` in a text editor or spreadsheet. The completed report source is `report/CS2201_C_GN24_X3.md`; its PDF export, when included in your checkout, is `output/pdf/CS2201_C_GN24_X3.pdf`.

With Python 3.9 or newer, validate the six saved runs and rebuild their CSV:

```bash
cd "$PROJECT"
python3 run.py --summarize --output results/verified-lab
```

This command reads existing evidence; it does not compile or simulate. It works without gem5 or GCC, including on Windows when Python is available. Use `python` instead of `python3` if that is your installed interpreter's command.

## 3. Prepare Linux for fresh simulations

The documented build targets **x86-64 Linux**. Ubuntu 24.04 with GCC 13 and Python 3.12 was used for the verified runs. Windows needs a Linux environment such as WSL or a Linux lab PC; native Windows GCC cannot build the Linux workload. ARM hosts require a deliberately configured cross-toolchain and are outside this setup.

On Ubuntu, install the starting build dependencies if they are not already available:

```bash
sudo apt update
sudo apt install build-essential git m4 scons python3-dev zlib1g-dev pkg-config
```

On a managed lab PC, use administrator-approved packages or existing tools. For another distribution or additional build requirements, consult the [gem5 build documentation](https://www.gem5.org/documentation/general_docs/building) and the pinned checkout's build diagnostics. The current online documentation also covers newer versions; keep the revision below for this experiment.

Check the tools and available resources:

```bash
uname -m
gcc --version
python3 --version
scons --version
free -h
df -h .
```

gem5 compilation is CPU- and memory-intensive. Start with two build jobs, or one if memory is limited. A successful build can take substantial time. For an SSH session, use an existing terminal multiplexer such as tmux if available so work can survive a disconnection.

## 4. Build gem5 and libm5 once

Keep gem5 outside the assignment repository. These commands use a new sibling directory:

```bash
GEM5="$HOME/coa-x3/gem5"
git clone https://github.com/gem5/gem5.git "$GEM5"
git -C "$GEM5" checkout f5c5a6e390f55dd5984977815bf9d0bd05da6945

cd "$GEM5"
scons build/X86/gem5.opt -j 2

cd "$GEM5/util/m5"
scons build/x86/out/libm5.a

cd "$PROJECT"
```

Check each command succeeds before continuing. Reuse an existing clean gem5 checkout only if you have verified its revision; do not reset unrelated work. This project requires no simulator patches.

Confirm the required files:

```bash
test -x "$GEM5/build/X86/gem5.opt"
test -f "$GEM5/util/m5/build/x86/out/libm5.a"
test -f "$GEM5/include/gem5/m5ops.h"
"$GEM5/build/X86/gem5.opt" --build-info
```

libm5 supplies the measurement marker functions. run.py compiles the marked benchmark automatically, so no separate benchmark build command is needed. Repeat the gem5 build only when its source/build configuration changes, rather than before every experiment.

If you open a new terminal, restore `PROJECT` and `GEM5` to their actual absolute paths before using commands that reference them.

## 5. Generate a complete new result set

Choose a directory that does not already exist:

```bash
cd "$PROJECT"
python3 run.py --gem5 "$GEM5" --output results/run-new
```

The runner compiles the benchmark and performs all six simulations:

| Workload arguments | Baseline directory | BOP directory |
| --- | --- | --- |
| seq 16 2 | seq_none | seq_bop |
| stride3 16 6 | stride3_none | stride3_bop |
| random 16 16 | random_none | random_bop |

Arguments specify pattern, allocation size in MiB and pass count. No manual prefetcher selection or statistics extraction is required. The runner checks each run, compares paired checksums and creates `results/run-new/summary.csv`.

Wait for the final **Validated six runs** message. If the command fails, inspect that run's log; a partial output directory is not a completed result set. After correcting a problem, use another new output directory rather than mix old and new runs. For example:

```bash
python3 run.py --gem5 "$GEM5" --output results/run-new2
```

Initialization is outside the measured interval, while initialized cache/prefetcher state is retained. Different compiler versions can change the compiled workload and its timing; keep environment records when comparing new results with the included snapshot.

## 6. Inspect, revalidate and retain the results

```bash
cat results/run-new/summary.csv
python3 run.py --summarize --output results/run-new
```

The CSV contains simulated seconds, same-workload speedup, L2 demand misses/miss rate, issued/useful prefetch counts and accuracy. Miss rate and accuracy are fractions; multiply by 100 for percentages. Speedup greater than one means faster than that workload's no-prefetcher baseline. NA means not applicable or undefined.

| File | Use |
| --- | --- |
| summary.csv | Six-row comparison table |
| commands.txt | Compilation and simulation commands used |
| environment.txt | Simulator build and compiler information |
| Each run's config.ini | Actual hardware and prefetcher configuration |
| Each run's run.log | Diagnostics, measurement ticks, checksum and completion marker |
| Each run's roi_stats.txt | Kernel-only statistics supporting the table |

gem5 also creates extra files such as `stats.txt`, `config.json` and citations. The selected evidence uses the saved ROI dump rather than later exit statistics, so these extra outputs need not be committed.

Before using a new set in the report, check:
- All six runs complete and their baseline/BOP checksums agree.
- Each run has one start marker, one end marker and BENCHMARK_OK.
- The saved statistics match the measured tick interval.
- Hardware/workload settings are those intended.
- The report's table and interpretation match the new measurements.

The included `results/verified-lab/` is the published verified snapshot. New `results/run*` folders are ignored by Git to avoid adding every rerun. Adopting new results into that snapshot is an explicit review step: retain the summary, commands, environment and the three per-run evidence files listed above, then update the report and PDF. Do not relabel an old result as a new simulation.

The summarizer validates all inputs before replacing an existing summary. Use its command rather than shell redirection onto a populated CSV.

## 7. Run optional development checks

```bash
cd "$PROJECT"
python3 -m unittest discover -s tests -v
```

These checks do not run gem5. They test benchmark sums/input handling and runner validation using small native workloads and test inputs. GCC is needed for the native benchmark checks; those checks are skipped if GCC is unavailable. gem5 is not required.

## 8. Use an optional AI helper

An AI tool is not a project dependency. You can complete the workflow manually. If you use an existing coding assistant, open this project in its workspace and ensure its terminal runs on the Linux machine where gem5 will be built. For SSH work, a local Windows-only terminal does not automatically execute commands on the lab PC.

Install/sign in to your chosen assistant according to that tool's own instructions; the project does not require a particular provider, API key or editor. Give it the actual project and gem5 paths. A useful task prompt is:

> Read README.md, bench.c, config.py, run.py and tests/test_project.py. Set up the pinned gem5 revision on this Linux machine using existing permissions, run the local checks and all six real simulations in a fresh output directory, then validate the results. Inspect failures and make only necessary, explained fixes. Preserve the existing verified results. Return the exact commands, tool versions, six-row table, raw evidence paths, test outcomes, warnings and any source changes. Do not invent values, remove validation to make a run pass, add new experiment suites, or push/upload files without permission.

After the helper finishes, inspect its commands and evidence. A claim of success or passing unit tests alone is not a substitute for the six completed simulator runs.

## 9. Common setup and execution problems

| Symptom | Action |
| --- | --- |
| No module named m5 | config.py must run through gem5.opt; run the normal run.py command. |
| Missing simulator or libm5.a | Finish both builds in section 4 and check --gem5 points to the correct tree. |
| gem5/m5ops.h not found | The pinned checkout uses gem5/include/gem5/m5ops.h. Check the include root and revision. |
| Static link failure | Check that the Linux static libc/development toolchain is installed. |
| Illegal instruction from running bench directly | The compiled workload contains simulator marker instructions. Run it inside gem5, not directly on the host. |
| Output already exists | Choose a new --output directory. |
| Build killed | Check available memory and retry with one build job. |
| Missing marker, checksum or statistic | Read the failing run.log and inspect compiler flags, workload arguments and the raw dump. Do not replace missing data with zeros. |
| Optional graph/library warning | Check whether it affects required simulation features; optional topology output is not needed for the CSV. |
