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
    labels = ['None (Baseline)', 'Tagged', 'Stride', 'Best-Offset (BOP)']
    colors = ['#7f7f7f', '#e377c2', '#ff7f0e', '#1f77b4']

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
    width = 0.20
    for i, p_label in enumerate(labels):
        vals = [data_speedup[w][i] for w in workloads]
        rects = ax.bar(x + (i - 1.5) * width, vals, width, label=p_label, color=colors[i])
        for r in rects:
            h = r.get_height()
            if h > 0:
                ax.annotate(f'{h:.2f}x', xy=(r.get_x() + r.get_width() / 2, h),
                            xytext=(0, 4), textcoords="offset points", ha='center', va='bottom', fontsize=8, weight='bold')

    ax.set_ylabel('Speedup (vs Baseline None)', fontsize=11)
    ax.set_title('E2: Execution Speedup across L2 Prefetchers (TimingSimpleCPU)', fontsize=12, weight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)', 'Random (random)'], fontsize=10)
    ax.axhline(1.0, color='black', linestyle='--', linewidth=0.9, alpha=0.7)
    ax.legend(frameon=True)
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e2_speedup.png'), dpi=200)
    plt.close()

    # Plot 2: Miss Rate
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, p_label in enumerate(labels):
        vals = [data_miss_rate[w][i] * 100.0 for w in workloads]
        rects = ax.bar(x + (i - 1.5) * width, vals, width, label=p_label, color=colors[i])
        for r in rects:
            h = r.get_height()
            if h > 0:
                ax.annotate(f'{h:.1f}%', xy=(r.get_x() + r.get_width() / 2, h),
                            xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8)
    ax.set_ylabel('L2 Miss Rate (%)', fontsize=11)
    ax.set_title('E2: L2 Cache Miss Rate Across Prefetchers', fontsize=12, weight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)', 'Random (random)'], fontsize=10)
    ax.legend(frameon=True)
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e2_miss_rate.png'), dpi=200)
    plt.close()

    # Plot 3: Accuracy vs Coverage for seq and stride3
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    sub_prefs = prefetchers[1:]
    sub_labels = labels[1:]
    sub_colors = colors[1:]

    # Accuracy
    for i, p in enumerate(sub_prefs):
        vals = [data_accuracy[w][i+1] * 100.0 for w in ['seq', 'stride3']]
        rects = ax1.bar(np.arange(2) + (i - 1) * 0.25, vals, 0.25, label=sub_labels[i], color=sub_colors[i])
        for r in rects:
            h = r.get_height()
            ax1.annotate(f'{h:.1f}%', xy=(r.get_x() + r.get_width() / 2, h),
                         xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8, weight='bold')
    ax1.set_xticks(np.arange(2))
    ax1.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)'])
    ax1.set_ylabel('Prefetch Accuracy (%)')
    ax1.set_title('Prefetch Accuracy')
    ax1.legend()
    ax1.grid(axis='y', linestyle=':', alpha=0.6)

    # Coverage
    for i, p in enumerate(sub_prefs):
        vals = [data_coverage[w][i+1] * 100.0 for w in ['seq', 'stride3']]
        rects = ax2.bar(np.arange(2) + (i - 1) * 0.25, vals, 0.25, label=sub_labels[i], color=sub_colors[i])
        for r in rects:
            h = r.get_height()
            ax2.annotate(f'{h:.1f}%', xy=(r.get_x() + r.get_width() / 2, h),
                         xytext=(0, 3), textcoords="offset points", ha='center', va='bottom', fontsize=8, weight='bold')
    ax2.set_xticks(np.arange(2))
    ax2.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)'])
    ax2.set_ylabel('Prefetch Coverage (%)')
    ax2.set_title('Prefetch Coverage')
    ax2.legend()
    ax2.grid(axis='y', linestyle=':', alpha=0.6)

    plt.suptitle('E2: Prefetcher Efficiency (Accuracy vs Coverage)', fontsize=12, weight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e2_accuracy_coverage.png'), dpi=200)
    plt.close()

def plot_e5(results_dir, output_dir):
    # E5.1: RR size sweep for seq
    rr_sizes = [32, 64, 128, 256]
    base_st = read_stats(os.path.join(results_dir, 'seq_none', 'stats.txt'))
    base_time = get_stat(base_st, ['simSeconds', 'sim_seconds'], default=1.0)
    
    speedups = []
    miss_rates = []
    for rr in rr_sizes:
        st = read_stats(os.path.join(results_dir, f"seq_rr{rr}", 'stats.txt'))
        t = get_stat(st, ['simSeconds', 'sim_seconds'], default=base_time)
        speedups.append(base_time / t if t > 0 else 1.0)
        miss_rates.append(get_stat(st, ['system.l2.overallMissRate::total', 'system.l2.overall_miss_rate::total']) * 100.0)

    fig, ax1 = plt.subplots(figsize=(7, 4.5))
    ax2 = ax1.twinx()

    l1 = ax1.plot(rr_sizes, speedups, marker='o', color='#1f77b4', linewidth=2.5, markersize=8, label='Speedup')
    l2 = ax2.plot(rr_sizes, miss_rates, marker='s', color='#d62728', linewidth=2.5, markersize=8, linestyle='--', label='L2 Miss Rate (%)')

    ax1.set_xlabel('Recent Requests (RR) Table Entries per Bank', fontsize=11)
    ax1.set_ylabel('Speedup (vs Baseline)', color='#1f77b4', fontsize=11)
    ax2.set_ylabel('L2 Miss Rate (%)', color='#d62728', fontsize=11)
    ax1.set_title('E5: Impact of RR Table Size on Sequential Workload', fontsize=12, weight='bold')
    ax1.set_xticks(rr_sizes)
    ax1.grid(True, linestyle=':', alpha=0.6)

    lines = l1 + l2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc='center right')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e5_rr_sweep.png'), dpi=200)
    plt.close()

    # E5.2: Bad Score threshold sweep on random
    bs_vals = ['1', '10']
    st1 = read_stats(os.path.join(results_dir, 'random_badscore1', 'stats.txt'))
    st10 = read_stats(os.path.join(results_dir, 'random_badscore10', 'stats.txt'))
    
    pf_issued = [get_stat(st1, ['system.l2.prefetcher.pfIssued']), get_stat(st10, ['system.l2.prefetcher.pfIssued'])]
    acc = [get_stat(st1, ['system.l2.prefetcher.accuracy']) * 100.0, get_stat(st10, ['system.l2.prefetcher.accuracy']) * 100.0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4.2))
    ax1.bar(['bad_score = 1\n(Paper)', 'bad_score = 10\n(gem5 default)'], [v / 1e6 for v in pf_issued], color=['#ff7f0e', '#2ca02c'], width=0.45)
    ax1.set_ylabel('Prefetches Issued (Millions)')
    ax1.set_title('Wasted Traffic Suppression')
    for i, v in enumerate(pf_issued):
        ax1.annotate(f'{v/1e6:.2f}M', xy=(i, v/1e6), xytext=(0, 4), textcoords="offset points", ha='center', weight='bold')
    ax1.grid(axis='y', linestyle=':', alpha=0.6)

    ax2.bar(['bad_score = 1\n(Paper)', 'bad_score = 10\n(gem5 default)'], acc, color=['#ff7f0e', '#2ca02c'], width=0.45)
    ax2.set_ylabel('Accuracy (%)')
    ax2.set_title('Prefetch Accuracy under Random Access')
    for i, v in enumerate(acc):
        ax2.annotate(f'{v:.1f}%', xy=(i, v), xytext=(0, 4), textcoords="offset points", ha='center', weight='bold')
    ax2.grid(axis='y', linestyle=':', alpha=0.6)

    plt.suptitle('E5: Bad Score Threshold Study on Random Workload', fontsize=12, weight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e5_badscore_comparison.png'), dpi=200)
    plt.close()

    # E5.3: Paper-like vs gem5 defaults
    st_seq_def = read_stats(os.path.join(results_dir, 'seq_BOPPrefetcher', 'stats.txt'))
    st_seq_pap = read_stats(os.path.join(results_dir, 'seq_paperlike', 'stats.txt'))
    st_str_def = read_stats(os.path.join(results_dir, 'stride3_BOPPrefetcher', 'stats.txt'))
    st_str_pap = read_stats(os.path.join(results_dir, 'stride3_paperlike', 'stats.txt'))

    base_seq = get_stat(base_st, ['simSeconds'])
    base_str = get_stat(read_stats(os.path.join(results_dir, 'stride3_none', 'stats.txt')), ['simSeconds'])

    sp_def = [base_seq / get_stat(st_seq_def, ['simSeconds']), base_str / get_stat(st_str_def, ['simSeconds'])]
    sp_pap = [base_seq / get_stat(st_seq_pap, ['simSeconds']), base_str / get_stat(st_str_pap, ['simSeconds'])]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    x = np.arange(2)
    width = 0.3
    r1 = ax.bar(x - width/2, sp_pap, width, label='Paper-like Configuration', color='#bcbd22')
    r2 = ax.bar(x + width/2, sp_def, width, label='gem5 Defaults', color='#17becf')

    for r in r1:
        h = r.get_height()
        ax.annotate(f'{h:.2f}x', xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 4), textcoords="offset points", ha='center', weight='bold')
    for r in r2:
        h = r.get_height()
        ax.annotate(f'{h:.2f}x', xy=(r.get_x() + r.get_width()/2, h), xytext=(0, 4), textcoords="offset points", ha='center', weight='bold')

    ax.set_ylabel('Speedup (vs Baseline None)')
    ax.set_title('E5: Paper-like Configuration vs gem5 Defaults', fontsize=12, weight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(['Sequential (seq)', 'Stride-3 (stride3)'])
    ax.legend()
    ax.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'e5_paper_vs_gem5.png'), dpi=200)
    plt.close()

def main():
    results_dir = sys.argv[1] if len(sys.argv) > 1 else 'results'
    output_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(results_dir, 'plots')
    os.makedirs(output_dir, exist_ok=True)
    plot_e2(results_dir, output_dir)
    plot_e5(results_dir, output_dir)
    print(f"All plots saved to {output_dir}")

if __name__ == '__main__':
    main()
