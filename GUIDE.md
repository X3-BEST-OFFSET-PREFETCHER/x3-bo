# Group 24 guide: Best-Offset prefetching in gem5

**Course:** CS2201, Computer Organization and Architecture
**Members:** Aditya Kumar (250101004), Aditya Mishra (250101005), Aditeya Goyal (250101003)
**Paper:** Pierre Michaud, *Best-Offset Hardware Prefetching*, HPCA 2016, DOI 10.1109/HPCA.2016.7446087.

This is a team study guide and viva reference, not an additional implementation requirement. The assignment report remains short. Read sections 1–10 first; use section 11 beside the code and practice the questions together.

## Contents

1. What was asked and what we built
2. The computer we simulate
3. Paper concepts and difficult logic
4. How the files depend on each other
5. Workload arithmetic and independent checksums
6. Results: every value and calculation
7. Conclusions and limits
8. Problems encountered and solutions
9. Design choices and alternatives
10. Equal preparation and demo responsibilities
11. Complete line-by-line source walkthroughs
12. Viva questions and follow-up challenges
13. Runbook and troubleshooting
14. Authorship and AI assistance
15. References and final checks

## 1. What was asked and what we built

The supplied announcement requires a demonstration to the assigned TA/instructor and a short coding report describing completed work, simulator changes and code modifications. Our coding filename is **CS2201_C_GN24_X3**. No paper-specific implementation guide was supplied. The announcement does not require a new C++ prefetcher, SPEC, custom simulator changes or a specific experiment count.

Our question is: **Does adding gem5's built-in Best-Offset prefetcher at L2 reduce simulated execution time for three memory-access patterns?**

We supply the program, configure the simulated computer, run each pattern without/with BOP, and interpret the measured output. The BO prediction algorithm belongs to upstream gem5; we do not claim to have invented or implemented it independently.

The code and six simulations are verified. The TA demonstration and official report-form upload remain separate group actions. The supplied deadline is 8 November 2026, 11:59 PM, Asia/Kolkata. Repository contents do not establish submission.

The reading assignment separately requires both selected papers, slides, equal participation, a 20–30 minute video, at least 720p, MP4/AVI/MOV, and a working Public/Unlisted YouTube link on the representative's account submitted through the form. Filename: CS2201_R_GN24_<PaperID1>_<PaperID2>. Only the X3 paper was supplied here; this guide does not invent a second paper.

### A 30-second explanation

“We used gem5 to model a timing CPU with L1 caches, L2 and RAM. We ran sequential, stride-three and pseudorandom accesses without and with its built-in Best-Offset prefetcher. We measured the kernel after initialization. BOP improved the regular patterns, while pseudorandom time was essentially unchanged. Our code configures and automates the experiment; the prediction algorithm is existing gem5 code.”

## 2. The computer we simulate

gem5 executes a compiled workload while modeling CPU/cache/memory behavior. It does not switch the real lab PC's cache hardware on/off. Linux is the host; the modeled machine is the target.

We use syscall-emulation (SE): supported workload system calls are handled by gem5; no guest Linux kernel is booted. “Classic caches” names the chosen gem5 framework, not obsolete hardware.

~~~mermaid
flowchart LR
    CPU["TimingSimpleCPU — 2 GHz"] --> I["L1I — 32 KiB"]
    CPU --> D["L1D — 64 KiB"]
    I --> B["L2 crossbar"]
    D --> B
    B --> L2["Unified L2 — 2 MiB"]
    L2 --> M["Memory crossbar"]
    M --> RAM["DDR3 controller — 512 MiB range"]
    PF["BOP in BOP runs only"] -.-> L2
~~~

| Concept | Meaning here |
| --- | --- |
| Cache line | 64 bytes; eight uint64_t words fit in one line. |
| Temporal/spatial locality | Reusing data / accessing nearby data. |
| Demand request | Traffic from work needing data, rather than speculative prefetching. L2 sees requests that get past L1. |
| Hit/miss | The requested usable block is present/absent at the particular level. |
| Associativity | Candidate lines per set: two ways at L1, eight at L2. |
| TimingSimpleCPU | A simple CPU timing model that experiences modeled memory delays; not a modern out-of-order processor. |
| Crossbar | Routes requests/responses; it is not another cache. |
| MSHR | Tracks an outstanding missing block. Multiple accesses may target one missing block. |
| Prefetch degree | Predicted blocks per eligible trigger; BOP defaults to one. |
| Offset | Distance in cache lines, not bytes or C array elements. |
| Timeliness | Whether a block arrives early enough to hide demand latency. |
| Cache pollution | Prefetched data displaces useful data. Not directly measured here. |

At 2 GHz one CPU cycle is 0.5 ns. The recorded tick frequency is 10^12 ticks/s: one tick is 1 ps, so a clock period is 500 ticks. A tick is not an instruction.

L2 has 2,097,152/64 = 32,768 lines and 32,768/8 = 4,096 sets. L1D has 1,024 lines/512 sets; L1I has 512 lines/256 sets. Configuration sizes are inputs; misses, times and accuracy are measured outputs.

## 3. Paper concepts and difficult logic

### 3.1 Offset prediction versus stride detection

An offset prefetcher predicts line X+D when line X triggers it. Fixed next-line uses D=1. BO learns D by scoring candidates; it need not identify every instruction's stride or every separate stream.

D=3 with 64-byte lines means 192 bytes ahead. Larger multiples of three can also suit a stride-three stream and provide lookahead. **We did not trace selected offsets; do not say our run chose exactly +3.**

Paper section 3.2 uses a 96-byte stride and a repeating line-delta pattern. Our benchmark uses 192 bytes, exactly three lines. These are different examples.

### 3.2 Accuracy versus timeliness

Suppose demands arrive one line every 5 cycles and memory needs 100 cycles. Next-line can predict the correct block but be too late. Roughly 20 lines of lookahead would be needed to cover that latency under the simplified steady-stream assumption. An offset of 5 is further ahead but still insufficient.

A very large distance is not automatically better: finite cache capacity, page boundaries, pattern changes and outstanding-request limits matter. See section 3.1 and the paper's conclusion for the distinction between a useful heuristic and a guaranteed optimum.

### 3.3 What the RR test really establishes

The paper's Recent Requests table records base/trigger addresses associated with completed prefetches. If trigger A fetched A+D and the fill address is Y, the base is reconstructed as Y-D, subject to page restrictions.

At demand X, candidate d checks for X-d in RR. A match means a real request from X-d using current D completed. BO infers that using candidate d from that trigger could have fetched X in time, assuming comparable service latency. It does not execute every candidate prefetch and measure it directly.

Example: current D=4; trigger 100 fetched line 104. Its completion records base 100. Demand 108 tests d=8, finds 108-8=100, and awards a score. The previously completed request was for 104, not a real d=8 request for 108.

**Reference:** section 4.1 and Figure 1, printed page 3 / supplied PDF page 4 (the PDF has a cover).

### 3.4 Candidate list, rounds and phases

The paper tests 52 positive offsets from 1 to 256 with prime factors only 2, 3 and 5. For example 24 qualifies; 7 does not. Sampling gives small offsets more representation while retaining some large distances without 256 scores.

Each eligible access tests one candidate. A round visits each candidate once. A phase contains rounds with initially zero scores. In the paper, the phase ends at a round boundary when a score reaches SCOREMAX=31 or ROUNDMAX=100 rounds is reached, then selects the best-scoring candidate. “100 rounds” does not mean 100 accesses. Consult gem5's implementation for its exact event/update details.

**Reference:** sections 4.1–4.2.

### 3.5 Throttling does not stop learning

If the paper's best score is <= BADSCORE, request generation is disabled but learning continues. When disabled, fetched demand-line information can seed the RR mechanism. The learner can recover when behavior changes.

The paper uses BADSCORE=1 and explicitly questions whether that empirically good threshold generalizes. gem5's default is 10. Few issued requests are consistent with throttling but do not constitute a full trace of enable/disable events.

**Reference:** section 4.3 and section 7 (conclusion).

### 3.6 Why page boundaries and simulator differences matter

A 4 KiB page has 64 cache lines. The paper avoids crossing pages; page size therefore limits useful within-page offsets. Parameters and address handling are not independent of the memory hierarchy.

| Item | Paper | Our experiment |
| --- | --- | --- |
| Simulator | In-house Pin-based trace-driven simulator | gem5 25.1.0.1 |
| RR | One hashed direct-mapped 256-entry table | Two banks, 64 entries per bank |
| Candidates | 52 positive offsets | 46 signed entries |
| SCOREMAX / ROUNDMAX | 31 / 100 | 31 / 100 |
| BADSCORE | 1 | 10 |
| Delay queue | Not gem5's delayed two-bank path | Enabled; 15 entries, 60 cycles |
| Baseline | Next-line prefetching; also Sandbox comparisons | No L2 prefetcher |
| Workloads/model | SPEC CPU2006, superscalar CPU, L3, multiple active-core/page configurations | Three synthetic kernels, one TimingSimpleCPU, no L3 |

Our speedups cannot be equated to the paper's graphs: denominators and modeled workloads/machines differ. Merely changing parameters would not reproduce the paper. The actual gem5 prediction code is external C++ under src/mem/cache/prefetch/; our BOPPrefetcher() instantiates it.

## 4. How the files depend on each other

~~~mermaid
sequenceDiagram
    participant R as Host: run.py
    participant G as gem5 + config.py
    participant B as Simulated bench
    R->>R: Compile bench.c with libm5
    R->>G: Start simulation with pattern and BOP option
    G->>G: Build CPU/cache/memory objects
    G->>B: Execute initialization
    B->>G: workbegin
    G->>G: Reset counters
    G->>B: Execute kernel
    B->>G: workend
    G->>G: Save roi_stats.txt
    G->>B: Resume checksum print and normal exit
    G-->>R: Completion, log and statistics
    R->>R: Validate six runs and write summary.csv
~~~

Keep three execution environments distinct:
- Host Python runs run.py. It can summarize saved results without gem5 installed.
- gem5's embedded Python runs config.py; ordinary python3 config.py usually cannot import m5.
- The compiled X86 workload runs in the simulated CPU. The marker-enabled executable is not for direct host execution.

