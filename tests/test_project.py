"""Small development checks; no gem5 installation needed."""
import contextlib
import csv
import io
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "tests/.build"
BUILD.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
import run

class ResultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=BUILD)
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name)

    def fixture(self, workload, pf):
        path = self.output / f"{workload}_{pf}"
        path.mkdir()
        (path / "run.log").write_text("ROI_BEGIN tick=100\nROI_END tick=200\nchecksum=42\nBENCHMARK_OK\n")
        (path / "config.ini").write_text(
            "[system.l2]\nprefetcher=" + ("Null\n" if pf=="none" else "system.l2.prefetcher\n[system.l2.prefetcher]\ntype=BOPPrefetcher\n"))
        stats = "simTicks 100\nsimSeconds " + ("2" if pf=="none" else "1")
        stats += "\nsystem.l2.demandMisses::total 10\nsystem.l2.demandMissRate::total 0.5\n"
        if pf=="bop":
            stats += "system.l2.prefetcher.pfIssued 10\nsystem.l2.prefetcher.pfUseful 8\nsystem.l2.prefetcher.accuracy 0.8\n"
        (path / "roi_stats.txt").write_text(
            "---------- Begin Simulation Statistics ----------\n"+stats+"---------- End Simulation Statistics ----------\n")
        return path

    def matrix(self):
        for workload in run.WORKLOADS:
            for pf in run.PREFETCHERS:
                self.fixture(workload,pf)

    def test_six_rows_and_speedup(self):
        self.matrix()
        run.save_summary(self.output)
        with (self.output / "summary.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows),6)
        self.assertEqual(rows[1]["speedup"],"2.0")
        self.assertEqual(rows[0]["accuracy"],"NA")

    def test_failed_validation_preserves_summary(self):
        (self.output / "summary.csv").write_text("previous")
        with self.assertRaises(OSError):
            run.save_summary(self.output)
        self.assertEqual((self.output / "summary.csv").read_text(),"previous")

    def test_checksum_mismatch(self):
        self.matrix()
        path=self.output / "seq_bop/run.log"
        path.write_text(path.read_text().replace("checksum=42","checksum=43"))
        with self.assertRaisesRegex(ValueError,"checksums"):
            run.summarize(self.output)

    def test_boundaries_and_normal_exit_required(self):
        path=self.fixture("seq","none")
        log=path / "run.log"
        original=log.read_text()
        for line in ["ROI_BEGIN tick=100","ROI_END tick=200","checksum=42","BENCHMARK_OK"]:
            log.write_text(original.replace(line,""))
            with self.assertRaises(ValueError):
                run.read_run(path,"none")

    def test_ticks_and_prefetcher_checked(self):
        path=self.fixture("seq","none")
        log=path / "run.log"
        log.write_text(log.read_text().replace("tick=200","tick=201"))
        with self.assertRaisesRegex(ValueError,"duration"):
            run.read_run(path,"none")
        log.write_text(log.read_text().replace("tick=201","tick=200"))
        (path / "config.ini").write_text("[system.l2]\nprefetcher=system.l2.prefetcher\n")
        with self.assertRaisesRegex(ValueError,"baseline"):
            run.read_run(path,"none")

    def test_measurement_sequence(self):
        # Execute the configuration's measurement section using a fake gem5.
        code=(ROOT / "config.py").read_text().split("# Initialization trains")[1]
        code="# Initialization trains"+code
        (self.output / "stats.txt").write_text("kernel dump")
        m5=Mock()
        m5.options.outdir=str(self.output)
        m5.simulate.side_effect=[
            Mock(getCause=lambda:"workbegin"), Mock(getCause=lambda:"workend"),
            Mock(getCause=lambda:"exiting with last active thread context",getCode=lambda:0)]
        m5.curTick.side_effect=[100,200]
        with contextlib.redirect_stdout(io.StringIO()):
            exec(code,{"m5":m5,"Path":Path})
        self.assertEqual((self.output / "roi_stats.txt").read_text(),"kernel dump")
        m5.stats.reset.assert_called_once()
        m5.stats.dump.assert_called_once()

    def test_simulator_failure_stops_before_summary(self):
        gem5 = self.output / "gem5"
        for name in ["build/X86/gem5.opt", "util/m5/build/x86/out/libm5.a"]:
            path = gem5 / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture")
        header = gem5 / "include/gem5/m5ops.h"
        header.parent.mkdir(parents=True)
        header.write_text("fixture")
        output = self.output / "new-run"
        with patch.object(run.subprocess, "check_output", return_value="test version") as query, \
             patch.object(run.subprocess, "run", side_effect=[None, subprocess.CalledProcessError(1, "gem5")]) as execute:
            with self.assertRaises(subprocess.CalledProcessError):
                run.simulate(gem5, output)
        self.assertEqual(execute.call_count, 2)  # Build, then first simulator run only.
        self.assertIn(str(gem5 / "include"), execute.call_args_list[0].args[0])
        self.assertEqual(query.call_args_list[0].args[0][-1], "--build-info")
        self.assertFalse((output / "summary.csv").exists())

class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("gcc"):
            raise unittest.SkipTest("gcc unavailable")
        cls.temp=tempfile.TemporaryDirectory(dir=BUILD)
        cls.binary=Path(cls.temp.name) / "bench.exe"
        subprocess.run(["gcc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        str(ROOT / "bench.c"),"-o",str(cls.binary)],check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_three_checksums(self):
        n=1048576//8
        expected={"seq":n*(n-1),"stride3":2*sum(range(0,n,24))}
        x=12345
        total=0
        for _ in range(2*(n//8)):
            x=(x*6364136223846793005+1442695040888963407)&((1<<64)-1)
            total+=(x>>20)%n
        expected["random"]=total
        for mode,value in expected.items():
            output=subprocess.check_output([str(self.binary),mode,"1","2"],text=True)
            self.assertEqual(output.strip(),f"checksum={value}")

    def test_reject_invalid_arguments(self):
        for args in [("bad",),("seq","0"),("seq","-1"),("seq","1","0"),("seq","abc"),
                     ("seq","18446744073709551615"),("seq","1","1","extra")]:
            result=subprocess.run([str(self.binary),*args],capture_output=True)
            self.assertEqual(result.returncode,2)
