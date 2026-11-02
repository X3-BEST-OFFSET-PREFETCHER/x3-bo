#!/bin/bash
# run_e5_sweep.sh: sweeps BOP parameters using my_se.py

GEM5=/gem5
MY_SE=$GEM5/configs/deprecated/example/my_se.py
OUT=/work/results
BENCH=/work/bench/bench

mkdir -p "$OUT"

# 1. Paper settings: bad_score 1, rr_size 256, 52 offsets, no neg, no delay queue
echo "Running paper-like settings..."
BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/seq_paperlike" "$MY_SE" \
  --caches --l2cache --cpu-type=TimingSimpleCPU \
  --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_paperlike.log" 2>&1

BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/stride3_paperlike" "$MY_SE" \
  --caches --l2cache --cpu-type=TimingSimpleCPU \
  --cmd="$BENCH" --options="stride3 16 6" > "$OUT/stride3_paperlike.log" 2>&1

# 2. RR size sweep on seq
for rr in 32 64 128 256; do
  echo "Running seq with rr_size=$rr..."
  BO_ENABLE=1 BO_RRSIZE=$rr \
  $GEM5/build/X86/gem5.opt --outdir="$OUT/seq_rr${rr}" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_rr${rr}.log" 2>&1
done

# 3. Bad score threshold on random
for bs in 1 10; do
  echo "Running random with bad_score=$bs..."
  BO_ENABLE=1 BO_BADSCORE=$bs \
  $GEM5/build/X86/gem5.opt --outdir="$OUT/random_badscore${bs}" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="random 16 16" > "$OUT/random_badscore${bs}.log" 2>&1
done

echo "Parameter sweeps done."
