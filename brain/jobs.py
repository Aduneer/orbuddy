"""Child processes that die with us: shared by the brain and live talk."""
import ctypes
from ctypes import wintypes

import mac

_JOBS = []      # the handles live as long as we do


def tie_to_us(proc):
    """Windows ends `proc` when this process ends, however it ends: a job object that
    kills its processes when its last handle closes. A live talk killed from outside
    once left its llama-server holding 3.5 GB of the card. False if it couldn't."""
    if mac.MAC:
        return mac.tie_to_us(proc)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class Limits(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("Basic", Limits), ("Io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.OpenProcess.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    info = Extended()
    info.Basic.LimitFlags = 0x2000                     # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    ok = k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info))
    h = k32.OpenProcess(0x0101, False, proc.pid)       # PROCESS_TERMINATE | PROCESS_SET_QUOTA
    ok = ok and h and k32.AssignProcessToJobObject(wintypes.HANDLE(job), wintypes.HANDLE(h))
    _JOBS.append(job)
    return bool(ok)
