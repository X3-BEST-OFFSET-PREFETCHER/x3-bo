# Best-Offset prefetching on gem5 — Group 24

**Course:** CS2201, Computer Organization and Architecture
**Members:** Aditya Kumar (250101004), Aditya Mishra (250101005), Aditeya Goyal (250101003)

**Question:** Does Best-Offset (BOP) prefetching improve a program's performance compared with no L2 prefetcher?

We run three memory-access patterns with and without gem5's built-in BOP: **six simulations**. We wrote the benchmark, hardware configuration and experiment script; the prefetcher algorithm is existing gem5 code.

## Files you need to understand

| File | Purpose |
| --- | --- |
| bench.c | Small program that reads memory sequentially, every third cache line, or pseudorandomly |
| config.py | Simulated CPU, L1/L2 caches, RAM, BOP selection and kernel measurement |
| run.py | Compile the benchmark, run the six experiments and make one results table |
| report/CS2201_C_GN24_X3.md | Short assignment report |
| results/run/ | Generated raw evidence and summary.csv after a successful fresh run |

tests/test_project.py contains small development checks. results/verified-lab/ contains the six completed experiments used in the report. Earlier backups and historical results have been removed from the active tree; tracked versions remain in Git history.

## Build gem5 once (x86-64 Linux)

Use a Linux system with gem5 build dependencies, GCC/static libc, Python 3.9+ and SCons. Windows-native GCC produces a different executable format and cannot build this simulator workload. See [gem5 build instructions](https://www.gem5.org/documentation/general_docs/building).

```bash
git clone https://github.com/gem5/gem5.git /path/to/gem5
git -C /path/to/gem5 checkout f5c5a6e390f55dd5984977815bf9d0bd05da6945
cd /path/to/gem5
scons build/X86/gem5.opt -j 4
cd util/m5
scons build/x86/out/libm5.a
```

Use a clean upstream checkout: this project does not modify gem5. libm5 provides the small start/end instructions used to mark the measured kernel.

## Run the assignment

From this project's directory on Linux:

```bash
python3 run.py --gem5 /path/to/gem5
```

This compiles bench.c with gem5 measurement markers and runs:

| Pattern | No prefetcher | BOP |
| --- | --- | --- |
| Sequential: seq 16 2 | seq_none | seq_bop |
| Three-line stride: stride3 16 6 | stride3_none | stride3_bop |
| Pseudorandom: random 16 16 | random_none | random_bop |

The numbers are array size in MiB and pass count. Outputs go to results/run/. For another run, choose a new directory with `--output results/run2`; existing directories are not overwritten.

The summary contains measured seconds, speedup, L2 demand misses/miss rate, issued/useful prefetches and accuracy. Speedup above 1 means faster than the same workload without BOP. Accuracy is useful/issued requests; it is NA when undefined. Miss rates and accuracy are fractions, so multiply by 100 for percentages.

Each run also keeps:
- config.ini: what hardware gem5 actually simulated.
- run.log: command output, measurement boundaries, checksum and success message.
- roi_stats.txt: kernel-only statistics used for the table.
- stats.txt and other gem5 outputs are also generated during a new simulation, but are not retained in the submitted evidence: roi_stats.txt is the exact measured statistics used by the table. Duplicate JSON configurations, citation files and extra outputs are excluded from Git.

commands.txt and environment.txt record the build/run commands and tool versions. No custom instrumentation or simulator patch is required.

Initialization is excluded from the measured time, but its cache and learned prefetcher state are retained. This is a warm-state comparison, not a cold-reset experiment. The runner checks that baseline and BOP produce identical checksums and that statistics match the measured interval. It stops on failed/incomplete runs.

To rebuild only the table from six completed runs:

```bash
python3 run.py --summarize --output results/run
```

The existing summary is replaced only after all six runs validate.

## Report and demonstration

1. Show the cache hierarchy in config.py and explain BOP in your own words.
2. Show the three loops in bench.c.
3. Run the command above and show the baseline/BOP results.
4. Explain time, cache misses and prefetch accuracy; do not assume every workload benefits.
5. Submit the completed report as CS2201_C_GN24_X3 in the format accepted by the course form.

The report includes verified Linux kernel-only results from results/verified-lab/. It describes completed work, our code and the fact that no upstream simulator source changes were needed. The TA demonstration and official form submission remain group responsibilities; repository contents do not prove those steps have occurred.

**Extended submission deadline:** 9 November 2026, 6:00 PM (Asia/Kolkata).

**Submission form:** [Microsoft Forms](https://forms.cloud.microsoft/r/uDVedrY85b).

**Coding report guidelines:** maximum 15 pages; any standard report format is acceptable, with IEEE format preferred. Include the work, implementation, methodology, experiments, results and relevant limitations. Export the Markdown report into the format accepted by the submission form and check its final page count.

The separate reading assignment still requires both selected papers, slides, equal member participation, a 20–30 minute video at 720p or better in MP4/AVI/MOV, and a working Public/Unlisted YouTube link on the representative's account submitted through the form. Its filename is CS2201_R_GN24_<PaperID1>_<PaperID2>. No reading video/link or submission receipt has been verified here.

For local development checks:

```bash
python3 -m unittest discover -s tests -v
```

All six simulations completed on the Linux lab PC using gem5 25.1.0.1 at the pinned revision. The returned statistics, checksums, measurement intervals and hardware settings were independently verified here. BOP speedups were 1.639x (sequential), 1.922x (stride-three) and 1.000x (pseudorandom). To validate the saved results locally, run `python3 run.py --summarize --output results/verified-lab`. A Linux gem5 installation is still required to generate new simulations. The separate reading assignment (two-paper slides/video and YouTube submission) is not produced by this code.
