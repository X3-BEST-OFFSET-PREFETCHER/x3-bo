#!/bin/bash
# Run inside container: bash /work/scripts/run_e4_debug.sh
GEM5=${GEM5:-/gem5}
SE=$GEM5/configs/deprecated/example/se.py
OUT=${OUT:-/work/results}
BENCH=${BENCH:-/work/bench/bench}
mkdir -p "$OUT/debug"

declare -A WL=( [seq]="seq 4 1" [stride3]="stride3 4 1" [random]="random 4 1" )

for w in "${!WL[@]}"; do
  echo "Running E4 debug tracking for $w with BOPPrefetcher..."
  $GEM5/build/X86/gem5.opt \
    --debug-flags=HWPrefetch \
    --debug-file=bo_debug_${w}.txt \
    --outdir="$OUT/debug/${w}_BOP" "$SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --l2-hwp-type=BOPPrefetcher \
    --cmd="$BENCH" --options="${WL[$w]}" > "$OUT/debug/${w}_BOP.log" 2>&1
  echo "Completed debug run for $w."
done
