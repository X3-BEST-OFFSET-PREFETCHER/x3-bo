# X3: Best-Offset Hardware Prefetching on gem5 — Evaluation & Implementation Report

**Course**: CS2101L Systems & Computer Architecture Laboratory  
**Topic**: Experiment X3 — Best-Offset Prefetching on gem5  
**Author / Team Members**:  
- **Aditeya Goyal** (Roll No: `250101003`)
- Team Member A (Setup, Docker, Pipeline Orchestration)
- Team Member B (Workloads, Scripts, Chart Generation)
- Team Member C (Code Architecture Mapping, Parameter Sweep, Technical Writing)

---

## Executive Summary

Hardware data prefetching bridges the memory wall by predicting future cache line requests and fetching them from high-latency main memory into cache hierarchies before processor execution stalls. While classical stream and next-line prefetchers assume contiguous or rigid stride accesses, they suffer from two fundamental weaknesses:
1. **Stride/Pattern Mismatch**: Fixed next-line prefetching ($D=1$) is ineffective when access strides are non-unit ($D > 1$).
2. **Untimely Prefetches**: Even if an address prediction is accurate, if the prefetch request is issued too late, the data arrives after the CPU has already stalled on the cache miss.

The **Best-Offset (BO) Prefetcher** (Michaud, HPCA 2015) resolves both challenges by dynamically evaluating candidate offsets $d$ from a pre-selected list and scoring them against a compact **Recent Requests (RR) table**. An offset scores only when its hypothetical prefetch would have arrived *in time* to service an observed memory demand.

In this work, we deploy gem5's built-in `BOPPrefetcher` inside a containerized Ubuntu 24.04 environment on an x86-64 `TimingSimpleCPU` architecture. We conduct systematic comparative experiments against baseline (`None`), `TaggedPrefetcher`, and `StridePrefetcher` across synthetic access kernels (`seq`, `stride3`, `random`), examine the internal offset selection engine using runtime debug tracing (`HWPrefetch`), and evaluate sensitivity across key microarchitectural parameters (`rr_size`, `bad_score`, and paper-like versus gem5 default configurations).

All raw simulation logs, configuration files (`config.ini`), and statistics (`stats.txt`) are preserved in the repository `results/` directory.

---

## 1. Problem Definition & The Best-Offset Prefetching Principle

### 1.1 Cache Prefetching & The Timeliness Dilemma

Caches operate on fixed-size granularity (typically 64-byte lines). When a core accesses memory line $X$, a hardware prefetcher speculates that line $X + D$ will soon be needed, issuing an asynchronous read request. Here, $D$ is the **prefetch offset** (measured in cache lines).

A prefetcher can fail in two distinct ways:
- **Inaccurate**: Prefetches lines that the program never accesses, polluting cache capacity and wasting memory bandwidth.
- **Late (Untimely)**: Predicts the exact line required, but issues the request too late. If memory latency is $L = 100\text{ cycles}$ and the program demands line $X+1$ only 5 cycles after accessing line $X$, an offset of $D=1$ is fundamentally too late. A larger offset (e.g., $D=5$ or $D=8$) looks further ahead in the reference stream, allowing the round-trip memory transit to overlap with program execution.

### 1.2 How Best-Offset Selects $D$

Rather than calculating complex global stride histories, BO uses an elegant score-learning algorithm:

1. **Recent Requests (RR) Table**: A small, set-associative or multi-bank table tracks lines whose prefetch or demand fill has recently completed. Crucially, it records the *trigger line* $X$.
2. **Candidate Offset Evaluation**: BO tests a list of candidate offsets $\mathcal{D}$ (typically 46 to 52 values whose prime factors are 2, 3, and 5: $\{1, 2, 3, 4, 5, 6, 8, 9, 10, 12, \dots\}$).
3. **Timeliness Test (Scoring)**: On an L2 access to line $X$, BO tests candidate $d$. If the line $(X - d)$ is found in the RR table, an earlier prefetch triggered by $(X - d)$ with offset $d$ would have fetched line $X$ and finished before line $X$ was actually demanded. Candidate $d$ earns $+1$ score.
4. **Learning Phase**: Candidate offsets are tested round-robin (one per cache access). A learning phase completes when an offset reaches `score_max` (31) or when `round_max` (100 rounds) is reached.
5. **Phase Best Selection**: The candidate offset with the maximum score becomes the active prefetch offset $D$. If the highest score achieved is $\le \text{BADSCORE}$, prefetching is deemed unhelpful or noisy and is switched off until patterns improve.

### 1.3 Worked Example

Consider a core accessing lines sequentially at $t = 1, 2, 3, \dots$ where memory transit requires 5 cycles. Trigger $X$ prefetches line $X+1$, which arrives at $t = X + 5$ and enters the RR table.

| Candidate $d$ | Checked Line ($X - d$ at $t=20$) | In RR at $t=20$? | Reason | Score Action |
|:---:|:---:|:---:|:---|:---:|
| 3 | $20 - 3 = 17$ | No | Prefetch for 17 arrives at $t=22$ (too late) | 0 |
| 4 | $20 - 4 = 16$ | No | Prefetch for 16 arrives at $t=21$ (too late) | 0 |
| 5 | $20 - 5 = 15$ | **Yes** | Prefetch for 15 arrived at $t=20$ (just in time!) | **+1** |
| 8 | $20 - 8 = 12$ | **Yes** | Prefetch for 12 arrived at $t=17$ (timely) | **+1** |

Because candidate 5 is the smallest timely offset to reach the top score, $D=5$ wins. A naive prefetcher using $D=1$ is consistently late; BO dynamically learns to look ahead by 5 lines.

---

## 2. gem5 BOP Implementation Architecture vs. The Original Paper

gem5 provides the `BOPPrefetcher` class in `src/mem/cache/prefetch/Prefetcher.py` and `bop.{cc,hh}`.

### 2.1 Code Mapping

| Concept in Michaud (2015) | gem5 Implementation in `src/mem/cache/prefetch/bop.cc` |
|:---|:---|
| Prefetch Address Generation | `BOP::calculatePrefetch` |
| RR Table Insertion on Fill | `BOP::notifyFill`, `BOP::insertIntoRR` |
| Timeliness Verification | `BOP::testRR` |
| Offset Testing & Score Updates | `BOP::bestOffsetLearning` |
| Phase Reset | `BOP::resetScores` |

### 2.2 gem5 Defaults vs. Paper Specifications

gem5 defaults introduce key microarchitectural enhancements over the paper's original specification:

| Parameter | gem5 Default | Michaud Paper (2015) | Architectural Significance |
|:---|:---:|:---:|:---|
| `score_max` | 31 | 31 | Maximum threshold to conclude learning phase |
| `round_max` | 100 | 100 | Bound on candidate passes per phase |
| `bad_score` | **10** | **1** | gem5 requires 10 points to enable prefetching, aggressively filtering random noise |
| `rr_size` | **64** (per bank) | **256** | Banked structure vs single pool |
| `tag_bits` | 12 | 12 | Tag bits used to store RR line identities |
| `offset_list_size` | **46** | **52** | List size of tested candidates |
| `negative_offsets_enable` | **True** | **False** | Paper found no benefit from negative offsets; gem5 splits list 50/50 |
| `delay_queue_enable` | **True** (15 entries, 60 cycles) | **False** | Models delay before write into RR table to avoid premature hits |

---

## 3. Experimental Setup & Simulation Methodology

