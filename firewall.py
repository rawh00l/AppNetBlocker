"""
AppNetBlocker - Universal Network Controller (Zero PowerShell / Zero Console Popups)
Routes operations either:
  1. Silently via AppNetBlockerSvc Named Pipe (Permanent Mode - ZERO UAC prompts)
  2. Directly via Native Windows COM (HNetCfg.FwPolicy2 + INetFwRule3) & Win32 APIs (Temporary Admin Mode)
Zero powershell.exe, netsh.exe, taskkill.exe, or ipconfig.exe subprocesses are ever spawned.
"""

import os
import sys
import re
import stat
import hashlib
import ctypes
from ctypes import wintypes
from typing import Set, Tuple, List, Dict, Optional

try:
    import pythoncom
    import win32com.client
    from win32com.client import gencache
    HAS_COM = True
except ImportError:
    HAS_COM = False

import service_client

RULE_PREFIX = "AppNetBlocker"
HOSTS_FILE_PATH = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), r"System32\drivers\etc\hosts")
HOSTS_BLOCK_START = "# === AppNetBlocker Managed Blocklist Start ==="
HOSTS_BLOCK_END = "# === AppNetBlocker Managed Blocklist End ==="

_NETFW_DIR_IN = 1
_NETFW_DIR_OUT = 2
_NETFW_ACTION_BLOCK = 0
_NETFW_ACTION_ALLOW = 1
_NETFW_PROFILES_ALL = 0x7FFFFFFF


def get_app_hash(identifier: str) -> str:
    """Generates an 8-character deterministic hash for an app identifier."""
    norm = identifier.strip().lower()
    return hashlib.md5(norm.encode("utf-8")).hexdigest()[:8]


def _clean_name(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_", ".")).strip()
    return (cleaned or "App")[:24]


def derive_package_sid(package_family: str) -> str:
    """Derives the Windows AppContainer SID (S-1-15-2-...) natively via userenv.dll."""
    if not package_family or sys.platform != "win32":
        return ""
    psid = ctypes.c_void_p()
    sid_ptr = wintypes.LPWSTR()
    try:
        userenv = ctypes.windll.userenv
        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32
        advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.LPWSTR)]
        advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL

        hr = userenv.DeriveAppContainerSidFromAppContainerName(package_family, ctypes.byref(psid))
        if hr == 0 and psid.value:
            if advapi32.ConvertSidToStringSidW(psid, ctypes.byref(sid_ptr)) and sid_ptr.value:
                return str(sid_ptr.value)
    except Exception:
        pass
    finally:
        try:
            if sid_ptr.value:
                ctypes.windll.kernel32.LocalFree(sid_ptr)
        except Exception:
            pass
        try:
            if psid.value:
                ctypes.windll.advapi32.FreeSid(psid)
        except Exception:
            pass
    return ""


def flush_dns_cache():
    """Flushes the Windows DNS resolver cache directly via native dnsapi.dll."""
    try:
        ctypes.windll.dnsapi.DnsFlushResolverCache()
    except Exception:
        pass


