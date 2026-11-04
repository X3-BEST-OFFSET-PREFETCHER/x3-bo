# Simulation results

run/ is created by python3 run.py --gem5 /path/to/gem5. It will contain six kernel-only runs and one summary.csv after successful validation. It is not present until the experiments run.

historical/ contains six earlier baseline/BOP runs, including array initialization in their measurements. Their original names use BOPPrefetcher rather than bop. They cannot be passed to the new kernel-only summarizer, and must not be presented as freshly generated results.

Historical evidence was recovered from commit 283d842; the complete pre-simplification project is preserved in archive/previous-project.zip.

verified-lab/ contains the six completed kernel-only runs returned from the Linux lab PC. They passed independent verification of raw metrics, ROI intervals, checksums and configurations. Use these results for the current report; run.py --summarize --output results/verified-lab validates the table locally without gem5.
