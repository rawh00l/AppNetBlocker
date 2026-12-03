"""
AppNetBlocker - Universal Network Controller
Combines Windows Defender Firewall (netsh advfirewall & PowerShell NetSecurity)
with DNS/Hosts Redirection (C:\\Windows\\System32\\drivers\\etc\\hosts) and active socket termination
to provide a 100% universal block for ANY application on Windows:
 - Standard Win32 .exe desktop apps (Chrome, Firefox, Brave, Steam, Discord, Spotify, games, etc.)
 - Windows Store / UWP apps with dedicated binaries (WhatsApp, Apple Music, Xbox, etc.)
 - Edge / Chrome PWAs and Hosted Web Apps (Instagram, TikTok, Twitter/X, Photoshop Web, etc.)
"""

import os
import sys
import re
import stat
import hashlib
import ctypes
from ctypes import wintypes
import subprocess
from typing import Set, Tuple, List, Dict, Optional

RULE_PREFIX = "AppNetBlocker"
HOSTS_FILE_PATH = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), r"System32\drivers\etc\hosts")
HOSTS_BLOCK_START = "# === AppNetBlocker Managed Blocklist Start ==="
HOSTS_BLOCK_END = "# === AppNetBlocker Managed Blocklist End ==="


def _get_silent_startupinfo() -> Optional[subprocess.STARTUPINFO]:
    """Returns STARTUPINFO configured to hide console windows on Windows."""
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 0  # SW_HIDE
        return startupinfo
    return None


def get_app_hash(identifier: str) -> str:
    """Generates an 8-character deterministic hash for an app identifier."""
    norm = identifier.strip().lower()
    return hashlib.md5(norm.encode("utf-8")).hexdigest()[:8]


def _clean_name(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_", ".")).strip()
    return (cleaned or "App")[:24]


def _run_netsh_cmd(args: List[str]) -> Tuple[int, str, str]:
    """Runs a netsh advfirewall command silently without console flash."""
    cmd = ["netsh", "advfirewall", "firewall"] + args
    startupinfo = _get_silent_startupinfo()

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            startupinfo=startupinfo,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as e:
        return 1, "", str(e)


def _run_powershell_cmd(ps_script: str) -> Tuple[int, str, str]:
    """Runs a PowerShell command silently without console flash."""
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script]
    startupinfo = _get_silent_startupinfo()

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            errors="replace",
            startupinfo=startupinfo,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except Exception as e:
        return 1, "", str(e)


def flush_dns_cache():
    """Flushes the Windows DNS resolver cache immediately."""
    # 1. High-speed native Win32 API call
    try:
        ctypes.windll.dnsapi.DnsFlushResolverCache()
    except Exception:
        pass

    # 2. Asynchronous ipconfig /flushdns fallback
    try:
        subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True,
            check=False,
            startupinfo=_get_silent_startupinfo(),
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
    except Exception:
        pass


