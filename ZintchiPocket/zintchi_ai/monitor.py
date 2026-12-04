# -*- coding: utf-8 -*-
"""مراقبة الموارد (RAM / GPU / المعالج) وقرار تشغيل المهام الثقيلة — مصمم لجهاز 16GB RAM + RTX 5060 (8GB)."""
import os
import shutil
import subprocess
import sys
import threading
import time


def ram():
    """(الإجمالي، المتاح) بالميغابايت — بدون مكتبات خارجية."""
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullExtendedVirtual", ctypes.c_ulonglong)]
            m = MS()
            m.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.ullTotalPhys // 2 ** 20, m.ullAvailPhys // 2 ** 20
        if os.path.exists("/proc/meminfo"):
            d = {}
            for line in open("/proc/meminfo"):
                k, v = line.split(":", 1)
                d[k] = int(v.split()[0])
            return d["MemTotal"] // 1024, d.get("MemAvailable", d.get("MemFree", 0)) // 1024
        if sys.platform == "darwin":
            tot = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) // 2 ** 20
            return tot, None
    except Exception:
        pass
    return None, None


def proc_rss():
    """ذاكرة البوت نفسه (ميغابايت)."""
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PMC(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                            ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            c = PMC()
            c.cb = ctypes.sizeof(PMC)
            ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb)
            return c.WorkingSetSize // 2 ** 20
        for line in open("/proc/self/status"):
            if line.startswith("VmRSS"):
                return int(line.split()[1]) // 1024
    except Exception:
        pass
    return None


_CPU = {"t": 0.0, "sys": None, "proc": None, "prev": None, "pprev": None}


def _sys_times():
    """(خامل، الإجمالي) لكل المعالج — لينكس /proc/stat، ويندوز GetSystemTimes. None لو ما ينعرف."""
    try:
        if os.name == "nt":
            import ctypes

            class FT(ctypes.Structure):
                _fields_ = [("lo", ctypes.c_ulong), ("hi", ctypes.c_ulong)]
            i, k, u = FT(), FT(), FT()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)):
                return None
            v = lambda f: (f.hi << 32) | f.lo          # noqa: E731
            return v(i), v(k) + v(u)                     # وقت النواة (kernel) يشمل الخامل
        if os.path.exists("/proc/stat"):
            with open("/proc/stat") as f:
                xs = [int(x) for x in f.readline().split()[1:]]
            return xs[3] + (xs[4] if len(xs) > 4 else 0), sum(xs)
    except Exception:
        pass
    return None


def cpu():
    """(نسبة استخدام المعالج للجهاز كله، نسبة البوت نفسه) — من الفرق بين قراءتين (كل 5 ثواني على الأقل)."""
    now = time.time()
    if now - _CPU["t"] < 5 and _CPU["sys"] is not None:
        return _CPU["sys"], _CPU["proc"]
    st = _sys_times()
    pt = (time.process_time(), now)
    if st and _CPU["prev"]:
        di, dt = st[0] - _CPU["prev"][0], st[1] - _CPU["prev"][1]
        if dt > 0:
            _CPU["sys"] = round(100.0 * (1 - di / dt), 1)
    if _CPU["pprev"]:
        dp, dw = pt[0] - _CPU["pprev"][0], pt[1] - _CPU["pprev"][1]
        if dw > 0:
            _CPU["proc"] = round(100.0 * dp / dw / (os.cpu_count() or 1), 1)
    _CPU["prev"], _CPU["pprev"], _CPU["t"] = st, pt, now
    return _CPU["sys"], _CPU["proc"]


_GPU = {"t": 0.0, "v": None}


def gpu():
    """حالة كرت الشاشة (NVIDIA) عن طريق nvidia-smi لو موجود."""
    if time.time() - _GPU["t"] < 15:
        return _GPU["v"]
    _GPU["t"] = time.time()
    exe = shutil.which("nvidia-smi")
    if not exe:
        _GPU["v"] = None
        return None
    try:
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        out = subprocess.run([exe, "--query-gpu=name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5, **kw).stdout.strip().splitlines()
        if out:
            nm, used, tot, util = [x.strip() for x in out[0].split(",")]
            _GPU["v"] = {"name": nm, "used": int(float(used)), "total": int(float(tot)), "util": int(float(util))}
    except Exception:
        _GPU["v"] = None
    return _GPU["v"]


class Resources:
    """حدود عملية: كم مهمة بنفس الوقت، ومتى نأجّل الثقيلة (اختبارات) أو النماذج اللغوية."""

    def __init__(s, max_workers=2, heavy_slots=1, llm_slots=1, min_free_mb=1200, min_free_llm_mb=2500):
        s.max_workers, s.min_free_mb, s.min_free_llm_mb = max_workers, min_free_mb, min_free_llm_mb
        s.heavy = threading.Semaphore(heavy_slots)
        s.llm = threading.Semaphore(llm_slots)
        s.heavy_slots, s.llm_slots = heavy_slots, llm_slots
        s.deferred = 0
        s.deferred_low = 0
        s.cpu = os.cpu_count() or 2

    CPU_HIGH = 85.0

    def snapshot(s):
        tot, av = ram()
        cs, cp = cpu()
        return {"ram_total": tot, "ram_free": av, "proc_mb": proc_rss(), "gpu": gpu(), "cpu": s.cpu, "cpu_sys": cs, "cpu_proc": cp,
                "workers": s.max_workers, "active_workers": s.target_workers(), "deferred": s.deferred, "deferred_low": s.deferred_low,
                "pressure": s.pressure()}

    def pressure(s):
        """ضغط على الجهاز؟ (ذاكرة قليلة أو المعالج فوق 85%) — وقتها المهام قليلة الأولوية تتأجل."""
        _, av = ram()
        cs, _ = cpu()
        why = []
        if av is not None and av < s.min_free_mb:
            why.append("ذاكرة متاحة %d MB" % av)
        if cs is not None and cs > s.CPU_HIGH:
            why.append("المعالج %.0f%%" % cs)
        return "، ".join(why)

    def target_workers(s):
        """العمّال الفعّالين: كلهم عادةً، وواحد بس تحت الضغط."""
        return 1 if s.pressure() else s.max_workers

    def admit(s, heavy=False, llm=False, priority=5):
        _, av = ram()
        need = s.min_free_llm_mb if llm else s.min_free_mb if heavy else 300
        if av is not None and av < need:
            s.deferred += 1
            return False
        if priority <= 2 and s.pressure():
            s.deferred_low += 1
            return False
        return True

    def free_vram_mb(s):
        g = gpu()
        return None if not g else g["total"] - g["used"]
