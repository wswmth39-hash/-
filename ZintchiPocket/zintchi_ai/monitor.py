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
        s.cpu = os.cpu_count() or 2

    def snapshot(s):
        tot, av = ram()
        return {"ram_total": tot, "ram_free": av, "proc_mb": proc_rss(), "gpu": gpu(), "cpu": s.cpu,
                "workers": s.max_workers, "deferred": s.deferred}

    def admit(s, heavy=False, llm=False):
        _, av = ram()
        need = s.min_free_llm_mb if llm else s.min_free_mb if heavy else 300
        if av is not None and av < need:
            s.deferred += 1
            return False
        return True