| Dependency | Purpose |
| --- | --- |
| bench.c -> m5ops.h and libm5.a | Declare/link start/end pseudo-instructions. |
| run.py -> GCC/static libc | Build a Linux ELF without guest dynamic-loader setup. |
| run.py -> gem5.opt | Start and check each simulation. |
| config.py -> matching gem5 object APIs | Supply CPU/cache/port classes. These are not a generic pip package. |
| config.py -> benchmark markers | Establish the precise kernel interval. |
| run.py -> logs and ROI dump | Check completion/duration/config and extract values. |
| report -> verified table/raw evidence | Keep explanations grounded in measured data. |

Project source and documentation were developed with AI assistance. gem5 and BO are upstream software. GCC generates bench. gem5 generates statistics/configuration records. Our configuration preserves roi_stats.txt; our runner captures run.log and writes summary.csv, commands.txt and environment.txt. The report is written from results; gem5 does not write it.

We retain 21 result files: summary, commands, environment, and config.ini/run.log/roi_stats.txt for each run. Extra dumps, JSON copies, binaries and transfer archives are not needed in the active submission.

## 5. Workload arithmetic and independent checksums

16 MiB = 16,777,216 bytes. Dividing by 8 gives n=2,097,152 words, about 262,144 lines. It is eight times L2 capacity. That does not mean every CPU load misses: adjacent words share a line and repeated/random references can hit.

### Sequential

Two passes give 4,194,304 C array reads. Initialization sets a[i]=i:
~~~
checksum = 2 * n*(n-1)/2 = 4,398,044,413,952
~~~
Array-only line visits are about 524,288. Actual baseline L2 demand accesses are 524,300. Instruction/stack/mode-handling traffic and allocation alignment can contribute; we did not trace every extra request to a specific instruction.

### Stride-three

24 words = 192 bytes = 3 lines. ceil(n/24)=87,382 reads per pass; six passes give 524,292 reads. Distinct touched-line storage is about 87,382*64 bytes = 5.33 MiB, still exceeding L2:
~~~
m = 87,382
one-pass sum = 24*m*(m-1)/2
checksum = 6*one-pass sum = 549,757,911,024
~~~
More passes make array line visits roughly comparable to sequential, but instruction counts are different. Compare each workload to its own baseline.

### Pseudorandom

n/8=262,144 accesses per pass; sixteen passes give 4,194,304 accesses:
~~~
x = (x*6364136223846793005 + 1442695040888963407) mod 2^64
index = (x >> 20) mod n
sum += index                  # because a[index] = index
~~~
The expected checksum is **4,395,934,023,380**. C unsigned arithmetic wraps at 64 bits; Python needs a mask. Fixed seed 12345 ensures identical reference sequences in each pair. This is not cryptographic randomness or proof of zero locality.

Generator/modulo/loop instructions are part of measured work; kernel time is not just DRAM latency. A checksum makes reads observable to the optimizer and checks computational agreement; it does not prove every address or every simulator component correct.

Native test builds disable gem5 markers. Simulation builds define GEM5_ROI and link libm5. Never execute the latter directly on the host.

## 6. Results: every value and calculation

Source: [summary.csv](results/verified-lab/summary.csv), with raw evidence in each adjacent run folder.

| Pattern | PF | Kernel seconds | Speedup | Demand misses | Miss rate | Issued | Useful | Accuracy |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| seq | None | 0.062031 | 1.000 | 524,300 | 100.00% | NA | NA | NA |
| seq | BOP | 0.037848 | 1.639 | 105,815 | 20.1821% | 420,078 | 418,485 | 99.6208% |
| stride3 | None | 0.039131 | 1.000 | 524,328 | 100.00% | NA | NA | NA |
| stride3 | BOP | 0.020356 | 1.922 | 229,313 | 43.7346% | 337,836 | 295,015 | 87.3249% |
| random | None | 0.403278 | 1.000 | 3,669,950 | 87.8437% | NA | NA | NA |
| random | BOP | 0.403266 | 1.000 | 3,669,975 | 87.8443% | 3,956 | 472 | 11.9312% |

| Field | Raw source/calculation | Do not confuse it with |
| --- | --- | --- |
| seconds | simSeconds in ROI dump | Host wall-clock runtime. |
| speedup | Same-workload baseline seconds / current seconds | Percentage time reduction. |
| l2_misses | system.l2.demandMisses::total | All CPU load misses or all DRAM accesses. |
| l2_miss_rate | demandMisses/demandAccesses at L2 | Fraction of C reads that miss. |
| issued | system.l2.prefetcher.pfIssued | Bytes transferred by DRAM. |
| useful | system.l2.prefetcher.pfUseful | A direct per-request timeliness trace. |
| accuracy | pfUseful/pfIssued when defined | Coverage or execution speed. |
| NA | No applicable/defined metric | Measured zero accuracy. |

### Exact durations

simFreq=10^12 ticks/s. All durations agree between logs and saved simTicks:

| Run | Begin tick | End tick | Duration |
| --- | ---: | ---: | ---: |
| seq_none | 31,527,245,500 | 93,557,801,000 | 62,030,555,500 |
| seq_bop | 18,742,684,500 | 56,590,430,500 | 37,847,746,000 |
| stride3_none | 31,527,245,500 | 70,658,464,000 | 39,131,218,500 |
| stride3_bop | 18,739,878,500 | 39,096,344,500 | 20,356,466,000 |
| random_none | 31,527,245,500 | 434,804,764,000 | 403,277,518,500 |
| random_bop | 18,739,878,500 | 422,006,310,000 | 403,266,431,500 |

Example: seq_bop duration/10^12 = 0.037847746 s, displayed as 0.037848. The runner uses displayed simSeconds; exact-tick ratios can differ in later decimal places. Begin ticks differ because initialization also ran under the respective prefetcher. Subtract each run's own begin tick; never compare absolute end ticks.

### Speedup and time reduction

~~~
seq speedup = 0.062031 / 0.037848 = about 1.639x
seq time reduction = (1 - 0.037848/0.062031)*100 = about 39.0%

stride3 speedup = 0.039131 / 0.020356 = about 1.922x
stride3 time reduction = about 48.0%
~~~

1.639x speedup is not 63.9% less time. Reciprocal-time throughput for fixed work rises about 63.9%; time falls about 39.0%.

### Miss rates and accuracy

~~~
seq_bop miss rate     = 105815 / 524300   = 0.201821...
stride3_bop miss rate = 229313 / 524328   = 0.437346...
random_bop miss rate  = 3669975 / 4177818 = 0.878443...

seq accuracy     = 418485 / 420078 = 0.996208...
stride3 accuracy = 295015 / 337836 = 0.873249...
random accuracy  = 472 / 3956     = 0.119312...
~~~

Many sequential reads hit L1, so 524,300 L2 demands is not 4,194,304 source reads. Random baseline and BOP each record 4,177,818 L2 demand accesses.

For these regular runs, baseline misses minus BOP misses equals useful prefetches. This observed equality is not a universal definition of coverage. Sequential misses decrease about 79.82%, but time falls about 39% because instructions, remaining misses/hits and other work still cost time.

Random BOP has 25 more demand misses, yet about 11 microseconds less simulated time. This tiny difference rounds to 1.000x: call performance essentially unchanged, not a meaningful win or proof of zero overhead.

## 7. Conclusions and limits

Measured:
- Regular kernels have lower times/misses with BOP in this setup.
- Pseudorandom time is essentially unchanged; few BOP requests were issued.
- Checksums, configurations, durations and raw metrics were verified.
- Paired simInsts agree: seq 16,777,290; stride3 2,097,510; random 41,943,861. This supports comparable executed work.

Interpretation:
- Regular patterns provide useful structure for offsets.
- Low random activity is consistent with throttling; phase scores were not traced.
- Initialization's direct time/counters are excluded, but trained caches/RR state and prefetched lines persist.

Not proven:
- Exact chosen offsets; perfect timeliness; no pollution; reduced DRAM traffic proportional to issued-count reductions.
- Multicore/energy/SPEC benefits, or superiority to other prefetchers.
- A cold-start experiment or reproduction of the paper.
- TA-demo completion, form submission or marks.

Linux runs precede the readability-only edits. Afterwards the hardware/measurement Python syntax was equivalent, native optimized benchmark assembly was identical, tests passed and the saved summary was unchanged. We do not claim a fresh simulator run after formatting.

## 8. Problems encountered and solutions

This describes observed project history, not invented individual experiences.

| Problem | Why it mattered | Resolution |
| --- | --- | --- |
| Too many scripts/comparators/sweeps | Difficult to explain a small assignment | Three code files and six experiments. |
| Initialization included in measurements | Whole-program statistics mixed sequential writes with the selected pattern | Mark kernel, reset/save counters, explicitly retain warm state. |
| Selected debug excerpts overinterpreted | “Always multiples of three” and “completely disabled” did not describe full traces | Remove unsupported universal claims; no custom debug instrumentation now required. |
| Copied deprecated configuration assumed a relative gem5 path | Fresh-checkout import/configuration failure | Standalone config.py. |
| Raw outputs absent | Summary claims were difficult to audit | Keep compact evidence for six verified runs. |
| Windows could not execute Linux gem5 | Native tests could not establish API/runtime correctness | Transfer to SSH-accessible lab PC; review actual returned output. |
| Wrong m5 include path | Real compilation failed | Prefer gem5/include; keep older-layout fallback. |
| Pinned gem5 rejected --version | Runner stopped before simulating | Use --build-info first. |
| Partial results looked finished | Stats/log existence does not prove completion | Check subprocess exit, markers, normal workload exit, config, duration and checksum. |
| Failed parsing could overwrite a table | Shell redirection truncates before validation | Validate first; atomically replace temporary CSV afterwards. |
| Traffic/offset claims exceeded evidence | Aggregate metrics do not establish all internal causes | Limit conclusions to measured facts. |
| Backup/duplicate output clutter | Unclear submission scope | Retain only source, report, tests and essential verified evidence. |

Lab environment: gem5 25.1.0.1, GCC 13.3.0, Python 3.12.3, SCons 4.11.1. See environment.txt for saved build/compiler details.

Missing pydot/optional libraries affected optional output, not these numeric experiments. The DDR3 model's nominal capacity exceeds the assigned range; the benchmark remains within assigned memory, but this is not a complete physical 512 MiB DIMM model. Ignored SE startup syscalls are acceptable for this benchmark, not proof arbitrary OS-dependent programs would run correctly.

## 9. Design choices and alternatives

These explain the current design, not an undocumented individual's thought process.