def manage_hosts_block(app_hash: str, safe_name: str, domains: List[str], block: bool) -> bool:
    """Safely adds or removes domain blocks in local Windows hosts file."""
    if not os.path.exists(HOSTS_FILE_PATH):
        return False

    try:
        try:
            os.chmod(HOSTS_FILE_PATH, stat.S_IWRITE)
        except Exception:
            pass

        with open(HOSTS_FILE_PATH, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        start_idx = content.find(HOSTS_BLOCK_START)
        end_idx = content.find(HOSTS_BLOCK_END)

        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            before = content[:start_idx].rstrip()
            managed = content[start_idx + len(HOSTS_BLOCK_START):end_idx].strip()
            after = content[end_idx + len(HOSTS_BLOCK_END):].strip()
        else:
            before = content.rstrip()
            managed = ""
            after = ""

        pattern = rf"# \[app:{app_hash}:.*?\][\s\S]*?# \[/app:{app_hash}\]"
        managed = re.sub(pattern, "", managed, flags=re.DOTALL).strip()

        if block and domains:
            valid_domains = [d.strip().lower() for d in domains if d.strip() and "." in d]
            if valid_domains:
                entries = "\n".join(f"0.0.0.0 {d}" for d in valid_domains)
                app_chunk = f"# [app:{app_hash}:{safe_name}]\n{entries}\n# [/app:{app_hash}]"
                managed = f"{managed}\n\n{app_chunk}".strip()

        if managed:
            new_content = f"{before}\n\n{HOSTS_BLOCK_START}\n{managed}\n{HOSTS_BLOCK_END}\n"
        else:
            new_content = f"{before}\n" if before else ""

        if after:
            new_content += f"\n{after}\n"

        with open(HOSTS_FILE_PATH, "w", encoding="utf-8") as f:
            f.write(new_content)

        flush_dns_cache()
        return True
    except Exception:
        return False


def close_windows_by_title(title_keyword: str):
    """Posts WM_CLOSE to visible top-level windows matching title_keyword."""
    if not title_keyword or len(title_keyword) < 3:
        return
    try:
        user32 = ctypes.windll.user32
        WM_CLOSE = 0x0010
        low_key = title_keyword.lower()

        def enum_cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    if low_key in buff.value.lower():
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return True

        cb = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(enum_cb)
        user32.EnumWindows(cb, 0)
    except Exception:
        pass


def _run_in_com(fn):
    """Initializes COM, runs fn() in an isolated frame so all COM refs drop before CoUninitialize()."""
    if not HAS_COM:
        return None
    co_init = False
    try:
        pythoncom.CoInitialize()
        co_init = True
        return fn()
    finally:
        if co_init:
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _kill_pid_win32(pid: int):
    PROCESS_TERMINATE = 0x0001
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, int(pid))
    if handle:
        try:
            ctypes.windll.kernel32.TerminateProcess(handle, 1)
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)


def terminate_app_processes(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
):
    """
    Terminates active instances & PWA workers natively via Win32_Process WMI + Win32 TerminateProcess.
    Zero taskkill/powershell console popups.
    """
    try:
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

        def _query_and_kill():
            wmi = win32com.client.GetObject("winmgmts:")
            for proc in wmi.ExecQuery("SELECT ProcessId, Name, CommandLine, ExecutablePath FROM Win32_Process"):
                try:
                    pid = int(proc.ProcessId)
                    if pid == os.getpid():
                        continue
                    pname = (proc.Name or "").lower()
                    cmd = (proc.CommandLine or "").lower()
                    ppath = (proc.ExecutablePath or "").lower()

                    match = False
                    if pname in target_names:
                        match = True
                    elif pwa_app_id and pwa_app_id.lower() in cmd:
                        match = True
                    elif len(pkg_prefix) > 2 and (pkg_prefix in pname or pkg_prefix in ppath):
                        match = True

                    if match:
                        _kill_pid_win32(pid)
                except Exception:
                    continue

        _run_in_com(_query_and_kill)

        if app_name and len(app_name) >= 3:
            close_windows_by_title(app_name)
    except Exception:
        pass


def _ensure_netfw_typelib():
    """Loads FirewallAPI.dll COM TypeLib so INetFwRule3 (LocalAppPackageId) is castable."""
    try:
        return gencache.EnsureModule("{58FBCF7C-E7A9-467C-80B3-FC65E8FCCA08}", 0, 1, 0)
    except Exception:
        return None


def _get_rule_pkg_id(rule, fw_mod) -> str:
    if fw_mod is not None:
        try:
            r3 = win32com.client.CastTo(rule, "INetFwRule3")
            return (r3.LocalAppPackageId or "").strip()
        except Exception:
            pass
    return ""


def _toggle_allow_rules_com(rules_col, fw_mod, package_family: str, pkg_sid: str, safe_name: str, exe_path: str, enable: bool):
    low_pkg = (package_family or "").lower()
    low_safe = (safe_name or "").lower()
    norm_exe = os.path.normcase(os.path.abspath(exe_path)) if exe_path else ""

    for rule in rules_col:
        try:
            if int(rule.Action) != _NETFW_ACTION_ALLOW:
                continue
            rname = (rule.Name or "").strip()
            if rname.startswith(RULE_PREFIX):
                continue

            rgroup = (rule.Grouping or "").lower()
            rapp = (rule.ApplicationName or "").strip()
            rpkg_sid = _get_rule_pkg_id(rule, fw_mod)

            matched = False
            if pkg_sid and rpkg_sid.lower() == pkg_sid.lower():
                matched = True
            elif low_pkg and low_pkg in rname.lower():
                matched = True
            elif len(low_safe) >= 3 and (low_safe in rgroup or low_safe in rname.lower()):
                matched = True
            elif norm_exe and rapp and os.path.normcase(os.path.abspath(os.path.expandvars(rapp))) == norm_exe:
                matched = True

            if matched:
                rule.Enabled = bool(enable)
        except Exception:
            continue


