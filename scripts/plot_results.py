#!/usr/bin/env python3
import os
import sys
import glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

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

def get_stat(st, candidates, default=0.0):
    for c in candidates:
        if c in st:
            try:
                return float(st[c])
            except ValueError:
                return default
    return default

def plot_e2(results_dir, output_dir):
    workloads = ['seq', 'stride3', 'random']
    prefetchers = ['none', 'TaggedPrefetcher', 'StridePrefetcher', 'BOPPrefetcher']
    labels = ['None', 'Tagged', 'Stride', 'Best-Offset (BOP)']

    data_speedup = {w: [] for w in workloads}
    data_miss_rate = {w: [] for w in workloads}
    data_coverage = {w: [] for w in workloads}
    data_accuracy = {w: [] for w in workloads}

    for w in workloads:
        base_st = read_stats(os.path.join(results_dir, f"{w}_none", 'stats.txt'))
        base_time = get_stat(base_st, ['simSeconds', 'sim_seconds'], default=1.0)

        for p in prefetchers:
            st = read_stats(os.path.join(results_dir, f"{w}_{p}", 'stats.txt'))
            t = get_stat(st, ['simSeconds', 'sim_seconds'], default=base_time)
            speedup = base_time / t if t > 0 else 1.0
            miss_rate = get_stat(st, ['system.l2.overallMissRate::total', 'system.l2.overall_miss_rate::total'])
            cov = get_stat(st, ['system.l2.prefetcher.coverage', 'system.l2.prefetcher.pf_coverage'])
            acc = get_stat(st, ['system.l2.prefetcher.accuracy', 'system.l2.prefetcher.pf_accuracy'])

            data_speedup[w].append(speedup)
            data_miss_rate[w].append(miss_rate)
            data_coverage[w].append(cov)
            data_accuracy[w].append(acc)

    # Plot 1: Speedup
    fig, ax = plt.subplots(figsize=(9, 5))
    x = np.arange(len(workloads))
    width = 0.18
    for i, p_label in enumerate(labels):
        vals = [data_speedup[w][i] for w in workloads]
        rects = ax.bar(x + (i - 1.5) * width, vals, width, label=p_label)
        for r in rects:
            h = r.get_height()
            if h > 0:
                ax.annotate(f'{h:.2f}', xy=(r.get_x() + r.get_width() / 2, h),
                            xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)

    ax.set_ylabel('Speedup (vs Baseline None)')
    ax.set_title('E2: Speedup Comparison Across L2 Prefetchers (TimingSimpleCPU)')
    ax.set_xticks(x)
    ax.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)', 'Random (random)'])
    ax.axhline(1.0, color='gray', linestyle='--', linewidth=0.8)
    ax.legend()
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e2_speedup.png'), dpi=200)
    plt.close()

    # Plot 2: Miss Rate
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, p_label in enumerate(labels):
        vals = [data_miss_rate[w][i] * 100.0 for w in workloads]
        ax.bar(x + (i - 1.5) * width, vals, width, label=p_label)
    ax.set_ylabel('L2 Miss Rate (%)')
    ax.set_title('E2: L2 Cache Miss Rate Across Prefetchers')
    ax.set_xticks(x)
    ax.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)', 'Random (random)'])
    ax.legend()
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e2_miss_rate.png'), dpi=200)
    plt.close()

def plot_e5(results_dir, output_dir):
    # E5: RR size sweep for seq
    rr_sizes = [32, 64, 128, 256]
    base_st = read_stats(os.path.join(results_dir, 'seq_none', 'stats.txt'))
    base_time = get_stat(base_st, ['simSeconds', 'sim_seconds'], default=1.0)
    
    speedups = []
    for rr in rr_sizes:
        st = read_stats(os.path.join(results_dir, f"seq_rr{rr}", 'stats.txt'))
        t = get_stat(st, ['simSeconds', 'sim_seconds'], default=base_time)
        speedups.append(base_time / t if t > 0 else 1.0)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.plot(rr_sizes, speedups, marker='o', color='#2b5c8f', linewidth=2, markersize=8)
    ax.set_xlabel('Recent Requests (RR) Table Entries per Bank')
    ax.set_ylabel('Speedup (vs Baseline None)')
    ax.set_title('E5: Impact of RR Table Size on Sequential Workload')
    ax.set_xticks(rr_sizes)
    ax.grid(True, linestyle=':', alpha=0.6)
    for x, y in zip(rr_sizes, speedups):
        ax.annotate(f'{y:.3f}x', (x, y), textcoords="offset points", xytext=(0, 8), ha='center', weight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e5_rr_sweep.png'), dpi=200)
    plt.close()

def main():
    results_dir = sys.argv[1] if len(sys.argv) > 1 else 'results'
    output_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(results_dir, 'plots')
    os.makedirs(output_dir, exist_ok=True)
    plot_e2(results_dir, output_dir)
    plot_e5(results_dir, output_dir)
    print(f"Plots saved to {output_dir}")

if __name__ == '__main__':
    main()
