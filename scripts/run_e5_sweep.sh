#!/bin/bash
# Run inside container: bash /work/scripts/run_e5_sweep.sh
GEM5=${GEM5:-/gem5}
MY_SE=$GEM5/configs/deprecated/example/my_se.py
OUT=${OUT:-/work/results}
BENCH=${BENCH:-/work/bench/bench}
mkdir -p "$OUT"

echo "=== E5.1: Paper-like configuration vs gem5 defaults ==="
# Paper-like settings: bad_score=1, rr_size=256, offset_list_size=52, neg=0, delay_queue=0
echo "Running paper-like configuration for seq..."
BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/seq_paperlike" "$MY_SE" \
  --caches --l2cache --cpu-type=TimingSimpleCPU \
  --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_paperlike.log" 2>&1

echo "Running paper-like configuration for stride3..."
BO_ENABLE=1 BO_BADSCORE=1 BO_RRSIZE=256 BO_NOFFSETS=52 BO_NEG=0 BO_DELAYQ=0 \
$GEM5/build/X86/gem5.opt --outdir="$OUT/stride3_paperlike" "$MY_SE" \
  --caches --l2cache --cpu-type=TimingSimpleCPU \
  --cmd="$BENCH" --options="stride3 16 6" > "$OUT/stride3_paperlike.log" 2>&1

echo "=== E5.2: RR Table Size Sweep (32, 64, 128, 256) on seq ==="
for rr in 32 64 128 256; do
  echo "Running seq with rr_size=$rr..."
  BO_ENABLE=1 BO_RRSIZE=$rr \
  $GEM5/build/X86/gem5.opt --outdir="$OUT/seq_rr${rr}" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="seq 16 2" > "$OUT/seq_rr${rr}.log" 2>&1
done

echo "=== E5.3: Bad Score Threshold Sweep (1 vs 10) on random ==="
for bs in 1 10; do
  echo "Running random with bad_score=$bs..."
  BO_ENABLE=1 BO_BADSCORE=$bs \
  $GEM5/build/X86/gem5.opt --outdir="$OUT/random_badscore${bs}" "$MY_SE" \
    --caches --l2cache --cpu-type=TimingSimpleCPU \
    --cmd="$BENCH" --options="random 16 16" > "$OUT/random_badscore${bs}.log" 2>&1
done

echo "=== E5 complete ==="