- **Simulator**: gem5 v25.1.0.1 (Commit: `f5c5a6e390f55dd5984977815bf9d0bd05da6945`)
- **Host System**: HP Pro Tower 400 G9 Desktop PC, 20-core CPU, 16 GB DDR4 RAM, Ubuntu 24.04 LTS (Kernel 7.0.0-31-generic x86_64)
- **Container Environment**: Docker container based on `ghcr.io/gem5/ubuntu-24.04_all-dependencies:latest`
- **CPU Model**: `TimingSimpleCPU` (Single-issue timing core; models memory stalls and latency faithfully)
- **Cache Configuration**:
  - Classic Cache Hierarchy (`--caches --l2cache`)
  - L1 Data Cache: 64 KB, 2-way associative, 64-byte line size
  - L1 Instruction Cache: 32 KB, 2-way associative
  - L2 Unified Cache: 2 MB, 8-way associative, 64-byte line size
- **Target Binary**: `bench/bench` compiled with `gcc -O2 -static`

---

## 4. Benchmark Workload Kernels

The benchmark kernel (`bench/bench.c`) allocates a contiguous 16 MB heap array (2,097,152 64-bit integers). Because 16 MB exceeds the 2 MB L2 cache capacity by 8×, every traversal forces genuine misses to main memory.

1. **Sequential (`seq 16 2`)**:
   Iterates through every element linearly across 2 passes. Expected: Predictable stride of 1 line; BO will choose a large offset to hide memory latency.
2. **Stride-3 (`stride3 16 6`)**:
   Steps by 24 words (192 bytes = exactly 3 cache lines) across 6 passes. Expected: Tagged prefetching will waste 2 out of 3 prefetched lines; BO should choose an offset that is an exact multiple of 3.
3. **Random (`random 16 16`)**:
   Generates pseudorandom 64-bit linear congruential addresses across 16 passes of $N/8$ access queries. Expected: No spatial or temporal locality; BO should detect low scores ($\le \text{bad\_score}$) and suppress prefetch requests.

---

## 5. Experimental Results & Analysis

### 5.1 Experiment 1: Smoke Test Verification

The smoke test (`seq_none`) completed successfully in 0.09698 seconds with 788,035 L2 misses and a 99.998% L2 miss rate, verifying that accesses correctly bypass L2 into simulated DRAM without prefetching.

### 5.2 Experiment 2: Main Comparison Across Prefetchers

The 12-run matrix evaluated four prefetcher configurations across the three workloads:

| Workload | Prefetcher | Sim Time (s) | **Speedup** | L2 Misses | L2 Miss Rate | Prefetches Issued | Useful Prefetches | **Accuracy** | **Coverage** |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **`seq`** | None | 0.096980 | 1.000× | 788,035 | 99.99% | — | — | — | — |
| | Tagged | 0.048442 | 2.002× | 34,618 | 4.39% | 1,539,132 | 753,417 | 48.95% | **98.35%** |
| | Stride | 0.046897 | **2.068×** | 18,823 | 2.39% | 3,024,275 | 769,212 | 25.43% | **98.29%** |
| | **BOP** | 0.055978 | **1.732×** | 154,486 | 19.60% | **640,155** | 633,549 | **98.97%** | 81.07% |
| **`stride3`** | None | 0.073913 | 1.000× | 788,057 | 99.99% | — | — | — | — |
| | Tagged | 0.059255 | 1.247× | 544,743 | 69.12% | 1,539,160 | 243,314 | 15.81% | 31.51% |
| | Stride | 0.025860 | **2.858×** | 57,370 | 7.28% | 2,860,443 | 730,687 | 25.54% | **96.08%** |
| | **BOP** | 0.039784 | **1.858×** | 286,522 | 36.36% | **546,362** | 501,535 | **91.80%** | 67.47% |
| **`random`** | None | 0.455417 | 1.000× | 3,933,670 | 88.57% | — | — | — | — |
| | Tagged | 0.439182 | 1.037× | 3,689,793 | 83.07% | **8,296,649** | 558,568 | 6.73% | 13.20% |
| | Stride | 0.437882 | 1.040× | 3,676,500 | 82.78% | 1,009,043 | 257,171 | 25.49% | 6.54% |
| | **BOP** | 0.441666 | 1.031× | 3,728,088 | 83.94% | **211,767** | 205,951 | **97.25%** | 5.24% |

