#!/bin/bash
# run_e4_debug.sh - Runs Experiment 4: inspect which offset BO chooses
# Uses --debug-flags=HWPrefetch to log prefetcher decisions to bo_debug.txt

GEM5=/gem5
SE=$GEM5/configs/deprecated/example/se.py
OUT=/work/results/debug
BENCH=/work/bench/bench

mkdir -p "$OUT"

# Use smaller array size (4MB, 1 pass) so trace files don't consume gigabytes of disk
declare -A WORKLOADS=(
    [seq]="seq 4 1"
    [stride3]="stride3 4 1"
    [random]="random 4 1"
)

for w in "${!WORKLOADS[@]}"; do
    args="${WORKLOADS[$w]}"
    echo ">>> Running debug trace for workload '$w' with Best-Offset..."

    $GEM5/build/X86/gem5.opt \
        --debug-flags=HWPrefetch \
        --debug-file=bo_debug_${w}.txt \
        --outdir="$OUT/${w}_BOP" \
        "$SE" \
        --caches --l2cache \
        --cpu-type=TimingSimpleCPU \
        --l2-hwp-type=BOPPrefetcher \
        --cmd="$BENCH" \
        --options="$args" > "$OUT/${w}_BOP.log" 2>&1
done

echo "Debug runs complete! Trace logs saved in $OUT"
