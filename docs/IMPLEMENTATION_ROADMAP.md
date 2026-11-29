# Roadmap
M0 documentation (current). M1 Python package, locked dependencies, CLI, analytic signal generators, FFT/RMS/pitch/THD/latency, pytest positive and negative fixtures; no production DSP changes. Exit: fresh install and reproducible self-tests on Mac/Windows, JSON report, nonzero failure status.
M2 independent transfer, alias/reference convergence, stereo, dynamics and decay analyzers; validate numerical methods and uncertainty. Exit: known correct and deliberately defective fixtures discriminate reliably.
M3 C/C++ render contract and mock adapter; integrate Paula's Revenge only with separate permission. Preserve existing tests and map product audit IDs to test IDs.
M4 isolated compiled plugin workers and validators, compatibility matrix, state and automation testing.
M5 versioned baselines, regression comparison, CI fast/extended jobs, report artifacts; require review for baseline promotion.
M6 dashboard over stable result schema; spectra, graphs, audio artifacts, before/after comparisons. No duplicate math in UI.
M7 hardware loopback and embedded adapters, calibrated interface and safe voltage tests for Mutator.
At each milestone: plan, reviewable commits, tests, commands, artifacts, limitations, owner review. Claude starts M1 only; do not implement future milestones until previous exit criteria reviewed.