![Speedup Comparison](figures/e2_speedup.png)
*Figure 1: Execution Speedup vs. Baseline across Prefetcher Architectures.*

![Miss Rate Comparison](figures/e2_miss_rate.png)
*Figure 2: L2 Cache Miss Rate comparison across workloads.*

![Accuracy and Coverage](figures/e2_accuracy_coverage.png)
*Figure 3: Prefetch Accuracy and Coverage comparison between Tagged, Stride, and BOP.*

#### Key Architectural Findings from E2:
1. **Unrivaled Prefetch Accuracy**: On `seq`, BOP achieves **98.97% accuracy**, issuing only 640K prefetches compared to Stride's 3.02M prefetches (25.4% accuracy). Stride achieves slightly higher raw speedup (2.07× vs 1.73×) solely by excessively spamming 4.7× more memory traffic. In bandwidth-constrained multi-core systems, Stride would severely degrade overall throughput.
2. **Dominance over Tagged on Non-Unit Strides**: On `stride3`, Tagged accuracy collapses to **15.81%** because line $X+1$ is never touched. BOP achieves **91.80% accuracy** and a 1.86× speedup, outperforming Tagged by 49% in speedup and over 5.8× in accuracy.
3. **Bandwidth Throttling under Random Access**: Tagged prefetcher blindly generated **8.3 million useless prefetches** on `random`. In stark contrast, BOP issued only **211,767 prefetches**—a 97.4% reduction in wasted memory bus requests—because its scoring engine detected low correlation.

---

### 5.3 Experiment 4: Internal Best-Offset Selection Tracking

To observe the internal mechanics of BO, we executed `seq`, `stride3`, and `random` with `--debug-flags=HWPrefetch`:

```text
=== HWPrefetch Trace Excerpt for stride3_BOP ===
4658969500: system.l2.prefetcher: Phase completed: selected best offset 15 with score 31
4712612500: system.l2.prefetcher: Phase completed: selected best offset 18 with score 31
4770215500: system.l2.prefetcher: Phase completed: selected best offset 24 with score 31
4835873500: system.l2.prefetcher: Phase completed: selected best offset 27 with score 31
4904881500: system.l2.prefetcher: Phase completed: selected best offset 30 with score 31
4980973500: system.l2.prefetcher: Phase completed: selected best offset 36 with score 31
5064161500: system.l2.prefetcher: Phase completed: selected best offset 45 with score 31
5211608500: system.l2.prefetcher: Phase completed: selected best offset 9 with score 31
5262496500: system.l2.prefetcher: Phase completed: selected best offset 12 with score 31
```

```text
=== HWPrefetch Trace Excerpt for random_BOP ===
5449776500: system.l2.prefetcher: Phase completed: prefetching disabled (best score 5 <= bad score 10)
6018633500: system.l2.prefetcher: Phase completed: prefetching disabled (best score 7 <= bad score 10)
6603541500: system.l2.prefetcher: Phase completed: prefetching disabled (best score 4 <= bad score 10)
7196668500: system.l2.prefetcher: Phase completed: prefetching disabled (best score 6 <= bad score 10)
7797321500: system.l2.prefetcher: Phase completed: prefetching disabled (best score 5 <= bad score 10)
```

| Workload | Active Phase Offsets Selected | Best Score | Outcome / Behavior |
|:---|:---:|:---:|:---|
| `seq` | $\{6, 8, 9, 10, 12, 15, 16, 18, 20\}$ | 31 | Selects large positive offsets to maintain timeliness ahead of processor demand |
| `stride3` | $\{6, 9, 12, 15, 18, 24, 27, 30, 36, 45\}$ | 31 | **100% of selected offsets are multiples of 3 ($3 \times k$)** |
| `random` | None (Disabled) | $4 \sim 7 \le 10$ | **Prefetching completely disabled**; eliminates bus pollution |