def block_app(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    domains: Optional[List[str]] = None,
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
) -> Tuple[bool, str]:
    """
    Universal multi-layer blocker:
      - Uses AppNetBlockerSvc Named Pipe if Permanent Service is active (zero UAC)
      - Otherwise uses pure native COM + Win32 APIs (zero PowerShell/netsh popups)
    """
    if service_client.is_service_available():
        resp = service_client.send_command({
            "cmd": "block_app",
            "exe_path": exe_path or "",
            "package_family": package_family or "",
            "app_name": app_name or "",
            "domains": domains or [],
            "companion_exes": companion_exes or [],
            "pwa_app_id": pwa_app_id or "",
        }, timeout_ms=8000)
        if resp is not None:
            return bool(resp.get("ok")), str(resp.get("message") or "Operation completed.")

    if not HAS_COM:
        return False, "Windows COM subsystem unavailable."

    identifier = (
        os.path.normcase(os.path.abspath(exe_path))
        if exe_path
        else (f"pkg:{package_family.lower()}" if package_family else app_name.lower())
    )
    app_hash = get_app_hash(identifier)
    safe_name = _clean_name(app_name)

    unblock_app(
        exe_path=exe_path,
        package_family=package_family,
        app_name=app_name,
        domains=domains,
        companion_exes=companion_exes,
        pwa_app_id=pwa_app_id,
    )

    success_any = False
    errors: List[str] = []

    if domains:
        if manage_hosts_block(app_hash, safe_name, domains, block=True):
            success_any = True

    def _apply_block_com():
        nonlocal success_any
        fw_mod = _ensure_netfw_typelib()
        policy = win32com.client.Dispatch("HNetCfg.FwPolicy2")
        rules_col = policy.Rules
        if package_family:
            pkg_sid = derive_package_sid(package_family)
            _toggle_allow_rules_com(rules_col, fw_mod, package_family, pkg_sid, safe_name, exe_path, enable=False)
            if pkg_sid:
                for direction, label in [(_NETFW_DIR_OUT, "Out"), (_NETFW_DIR_IN, "In")]:
                    try:
                        rule = win32com.client.Dispatch("HNetCfg.FWRule")
                        if fw_mod is not None:
                            rule = win32com.client.CastTo(rule, "INetFwRule3")
                        rule.Name = f"{RULE_PREFIX}-{label}-{safe_name}-Pkg-{app_hash}"
                        rule.LocalAppPackageId = pkg_sid
                        rule.Direction = direction
                        rule.Action = _NETFW_ACTION_BLOCK
                        rule.Profiles = _NETFW_PROFILES_ALL
                        rule.Enabled = True
                        rules_col.Add(rule)
                        success_any = True
                    except Exception as e:
                        errors.append(str(e))

        all_exes: List[Tuple[str, str]] = []
        if exe_path and os.path.exists(exe_path):
            all_exes.append((exe_path, app_hash))
        if companion_exes:
            for ce in companion_exes:
                if ce and os.path.exists(ce) and ce != exe_path:
                    all_exes.append((ce, get_app_hash(os.path.normcase(os.path.abspath(ce)))))

        for target_exe, h in all_exes:
            for direction, label in [(_NETFW_DIR_OUT, "Out"), (_NETFW_DIR_IN, "In")]:
                try:
                    rule = win32com.client.Dispatch("HNetCfg.FWRule")
                    rule.Name = f"{RULE_PREFIX} - {label} - {safe_name} [exe-{h}]"
                    rule.ApplicationName = target_exe
                    rule.Direction = direction
                    rule.Action = _NETFW_ACTION_BLOCK
                    rule.Profiles = _NETFW_PROFILES_ALL
                    rule.Enabled = True
                    rules_col.Add(rule)
                    success_any = True
                except Exception as e:
                    errors.append(str(e))

    try:
        _run_in_com(_apply_block_com)
    except Exception as e:
        errors.append(str(e))

    terminate_app_processes(
        exe_path=exe_path,
        package_family=package_family,
        app_name=app_name,
        companion_exes=companion_exes,
        pwa_app_id=pwa_app_id,
    )

    if success_any:
        return True, "Traffic blocked successfully."

    combined = " ".join(errors)
    if any(w in combined.lower() for w in ["access is denied", "unauthorized", "elevation", "-2147024891", "0x80070005"]):
        return False, "Permission required: Enable Permanent Service or Elevate temporarily."
    return False, f"Failed to block traffic: {combined or 'Unknown error'}"


