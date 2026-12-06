# Z-RB run 2 — how it was run

Run 1 (previous container) was lost when that container was reclaimed: `baseline_current` finished (96/96), `dro` reached 90/96.
The `dro` learning state lived in a temp database that no longer exists, so `dro` could not be resumed and is re-run from the start.

Fixed for run 2, identical to run 1:
- Code: frozen snapshot `git archive 820060b ZintchiPocket` outside the repo (`/opt/zrb/bench_snapshot`). Development never touches it.
- Problems: regenerated from the snapshot; all 96 questions and answers match run 1's raw records exactly.
- Ollama 0.40.21, CPU only, 4 cores, ~15.7 GB RAM, no GPU (same as run 1).
- Model weight blobs: 0.8b `889ea3b9143c`, 2b `e8bf47d40c5b`, 4b `a9d0a3e1d8c9` (same as run 1).
- Order of runs: as pre-registered.

Differences (deviations, recorded):
1. `run_rb2.py` keeps each run's database and logs in a persistent folder and resumes at the interrupted problem after a worker restart. Each resume point is in `<label>_resume.log`. Finished problems are never re-solved.
2. A run is accepted only if it has 96 records and no record with zero model tokens (guards against Ollama being down).
3. `baseline_current` (run 1) is still the H1 reference; `baseline_current_r2` (run 2) measures run-to-run variance, now also across containers.
4. Run 1's partial `dro` (90/96) and the stopped untraced `dro` are kept in `../run1_partial/` and are not used in any comparison.