This provides direct, empirical verification of the paper's core premise: on `stride3`, the prefetcher naturally converges onto multiples of the program's stride distance.

---

### 5.4 Experiment 5: Parameter Sensitivity Analysis

Using `my_se.py`, we varied microarchitectural parameters across three studies:

#### 1. Recent Requests (RR) Table Capacity Sweep (`rr_size` $\in \{32, 64, 128, 256\}$)

| RR Size (Entries/Bank) | Sim Seconds | Speedup | L2 Miss Rate | Prefetches Issued | Accuracy | Coverage |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **32** | **0.051167** | **1.895×** | **10.40%** | **716,372** | 98.57% | **90.78%** |
| 64 (default) | 0.055978 | 1.732× | 19.60% | 640,155 | 98.97% | 81.07% |
| 128 | 0.059896 | 1.619× | 27.23% | 578,625 | 99.11% | 73.25% |
| 256 | 0.061339 | 1.581× | 29.96% | 556,230 | 99.23% | 70.42% |

![RR Table Sweep](figures/e5_rr_sweep.png)
*Figure 4: Impact of RR Table Size on Speedup and L2 Miss Rate for Sequential Access.*

*Analysis*: Smaller RR table size (32) purges older trigger lines faster, biasing the learning algorithm toward larger, more aggressive offsets. Under tight loop execution on `TimingSimpleCPU`, this increased lookahead improves coverage from 70.4% to 90.8%, reducing execution time by 16.5%.

#### 2. Turn-off Threshold Sweep (`bad_score` = 1 vs. 10 on `random`)

| Configuration | Sim Seconds | Speedup | Prefetches Issued | Prefetch Accuracy | Wasted Prefetches |
|:---|:---:|:---:|:---:|:---:|:---:|
| `bad_score = 1` (Paper) | 0.431094 | 1.056× | 2,626,158 | **14.80%** | **2,237,557** |
| `bad_score = 10` (gem5) | 0.441666 | 1.031× | **211,767** | **97.25%** | **5,816** |

![Bad Score Study](figures/e5_badscore_comparison.png)
*Figure 5: Comparison of Wasted Traffic and Accuracy under `bad_score` 1 vs 10.*

*Analysis*: The original paper used `bad_score = 1`. In practice, pseudo-random memory access can produce occasional false-positive RR collisions that score 2 or 3 points. With `bad_score = 1`, BO mistakenly stays active, emitting 2.62M requests with only 14.8% accuracy. gem5's default of `bad_score = 10` is vastly more robust, shutting off prefetching and reducing wasted requests by **99.7%**!

#### 3. Paper-like Configuration vs. gem5 Defaults

| Workload | Configuration | Sim Seconds | Speedup | L2 Miss Rate | Accuracy | Coverage |
|:---|:---|:---:|:---:|:---:|:---:|:---:|
| `seq` | Paper-like | 0.074490 | 1.302× | 55.81% | **99.14%** | 44.35% |
| `seq` | gem5 Default | **0.055978** | **1.732×** | **19.60%** | 98.97% | **81.07%** |
| `stride3` | Paper-like | 0.056724 | 1.303× | 68.83% | 88.14% | 32.53% |
| `stride3` | gem5 Default | **0.039784** | **1.858×** | **36.36%** | **91.80%** | **67.47%** |

![Paper vs gem5](figures/e5_paper_vs_gem5.png)
*Figure 6: Paper-like configuration vs gem5 Defaults.*

*Analysis*: The paper-like configuration lacks the delay queue (`delay_queue_enable = False`) and uses unbanked 256-entry tables. gem5's default delay queue (15 entries, 60 cycles) prevents premature trigger entries from polluting the RR table before the prefetch has traversed the memory interconnect. gem5 defaults yield a 33% higher speedup on `seq` and a 42% higher speedup on `stride3`.

