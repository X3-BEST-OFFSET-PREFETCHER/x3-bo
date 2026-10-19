#!/usr/bin/env python3
import glob
import os
import sys

def read_stats(path):
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, 'r', errors='ignore') as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2:
                out[parts[0]] = parts[1]
    return out

def get_stat(st, candidates, default='NA'):
    for c in candidates:
        if c in st:
            return st[c]
    return default

def main():
    results_dir = sys.argv[1] if len(sys.argv) > 1 else 'results'
    runs = {}
    pattern = os.path.join(results_dir, '*/')
    for d in sorted(glob.glob(pattern)):
        run_name = os.path.basename(d.rstrip('/'))
        stats_path = os.path.join(d, 'stats.txt')
        if os.path.isfile(stats_path):
            runs[run_name] = read_stats(stats_path)

    metrics = [
        ('simSeconds', ['simSeconds', 'sim_seconds']),
        ('l2Misses', ['system.l2.overallMisses::total', 'system.l2.overall_misses::total', 'system.l2.demandMisses::total']),
        ('l2MissRate', ['system.l2.overallMissRate::total', 'system.l2.overall_miss_rate::total', 'system.l2.demandMissRate::total']),
        ('pfIssued', ['system.l2.prefetcher.pfIssued', 'system.l2.prefetcher.pf_issued', 'system.l2.prefetcher.numPfIssued']),
        ('pfUseful', ['system.l2.prefetcher.pfUseful', 'system.l2.prefetcher.pf_useful', 'system.l2.prefetcher.numPfUseful']),
        ('accuracy', ['system.l2.prefetcher.accuracy', 'system.l2.prefetcher.pf_accuracy']),
        ('coverage', ['system.l2.prefetcher.coverage', 'system.l2.prefetcher.pf_coverage'])
    ]

    header = ['run', 'speedup_vs_none'] + [m[0] for m in metrics]
    print(','.join(header))

    for name, st in sorted(runs.items()):
        # Workload baseline is <workload>_none
        workload = name.rsplit('_', 1)[0]
        base = runs.get(f"{workload}_none", {})
        
        sim_sec = get_stat(st, ['simSeconds', 'sim_seconds'], None)
        base_sim_sec = get_stat(base, ['simSeconds', 'sim_seconds'], None)
        
        speedup = 'NA'
        if sim_sec and base_sim_sec:
            try:
                val = float(base_sim_sec) / float(sim_sec)
                speedup = f"{val:.3f}"
            except (ValueError, ZeroDivisionError):
                speedup = 'NA'

        row = [name, speedup]
        for _, keys in metrics:
            row.append(str(get_stat(st, keys, 'NA')))
        print(','.join(row))

if __name__ == '__main__':
    main()