| Choice | Why suitable | Alternative / tradeoff |
| --- | --- | --- |
| Existing BOP | Course-level integration/evaluation | New C++ algorithm adds validation beyond this scope. |
| Simple loops | Explainable patterns and independent sums | SPEC needs inputs/binaries/setup and complicates interpretation. |
| 16 MiB | Both regular touched footprints exceed 2 MiB L2 | Cache-fitting arrays test a different problem. |
| TimingSimpleCPU | Models timing stalls with manageable setup | O3 adds overlap/speculation and more complexity; Atomic is a different timing abstraction. |
| Two levels / no L1 prefetcher | Keeps L2 comparison focused | L3/L1 prefetching changes which traffic reaches BOP. |
| Defaults / six runs | Small reproducible assignment | Sweeps/multiple seeds improve breadth but are not required here. |
| Static binary | Avoid guest dynamic linking setup | Dynamic execution needs compatible guest paths/libraries. |
| Fixed seed | Same sequence across each pair | Multiple seeds test sensitivity; nondeterministic seeding hurts reproducibility. |
| Warm state, kernel counters | Removes initialization's direct cost simply | Cold-reset/checkpoint designs need careful handling of RR, cache and in-flight state. |
| Subprocess argument lists | Avoid shell interpolation/quoting bugs | Shell strings are easier to quote incorrectly. |
| One CSV | Easy report table and manual inspection | Automated charts are optional. |

Repetition of one deterministic simulator input is not the same as workload diversity. There is no claim of broad statistical generalization.

## 10. Equal preparation and demo responsibilities

### Confirmed versus assigned

All three identities are confirmed. Individual historical code authorship is not established. The following division is a **proposed responsibility plan to complete now**, not a claim about who previously wrote or debugged components. After actually doing these tasks, members can truthfully report them as contributions.

| Member | Preparation and verification assignment | Deliverable and demo role |
| --- | --- | --- |
| Aditya Kumar (250101004) | Understand every bench.c line; paper's pattern examples; array/cache arithmetic; independently reproduce three checksums | Explain the aim, all loops, read counts, arguments and why each pattern was chosen. |
| Aditya Mishra (250101005) | Understand every config.py line; timing/RR concepts; ports; three simulate stops; inspect actual configuration | Draw the machine; explain retained warm state, marker handling and exactly what is timed. |
| Aditeya Goyal (250101003) | Understand every run.py line; compile/validation flow; recalculate table; paper's throttling and limitations | Demonstrate run/summary commands; explain every result column, setup fixes and conclusion limits. |

Use equal preparation time and approximately one third of speaking time each. For a 9-minute coding demo, 3 minutes each is one option; follow the TA's actual allotted time. The 20–30 minute rule applies to the separate reading video, not necessarily the coding demo.

Cross-review: Kumar questions Mishra about measurement, Mishra questions Goyal about denominators, Goyal questions Kumar about checksums. Each person must explain the entire project in 30 seconds and answer outside their primary file.

Do not invent that a named person authored all lines, operated the lab PC, or solved a particular historical bug. Explain project-specific work and actual preparation honestly.

## 11. Complete line-by-line source walkthroughs

Every nonblank source line is included below with its actual line number, including comments and closing delimiters. Blank lines execute nothing and separate sections. Python indentation groups statements; C braces group statements.

Common syntax: assignment sets a value; equality compares; C ! negates; &&/|| short-circuit; strcmp returns zero for equal strings. Python Path / name joins paths; **row merges dictionary entries. Read each whole function before reading its individual lines.


### bench.c — every nonblank line

See [bench.c](bench.c) for indentation and the full source. Line numbers below match this source snapshot.