def unblock_app(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    domains: Optional[List[str]] = None,
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
) -> Tuple[bool, str]:
    """Restores network access via Permanent Service Pipe or pure COM."""
    if service_client.is_service_available():
        resp = service_client.send_command({
            "cmd": "unblock_app",
            "exe_path": exe_path or "",
            "package_family": package_family or "",
            "app_name": app_name or "",
            "companion_exes": companion_exes or [],
        }, timeout_ms=8000)
        if resp is not None:
            return bool(resp.get("ok")), str(resp.get("message") or "Network access restored.")

    identifier = (
        os.path.normcase(os.path.abspath(exe_path))
        if exe_path
        else (f"pkg:{package_family.lower()}" if package_family else app_name.lower())
    )
    app_hash = get_app_hash(identifier)
    safe_name = _clean_name(app_name)

    manage_hosts_block(app_hash, safe_name, domains=[], block=False)

    all_hashes = {app_hash}
    if companion_exes:
        for ce in companion_exes:
            if ce:
                all_hashes.add(get_app_hash(os.path.normcase(os.path.abspath(ce))))

    if not HAS_COM:
        return False, "Windows COM subsystem unavailable."

    def _unblock_com():
        fw_mod = _ensure_netfw_typelib()
        policy = win32com.client.Dispatch("HNetCfg.FwPolicy2")
        rules_col = policy.Rules

        to_remove = []
        for rule in rules_col:
            rname = (rule.Name or "").strip()
            if rname.startswith(RULE_PREFIX) and any(h in rname for h in all_hashes):
                to_remove.append(rname)

        for rname in to_remove:
            try:
                rules_col.Remove(rname)
            except Exception:
                pass

        pkg_sid = derive_package_sid(package_family) if package_family else ""
        if package_family or exe_path:
            _toggle_allow_rules_com(rules_col, fw_mod, package_family, pkg_sid, safe_name, exe_path, enable=True)

    try:
        _run_in_com(_unblock_com)
        return True, "Network access restored."
    except Exception as e:
        err = str(e)
        if any(w in err.lower() for w in ["access is denied", "-2147024891", "0x80070005"]):
            return False, "Permission required: Enable Permanent Service or Elevate temporarily."
        return False, f"Failed to restore access: {err}"


def sync_firewall_state() -> Dict[str, any]:
    """
    Queries Windows Firewall & hosts state instantaneously without PowerShell/netsh.
    Uses Service Pipe if available, else direct HNetCfg.FwPolicy2 COM.
    """
    if service_client.is_service_available():
        resp = service_client.send_command({"cmd": "sync_state"}, timeout_ms=5000)
        if resp and resp.get("ok"):
            return {
                "blocked_paths": set(resp.get("blocked_paths", [])),
                "blocked_hashes": set(resp.get("blocked_hashes", [])),
                "disabled_sids": set(s.lower() for s in resp.get("disabled_sids", [])),
                "disabled_pkgs": set(),
                "total_rules": int(resp.get("total_rules", 0)),
            }

    blocked_paths: Set[str] = set()
    blocked_hashes: Set[str] = set()
    disabled_sids: Set[str] = set()
    total_rules = 0
    hash_pattern = re.compile(r"([a-f0-9]{8})")

    def _sync_com():
        nonlocal total_rules
        fw_mod = _ensure_netfw_typelib()
        policy = win32com.client.Dispatch("HNetCfg.FwPolicy2")
        rules_col = policy.Rules
        for rule in rules_col:
            total_rules += 1
            try:
                rname = (rule.Name or "").strip()
                action = int(rule.Action)
                enabled = bool(rule.Enabled)
                prog = (rule.ApplicationName or "").strip()

                if rname.startswith(RULE_PREFIX):
                    m = hash_pattern.search(rname)
                    if m:
                        blocked_hashes.add(m.group(1))

                if action == _NETFW_ACTION_BLOCK and enabled and prog and prog.lower() != "any":
                    resolved = os.path.normcase(os.path.abspath(os.path.expandvars(prog)))
                    blocked_paths.add(resolved)

                if action == _NETFW_ACTION_ALLOW and not enabled:
                    sid = _get_rule_pkg_id(rule, fw_mod)
                    if sid:
                        disabled_sids.add(sid.lower())
            except Exception:
                continue

    try:
        _run_in_com(_sync_com)
    except Exception:
        pass

    try:
        if os.path.exists(HOSTS_FILE_PATH):
            with open(HOSTS_FILE_PATH, "r", encoding="utf-8", errors="replace") as f:
                h_text = f.read()
            for m in re.finditer(r"# \[app:([a-f0-9]{8}):", h_text):
                blocked_hashes.add(m.group(1))
    except Exception:
        pass

    return {
        "blocked_paths": blocked_paths,
        "blocked_hashes": blocked_hashes,
        "disabled_sids": disabled_sids,
        "disabled_pkgs": set(),
        "total_rules": total_rules,
    }


