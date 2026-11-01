#!/bin/bash
# run_all.sh - Runs Experiment 2: 3 workloads x 4 prefetchers (12 runs total)

GEM5=/gem5
SE=$GEM5/configs/deprecated/example/se.py
OUT=/work/results
BENCH=/work/bench/bench

mkdir -p "$OUT"

# 1. Workloads and their command-line arguments
# seq: sequential scan over 16MB array, 2 passes
# stride3: touch every 3rd cache line over 16MB array, 6 passes
# random: random memory accesses over 16MB array, 16 passes
declare -A WORKLOADS=(
    [seq]="seq 16 2"
    [stride3]="stride3 16 6"
    [random]="random 16 16"
)

# 2. Prefetcher configurations
# none = baseline (no hardware prefetcher)
PREFETCHERS=(none TaggedPrefetcher StridePrefetcher BOPPrefetcher)

# 3. Run all 12 combinations
for w in "${!WORKLOADS[@]}"; do
    args="${WORKLOADS[$w]}"
    for p in "${PREFETCHERS[@]}"; do
        
        # If prefetcher is not 'none', pass the flag to gem5
        pref_flag=""
        if [ "$p" != "none" ]; then
            pref_flag="--l2-hwp-type=$p"
        fi

        echo ">>> Running workload '$w' with prefetcher '$p'..."

        $GEM5/build/X86/gem5.opt \
            --outdir="$OUT/${w}_${p}" \
            "$SE" \
            --caches --l2cache \
            --cpu-type=TimingSimpleCPU \
            $pref_flag \
            --cmd="$BENCH" \
            --options="$args" > "$OUT/${w}_${p}.log" 2>&1

    done
done

echo "All 12 simulation runs finished! Results saved in $OUT"
