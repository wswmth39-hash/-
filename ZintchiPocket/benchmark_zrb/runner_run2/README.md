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

## Keeping it running (cloud container)
- `start.sh` is idempotent: it starts local Ollama (models in `/opt/ollama/models`), the queue, and the checkpoint loop.
  Run it after any worker restart. Processes die on restart; files in `/opt` survive.
- Finished runs are committed to `../run2/` the moment they pass the check (96 records, no zero-token record).
- `checkpoint.sh` pushes each unfinished run to `../run2_wip/<label>/` every 20 minutes (records + a consistent copy of its database).
  On a brand-new container: install Ollama 0.40.21 and the three models, rebuild `/opt/zrb` from this folder and the 820060b snapshot,
  copy `run2_wip/<label>/*` into `/opt/zrb/work/<label>/`, then `start.sh`. The run resumes at the next unfinished problem
  (the resume point is logged). Files in `run2_wip` are partial and are never used in the analysis.

## Resume safety (added 06:55 UTC, after the second worker restart)
- After every finished step (a problem record, or a learning-feedback step) the runner saves a consistent copy of the run's
  database tagged with (records, feedback steps). On resume it restores that copy only if the tags match the logs exactly,
  so an interrupted step leaves no partial state and its learning updates are never applied twice. Each resume says in
  `<label>_resume.log` whether the database was restored or used as found, and why.
- First resume of `dro` (before this existed): checked by file times. The last record and the last database write are
  both at 06:16:32, so the interrupted problem wrote nothing. That is recorded in the resume log.
- Observed: the container stops shortly after the session goes idle and runs only while the session is active.
  Lost time is only the interrupted problem; no result is reused from a different run.
