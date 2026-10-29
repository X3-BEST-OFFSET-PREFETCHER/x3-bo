#!/bin/bash
# Run inside the container:  bash /work/scripts/run_all.sh
GEM5=${GEM5:-/gem5}
SE=$GEM5/configs/deprecated/example/se.py
OUT=${OUT:-/work/results}
BENCH=${BENCH:-/work/bench/bench}
mkdir -p "$OUT"

declare -A WL=( [seq]="seq 16 2" [stride3]="stride3 16 6" [random]="random 16 16" )
PREFS=( none TaggedPrefetcher StridePrefetcher BOPPrefetcher )

for w in "${!WL[@]}"; do
  for p in "${PREFS[@]}"; do
    flag=""
    [ "$p" != "none" ] && flag="--l2-hwp-type=$p"
    echo "Running $w with $p..."
    $GEM5/build/X86/gem5.opt --outdir="$OUT/${w}_${p}" "$SE" \
      --caches --l2cache --cpu-type=TimingSimpleCPU $flag \
      --cmd="$BENCH" --options="${WL[$w]}" > "$OUT/${w}_${p}.log" 2>&1
    echo "Finished $w with $p (exit code $?)"
  done
done