def manage_hosts_block(app_hash: str, safe_name: str, domains: List[str], block: bool) -> bool:
    """
    Safely adds or removes domain blocks in C:\\Windows\\System32\\drivers\\etc\\hosts.
    Preserves all existing user entries, handles read-only attributes, and flushes DNS.
    """
    if not os.path.exists(HOSTS_FILE_PATH):
        return False

    try:
        # Check permissions & remove read-only attribute if set
        try:
            os.chmod(HOSTS_FILE_PATH, stat.S_IWRITE)
        except Exception:
            pass

        try:
            with open(HOSTS_FILE_PATH, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception:
            return False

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

        # Remove any existing entry for this app hash
        pattern = rf"# \[app:{app_hash}:.*?\][\s\S]*?# \[/app:{app_hash}\]"
        managed = re.sub(pattern, "", managed, flags=re.DOTALL).strip()

        # If blocking, add the domains
        if block and domains:
            valid_domains = [d.strip().lower() for d in domains if d.strip() and "." in d]
            if valid_domains:
                entries = "\n".join(f"0.0.0.0 {d}" for d in valid_domains)
                app_chunk = f"# [app:{app_hash}:{safe_name}]\n{entries}\n# [/app:{app_hash}]"
                managed = f"{managed}\n\n{app_chunk}".strip()

        # Reconstruct hosts file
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
    """
    Enumerates top-level visible windows and posts WM_CLOSE to any window
    matching title_keyword (e.g. 'Instagram', 'WhatsApp').
    """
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
                    title = buff.value
                    if low_key in title.lower():
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return True

        cb = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(enum_cb)
        user32.EnumWindows(cb, 0)
    except Exception:
        pass


def terminate_app_processes(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
):
    """
    Terminates active app instances, companion workers, PWA helper processes,
    and closes open windows to sever persistent sockets immediately.
    """
    try:
        # 1. Kill primary executable and companion executables
        all_exes = []
        if exe_path and os.path.exists(exe_path):
            all_exes.append(exe_path)
        if companion_exes:
            for ce in companion_exes:
                if ce not in all_exes and os.path.exists(ce):
                    all_exes.append(ce)

        for ep in all_exes:
            base_name = os.path.splitext(os.path.basename(ep))[0]
            subprocess.run(
                ["taskkill", "/F", "/IM", f"{base_name}.exe"],
                capture_output=True,
                check=False,
                startupinfo=_get_silent_startupinfo(),
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )

        # 2. Kill PWA helper or process matching pwa_app_id
        if pwa_app_id:
            ps_kill_pwa = f"""
            Get-CimInstance Win32_Process | Where-Object {{
                $_.CommandLine -like '*{pwa_app_id}*'
            }} | ForEach-Object {{
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            }}
            """
            _run_powershell_cmd(ps_kill_pwa)

        # 3. Kill by package family prefix
        if package_family:
            pkg_prefix = package_family.split("_")[0].split(".")[-1].lower()
            if len(pkg_prefix) > 2:
                ps_kill_pkg = f"""
                Get-Process | Where-Object {{ $_.ProcessName -like '*{pkg_prefix}*' }} | Stop-Process -Force -ErrorAction SilentlyContinue
                """
                _run_powershell_cmd(ps_kill_pkg)

        # 4. Gracefully close active windows matching app title
        if app_name and len(app_name) >= 3:
            close_windows_by_title(app_name)

    except Exception:
        pass


def block_app(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    domains: Optional[List[str]] = None,
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
) -> Tuple[bool, str]:
    """
    Universal multi-layer network blocker:
    1. Layer 1 (DNS/Hosts): Routes service domains to 0.0.0.0 and flushes DNS.
    2. Layer 2 (Firewall Exe): Adds Inbound/Outbound block rules for primary & companion executables.
    3. Layer 3 (Firewall Package): Adds Inbound/Outbound block rules for PackageFamilyName & disables Allow rules.
    4. Layer 4 (Socket/Process): Terminates active processes and closes app window.
    """
    identifier = os.path.normcase(os.path.abspath(exe_path)) if exe_path else (f"pkg:{package_family.lower()}" if package_family else app_name.lower())
    app_hash = get_app_hash(identifier)
    safe_name = _clean_name(app_name)

    # Pre-clean any previous rules for idempotency
    unblock_app(
        exe_path=exe_path,
        package_family=package_family,
        app_name=app_name,
        domains=domains,
        companion_exes=companion_exes,
        pwa_app_id=pwa_app_id,
    )

    success_any = False
    errors = []

    # 1. Hosts block
    if domains:
        h_ok = manage_hosts_block(app_hash, safe_name, domains, block=True)
        if h_ok:
            success_any = True

    # 2. PackageFamily block
    if package_family:
        rule_out_pkg = f"{RULE_PREFIX}-Out-{safe_name}-Pkg-{app_hash}"
        rule_in_pkg = f"{RULE_PREFIX}-In-{safe_name}-Pkg-{app_hash}"
        ps_block_code = f"""
        # Disable existing Allow rules
        Get-NetFirewallRule | Where-Object {{
            ($_.PackageFamilyName -eq '{package_family}' -or $_.Group -like '*{safe_name}*' -or $_.DisplayGroup -like '*{safe_name}*' -or $_.DisplayName -like '*{safe_name}*') -and $_.Action -eq 'Allow'
        }} | Disable-NetFirewallRule -ErrorAction SilentlyContinue | Out-Null

        # Add Block rules
        New-NetFirewallRule -Name '{rule_out_pkg}' -DisplayName '{rule_out_pkg}' -Direction Outbound -Action Block -PackageFamilyName '{package_family}' -Enabled True -Profile Any -ErrorAction SilentlyContinue | Out-Null
        New-NetFirewallRule -Name '{rule_in_pkg}' -DisplayName '{rule_in_pkg}' -Direction Inbound -Action Block -PackageFamilyName '{package_family}' -Enabled True -Profile Any -ErrorAction SilentlyContinue | Out-Null
        """
        rc, _, err = _run_powershell_cmd(ps_block_code)
        if rc == 0:
            success_any = True
        elif err:
            errors.append(err.strip())

    # 3. Executable block (primary + companions)
    all_exes = []
    if exe_path and os.path.exists(exe_path):
        all_exes.append((exe_path, app_hash))
    if companion_exes:
        for ce in companion_exes:
            if ce and os.path.exists(ce) and ce != exe_path:
                c_hash = get_app_hash(os.path.normcase(os.path.abspath(ce)))
                all_exes.append((ce, c_hash))

    for target_exe, h in all_exes:
        r_out = f"{RULE_PREFIX} - Out - {safe_name} [exe-{h}]"
        r_in = f"{RULE_PREFIX} - In - {safe_name} [exe-{h}]"

        rc_out, out_out, err_out = _run_netsh_cmd([
            "add", "rule", f"name={r_out}", "dir=out", "action=block",
            f"program={target_exe}", "enable=yes", "profile=any"
        ])
        rc_in, out_in, err_in = _run_netsh_cmd([
            "add", "rule", f"name={r_in}", "dir=in", "action=block",
            f"program={target_exe}", "enable=yes", "profile=any"
        ])
        if rc_out == 0 or rc_in == 0:
            success_any = True
        else:
            errors.append(f"{err_out} {err_in}".strip())

    # 4. Terminate active processes and sever lingering sockets
    terminate_app_processes(
        exe_path=exe_path,
        package_family=package_family,
        app_name=app_name,
        companion_exes=companion_exes,
        pwa_app_id=pwa_app_id,
    )

    if success_any:
        return True, "Traffic blocked successfully."

    combined_err = " ".join(errors)
    if any(w in combined_err.lower() for w in ["elevation", "administrator", "access is denied"]):
        return False, "Administrator elevation required to update Windows Firewall."

    return False, f"Failed to block traffic: {combined_err or 'Unknown error'}"


def unblock_app(
    exe_path: str = "",
    package_family: str = "",
    app_name: str = "",
    domains: Optional[List[str]] = None,
    companion_exes: Optional[List[str]] = None,
    pwa_app_id: str = "",
) -> Tuple[bool, str]:
    """
    Restores network access:
    1. Removes domain blocks from hosts file and flushes DNS.
    2. Removes netsh firewall rules for primary and companion executables.
    3. Removes NetFirewallRules for package family.
    4. Re-enables native Allow rules.
    """
    identifier = os.path.normcase(os.path.abspath(exe_path)) if exe_path else (f"pkg:{package_family.lower()}" if package_family else app_name.lower())
    app_hash = get_app_hash(identifier)
    safe_name = _clean_name(app_name)

    # 1. Hosts unblock
    manage_hosts_block(app_hash, safe_name, domains=[], block=False)

    # 2. Netsh rules deletion
    all_hashes = [app_hash]
    if companion_exes:
        for ce in companion_exes:
            if ce:
                all_hashes.append(get_app_hash(os.path.normcase(os.path.abspath(ce))))

    for h in all_hashes:
        rule_out = f"{RULE_PREFIX} - Out - {safe_name} [exe-{h}]"
        rule_in = f"{RULE_PREFIX} - In - {safe_name} [exe-{h}]"
        _run_netsh_cmd(["delete", "rule", f"name={rule_out}"])
        _run_netsh_cmd(["delete", "rule", f"name={rule_in}"])

    # 3. PowerShell unblock & re-enable Allow rules
    ps_unblock = f"""
    # Remove block rules matching any of the hashes
    Remove-NetFirewallRule -Name '*{app_hash}*' -ErrorAction SilentlyContinue | Out-Null
    Remove-NetFirewallRule -DisplayName '*{app_hash}*' -ErrorAction SilentlyContinue | Out-Null

    # Re-enable original Allow rules for package
    if ('{package_family}') {{
        Get-NetFirewallRule | Where-Object {{
            ($_.PackageFamilyName -eq '{package_family}' -or $_.Group -like '*{safe_name}*' -or $_.DisplayGroup -like '*{safe_name}*' -or $_.DisplayName -like '*{safe_name}*') -and $_.Action -eq 'Allow'
        }} | Enable-NetFirewallRule -ErrorAction SilentlyContinue | Out-Null
    }}

    # Re-enable original Allow rules for executable
    if ('{exe_path}') {{
        Get-NetFirewallRule | Where-Object {{
            $_.Program -eq '{exe_path}' -and $_.Action -eq 'Allow'
        }} | Enable-NetFirewallRule -ErrorAction SilentlyContinue | Out-Null
    }}
    """
    _run_powershell_cmd(ps_unblock)

    return True, "Network access restored."


def parse_all_rules() -> List[Dict[str, str]]:
    """Parses all rules from Windows Firewall with full details."""
    code, stdout, _ = _run_netsh_cmd(["show", "rule", "name=all", "verbose"])
    if code != 0 or not stdout:
        return []

    rules: List[Dict[str, str]] = []
    current: Dict[str, str] = {}

    for raw_line in stdout.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("---") or line.startswith("Ok."):
            continue
        if ":" in line:
            parts = line.split(":", 1)
            k = parts[0].strip()
            v = parts[1].strip()
            if k == "Rule Name":
                if current and "Rule Name" in current:
                    rules.append(current)
                current = {"Rule Name": v}
            elif current:
                current[k] = v

    if current and "Rule Name" in current:
        rules.append(current)

    return rules


def sync_firewall_state() -> Dict[str, any]:
    """
    Queries Windows Firewall and Windows Hosts to synchronize blocked state.
    Returns:
      {
        "blocked_paths": set of normalized paths with active block rules,
        "blocked_hashes": set of hashes with active block rules or host entries,
        "disabled_pkgs": set of package family names with disabled allow rules,
        "managed_rules": list of rules created by AppNetBlocker,
        "total_rules": int
      }
    """
    rules = parse_all_rules()
    blocked_paths: Set[str] = set()
    blocked_hashes: Set[str] = set()
    managed_rules: List[Dict[str, str]] = []

    hash_pattern = re.compile(r"([a-f0-9]{8})")

    for rule in rules:
        rule_name = rule.get("Rule Name", "")
        action = rule.get("Action", "").lower()
        enabled = rule.get("Enabled", "").lower()
        prog = rule.get("Program", "")

        is_managed = rule_name.startswith(RULE_PREFIX)
        if is_managed:
            managed_rules.append(rule)
            m = hash_pattern.search(rule_name)
            if m:
                blocked_hashes.add(m.group(1))

        if action == "block" and enabled == "yes":
            if prog and prog.lower() != "any":
                resolved = os.path.normcase(os.path.abspath(os.path.expandvars(prog)))
                blocked_paths.add(resolved)

    # Check for disabled Allow rules via PowerShell
    disabled_pkgs: Set[str] = set()
    try:
        ps_check = "Get-NetFirewallRule | Where-Object { $_.Action -eq 'Allow' -and $_.Enabled -eq $false -and $_.PackageFamilyName } | Select-Object -ExpandProperty PackageFamilyName"
        rc, out, _ = _run_powershell_cmd(ps_check)
        if rc == 0 and out:
            for line in out.splitlines():
                if line.strip():
                    disabled_pkgs.add(line.strip().lower())
    except Exception:
        pass

    # Check hosts file for managed app blocks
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
        "disabled_pkgs": disabled_pkgs,
        "managed_rules": managed_rules,
        "total_rules": len(rules),
    }


