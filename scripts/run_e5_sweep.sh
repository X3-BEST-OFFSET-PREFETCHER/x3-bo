#!/bin/bash
# run_e5_sweep.sh - Runs Experiment 5: Best-Offset parameter study
# Uses my_se.py to pass BOP parameters via environment variables

GEM5=/gem5
MY_SE=$GEM5/configs/deprecated/example/my_se.py
OUT=/work/results
BENCH=/work/bench/bench

mkdir -p "$OUT"

echo "=========================================================="
echo "Part 1: Paper-like configuration vs gem5 defaults"
echo "Paper settings: bad_score=1, rr_size=256, offsets=52, no neg offsets, no delay queue"
echo "=========================================================="

# 1. Paper-like on sequential access
BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/seq_paperlike" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_paperlike.log" 2>&1

# 2. Paper-like on stride3 access
BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/stride3_paperlike" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="stride3 16 6" > "$OUT/stride3_paperlike.log" 2>&1


echo "=========================================================="
echo "Part 2: Sweeping RR Table Size (32, 64, 128, 256) on seq"
echo "=========================================================="

for rr in 32 64 128 256; do
    echo ">>> Running seq with rr_size = $rr..."
    BO_ENABLE=1 BO_RRSIZE=$rr \
    $GEM5/build/X86/gem5.opt --outdir="$OUT/seq_rr${rr}" "$MY_SE" \
        --caches --l2cache --cpu-type=TimingSimpleCPU \
        --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_rr${rr}.log" 2>&1
done


echo "=========================================================="
echo "Part 3: Bad score threshold (1 vs 10) on random access"
echo "=========================================================="

for bs in 1 10; do
    echo ">>> Running random with bad_score = $bs..."
    BO_ENABLE=1 BO_BADSCORE=$bs \
    $GEM5/build/X86/gem5.opt --outdir="$OUT/random_badscore${bs}" "$MY_SE" \
        --caches --l2cache --cpu-type=TimingSimpleCPU \
        --cmd="$BENCH" --options="random 16 16" > "$OUT/random_badscore${bs}.log" 2>&1
done

echo "Parameter sweeps complete! Results saved in $OUT"
