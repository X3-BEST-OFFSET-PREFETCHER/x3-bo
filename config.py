"""Set up the simulated computer and measure the benchmark's main loop."""

import argparse
from pathlib import Path

import m5
from m5.objects import (
    System,
    Root,
    SrcClockDomain,
    VoltageDomain,
    AddrRange,
    TimingSimpleCPU,
    Cache,
    L2XBar,
    SystemXBar,
    MemCtrl,
    DDR3_1600_8x8,
    Process,
    SEWorkload,
    BOPPrefetcher,
)


parser = argparse.ArgumentParser()
parser.add_argument("--cmd", required=True)
parser.add_argument("--options", required=True)
parser.add_argument(
    "--l2-hwp-type",
    choices=["none", "bop"],
    default="none",
)
args = parser.parse_args()


# Timing mode lets memory requests and CPU stalls take simulated time.
system = System()
system.voltage_domain = VoltageDomain()
system.clk_domain = SrcClockDomain(
    clock="2GHz",
    voltage_domain=system.voltage_domain,
)
system.mem_mode = "timing"
system.mem_ranges = [AddrRange("512MiB")]
system.cache_line_size = 64
system.exit_on_work_items = True

system.cpu = TimingSimpleCPU()


# Separate L1 instruction/data caches feed a shared L2 cache.
system.cpu.icache = Cache(
    size="32KiB",
    assoc=2,
    tag_latency=2,
    data_latency=2,
    response_latency=2,
    mshrs=4,
    tgts_per_mshr=20,
)
system.cpu.dcache = Cache(
    size="64KiB",
    assoc=2,
    tag_latency=2,
    data_latency=2,
    response_latency=2,
    mshrs=4,
    tgts_per_mshr=20,
)

system.l2bus = L2XBar()
system.l2 = Cache(
    size="2MiB",
    assoc=8,
    tag_latency=20,
    data_latency=20,
    response_latency=20,
    mshrs=20,
    tgts_per_mshr=12,
)
system.membus = SystemXBar()


# Connect the path: CPU -> L1 caches -> L2 bus -> L2 -> memory bus.
system.cpu.icache_port = system.cpu.icache.cpu_side
system.cpu.dcache_port = system.cpu.dcache.cpu_side

system.cpu.icache.mem_side = system.l2bus.cpu_side_ports
system.cpu.dcache.mem_side = system.l2bus.cpu_side_ports
system.l2.cpu_side = system.l2bus.mem_side_ports

system.l2.mem_side = system.membus.cpu_side_ports
system.system_port = system.membus.cpu_side_ports


# X86 also needs interrupt and page-table walker connections.
system.cpu.createInterruptController()
system.cpu.interrupts[0].pio = system.membus.mem_side_ports
system.cpu.interrupts[0].int_requestor = system.membus.cpu_side_ports
system.cpu.interrupts[0].int_responder = system.membus.mem_side_ports
system.cpu.mmu.connectWalkerPorts(
    system.membus.cpu_side_ports,
    system.membus.cpu_side_ports,
)

system.mem_ctrl = MemCtrl(dram=DDR3_1600_8x8())
system.mem_ctrl.dram.range = system.mem_ranges[0]
system.mem_ctrl.port = system.membus.mem_side_ports


# Use gem5 defaults; only the presence of the L2 prefetcher changes.
if args.l2_hwp_type == "bop":
    system.l2.prefetcher = BOPPrefetcher()

system.workload = SEWorkload.init_compatible(args.cmd)
system.cpu.workload = Process(
    cmd=[args.cmd] + args.options.split(),
    executable=args.cmd,
)
system.cpu.createThreads()

root = Root(full_system=False, system=system)


# Initialization trains cache/prefetcher state, but is excluded from counters.
m5.instantiate()

event = m5.simulate()
if event.getCause() != "workbegin":
    raise RuntimeError("Expected kernel start, got " + event.getCause())

print(f"ROI_BEGIN tick={m5.curTick()}", flush=True)
m5.stats.reset()


# Run until the benchmark reaches its end marker.
event = m5.simulate()
if event.getCause() != "workend":
    raise RuntimeError("Expected kernel end, got " + event.getCause())

print(f"ROI_END tick={m5.curTick()}", flush=True)
m5.stats.dump()

# Save this dump before gem5 writes any later exit statistics.
out = Path(m5.options.outdir)
(out / "roi_stats.txt").write_bytes((out / "stats.txt").read_bytes())


# Let the program print its checksum and finish normally.
event = m5.simulate()
if (
    event.getCause() != "exiting with last active thread context"
    or event.getCode() != 0
):
    raise RuntimeError("Benchmark failed: " + event.getCause())

print("BENCHMARK_OK", flush=True)