def is_app_blocked(identifier: str, exe_path: str = "", package_family: str = "", sync_data: Optional[Dict] = None) -> bool:
    """Checks whether the given application is currently blocked across Firewall or Hosts."""
    if sync_data is None:
        sync_data = sync_firewall_state()

    blocked_hashes = sync_data.get("blocked_hashes", set())
    blocked_paths = sync_data.get("blocked_paths", set())
    disabled_pkgs = sync_data.get("disabled_pkgs", set())

    # Check by hash
    app_hash = get_app_hash(identifier)
    if app_hash in blocked_hashes:
        return True

    # Check by package family if its Allow rule is disabled
    if package_family and package_family.lower() in disabled_pkgs:
        return True

    # Check by exe path
    if exe_path:
        norm_path = os.path.normcase(os.path.abspath(exe_path))
        if norm_path in blocked_paths:
            return True

    return False


def unblock_all_managed() -> Tuple[bool, str]:
    """
    Removes ALL AppNetBlocker-managed firewall rules, restores disabled Store Allow rules,
    clears the AppNetBlocker hosts blocklist section, and flushes DNS cache.
    """
    try:
        # 1. Remove managed hosts section cleanly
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

        # 2. Remove all PowerShell/netsh rules prefixed with RULE_PREFIX and restore disabled Allow rules
        ps_cleanup = f"""
        Get-NetFirewallRule | Where-Object {{
            $_.DisplayName -like '{RULE_PREFIX}*' -or $_.Name -like '{RULE_PREFIX}*'
        }} | Remove-NetFirewallRule -ErrorAction SilentlyContinue | Out-Null

        Get-NetFirewallRule | Where-Object {{
            $_.Action -eq 'Allow' -and $_.Enabled -eq $false -and $_.PackageFamilyName
        }} | Enable-NetFirewallRule -ErrorAction SilentlyContinue | Out-Null
        """
        rc, _, err = _run_powershell_cmd(ps_cleanup)
        flush_dns_cache()

        if rc != 0 and any(w in err.lower() for w in ["elevation", "administrator", "access is denied"]):
            return False, "Administrator elevation required to restore all rules."

        return True, "All AppNetBlocker rules and host blocks cleared."
    except Exception as e:
        return False, f"Failed to restore all rules: {e}"