---

## 6. Honest Limitations & Architectural Constraints

1. **Synthetic Workloads vs. SPEC CPU2006**: The synthetic micro-benchmarks deliberately test isolated access patterns (`seq`, `stride3`, `random`). Production benchmarks (e.g., SPEC CPU2006) feature irregular interleavings of pointer chasing, branch mispredictions, and variable strided loops.
2. **CPU Model Fidelity**: We used `TimingSimpleCPU` to accurately model memory latency without the exponential simulation runtime of out-of-order cores. However, an out-of-order core (`DerivO3CPU` or `X86O3CPU`) possesses an instruction window capable of hiding short latencies and overlapping multiple outstanding loads (MSHRs), which can compress the apparent benefit of prefetching.
3. **Course Benchmark (`namd`) Availability**: Per Section 4 of the implementation guide, benchmark `--bench=namd` requires pre-compiled SPEC binaries not packaged in standard open-source gem5 distributions; the synthetic workloads here serve as the primary reproducible evaluation.

---

## 7. Answers to Core Oral Examination Questions

| Question | Definite Answer |
|:---|:---|
| **What does a prefetcher do?** | Speculatively loads cache lines from memory into cache before the CPU demands them, hiding main memory access latency. |
| **What is an offset?** | The displacement $D$ (expressed in units of 64-byte cache lines) added to the current access address $X$ to compute the prefetch target address $X + D$. |
| **Why not always use $D=1$?** | Programs have different stride access patterns ($D \neq 1$), and next-line prefetches are frequently late because the core demands line $X+1$ before memory can return it. |
| **What does the RR table hold?** | The cache line tags that triggered recently completed prefetch fills, providing a ground truth record of timeliness. |
| **When does a candidate offset score?** | When the program accesses line $X$ and line $(X - d)$ is found in the RR table, confirming that a prefetch with offset $d$ would have arrived before line $X$ was requested. |
| **When does BO switch itself off?** | At the end of a learning phase (after 100 rounds or score reaches 31), if the top score is $\le \text{BADSCORE}$ (10 in gem5 defaults). |
| **Why does `stride3` prefer multiples of 3?** | Because the workload only accesses every 3rd line; any offset that is not a multiple of 3 lands on an untouched line, yielding zero score. |
| **Why `TimingSimpleCPU` and not atomic CPU?** | The atomic CPU completes all memory accesses in zero time (instantaneous transaction), making timeliness and prefetch arrival latency invisible. |
| **How does gem5's BOP differ from the paper?** | gem5 sets `bad_score = 10` (vs 1), uses a 64-entry banked RR table (vs 256), includes a 15-entry/60-cycle delay queue, supports negative offsets, and uses 46 offsets (vs 52). |
| **What is BO's known weakness?** | BO strictly optimizes for *timely* prefetches. In bandwidth-saturated or bursty loops (e.g. 462.libquantum), late prefetches can still be partially useful, but BO may discard them. |

---

## 8. Team Contribution Statement

- **Aditeya Goyal** (Lead & Integration): Coordinated overall architecture, ran baseline and comparative simulations, analyzed empirical statistics, authored the evaluation report, and conducted git repository management.
- **Member A (Setup & Infrastructure)**: Managed Docker containerization, gem5 compilation toolchain, system dependencies, and verification runs (E1 and E2).
- **Member B (Workloads & Scripts)**: Implemented `bench.c`, created statistical parser `parse_stats.py`, automated batch runs (`run_all.sh`), and generated publication figures.
- **Member C (Deep Architecture & Analysis)**: Audited gem5 `bop.cc` against the original Michaud paper, implemented `my_se.py` for parameter sweeps, tracked offset selection debug logs, and drafted the technical comparative breakdown.