def is_app_blocked(identifier: str, exe_path: str = "", package_family: str = "", sync_data: Optional[Dict] = None) -> bool:
    """Checks whether the given application is currently blocked across Firewall or Hosts."""
    if sync_data is None:
        sync_data = sync_firewall_state()

    blocked_hashes = sync_data.get("blocked_hashes", set())
    blocked_paths = sync_data.get("blocked_paths", set())
    disabled_pkgs = sync_data.get("disabled_pkgs", set())
    disabled_sids = sync_data.get("disabled_sids", set())

    app_hash = get_app_hash(identifier)
    if app_hash in blocked_hashes:
        return True

    if package_family:
        if package_family.lower() in disabled_pkgs:
            return True
        sid = derive_package_sid(package_family)
        if sid and sid.lower() in disabled_sids:
            return True

    if exe_path:
        norm_path = os.path.normcase(os.path.abspath(exe_path))
        if norm_path in blocked_paths:
            return True

    return False


def unblock_all_managed() -> Tuple[bool, str]:
    """Removes ALL AppNetBlocker-managed rules and hosts entries cleanly."""
    if service_client.is_service_available():
        resp = service_client.send_command({"cmd": "unblock_all"}, timeout_ms=10000)
        if resp is not None:
            return bool(resp.get("ok")), str(resp.get("message") or "All rules cleared.")

    try:
        if os.path.exists(HOSTS_FILE_PATH):
            try:
                os.chmod(HOSTS_FILE_PATH, stat.S_IWRITE)
            except Exception:
                pass
            with open(HOSTS_FILE_PATH, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()

            start_idx = content.find(HOSTS_BLOCK_START)
            end_idx = content.find(HOSTS_BLOCK_END)
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                before = content[:start_idx].rstrip()
                after = content[end_idx + len(HOSTS_BLOCK_END):].strip()
                new_content = f"{before}\n" if before else ""
                if after:
                    new_content += f"\n{after}\n"
                with open(HOSTS_FILE_PATH, "w", encoding="utf-8") as f:
                    f.write(new_content)
        flush_dns_cache()

        def _unblock_all_com():
            fw_mod = _ensure_netfw_typelib()
            policy = win32com.client.Dispatch("HNetCfg.FwPolicy2")
            rules_col = policy.Rules
            to_remove = []
            for rule in rules_col:
                rname = (rule.Name or "").strip()
                if rname.startswith(RULE_PREFIX):
                    to_remove.append(rname)
                else:
                    try:
                        if int(rule.Action) == _NETFW_ACTION_ALLOW and not bool(rule.Enabled):
                            if _get_rule_pkg_id(rule, fw_mod):
                                rule.Enabled = True
                    except Exception:
                        pass
            for rname in to_remove:
                try:
                    rules_col.Remove(rname)
                except Exception:
                    pass

        _run_in_com(_unblock_all_com)

        return True, "All AppNetBlocker rules and host blocks cleared."
    except Exception as e:
        err = str(e)
        if any(w in err.lower() for w in ["access is denied", "-2147024891", "0x80070005"]):
            return False, "Permission required: Enable Permanent Service or Elevate temporarily."
        return False, f"Failed to restore all rules: {err}"
