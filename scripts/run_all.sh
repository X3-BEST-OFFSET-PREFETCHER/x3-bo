#!/bin/bash
# run_all.sh: runs 3 workloads x 4 prefetchers on gem5

GEM5=/gem5
SE=$GEM5/configs/deprecated/example/se.py
OUT=/work/results
BENCH=/work/bench/bench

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
  done
done

echo "Done running all workloads."
