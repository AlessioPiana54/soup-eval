"""Lanciatore: mette SE STESSO in un Job Object con tetto di memoria (MiB) e poi esegue il comando; i figli ereditano il tetto.
Cosi' il driver di misura resta fuori dal Job e puo' registrare il fallimento. Uso: capped_run.py <cap_mib> <comando...>"""
import ctypes, subprocess, sys
from ctypes import wintypes as w


def apply_cap(mib):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.restype = w.HANDLE
    k.GetCurrentProcess.restype = w.HANDLE
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]

    class BASIC(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("MinWS", ctypes.c_size_t),
                    ("MaxWS", ctypes.c_size_t), ("Active", w.DWORD), ("Aff", ctypes.c_size_t), ("Prio", w.DWORD), ("Sched", w.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class EXT(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcMem", ctypes.c_size_t), ("JobMem", ctypes.c_size_t),
                    ("PeakProc", ctypes.c_size_t), ("PeakJob", ctypes.c_size_t)]

    h = k.CreateJobObjectW(None, None)
    e = EXT()
    e.Basic.LimitFlags = 0x200  # JOB_OBJECT_LIMIT_JOB_MEMORY
    e.JobMem = mib * 2**20
    if not k.SetInformationJobObject(h, 9, ctypes.byref(e), ctypes.sizeof(e)) or not k.AssignProcessToJobObject(h, k.GetCurrentProcess()):
        raise OSError(ctypes.get_last_error(), "job object")
    return h


if __name__ == "__main__":
    _h = apply_cap(int(sys.argv[1]))
    sys.exit(subprocess.call(sys.argv[2:]))
