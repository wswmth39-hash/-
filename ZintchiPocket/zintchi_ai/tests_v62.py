# -*- coding: utf-8 -*-
"""Tests for priorities, knowledge transfer and the evolution control center (no language model: scripted fakes).
Run: python -m zintchi_ai.tests_v62"""
import os
import shutil
import tempfile
import time

from . import aimon
from . import priorities as PR
from . import skillfactory as SF
from . import tests_v60 as V60
from . import tests_v61 as V61
from .codevo import CodeEvolution
from .core import Core
from .devteam import DevTeam
from .memory2 import Memory2


def run(verbose=True):
    tmp = tempfile.mkdtemp(prefix="zai_v62_")
    cwd = os.getcwd()
    os.chdir(tmp)
    ok = [0]

    def check(cond, what):
        if not cond:
            raise AssertionError("فشل (الأولويات/المعرفة/المركز): " + what)
        ok[0] += 1
        if verbose:
            print("  ✓", what)
    try:
        _run(check, tmp)
    finally:
        os.chdir(cwd)
        shutil.rmtree(tmp, ignore_errors=True)
    return ok[0]


def _run(check, tmp):
    c = Core(host=None, path="v62.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    c.mem2 = Memory2(c)
    c.skillf = SF.SkillFactory(c, llm=V60.FakeLLM(), make_solver=V60.fake_solver(True, 0.34))
    root = V61.toy(os.path.join(tmp, "proj"))
    cv = CodeEvolution(c, root=root, backup_dir=os.path.join(tmp, "bkc"), timeout=120)
    cv.smoke_enabled = False
    c.devteam = DevTeam(c, llm=V61.FakeLLM(), codevo=cv)

    # ---------- priorities: measured signals only ----------
    check(PR.rank(c) == [], "nothing measured yet → no priorities (no invented work)")
    V60.only_clock(c.skillf)
    st = c.skillf.st.kv_get("skill_family_stats")
    st["clock"] = {"acc": 0.5, "n": 6}
    c.st.kv_set("skill_family_stats", st)
    V61.failures(c, 3, os.path.join(root, "zintchi_ai", "calc.py"))
    c.st.kv_set("reason_recent", [{"ts": time.time(), "type": "table", "verified": False, "cands": []} for _ in range(3)])
    items = PR.rank(c)
    kinds = [x["type"] for x in items]
    check(kinds[0] == "fix" and "skill" in kinds and "reliability" in kinds,
          "ranked: repeated real error first, then the measured skill gap and the unreliable reasoning type (%s)" % kinds)
    check(all(x["why"] and x["score"] > 0 for x in items), "every priority carries its measured reason and a positive score")
    check(not any(x["target"] in ("weekday", "roman") for x in items), "families measured as solved are not listed")
    check(PR.task_priority(items, "devteam") == 4 and PR.task_priority(items, "skill_factory") == 3 and PR.task_priority([], "x") == 2,
          "the owner of the top item gets the highest scheduler priority")
    for _ in range(8):
        r = c.devteam.step()
        if r.get("state") in ("applied", "rejected", "failed"):
            break
    check(r.get("state") == "applied" and not [x for x in PR.rank(c) if x["type"] == "fix"], "a fixed error leaves the priority list")

    # ---------- knowledge transfer ----------
    c.skillf.run_until(80)
    lib = c.skillf.library()
    check(len(lib) == 1, "the skill was acquired (fake model and solver)")
    hits = c.mem2.recall("what time is it after adding 95 minutes to a clock time", k=5)
    check(any("add_minutes" in h["title"] for h in hits), "an acquired skill becomes shared knowledge other agents can recall")
    pid = lib[0]["id"]
    for i in range(SF.RETIRE_MIN_USES):
        c.skillf.record_use(["add_minutes"], False)
    hits = c.mem2.recall("what time is it after adding 95 minutes to a clock time", k=5)
    check(c.skillf.row(pid)["state"] == "retired" and not any("add_minutes" in h["title"] for h in hits),
          "a retired skill is marked outdated and no longer offered to any agent")
    r = c.mem2.put("procedural", "Late fees are charged per started week", "test", tags=["rtype:compute", "lesson:candidate"])
    check(any(h["id"] == r["id"] for h in c.mem2.recall("late fees per started week", k=5)), "an untested lesson is recallable (marked experimental)")
    c.st.exec("UPDATE knowledge SET tags=REPLACE(tags, '\"lesson:candidate\"', '\"lesson:rejected\"') WHERE id=?", (r["id"],))
    check(not any(h["id"] == r["id"] for h in c.mem2.recall("late fees per started week", k=5)),
          "a lesson rejected by its own test is never injected into any agent's context")

    # ---------- control center: real records only ----------
    V = aimon.evolution_view(c)
    check(len(V["roles"]) >= 27 and V["roles"][0]["depth"] == 0, "control center lists every role with its hierarchy")
    check(V["skills"]["by_state"].get("retired") == 1 and V["dev"]["by_state"].get("applied") == 1, "skills and developer states come from their tables")
    check(any(a["kind"] == "skills" for a in V["auto"]) and any(a["kind"] == "code_evolution" for a in V["auto"]), "autonomous activity is read from the log")
    check(V["growth"] and V["growth"][-1]["n"] >= 1, "knowledge growth is counted from stored items")
    c2 = Core(host=None, path="empty.db", online=False, llm=False, inbox="inbox", backup_dir="bk", workers=1, code_evo=False, bench=False)
    V2 = aimon.evolution_view(c2)
    check(not (V2["skills"] or {}).get("by_state") and not (V2["skills"] or {}).get("recent") and not (V2["dev"] or {}).get("by_state") and
          all(g["acc"] is None for g in (V2["skills"] or {}).get("gaps", [])) and V2["priorities"] == [] and V2["auto"] == [] and
          all(r["measure"] is None for r in V2["roles"]), "an empty system shows empty sections, not fake counters")


if __name__ == "__main__":
    print("✅ %d فحص" % run())
