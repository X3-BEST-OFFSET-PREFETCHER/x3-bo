#!/bin/bash
# run_e4_debug.sh: runs HWPrefetch debug trace to see chosen offsets

GEM5=/gem5
SE=$GEM5/configs/deprecated/example/se.py
OUT=/work/results/debug
BENCH=/work/bench/bench

mkdir -p "$OUT"

# using smaller inputs so debug logs stay reasonably small
declare -A WL=( [seq]="seq 4 1" [stride3]="stride3 4 1" [random]="random 4 1" )

for w in "${!WL[@]}"; do
  echo "Tracing $w with BOPPrefetcher..."
  $GEM5/build/X86/gem5.opt \
    --debug-flags=HWPrefetch \
    --debug-file=bo_debug_${w}.txt \
    --outdir="$OUT/${w}_BOP" "$SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --l2-hwp-type=BOPPrefetcher \
    --cmd="$BENCH" --options="${WL[$w]}" > "$OUT/${w}_BOP.log" 2>&1
done

echo "Debug tracing done."