| Line | Source | Explanation |
| ---: | --- | --- |
| 1 | `/*` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 2 | `* Memory-access patterns for the cache experiment.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 3 | `* GEM5_ROI enables the markers used to time just the main loop in gem5.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 4 | `*/` | End the C comment; this line does not execute. |
| 5 | `#include <errno.h>` | Supplies errno so numeric-conversion range errors can be detected. |
| 6 | `#include <inttypes.h>` | Supplies PRIu64 for portable uint64_t printing. |
| 7 | `#include <stdint.h>` | Supplies fixed-width uint64_t, UINT64_C and SIZE_MAX. |
| 8 | `#include <stdio.h>` | Declares printf, fprintf, perror and stderr. |
| 9 | `#include <stdlib.h>` | Declares allocation, freeing and strtoull. |
| 10 | `#include <string.h>` | Declares strcmp for mode selection. |
| 12 | `#ifdef GEM5_ROI` | Compile marker calls only when GCC defines GEM5_ROI for simulator execution. |
| 13 | `#include <gem5/m5ops.h>` | Declares m5_work_begin and m5_work_end, linked from libm5. |
| 14 | `#define ROI_BEGIN() m5_work_begin(0, 0)` | Start work item 0 on thread ID 0; gem5 recognizes this pseudo-instruction. |
| 15 | `#define ROI_END() m5_work_end(0, 0)` | End the same work item so the simulator can stop and save counters. |
| 16 | `#else` | Select native-build behavior when GEM5_ROI is absent. |
| 17 | `/* Native builds are useful for checking the computed sums. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 18 | `#define ROI_BEGIN() ((void)0)` | Native test builds make the start marker a no-op. |
| 19 | `#define ROI_END() ((void)0)` | Native test builds make the end marker a no-op. |
| 20 | `#endif` | End conditional compilation; exactly one pair of marker definitions is used. |
| 23 | `/* Reject empty strings, negative numbers and partially parsed arguments. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 24 | `static int positive(const char *text, uint64_t *value) {` | File-local helper: parse text and store a positive integer through the pointer. |
| 25 | `char *end;` | Receives the position where numeric parsing stops. |
| 27 | `if (!text[0] \|\| text[0] == '-') {` | Reject empty input and a leading minus character before unsigned conversion. |
| 28 | `return 0;` | Report normal program completion. |
| 29 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 31 | `errno = 0;` | Clear an earlier error so strtoull's result can be checked reliably. |
| 32 | `*value = strtoull(text, &end, 10);` | Parse base-10 unsigned input and write it to the caller's variable. |
| 34 | `return !errno && !*end && *value > 0;` | Succeed only with no conversion error, no trailing characters and a nonzero value. |
| 35 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 38 | `int main(int argc, char **argv) {` | Program entry point; argc counts arguments and argv stores their strings. |
| 39 | `const char *mode = argc > 1 ? argv[1] : "seq";` | Use the supplied pattern, or sequential if no pattern is given. |
| 40 | `uint64_t mb = 16;` | Default allocation is 16 MiB; the variable name is abbreviated. |
| 41 | `uint64_t passes = 2;` | Default to two passes, unless a third user argument changes it. |
| 43 | `/* Check the mode, optional size/pass arguments and allocation size. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 44 | `if (argc > 4 \|\|` | Begin rejection if too many command-line arguments were supplied. |
| 45 | `(strcmp(mode, "seq") &&` | First part of rejecting a mode: it must differ from seq... |
| 46 | `strcmp(mode, "stride3") &&` | ...and differ from stride3... |
| 47 | `strcmp(mode, "random")) \|\|` | ...and differ from random to be an unknown mode. |
| 48 | `(argc > 2 && !positive(argv[2], &mb)) \|\|` | If size was supplied, parse it; reject an invalid value. Short-circuiting protects argv access. |
| 49 | `(argc > 3 && !positive(argv[3], &passes)) \|\|` | Likewise parse/reject the optional pass count only when present. |
| 50 | `mb > SIZE_MAX / 1048576) {` | Reject MiB values whose byte-size multiplication could overflow size_t. |
| 52 | `fprintf(` | Begin a usage message for invalid arguments. |
| 53 | `stderr,` | Send that message to standard error, separate from normal checksum output. |
| 54 | `"Usage: bench [seq\|stride3\|random] [positive MiB] [positive passes]\n"` | Describe accepted arguments; brackets indicate optional arguments, not literal input characters. |
| 55 | `);` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 56 | `return 2;` | Exit with a nonzero argument-error status before running a workload. |
| 57 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 59 | `size_t n = (size_t)mb * 1048576 / sizeof(uint64_t);` | Convert MiB to bytes and divide by eight to get the number of array elements. |
| 60 | `uint64_t *a = malloc(n * sizeof(*a));` | Allocate enough heap memory for n 64-bit values; a points to its first element. |
| 62 | `if (!a) {` | Detect failed allocation before dereferencing the pointer. |
| 63 | `perror("malloc");` | Print an allocation error with its system-provided explanation. |
| 64 | `return 1;` | Exit unsuccessfully on allocation failure. |
| 65 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 67 | `/* Initialize before timing. The cache and prefetcher keep this state. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 68 | `for (size_t i = 0; i < n; ++i) {` | Visit all indices from zero to n-1; this form occurs in initialization and sequential reads. |
| 69 | `a[i] = i;` | Initialize every element to its index, permitting independent checksum calculation. |
| 70 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 72 | `uint64_t sum = 0;` | Accumulate read values into an observable 64-bit checksum. |
| 73 | `uint64_t x = 12345;` | Fixed initial state for the pseudorandom address generator. |
| 75 | `ROI_BEGIN();` | Signal gem5 to end initialization and reset measured counters. |
| 77 | `for (uint64_t p = 0; p < passes; ++p) {` | Repeat the selected kernel the requested number of times. |
| 78 | `if (!strcmp(mode, "seq")) {` | Execute this branch when strcmp reports the mode equals seq. |
| 79 | `/* Read every word, in order. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 80 | `for (size_t i = 0; i < n; ++i) {` | Visit all indices from zero to n-1; this form occurs in initialization and sequential reads. |
| 81 | `sum += a[i];` | Read the selected array element and add its value to the checksum. |
| 82 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 84 | `} else if (!strcmp(mode, "stride3")) {` | Close the sequential branch and select the strided branch when its mode matches. |
| 85 | `/* 24 eight-byte words = 192 bytes = three cache lines. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 86 | `for (size_t i = 0; i < n; i += 24) {` | Read indices 0,24,48,...: exactly 192 bytes between elements. |
| 87 | `sum += a[i];` | Read the selected array element and add its value to the checksum. |
| 88 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 90 | `} else {` | Otherwise run pseudorandom; prior validation ensures only the random mode remains. |
| 91 | `/* Fixed seed and constants make both runs access the same words. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 92 | `for (size_t k = 0; k < n / 8; ++k) {` | Perform one pseudorandom access per eight array words per pass. |
| 93 | `x = x * UINT64_C(6364136223846793005)` | Multiply the 64-bit generator state by its fixed multiplier; unsigned arithmetic wraps. |
| 94 | `+ UINT64_C(1442695040888963407);` | Add the fixed increment to complete the deterministic generator update. |
| 96 | `sum += a[(x >> 20) % n];` | Discard 20 low bits, map into valid indices with modulo, read that word and accumulate it. |
| 97 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 98 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 99 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 101 | `ROI_END();` | Stop the measured kernel interval before printing and freeing. |
| 103 | `/* Printing the sum also keeps the compiler from discarding the reads. */` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 104 | `printf("checksum=%" PRIu64 "\n", sum);` | Print the portable decimal checksum in the exact format the runner validates. |
| 106 | `free(a);` | Release the allocated array after the measured kernel. |
| 107 | `return 0;` | Report normal program completion. |
| 108 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |

### config.py — every nonblank line

See [config.py](config.py) for indentation and the full source. Line numbers below match this source snapshot.

| Line | Source | Explanation |
| ---: | --- | --- |
| 1 | `"""Set up the simulated computer and measure the benchmark's main loop."""` | Documentation string describing the purpose of this module/function. |
| 3 | `import argparse` | Use standard-library command-line parsing for the options supplied by run.py. |
| 4 | `from pathlib import Path` | Use filesystem paths for preserving the measured statistics dump. |
| 6 | `import m5` | Access gem5's embedded simulation control and statistics API. |
| 7 | `from m5.objects import (` | Begin importing the SimObject classes supplied by gem5. |
| 8 | `System,` | Import the container for CPU, memory mode, clock and address ranges. |
| 9 | `Root,` | Import the top-level simulator object. |
| 10 | `SrcClockDomain,` | Import an explicit clock source shared by these objects. |
| 11 | `VoltageDomain,` | Import the voltage-domain object required by the clock setup. |
| 12 | `AddrRange,` | Import representation of a modeled physical address interval. |
| 13 | `TimingSimpleCPU,` | Import the chosen simple CPU with timing memory transactions. |
| 14 | `Cache,` | Import the classic-cache SimObject used for L1I, L1D and L2. |
| 15 | `L2XBar,` | Import a crossbar suitable for connecting L1 traffic to L2. |
| 16 | `SystemXBar,` | Import the system/memory crossbar. |
| 17 | `MemCtrl,` | Import the memory controller that schedules requests to DRAM. |
| 18 | `DDR3_1600_8x8,` | Import the predefined DDR3 device/organization timing model. |
| 19 | `Process,` | Import an SE process description for the benchmark executable and arguments. |
| 20 | `SEWorkload,` | Import workload support that recognizes a compatible executable. |
| 21 | `BOPPrefetcher,` | Import the upstream prefetcher; importing does not yet attach it to a cache. |
| 22 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 25 | `parser = argparse.ArgumentParser()` | Create a command-line parser for this gem5 configuration. |
| 26 | `parser.add_argument("--cmd", required=True)` | Require the path to the compiled benchmark. |
| 27 | `parser.add_argument("--options", required=True)` | Require the string containing pattern, MiB and passes. |
| 28 | `parser.add_argument(` | Begin a multiline argument declaration. |
| 29 | `"--l2-hwp-type",` | Name the option used by run.py to choose baseline or BOP. |
| 30 | `choices=["none", "bop"],` | Reject prefetcher choices outside this experiment. |
| 31 | `default="none",` | Default to no L2 prefetcher if the option is omitted. |
| 32 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 33 | `args = parser.parse_args()` | Parse arguments after gem5 has processed its own simulator options. |
| 36 | `# Timing mode lets memory requests and CPU stalls take simulated time.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 37 | `system = System()` | Create the simulated system container. |
| 38 | `system.voltage_domain = VoltageDomain()` | Give the modeled clock a voltage domain; this does not add an energy experiment. |
| 39 | `system.clk_domain = SrcClockDomain(` | Create the system clock and reference its voltage domain. |
| 40 | `clock="2GHz",` | Set modeled frequency to two billion cycles per second. |
| 41 | `voltage_domain=system.voltage_domain,` | Associate the clock with the created voltage domain. |
| 42 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 43 | `system.mem_mode = "timing"` | Use timing requests, including modeled waiting and queuing. |
| 44 | `system.mem_ranges = [AddrRange("512MiB")]` | Assign a 512 MiB modeled memory address range. |
| 45 | `system.cache_line_size = 64` | Set block size to 64 bytes, shared by the cache hierarchy. |
| 46 | `system.exit_on_work_items = True` | Make workbegin/workend annotations return control from m5.simulate. |
| 48 | `system.cpu = TimingSimpleCPU()` | Create one CPU using the previously imported timing model. |
| 51 | `# Separate L1 instruction/data caches feed a shared L2 cache.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 52 | `system.cpu.icache = Cache(` | Instantiate the instruction L1 and attach it under the CPU. |
| 53 | `size="32KiB",` | Set L1 instruction-cache capacity to 32 KiB. |
| 54 | `assoc=2,` | Use two ways per set at this L1 cache. |
| 55 | `tag_latency=2,` | Specify two cache-clock cycles for the tag-latency parameter. |
| 56 | `data_latency=2,` | Specify two cycles for the cache data-latency parameter. |
| 57 | `response_latency=2,` | Specify two cycles for the cache response-latency parameter; do not simply sum these into total miss latency. |
| 58 | `mshrs=4,` | Allow four miss-status entries at this L1. |
| 59 | `tgts_per_mshr=20,` | Allow up to 20 targets sharing each outstanding block entry. |
| 60 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 61 | `system.cpu.dcache = Cache(` | Instantiate the separate data L1 for loads/stores. |
| 62 | `size="64KiB",` | Set L1 data-cache capacity to 64 KiB. |
| 63 | `assoc=2,` | Use two ways per set at this L1 cache. |
| 64 | `tag_latency=2,` | Specify two cache-clock cycles for the tag-latency parameter. |
| 65 | `data_latency=2,` | Specify two cycles for the cache data-latency parameter. |
| 66 | `response_latency=2,` | Specify two cycles for the cache response-latency parameter; do not simply sum these into total miss latency. |
| 67 | `mshrs=4,` | Allow four miss-status entries at this L1. |
| 68 | `tgts_per_mshr=20,` | Allow up to 20 targets sharing each outstanding block entry. |
| 69 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 71 | `system.l2bus = L2XBar()` | Create the interconnect that collects both L1s' downstream requests. |
| 72 | `system.l2 = Cache(` | Instantiate one unified instruction/data L2. |
| 73 | `size="2MiB",` | Set L2 capacity to 2 MiB. |
| 74 | `assoc=8,` | Use eight ways per set in L2. |
| 75 | `tag_latency=20,` | Set L2's tag-latency parameter to 20 cache cycles. |
| 76 | `data_latency=20,` | Set L2's data-latency parameter to 20 cycles. |
| 77 | `response_latency=20,` | Set L2's response-latency parameter to 20 cycles. |
| 78 | `mshrs=20,` | Permit 20 tracked outstanding missing blocks at L2. |
| 79 | `tgts_per_mshr=12,` | Permit 12 targets sharing one L2 MSHR. |
| 80 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 81 | `system.membus = SystemXBar()` | Create the crossbar between L2, auxiliary CPU ports and the controller. |
| 84 | `# Connect the path: CPU -> L1 caches -> L2 bus -> L2 -> memory bus.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 85 | `system.cpu.icache_port = system.cpu.icache.cpu_side` | Connect the CPU's instruction-request port to L1I. |
| 86 | `system.cpu.dcache_port = system.cpu.dcache.cpu_side` | Connect the CPU's data-request port to L1D. |
| 88 | `system.cpu.icache.mem_side = system.l2bus.cpu_side_ports` | Connect L1I misses/downstream traffic to the L2 crossbar. |
| 89 | `system.cpu.dcache.mem_side = system.l2bus.cpu_side_ports` | Connect L1D downstream traffic to the same crossbar. |
| 90 | `system.l2.cpu_side = system.l2bus.mem_side_ports` | Connect requests leaving the crossbar to L2's incoming side. |
| 92 | `system.l2.mem_side = system.membus.cpu_side_ports` | Connect requests leaving L2 to the system crossbar. |
| 93 | `system.system_port = system.membus.cpu_side_ports` | Provide the system's functional access port, used for operations such as loading memory. |
| 96 | `# X86 also needs interrupt and page-table walker connections.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 97 | `system.cpu.createInterruptController()` | Instantiate the X86 CPU interrupt interface before wiring it. |
| 98 | `system.cpu.interrupts[0].pio = system.membus.mem_side_ports` | Connect programmed-I/O access for the interrupt controller. |
| 99 | `system.cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports` | Connect outgoing interrupt requests to the crossbar's request side. |
| 100 | `system.cpu.interrupts[0].int_responder = system.membus.mem_side_ports` | Connect the interrupt response-side interface. |
| 101 | `system.cpu.mmu.connectWalkerPorts(` | Attach instruction/data page-table walkers to the memory system. |
| 102 | `system.membus.cpu_side_ports,` | Supply a crossbar request port; the two occurrences connect instruction and data walkers. |
| 103 | `system.membus.cpu_side_ports,` | Supply a crossbar request port; the two occurrences connect instruction and data walkers. |
| 104 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 106 | `system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())` | Instantiate a controller with the predefined DDR3 interface. |
| 107 | `system.mem_ctrl.dram.range = system.mem_ranges[0]` | Restrict modeled accessible DRAM to the assigned range. |
| 108 | `system.mem_ctrl.port = system.membus.mem_side_ports` | Connect the controller as a responder on the memory crossbar. |
| 111 | `# Use gem5 defaults; only the presence of the L2 prefetcher changes.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 112 | `if args.l2_hwp_type == "bop":` | Attach a prefetcher only for the BOP experiment. |
| 113 | `system.l2.prefetcher = BOPPrefetcher()` | Instantiate upstream BOP with defaults; this is where its predictions enter our setup. |
| 115 | `system.workload = SEWorkload.init_compatible(args.cmd)` | Choose SE workload support matching the benchmark executable format/ISA. |
| 116 | `system.cpu.workload = Process(` | Describe the user process that this simulated CPU will execute. |
| 117 | `cmd=[args.cmd] + args.options.split(),` | Build its argument vector: executable followed by the pattern/size/pass words. |
| 118 | `executable=args.cmd,` | Set the binary path gem5 must load. |
| 119 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 120 | `system.cpu.createThreads()` | Create the CPU's simulated thread context for the workload. |
| 122 | `root = Root(full_system=False, system=system)` | Install this system in SE mode under the simulator root. |
| 125 | `# Initialization trains cache/prefetcher state, but is excluded from counters.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 126 | `m5.instantiate()` | Construct and initialize the configured simulator objects before executing. |
| 128 | `event = m5.simulate()` | Run until the next exit event: start marker, end marker, then process exit on successive calls. |
| 129 | `if event.getCause() != "workbegin":` | Require the first stop to be our start marker rather than a premature exit. |
| 130 | `raise RuntimeError("Expected kernel start, got " + event.getCause())` | Fail if initialization never reaches the expected marker. |
| 132 | `print(f"ROI_BEGIN tick={m5.curTick()}", flush=True)` | Record exact interval start in the host log; flush makes it immediately visible. |
| 133 | `m5.stats.reset()` | Reset measured counters without resetting caches, predictor state or global time. |
| 136 | `# Run until the benchmark reaches its end marker.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 137 | `event = m5.simulate()` | Run until the next exit event: start marker, end marker, then process exit on successive calls. |
| 138 | `if event.getCause() != "workend":` | Require the second stop to be the matching kernel end. |
| 139 | `raise RuntimeError("Expected kernel end, got " + event.getCause())` | Fail rather than measure a partial/incorrect region. |
| 141 | `print(f"ROI_END tick={m5.curTick()}", flush=True)` | Log the exact end tick used by independent duration checks. |
| 142 | `m5.stats.dump()` | Write current kernel counters to gem5's statistics output. |
| 144 | `# Save this dump before gem5 writes any later exit statistics.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 145 | `out = Path(m5.options.outdir)` | Locate this simulation's output directory. |
| 146 | `(out / "roi_stats.txt").write_bytes((out / "stats.txt").read_bytes())` | Preserve the dump before later automatic exit statistics are written. |
| 149 | `# Let the program print its checksum and finish normally.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 150 | `event = m5.simulate()` | Run until the next exit event: start marker, end marker, then process exit on successive calls. |
| 151 | `if (` | Begin the final multi-line successful-process-exit check. |
| 152 | `event.getCause() != "exiting with last active thread context"` | Reject unexpected simulator stop reasons instead of normal process exit... |
| 153 | `or event.getCode() != 0` | ...or a nonzero exit code from the workload. |
| 154 | `):` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 155 | `raise RuntimeError("Benchmark failed: " + event.getCause())` | Raise a host error if checksum/cleanup execution ended unsuccessfully. |
| 157 | `print("BENCHMARK_OK", flush=True)` | Mark success for run.py only after normal completion. |

### run.py — every nonblank line

See [run.py](run.py) for indentation and the full source. Line numbers below match this source snapshot.

| Line | Source | Explanation |
| ---: | --- | --- |
| 1 | `#!/usr/bin/env python3` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 2 | `"""Run the six cache experiments and collect their results in one CSV."""` | Documentation string describing the purpose of this module/function. |
| 4 | `import argparse` | Parse the runner's --gem5, --output and --summarize options. |
| 5 | `import configparser` | Read generated INI configuration files. |
| 6 | `import csv` | Produce a correctly delimited results table. |
| 7 | `import math` | Check whether parsed measurements are finite. |
| 8 | `from pathlib import Path` | Build portable filesystem paths rather than concatenate directory separators. |
| 9 | `import re` | Match exact marker/checksum lines in logs. |
| 10 | `import shlex` | Format argument lists as readable, correctly quoted command records. |
| 11 | `import subprocess` | Compile and invoke gem5 as checked child processes. |
| 14 | `ROOT = Path(__file__).resolve().parent` | Find the project directory from this source file rather than the current shell directory. |
| 16 | `# Each string is passed to bench as: pattern, array size in MiB, passes.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 17 | `WORKLOADS = {` | Begin the ordered workload definitions used to generate every pair. |
| 18 | `"seq": "seq 16 2",` | Sequential workload: 16 MiB, two passes. |
| 19 | `"stride3": "stride3 16 6",` | Stride-three workload: 16 MiB, six passes. |
| 20 | `"random": "random 16 16",` | Pseudorandom workload: 16 MiB, sixteen passes. |
| 21 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 22 | `PREFETCHERS = ("none", "bop")` | Keep baseline first; summarize relies on this order before calculating BOP speedup. |
| 25 | `def number(stats, key):` | Helper that extracts and validates a statistic as a number. |
| 26 | `"""Read a numeric statistic and reject missing or invalid measurements."""` | Documentation string describing the purpose of this module/function. |
| 27 | `value = float(stats[key])` | Convert the stored text value; missing keys or nonnumeric values raise errors. |
| 29 | `if not math.isfinite(value) or value < 0:` | Reject NaN, infinity and negative counts/times. |
| 30 | `raise ValueError("Invalid statistic: " + key)` | Identify which measurement was invalid. |
| 32 | `return value` | Return the validated float. |
| 35 | `def read_run(path, prefetcher):` | Validate and summarize one output directory for its expected prefetcher. |
| 36 | `"""Check one completed run, then extract the fields needed by the table."""` | Documentation string describing the purpose of this module/function. |
| 37 | `log = (path / "run.log").read_text(encoding="utf-8")` | Read the captured simulator/workload output. |
| 39 | `begin = re.findall(r"^ROI_BEGIN tick=(\d+)$", log, re.MULTILINE)` | Find all whole-line start markers and capture their decimal ticks. |
| 40 | `end = re.findall(r"^ROI_END tick=(\d+)$", log, re.MULTILINE)` | Find all whole-line end markers; multiple markers would be ambiguous. |
| 41 | `checksum = re.findall(r"^checksum=(\d+)$", log, re.MULTILINE)` | Capture the decimal workload sum, not incidental log numbers. |
| 43 | `if (` | Start a readable multi-line condition for missing/ambiguous completion evidence. |
| 44 | `len(begin) != 1` | Require exactly one start... |
| 45 | `or len(end) != 1` | ...exactly one end... |
| 46 | `or len(checksum) != 1` | ...exactly one checksum... |
| 47 | `or "BENCHMARK_OK" not in log` | ...and the successful-exit marker. |
| 48 | `):` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 49 | `raise ValueError(` | Begin reporting failed validation without producing a summary row. |
| 50 | `f"{path}: missing kernel boundaries, checksum or successful exit"` | Identify the failing directory and the required evidence. |
| 51 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 53 | `ticks = int(end[0]) - int(begin[0])` | Calculate measured duration from the two log endpoints. |
| 55 | `# Use the saved kernel dump, not the later whole-program exit dump.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 56 | `text = (path / "roi_stats.txt").read_text(encoding="utf-8")` | Load the preserved kernel dump. |
| 58 | `if (` | Start a readable multi-line condition for missing/ambiguous completion evidence. |
| 59 | `text.count("Begin Simulation Statistics") != 1` | Require one start delimiter for the statistics block... |
| 60 | `or text.count("End Simulation Statistics") != 1` | ...and one end delimiter, rejecting partial or concatenated blocks. |
| 61 | `):` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 62 | `raise ValueError(f"{path}: incomplete or ambiguous statistics")` | Stop if the measured dump cannot be interpreted uniquely. |
| 64 | `stats = {}` | Build a dictionary mapping statistic names to their value strings. |
| 65 | `for line in text.splitlines():` | Visit the statistics text one line at a time. |
| 66 | `parts = line.split()` | Split on whitespace; columns after the value are not needed. |
| 68 | `if len(parts) >= 2 and not line.startswith("#"):` | Ignore blank/comment-only lines and retain name/value pairs. |
| 69 | `stats[parts[0]] = parts[1]` | Store the first column as key and second as value. |
| 71 | `if ticks <= 0 or number(stats, "simTicks") != ticks:` | Require positive duration and exact agreement between log markers and dumped elapsed ticks. |
| 72 | `raise ValueError(f"{path}: statistics do not match kernel duration")` | Reject a dump covering a different interval. |
| 74 | `# Check what gem5 actually configured, rather than trusting the run's name.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 75 | `cfg = configparser.ConfigParser()` | Create a parser for gem5's actual generated configuration. |
| 76 | `cfg.read(path / "config.ini")` | Load the hardware/configuration evidence for this run. |
| 77 | `pf = cfg["system.l2"]["prefetcher"]` | Follow L2's prefetcher reference; this is Null or an object section name. |
| 79 | `if prefetcher == "none":` | Validate baseline-specific configuration. |
| 80 | `if pf.lower() != "null":` | Ensure no L2 prefetcher is silently active. |
| 81 | `raise ValueError(f"{path}: baseline has a prefetcher")` | Refuse to compare a mislabeled baseline. |
| 83 | `elif cfg[pf]["type"] != "BOPPrefetcher":` | For BOP, follow the referenced object and check its actual class. |
| 84 | `raise ValueError(f"{path}: expected BOPPrefetcher")` | Reject a different or incorrectly configured prefetcher. |
| 86 | `seconds = number(stats, "simSeconds")` | Read simulated kernel time, not host elapsed runtime. |
| 87 | `if seconds <= 0:` | Avoid invalid timing and later division by zero. |
| 88 | `raise ValueError(f"{path}: nonpositive execution time")` | Stop instead of reporting an impossible speedup. |
| 90 | `row = {` | Begin the per-run metric record. |
| 91 | `"seconds": seconds,` | Keep measured seconds as a float. |
| 92 | `"l2_misses": int(number(stats, "system.l2.demandMisses::total")),` | Store validated L2 demand misses as an integer count. |
| 93 | `"l2_miss_rate": number(stats, "system.l2.demandMissRate::total"),` | Store L2 demand miss fraction; multiply by 100 for a percentage. |
| 94 | `"prefetches_issued": "NA",` | Default to no applicable issued-count metric for the baseline. |
| 95 | `"useful_prefetches": "NA",` | Default useful count to not applicable. |
| 96 | `"accuracy": "NA",` | Default accuracy to undefined/not applicable. |
| 97 | `}` | Close the C block or Python dictionary begun above; nesting identifies which block ends. |
| 99 | `if prefetcher == "bop":` | Read BOP counters only where a prefetcher exists. |
| 100 | `row["prefetches_issued"] = int(` | Convert validated issued count to an integer. |
| 101 | `number(stats, "system.l2.prefetcher.pfIssued")` | Read packets issued by the prefetcher, not DRAM bytes. |
| 102 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 103 | `row["useful_prefetches"] = int(` | Convert the useful-prefetch counter to an integer. |
| 104 | `number(stats, "system.l2.prefetcher.pfUseful")` | Read recorded useful prefetches within the measured interval. |
| 105 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 107 | `# Accuracy is undefined if no requests were issued in this interval.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 108 | `if row["prefetches_issued"]:` | Read a ratio only when its issued-count denominator is nonzero. |
| 109 | `row["accuracy"] = number(stats, "system.l2.prefetcher.accuracy")` | Keep gem5's validated useful/issued fraction. |
| 111 | `return row, checksum[0]` | Return metrics and the one checksum for pairwise comparison. |
| 114 | `def summarize(output):` | Build six validated rows from existing raw results. |
| 115 | `rows = []` | Accumulate output records in workload/prefetcher order. |
| 117 | `for workload in WORKLOADS:` | Iterate seq, stride3 and random. |
| 118 | `baseline_time = None` | Reset baseline timing for each new workload. |
| 119 | `baseline_checksum = None` | Reset the reference sum for each new workload. |
| 121 | `# "none" runs first so BOP can be compared with the same workload.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 122 | `for pf in PREFETCHERS:` | Visit none first, then bop for the same workload. |
| 123 | `row, checksum = read_run(output / f"{workload}_{pf}", pf)` | Validate the expected run directory and retrieve its metrics/checksum. |
| 125 | `if pf == "none":` | Use the first run as this workload's reference. |
| 126 | `baseline_time, baseline_checksum = row["seconds"], checksum` | Save reference seconds and checksum together. |
| 128 | `elif checksum != baseline_checksum:` | Ensure BOP performed the same computation as its baseline. |
| 129 | `raise ValueError(workload + ": baseline/BOP checksums differ")` | Stop rather than publish comparisons of different computations. |
| 131 | `rows.append({` | Add identifiers and derived speedup to the measured metric record. |
| 132 | `"workload": workload,` | Name the access pattern for this row. |
| 133 | `"prefetcher": pf,` | Label none or bop. |
| 134 | `"speedup": round(baseline_time / row["seconds"], 3),` | Divide reference time by this time, rounded to three decimals; baseline gives one. |
| 135 | `**row,` | Merge the previously read fields into the final dictionary. |
| 136 | `})` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 138 | `return rows` | Return all six records after every validation succeeds. |
| 141 | `def save_summary(output):` | Validate and safely publish the CSV table. |
| 142 | `# Validate every run before touching an existing summary.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 143 | `rows = summarize(output)` | Complete all six validations before opening an output CSV. |
| 144 | `temporary = output / "summary.csv.tmp"` | Choose a temporary file so an old valid summary survives validation failure. |
| 146 | `with temporary.open("w", newline="", encoding="utf-8") as stream:` | Open the temporary text file with CSV-safe newline handling; close it automatically. |
| 147 | `writer = csv.DictWriter(stream, fieldnames=list(rows[0]))` | Use dictionary key order from the first row as column order. |
| 148 | `writer.writeheader()` | Write the CSV column names. |
| 149 | `writer.writerows(rows)` | Write all validated result records. |
| 151 | `temporary.replace(output / "summary.csv")` | Replace the published summary only after a complete temporary CSV exists. |
| 154 | `def simulate(gem5, output):` | Compile the marked workload, run the matrix and summarize. |
| 155 | `binary = gem5 / "build/X86/gem5.opt"` | Locate the expected built simulator. |
| 156 | `library = gem5 / "util/m5/build/x86/out/libm5.a"` | Locate the pseudo-instruction library for X86. |
| 158 | `for path in (binary, library):` | Check both required build products. |
| 159 | `if not path.is_file():` | Reject a missing simulator/library before attempting work. |
| 160 | `raise ValueError(f"Missing {path}; follow README build instructions")` | Explain which prerequisite is absent. |
| 162 | `if output.exists():` | Avoid mixing fresh evidence with an earlier run directory. |
| 163 | `raise ValueError("Output already exists; choose a new --output directory")` | Require an explicit new destination instead of overwriting data. |
| 165 | `# The pinned gem5 checkout uses include/. Older layouts used util/m5/include.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 166 | `bench = ROOT / "bench"` | Name the compiled Linux workload in the project directory. |
| 168 | `if (gem5 / "include" / "gem5" / "m5ops.h").exists():` | Detect the header layout used by the verified pinned gem5 checkout. |
| 169 | `inc_dir = gem5 / "include"` | Select its correct compiler include root. |
| 170 | `else:` | Use the alternative branch when the preceding condition does not hold. |
| 171 | `inc_dir = gem5 / "util/m5/include"` | Retain an older-layout include root; GCC still fails if its header is missing. |
| 173 | `compile_cmd = [` | Build GCC arguments as a list, without shell interpolation. |
| 174 | `"gcc",` | Invoke the C compiler. |
| 175 | `"-O2", "-static",` | Enable level-two optimization and static linking for the simulated executable. |
| 176 | `"-Wall", "-Wextra", "-Werror",` | Enable compiler diagnostics and treat reported warnings as errors. |
| 177 | `"-DGEM5_ROI",` | Enable benchmark work-item marker macros at compile time. |
| 178 | `"-I", str(inc_dir),` | Tell GCC where gem5/m5ops.h can be found. |
| 179 | `str(ROOT / "bench.c"),` | Supply the C source file. |
| 180 | `str(library),` | Link the library providing marker function implementations. |
| 181 | `"-o", str(bench),` | Choose the workload output executable path. |
| 182 | `]` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 183 | `subprocess.run(compile_cmd, check=True)` | Wait for GCC and raise an exception on failed compilation. |
| 185 | `output.mkdir(parents=True)` | Create the fresh output directory and needed parents. |
| 187 | `# Record the simulator/compiler details alongside the measurements.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 188 | `try:` | Start an operation whose expected failure is handled below. |
| 189 | `version = subprocess.check_output([str(binary), "--build-info"], text=True)` | Capture supported gem5 build information as text. |
| 190 | `except subprocess.CalledProcessError:` | If the build-info command exits unsuccessfully, try an alternative. |
| 191 | `version = subprocess.check_output([str(binary), "--version"], text=True)` | Fallback for binaries supporting a version option. |
| 193 | `(output / "environment.txt").write_text(` | Save tool/build details beside the results. |
| 194 | `version + subprocess.check_output(["gcc", "--version"], text=True),` | Combine simulator information with the compiler's version output. |
| 195 | `encoding="utf-8",` | Write documentation/log text using an explicit encoding. |
| 196 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 198 | `commands = ["Build: " + shlex.join(compile_cmd)]` | Begin a readable command record; shlex.join formats it but does not execute it. |
| 200 | `for workload, options in WORKLOADS.items():` | Get each access-pattern name and its benchmark argument string. |
| 201 | `for pf in PREFETCHERS:` | Visit none first, then bop for the same workload. |
| 202 | `path = output / f"{workload}_{pf}"` | Give each of the six experiments its own directory. |
| 203 | `path.mkdir()` | Create that run's directory, failing rather than reusing existing files. |
| 205 | `cmd = [` | Assemble one simulator invocation as direct arguments. |
| 206 | `str(binary),` | Execute the built gem5 simulator. |
| 207 | `"--outdir=" + str(path),` | Direct this run's generated outputs to its own directory. |
| 208 | `str(ROOT / "config.py"),` | Tell gem5 which Python hardware/measurement configuration to execute. |
| 209 | `"--cmd=" + str(bench),` | Pass the benchmark executable to the configuration. |
| 210 | `"--options=" + options,` | Pass the selected pattern/MiB/passes as one option string. |
| 211 | `"--l2-hwp-type=" + pf,` | Select only none or bop in the configuration. |
| 212 | `]` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 214 | `commands.append(shlex.join(cmd))` | Add this exact invocation to the readable command record. |
| 215 | `(output / "commands.txt").write_text(` | Persist commands before execution so failures remain reproducible. |
| 216 | `"\n".join(commands) + "\n",` | Store one command per line with a final newline. |
| 217 | `encoding="utf-8",` | Write documentation/log text using an explicit encoding. |
| 218 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 220 | `print(f"Running {workload} with {pf}", flush=True)` | Show progress immediately in the host terminal. |
| 222 | `with (path / "run.log").open("w", encoding="utf-8") as log:` | Open this run's captured stdout/stderr log. |
| 223 | `subprocess.run(` | Start the simulation as a checked blocking subprocess. |
| 224 | `cmd,` | Execute the simulator argument list assembled above. |
| 225 | `stdout=log,` | Capture normal simulator/workload output in run.log. |
| 226 | `stderr=subprocess.STDOUT,` | Capture diagnostics in the same file rather than losing errors. |
| 227 | `check=True,` | Raise on a nonzero simulator exit status. |
| 228 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 230 | `# Stop here if this run failed, instead of building a partial table.` | Explanatory comment or interpreter directive; no simulation work is performed by this line. |
| 231 | `read_run(path, pf)` | Immediately validate this run's evidence before starting the next one. |
| 233 | `save_summary(output)` | Generate the validated six-row CSV after all simulations, or re-summarize existing evidence in main. |
| 236 | `def main():` | Define the ordinary host-Python command-line entry point. |
| 237 | `parser = argparse.ArgumentParser(description=__doc__)` | Use the module description in help output. |
| 238 | `parser.add_argument("--gem5", type=Path, help="Built X86 gem5 source directory")` | Accept the path to the built simulator source tree. |
| 239 | `parser.add_argument("--output", type=Path, default=ROOT / "results/run")` | Select results directory; default is project/results/run. |
| 240 | `parser.add_argument(` | Begin the multiline summarize-only option declaration. |
| 241 | `"--summarize",` | Name the option that skips compilation and simulator execution. |
| 242 | `action="store_true",` | Make the option a Boolean flag. |
| 243 | `help="Validate and summarize six existing kernel runs",` | Explain what the flag does in --help. |
| 244 | `)` | Close the preceding multiline expression, call, list, dictionary or condition; continue at the enclosing indentation. |
| 245 | `args = parser.parse_args()` | Parse the runner's own host command line. |
| 247 | `try:` | Start an operation whose expected failure is handled below. |
| 248 | `if args.summarize:` | Choose analysis of already saved evidence. |
| 249 | `save_summary(args.output.resolve())` | Validate/summarize existing runs using an absolute directory path. |
| 250 | `else:` | Use the alternative branch when the preceding condition does not hold. |
| 251 | `if args.gem5 is None:` | Require a simulator path for new simulations, but not for summarization. |
| 252 | `parser.error("--gem5 is required for simulations")` | Show an argument error and exit if a required simulation path is missing. |
| 254 | `simulate(args.gem5.resolve(), args.output.resolve())` | Start the compile/six-run workflow with absolute paths. |
| 256 | `print("Validated six runs: " + str(args.output / "summary.csv"))` | Announce success only after the selected workflow returns normally. |
| 258 | `except (` | Begin handling the expected filesystem, data, parser and child-process failure classes. |
| 259 | `OSError,` | Catch file-access errors and executable-launch errors. |
| 260 | `ValueError,` | Catch invalid measured values or explicit validation failures. |
| 261 | `KeyError,` | Catch missing statistics or configuration keys. |
| 262 | `configparser.Error,` | Catch malformed INI configuration input. |
| 263 | `subprocess.CalledProcessError,` | Catch nonzero compiler/simulator/tool exits. |
| 264 | `) as error:` | Bind whichever listed exception occurred to a readable error variable. |
| 265 | `parser.exit(1, f"Failed: {error}\n")` | Exit unsuccessfully with the actual error; do not claim a completed experiment. |
| 268 | `if __name__ == "__main__":` | Run the CLI only when executed as a script, not when imported by tests. |
| 269 | `main()` | Enter the runner's command-line workflow. |

## 12. Viva questions and follow-up challenges

Practice answering aloud, then support the answer by opening the relevant source or result file. “We did not measure that” is a valid answer when followed by what we actually measured.

### Project and simulation questions

| Question | Answer / follow-up |
| --- | --- |
| 1. What did your group implement? | The benchmark, simulator configuration, measurement/automation and analysis. We use upstream BOP; no simulator C++ prediction algorithm was newly written. |
| 2. What does gem5 simulate? | A target processor and memory hierarchy executing a workload. It models timing; it does not change the host's hardware prefetcher. |
| 3. Is this a full-system Linux simulation? | No. SE runs a user process and emulates supported syscalls. The host Linux system and the target modeled CPU are different things. |
| 4. Why is config.py Python if gem5 is a simulator? | Python constructs/configures SimObjects; gem5's compiled implementation executes the modeled behavior. The Python file is a configuration/programmatic control layer. |
| 5. Why is bench.c needed? | A simulated machine needs a workload. These loops provide known patterns with independently checkable work. |
| 6. Why not just time the program on the real PC? | Real hardware has different processors/caches and existing prefetchers. Our question compares controlled simulated L2 configurations. |
| 7. What does none mean? | No L2 prefetcher is attached; ordinary cache demand fetching remains enabled. It does not disable L2 or all caching. |
| 8. Why TimingSimpleCPU? | It models timing stalls at manageable complexity. We do not claim modern out-of-order overlap or realistic performance for every CPU. |
| 9. Why choose 16 MiB and a 2 MiB L2? | The array exceeds L2; even the approximately 5.33 MiB touched stride-line footprint exceeds it, exposing memory behavior. |
| 10. Does every word read generate an L2 access? | No. L1 hits and shared cache-line locality reduce downstream demands. Use the L2 demand-access denominator. |
| 11. Are the three workloads equally expensive? | No: pass counts, line visits and instruction counts differ. Every speedup uses its own workload's baseline. |

### Paper questions

| Question | Answer / challenge |
| --- | --- |
| 12. Why not always prefetch the next line? | A prediction can be accurate but late, and non-unit patterns may need a different distance. Paper section 3. |
| 13. How does BO differ from a PC-indexed stride prefetcher? | BO tests global line offsets using RR evidence; it need not identify a single instruction's constant byte stride. This is not a claim that one mechanism always wins. |
| 14. What is stored in the paper's RR? | Base addresses associated with completed requests, represented by hashed partial tags. It is not simply a list of every recently demanded address. |
| 15. Why test X-d? | If a sufficiently old/completed trigger existed at X-d, a candidate offset d could have brought X. Explain the comparable-latency assumption. Section 4.1. |
| 16. Is an RR hit proof the candidate was actually issued? | No: the real completed request used current D. Candidate d is evaluated by inference. |
| 17. Why only factors 2,3,5? | It samples candidate distances compactly and includes useful small/multiple relationships; it is a heuristic, not a theorem of optimality. Section 4.2. |
| 18. Can one offset handle two streams with strides 2 and 3? | A common multiple such as 6 can suit both in the idealized pattern example. Real timing/page/capacity effects still matter. Section 3.3. |
| 19. Why not issue two or more offsets per trigger? | Higher degree can cover more patterns but increases request pressure and redundancy; the paper discusses this tradeoff in section 4.3. |
| 20. Does BO stop forever after a low score? | No. Throttling stops issuance, not learning, so it can adapt to later changes. |
| 21. Why can we not claim paper reproduction? | Different simulator, CPU, hierarchy, inputs, RR organization, parameters and baseline. The paper's baseline includes next-line prefetching. |
| 22. Are negative offsets impossible? | No. The paper did not find a benefit in its study and used positives; gem5 defaults include negatives. |
| 23. Why does page size matter? | Larger pages permit more within-page lookahead; a 4 KiB page has only 64 lines. Avoiding page crossings limits useful offsets. |
| 24. Is Best-Offset guaranteed to choose the mathematically best offset? | No. Finite candidate sampling, partial tags, limited history and changing behavior limit it. The conclusion also notes that maximizing timeliness is not always optimal. |
| 25. Will paper BADSCORE=1 work everywhere? | Not established. It was empirical; section 7 explicitly questions generalization and suggests adaptive thresholds as future work. |
| 26. Did the paper use gem5? | No; it describes an in-house Pin-based simulator and SPEC CPU2006. We use gem5 to explore the concept. |
| 27. What is Sandbox prefetching? | The BO paper describes it as evaluating hypothetical prefetches with a sandbox mechanism that does not incorporate timeliness in the same way. We did not implement or independently reproduce Sandbox here. |

### Results and code questions

| Question | Answer / challenge |
| --- | --- |
| 28. What exactly is timed? | The interval from workbegin to workend: kernel execution and associated loop/control instructions, excluding initialization/print/free. |
| 29. Did resetting counters also flush the caches? | No. Warm cache/prefetcher state is retained; reset statistics is not a hardware-state reset. |
| 30. Why can useful requests cross the measurement boundary? | Prefetched lines already present at start can later be used inside the interval. Interpret aggregate accuracy in that warm-state context. |
| 31. Does 99.62% accuracy prove all sequential prefetches were early? | No. It measures recorded usefulness divided by issued count, not a per-request latency/timeliness trace. |
| 32. Is 1.639x speedup a 63.9% runtime reduction? | No: about 39% less time. Derive 1 - 1/speedup. |
| 33. Why do 80% fewer misses not imply 80% less time? | The rest of execution still costs time, and memory-system timing is not a single fixed cost per miss. |
| 34. Why is random miss rate below 100%? | Random references can revisit cached lines; the dataset exceeds cache but that does not eliminate hits. |
| 35. Why is random accuracy low but slowdown negligible? | Few issued requests and this particular hierarchy/CPU can produce little net effect. No general claim of zero pollution or overhead follows. |
| 36. Why not claim random speedup from the tiny time difference? | It rounds to 1.000x and is tiny compared with the regular-pattern gains. Report essentially unchanged performance. |
| 37. Did stride3 select offset +3? | We did not trace it. Larger multiples may be useful; do not infer a selected internal value from an external loop stride. |
| 38. Why use a fixed seed? | So paired runs issue the same deterministic sequence and differ in prefetcher configuration rather than input randomness. |
| 39. Why print a checksum after the end marker? | Makes work observable/checkable while excluding output formatting/I/O from kernel timing. |
| 40. Can matching checksums prove every memory access is correct? | No. They provide an independent check of computed work, not formal execution equivalence or full simulator verification. |
| 41. Why not mark the array volatile? | Reading and printing the sum keeps the work observable here; volatile changes compiler behavior and is not required for the selected experiment. It could be investigated separately, not silently changed after measuring. |
| 42. What does --static do? | Links required runtime libraries into the executable, simplifying guest execution; larger binary/startup is outside the measured kernel. |
| 43. Why are two Python command lines involved? | Host run.py invokes gem5, which executes config.py in its embedded Python. CLI parsing occurs at both layers. |
| 44. Why does --summarize work without gem5 installed? | It only reads already generated files using standard Python libraries. |
| 45. Why is a missing metric an error instead of zero? | Zero would invent a measurement and could produce a plausible but false result table. |
| 46. Why not overwrite an existing output folder? | Avoid mixing old and new evidence. Pick a new directory and preserve failed diagnostics until understood. |
| 47. Are run.py and tests checking every conceivable issue? | No. They check key completeness/duration/config/checksum/data conditions; independent inspection additionally verified cache sizes, clock and defaults. |
| 48. What would you try next? | Another seed/pattern, size sweep, fixed-next-line baseline or O3 CPU, one controlled change at a time. These are optional extensions, not work already completed. |

### Questions to ask each other

- Open one raw ROI file: locate the actual miss-rate denominator, not just the summary.
- Calculate why i+=24 means three cache lines, then explain why not every paper stride example is the same pattern.
- Point to the exact line attaching BOP; point separately to where the external algorithm lives.
- Explain how a simulation can exit without reaching a marker and why the runner rejects it.
- Predict what happens if the array fits L2, then distinguish that prediction from an experiment we actually ran.
- Explain why changing clock frequency after taking results requires rerunning, while adding comments does not.
- Explain where a report claim would need more evidence than the current six runs provide.

## 13. Runbook and troubleshooting

### Understand what runs where

Use an x86-64 Linux host with gem5 dependencies, a static C toolchain and SCons. The verified source revision is f5c5a6e390f55dd5984977815bf9d0bd05da6945. Do not assume the latest gem5 documentation matches every older API.

Build upstream gem5 in a separate directory:
~~~bash
git clone https://github.com/gem5/gem5.git /path/to/gem5
git -C /path/to/gem5 checkout f5c5a6e390f55dd5984977815bf9d0bd05da6945
cd /path/to/gem5
scons build/X86/gem5.opt -j 2
cd util/m5
scons build/x86/out/libm5.a
~~~

Use a new checkout rather than resetting another person's work. Choose parallelism according to available RAM and lab policy. A fresh build can take much longer than the six simulations; use tmux if needed for SSH persistence.

From the assignment root:
~~~bash
python3 run.py --gem5 /path/to/gem5 --output results/run-demo
~~~

run.py already performs the marked benchmark compilation. The equivalent compiler ingredients are GCC, O2, static, warning flags, GEM5_ROI, the pinned gem5/include header root, bench.c and libm5.a. Do not use the native test executable for simulation: it deliberately lacks markers.

A single manual BOP invocation, after the benchmark is compiled, has this shape:
~~~bash
/path/to/gem5/build/X86/gem5.opt --outdir=/absolute/new/demo-output   /absolute/project/config.py   --cmd=/absolute/project/bench   --options="seq 16 2"   --l2-hwp-type=bop
~~~

A single run is useful for a demo, but the six-run summarizer expects the complete named matrix. Prefer the normal runner when collecting final comparison evidence.

Revalidate the supplied completed data without compiling or simulating:
~~~bash
python3 run.py --summarize --output results/verified-lab
python3 -m unittest discover -s tests -v
~~~

### What the tests prove

Nine tests cover argument rejection, independent native sums, evidence completeness, tick/config checks, six output rows/speedup, mismatched checksums, preserving summaries on failure, marker sequencing and stopping on compiler/simulator failures. The compile-path/build-info regression is checked in the existing failure test.

Mocks check our control flow without executing gem5. Actual Linux runs establish that the selected gem5 APIs and marked binary worked together. Tests alone would not establish that. They also do not formally prove BO's algorithm, all timing effects, or arbitrary configurations.

### Troubleshooting table

| Symptom | Likely check and action |
| --- | --- |
| No module named m5 | config.py was probably run with host Python. Invoke it through gem5.opt. |
| gem5/m5ops.h missing | Check the actual checkout's include/gem5/m5ops.h and the compiler include root, not include/gem5 itself. |
| Undefined reference to m5_work_begin/end | Link libm5.a after the source/object and ensure it was built for X86. |
| Failed static link | Check the host's static libc/development toolchain; do not silently change simulation strategy without recording it. |
| Illegal instruction running bench directly | The binary may contain m5 pseudo-instructions. Run it inside gem5; native tests compile markers out. |
| Expected kernel start, got process exit | Wrong/unmarked executable, wrong marker setup or early benchmark failure. Inspect compilation flags and run.log. |
| Expected kernel end | Workload stopped before matching workend; inspect exit cause and input arguments. |
| Output already exists | Choose another --output path. Do not merge unrelated runs. |
| Missing statistic / KeyError | Inspect pinned-version raw names and whether the dump completed; do not fabricate zeros. |
| Ticks disagree | Check dump timing, reset behavior and whether the wrong exit dump was parsed. |
| Checksums differ | Verify identical workload arguments, source/binary and initialization/generator; stop interpretation until resolved. |
| --version unsupported | Pinned binary uses --build-info; current runner already handles this. |
| Build killed | Check memory and reduce parallel jobs; do not describe an incomplete build as success. |
| Missing pydot or optional output libraries | Distinguish optional graph/tracing output from required numerical simulation features. |
| Capacity/address-range warning | Inspect assigned memory range and model parameters; explain the modeling simplification rather than claiming every warning is harmless. |

### Failure cases worth understanding

- A process can print an early startup message and then fail. Only complete markers/checksum/success and checked process status establish our run contract.
- A tiny time display may round to zero for an extremely short workload. The runner rejects nonpositive displayed time; choose meaningful workloads, not invented precision.
- Matching baseline/BOP checksums alone would not detect both using the same wrong input. That is why independent expected values and recorded commands matter.
- A plausible CSV can come from stale data. Verify the log's actual workload, generated configuration, directory and experiment scope.
- Useful/issued can be affected by the ROI boundary if warmed prefetched blocks are consumed later. Document state rather than silently clipping anomalous values.
- Input validation uses strtoull and rejects empty input, an immediate leading minus, trailing junk, zero, conversion overflow and unsafe allocation sizes. It is not a strict numeric grammar: strtoull also recognizes whitespace and signs, so unusual signed/whitespace combinations need extra validation if arbitrary input must be supported. The fixed experiment commands do not use those forms.
- The runner targets these three fixed workloads and the saved statistic format. It is not intended as a general gem5 experiment framework.

## 14. Authorship and AI assistance

### Honest ownership

There are four distinct kinds of contribution:
1. Upstream gem5 authors provide the simulator and BOP algorithm.
2. Project-specific code configures, exercises, measures and analyzes that implementation.
3. AI assistance in this recorded workflow included explanations, code/test/documentation drafting and revisions, debugging, simplification and analysis.
4. Actual experiment values come from the Linux gem5 runs. They were checked against raw evidence, rather than generated as plausible answers.

Individual historical member authorship was not established. Section 10 divides future preparation/verification/demo work equally; it must not be presented as evidence that those tasks already occurred.

### Difficult paper ideas where explanation assistance is relevant

These are concrete topics the team should be able to explain independently, whether or not it used AI while studying:

| Topic | Explanation to master | Paper location |
| --- | --- | --- |
| RR base-address reconstruction and candidate scoring | Fill Y from current offset D reconstructs trigger Y-D; testing X-d infers candidate timeliness from a different completed request under a latency assumption. | Figure 1, section 4.1 |
| Accuracy versus timeliness | A correct next-line prediction can arrive too late; more lookahead may hide latency, but not indefinitely. | Section 3.1 and section 7 |
| Learner behavior while issuance is disabled | Low scores stop requests but learning continues using fetched-line information; otherwise adaptation could not recover. | Section 4.3 |
| Candidate sampling and common multiples | Small-prime offsets reduce state while covering many patterns; a common offset can serve interleaved strides. This is heuristic sampling, not universal optimality. | Sections 3.3 and 4.2 |
| Threshold/generalization limitations | A low BADSCORE that worked for SPEC is not guaranteed across arbitrary applications. | Section 7 |

These explanations are paraphrases, not copied passages. They also do not imply that every proposed behavior was traced in our experiment.

### Debugging assistance supported by actual execution

The lab identified the incorrect header root and unsupported --version command. Fixes used the actual installed source layout and gem5 --build-info output. Earlier debugging also corrected measurement scope and evidence/validation issues. Subsequent tests, raw-statistic checks and actual successful Linux runs support the final implementation.

### Disclosure for the short report

The report should state AI use briefly but accurately. It cannot claim assistance was *only* paper explanation and debugging: this project's recorded AI assistance also includes producing/revising source, tests and documentation. Suggested wording, included in the report:

“AI tools assisted with understanding the paper's RR/timeliness and learning logic, debugging build/runtime issues, and drafting or revising project code, tests and documentation. Performance values were obtained from actual gem5 runs and checked against the saved raw evidence.”

Follow any additional course-specific disclosure policy if one is supplied. Understanding and demonstrating the work remain the team's responsibility.

## 15. References and final checks

### Reading and documentation trail

| Source | What to learn/check |
| --- | --- |
| [Michaud, Best-Offset Hardware Prefetching, HPCA 2016](https://doi.org/10.1109/HPCA.2016.7446087) | The selected research contribution; sections/figures referenced above. |
| [Author's HAL record](https://inria.hal.science/hal-01254863) | Public bibliographic/access record for the supplied paper. |
| Supplied X3 PDF | Local reference used here. Printed page numbering is one below PDF page numbering because of the cover. |
| [gem5 parameter definitions at the pinned revision](https://github.com/gem5/gem5/blob/f5c5a6e390f55dd5984977815bf9d0bd05da6945/src/mem/cache/prefetch/Prefetcher.py) | Defaults and SimObject class metadata; confirm against generated config.ini. |
| [gem5 prefetch statistics implementation](https://github.com/gem5/gem5/blob/f5c5a6e390f55dd5984977815bf9d0bd05da6945/src/mem/cache/prefetch/base.cc) | Meanings of useful/issued and metric formulas. |
| [gem5 BOP source at the recorded revision](https://github.com/gem5/gem5/blob/f5c5a6e390f55dd5984977815bf9d0bd05da6945/src/mem/cache/prefetch/bop.cc) | Algorithm implementation; this external file was not authored by the team. |
| [gem5 learning example: adding caches](https://www.gem5.org/documentation/learning_gem5/part1/cache_config/) | CPU/cache/crossbar connection conventions. Check compatibility with the pinned version. |
| [gem5 m5ops documentation](https://www.gem5.org/documentation/general_docs/m5ops/) | Host/simulator boundary and work-item annotations. |
| [gem5 build documentation](https://www.gem5.org/documentation/general_docs/building) | Dependencies and build guidance; current documentation may describe newer releases. |
| [Python subprocess](https://docs.python.org/3/library/subprocess.html) | Argument lists, check=True, captured output and errors. |
| [Python pathlib](https://docs.python.org/3/library/pathlib.html), [argparse](https://docs.python.org/3/library/argparse.html), [csv](https://docs.python.org/3/library/csv.html) | Path handling, CLI parsing and table output. |
| [GCC optimization options](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html) | Meaning of O2; do not infer a particular optimization without inspecting the compiler output. |

This is how a member can substantiate the code: connect a requirement to the relevant paper/API concept, read the official example/source, inspect the actual output, and run a check. It is not a fabricated account of where a particular member originally learned every line. Only one full research paper was supplied; Sandbox discussion is background from that paper, not a claim of reviewing a second selected reading paper.

### Before the coding demonstration

- [ ] All three can explain the aim, the hierarchy and the six-run comparison.
- [ ] Each member completed the assigned preparation and checked someone else's section.
- [ ] Each can identify source versus generated output and upstream versus project code.
- [ ] Each can calculate a speedup, miss rate, accuracy and checksum independently.
- [ ] The live command is tested in the intended Linux environment, with a new output directory.
- [ ] Saved verified results are available if a live build/run is too slow for the demo.
- [ ] Claims distinguish measured facts from plausible explanations.
- [ ] The AI disclosure and individual contribution statements accurately reflect actual work.
- [ ] The report filename/accepted format and official form submission are checked.
- [ ] Reading slides/video/YouTube submission are handled separately.

### Maintain this guide

The detailed tables describe source snapshot f03e643. Adding whitespace later shifts line numbers; changing executable logic can require new tests and simulations. Update explanations and calculations when their source changes. Do not reuse the old table after changing cache sizes, workloads, CPU model, seed or measurement policy.
