"""
AppNetBlocker - Native Live Connection Inspector
Queries active IPv4 TCP/UDP endpoints mapped to application PIDs directly via
Windows iphlpapi.dll (GetExtendedTcpTable / GetExtendedUdpTable) with zero subprocesses.
"""

import os
import sys
import socket
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import List, Set

try:
    import pythoncom
    import win32com.client
    HAS_COM = True
except ImportError:
    HAS_COM = False


@dataclass
class LiveConnection:
    protocol: str
    pid: int
    process_name: str
    local_addr: str
    remote_addr: str
    state: str


_TCP_STATES = {
    1: "CLOSED",
    2: "LISTEN",
    3: "SYN_SENT",
    4: "SYN_RCVD",
    5: "ESTABLISHED",
    6: "FIN_WAIT1",
    7: "FIN_WAIT2",
    8: "CLOSE_WAIT",
    9: "CLOSING",
    10: "LAST_ACK",
    11: "TIME_WAIT",
    12: "DELETE_TCB",
}


class _MIB_TCPROW_OWNER_PID(ctypes.Structure):
    _fields_ = [
        ("dwState", wintypes.DWORD),
        ("dwLocalAddr", wintypes.DWORD),
        ("dwLocalPort", wintypes.DWORD),
        ("dwRemoteAddr", wintypes.DWORD),
        ("dwRemotePort", wintypes.DWORD),
        ("dwOwningPid", wintypes.DWORD),
    ]


class _MIB_UDPROW_OWNER_PID(ctypes.Structure):
    _fields_ = [
        ("dwLocalAddr", wintypes.DWORD),
        ("dwLocalPort", wintypes.DWORD),
        ("dwOwningPid", wintypes.DWORD),
    ]


def _fmt_ipv4(raw_addr: int) -> str:
    try:
        return socket.inet_ntoa(int(raw_addr).to_bytes(4, "little"))
    except Exception:
        return "0.0.0.0"


def _fmt_port(raw_port: int) -> int:
    return socket.ntohs(int(raw_port) & 0xFFFF)


def _matching_pids(
    exe_path: str = "",
    package_family: str = "",
    companion_exes: List[str] = None,
    pwa_app_id: str = "",
) -> dict:
    """Returns {pid: process_name} matching the target app."""
    pids = {}
    if not HAS_COM or sys.platform != "win32":
        return pids

    target_names: Set[str] = set()
    if exe_path:
        target_names.add(os.path.basename(exe_path).lower())
    if companion_exes:
        for ce in companion_exes:
            if ce:
                target_names.add(os.path.basename(ce).lower())

    pkg_prefix = ""
    if package_family:
        pkg_prefix = package_family.split("_")[0].split(".")[-1].lower()

    co_init = False
    try:
        pythoncom.CoInitialize()
        co_init = True

        def _query_pids():
            wmi = win32com.client.GetObject("winmgmts:")
            for proc in wmi.ExecQuery("SELECT ProcessId, Name, CommandLine, ExecutablePath FROM Win32_Process"):
                try:
                    pid = int(proc.ProcessId)
                    pname = (proc.Name or "").strip()
                    plow = pname.lower()
                    cmd = (proc.CommandLine or "").lower()
                    ppath = (proc.ExecutablePath or "").lower()

                    matched = False
                    if plow in target_names:
                        matched = True
                    elif pwa_app_id and pwa_app_id.lower() in cmd:
                        matched = True
                    elif len(pkg_prefix) > 2 and (pkg_prefix in plow or pkg_prefix in ppath):
                        matched = True

                    if matched:
                        pids[pid] = pname
                except Exception:
                    continue

        _query_pids()
    except Exception:
        pass
    finally:
        if co_init:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass
    return pids


def get_app_live_connections(
    exe_path: str = "",
    package_family: str = "",
    companion_exes: List[str] = None,
    pwa_app_id: str = "",
    limit: int = 30,
) -> List[LiveConnection]:
    """Queries live active TCP & UDP sockets belonging to the specified application."""
    if sys.platform != "win32":
        return []

    pid_map = _matching_pids(exe_path, package_family, companion_exes or [], pwa_app_id)
    if not pid_map:
        return []

    results: List[LiveConnection] = []
    iphlp = ctypes.windll.iphlpapi
    AF_INET = 2
    TCP_TABLE_OWNER_PID_ALL = 5
    UDP_TABLE_OWNER_PID = 1

    # 1. TCP Table
    try:
        size = wintypes.DWORD(0)
        iphlp.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
        if size.value > 0:
            buf = (ctypes.c_ubyte * size.value)()
            if iphlp.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0) == 0:
                num_entries = wintypes.DWORD.from_buffer(buf, 0).value
                row_size = ctypes.sizeof(_MIB_TCPROW_OWNER_PID)
                base_offset = ctypes.sizeof(wintypes.DWORD)
                for idx in range(num_entries):
                    if base_offset + (idx + 1) * row_size > size.value:
                        break
                    row = _MIB_TCPROW_OWNER_PID.from_buffer(buf, base_offset + idx * row_size)
                    pid = int(row.dwOwningPid)
                    if pid not in pid_map:
                        continue
                    l_ip = _fmt_ipv4(row.dwLocalAddr)
                    l_port = _fmt_port(row.dwLocalPort)
                    r_ip = _fmt_ipv4(row.dwRemoteAddr)
                    r_port = _fmt_port(row.dwRemotePort)
                    state_str = _TCP_STATES.get(int(row.dwState), str(row.dwState))
                    results.append(LiveConnection(
                        protocol="TCP",
                        pid=pid,
                        process_name=pid_map[pid],
                        local_addr=f"{l_ip}:{l_port}",
                        remote_addr=f"{r_ip}:{r_port}" if r_ip != "0.0.0.0" else "*:*",
                        state=state_str,
                    ))
                    if len(results) >= limit:
                        return results
    except Exception:
        pass

    # 2. UDP Table
    try:
        size = wintypes.DWORD(0)
        iphlp.GetExtendedUdpTable(None, ctypes.byref(size), False, AF_INET, UDP_TABLE_OWNER_PID, 0)
        if size.value > 0:
            buf = (ctypes.c_ubyte * size.value)()
            if iphlp.GetExtendedUdpTable(buf, ctypes.byref(size), False, AF_INET, UDP_TABLE_OWNER_PID, 0) == 0:
                num_entries = wintypes.DWORD.from_buffer(buf, 0).value
                row_size = ctypes.sizeof(_MIB_UDPROW_OWNER_PID)
                base_offset = ctypes.sizeof(wintypes.DWORD)
                for idx in range(num_entries):
                    if base_offset + (idx + 1) * row_size > size.value:
                        break
                    row = _MIB_UDPROW_OWNER_PID.from_buffer(buf, base_offset + idx * row_size)
                    pid = int(row.dwOwningPid)
                    if pid not in pid_map:
                        continue
                    l_ip = _fmt_ipv4(row.dwLocalAddr)
                    l_port = _fmt_port(row.dwLocalPort)
                    results.append(LiveConnection(
                        protocol="UDP",
                        pid=pid,
                        process_name=pid_map[pid],
                        local_addr=f"{l_ip}:{l_port}",
                        remote_addr="*:*",
                        state="OPEN",
                    ))
                    if len(results) >= limit:
                        break
    except Exception:
        pass

    return results
