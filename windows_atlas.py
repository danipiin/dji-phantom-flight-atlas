"""Find a Windows-mounted DJI log volume without writing to it."""
import os
from pathlib import Path


def data_dir():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / 'Phantom Flight Atlas'


def select_volume(roots, label):
    matches = [Path(root) for root in roots if (label(root) or '').strip().upper() == 'DJI FLY LOG']
    return matches[0] if len(matches) == 1 else None


def drives_and_label():
    import ctypes
    from ctypes import wintypes as w

    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.GetLogicalDrives.argtypes = []
    k.GetLogicalDrives.restype = w.DWORD
    k.GetDriveTypeW.argtypes = [w.LPCWSTR]
    k.GetDriveTypeW.restype = w.UINT
    k.GetVolumeInformationW.argtypes = [
        w.LPCWSTR, w.LPWSTR, w.DWORD, ctypes.POINTER(w.DWORD),
        ctypes.POINTER(w.DWORD), ctypes.POINTER(w.DWORD), w.LPWSTR, w.DWORD,
    ]
    k.GetVolumeInformationW.restype = w.BOOL
    mask = k.GetLogicalDrives()
    if not mask:
        raise ctypes.WinError(ctypes.get_last_error())
    roots = [chr(65+i) + ':\\' for i in range(26) if mask & (1 << i)]

    def label(root):
        if k.GetDriveTypeW(root) not in (2, 3):  # removable and local fixed volumes
            return None
        name = ctypes.create_unicode_buffer(261)
        if k.GetVolumeInformationW(root, name, len(name), None, None, None, None, 0):
            return name.value
        return None

    return roots, label


def find_log_volume():
    return select_volume(*drives_and_label())
