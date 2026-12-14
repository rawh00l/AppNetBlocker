using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Management;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.ServiceProcess;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;

namespace AppNetBlockerService
{
    public class FirewallService : ServiceBase
    {
        public const string ServiceNameConst = "AppNetBlockerSvc";
        public const string PipeName = "AppNetBlockerService";
        public const string RulePrefix = "AppNetBlocker";
        public const string AppVersion = "3.0.0";

        private static readonly string HostsFilePath = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.System),
            @"drivers\etc\hosts"
        );
        private const string HostsStart = "# === AppNetBlocker Managed Blocklist Start ===";
        private const string HostsEnd = "# === AppNetBlocker Managed Blocklist End ===";

        private Thread _serverThread;
        private volatile bool _running = false;
        private static readonly object _fwLock = new object();

        [DllImport("dnsapi.dll", EntryPoint = "DnsFlushResolverCache")]
        private static extern uint DnsFlushResolverCache();

        [DllImport("userenv.dll", CharSet = CharSet.Unicode)]
        private static extern int DeriveAppContainerSidFromAppContainerName(
            string pszAppContainerName,
            out IntPtr ppsidAppContainerSid
        );

        [DllImport("advapi32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern bool ConvertSidToStringSid(IntPtr pSid, out string strSid);

        [DllImport("advapi32.dll")]
        private static extern IntPtr FreeSid(IntPtr pSid);

        private delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

        [DllImport("user32.dll")]
        private static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);

        [DllImport("user32.dll")]
        private static extern bool IsWindowVisible(IntPtr hWnd);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        private static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

        [DllImport("user32.dll")]
        private static extern int GetWindowTextLength(IntPtr hWnd);

        [DllImport("user32.dll")]
        private static extern bool PostMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);

        private const uint WM_CLOSE = 0x0010;

        public FirewallService()
        {
            this.ServiceName = ServiceNameConst;
            this.CanStop = true;
            this.CanPauseAndContinue = false;
            this.AutoLog = false;
        }

        public static int Main(string[] args)
        {
            if (args != null && args.Length > 0 && args[0].Equals("--console", StringComparison.OrdinalIgnoreCase))
            {
                FirewallService svc = new FirewallService();
                svc.OnStart(args);
                Console.WriteLine("AppNetBlockerService running in console mode. Press Enter to exit.");
                Console.ReadLine();
                svc.OnStop();
                return 0;
            }

            ServiceBase.Run(new FirewallService());
            return 0;
        }

        protected override void OnStart(string[] args)
        {
            _running = true;
            _serverThread = new Thread(PipeServerLoop);
            _serverThread.IsBackground = true;
            _serverThread.SetApartmentState(ApartmentState.MTA);
            _serverThread.Start();
        }

        protected override void OnStop()
        {
            _running = false;
            // Unblock WaitForConnection by connecting briefly as dummy client
            try
            {
                using (NamedPipeClientStream dummy = new NamedPipeClientStream(".", PipeName, PipeDirection.InOut))
                {
                    dummy.Connect(150);
                }
            }
            catch { }
        }

        private PipeSecurity BuildPipeSecurity()
        {
            PipeSecurity ps = new PipeSecurity();
            SecurityIdentifier authUsers = new SecurityIdentifier(WellKnownSidType.AuthenticatedUserSid, null);
            SecurityIdentifier localSystem = new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null);
            SecurityIdentifier admins = new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null);

            ps.AddAccessRule(new PipeAccessRule(authUsers, PipeAccessRights.ReadWrite, AccessControlType.Allow));
            ps.AddAccessRule(new PipeAccessRule(localSystem, PipeAccessRights.FullControl, AccessControlType.Allow));
            ps.AddAccessRule(new PipeAccessRule(admins, PipeAccessRights.FullControl, AccessControlType.Allow));
            try
            {
                SecurityIdentifier currentUser = WindowsIdentity.GetCurrent().User;
                if (currentUser != null)
                {
                    ps.AddAccessRule(new PipeAccessRule(currentUser, PipeAccessRights.FullControl, AccessControlType.Allow));
                }
            }
            catch { }
            return ps;
        }

        private NamedPipeServerStream CreateServerPipe(PipeSecurity security)
        {
            return new NamedPipeServerStream(
                PipeName,
                PipeDirection.InOut,
                16,
                PipeTransmissionMode.Byte,
                PipeOptions.Asynchronous,
                65536,
                65536,
                security
            );
        }

        private void PipeServerLoop()
        {
            PipeSecurity security = BuildPipeSecurity();
            NamedPipeServerStream nextPipe = null;
            while (_running)
            {
                NamedPipeServerStream server = null;
                try
                {
                    server = nextPipe ?? CreateServerPipe(security);
                    nextPipe = null;
                    server.WaitForConnection();
                    if (!_running)
                    {
                        server.Close();
                        break;
                    }

                    // Immediately bind standby server instance before handing client off
                    try { nextPipe = CreateServerPipe(security); } catch { nextPipe = null; }

                    NamedPipeServerStream clientPipe = server;
                    Thread worker = new Thread(delegate() { HandleClient(clientPipe); });
                    worker.IsBackground = true;
                    worker.SetApartmentState(ApartmentState.STA);
                    worker.Start();
                }
                catch
                {
                    if (server != null)
                    {
                        try { server.Dispose(); } catch { }
                    }
                    Thread.Sleep(50);
                }
            }
            if (nextPipe != null)
            {
                try { nextPipe.Dispose(); } catch { }
            }
        }

        private void HandleClient(NamedPipeServerStream pipe)
        {
            try
            {
                using (pipe)
                using (StreamReader reader = new StreamReader(pipe, new UTF8Encoding(false), false, 4096, true))
                using (StreamWriter writer = new StreamWriter(pipe, new UTF8Encoding(false), 4096, true))
                {
                    string line = reader.ReadLine();
                    if (string.IsNullOrEmpty(line)) return;

                    JavaScriptSerializer json = new JavaScriptSerializer();
                    json.MaxJsonLength = 10 * 1024 * 1024;
                    Dictionary<string, object> req = json.Deserialize<Dictionary<string, object>>(line);
                    Dictionary<string, object> resp = DispatchCommand(req);
                    writer.WriteLine(json.Serialize(resp));
                    writer.Flush();
                }
            }
            catch { }
        }

        private static string GetStr(Dictionary<string, object> d, string key)
        {
            object val;
            if (d != null && d.TryGetValue(key, out val) && val != null)
                return val.ToString();
            return "";
        }

        private static List<string> GetStrList(Dictionary<string, object> d, string key)
        {
            List<string> list = new List<string>();
            object val;
            if (d != null && d.TryGetValue(key, out val) && val != null)
            {
                IEnumerable seq = val as IEnumerable;
                if (seq != null && !(val is string))
                {
                    foreach (object item in seq)
                    {
                        if (item != null)
                        {
                            string s = item.ToString().Trim();
                            if (s.Length > 0) list.Add(s);
                        }
                    }
                }
            }
            return list;
        }

        private Dictionary<string, object> DispatchCommand(Dictionary<string, object> req)
        {
            Dictionary<string, object> res = new Dictionary<string, object>();
            try
            {
                string cmd = GetStr(req, "cmd").ToLowerInvariant();
                if (cmd == "ping")
                {
                    res["ok"] = true;
                    res["version"] = AppVersion;
                    return res;
                }

                lock (_fwLock)
                {
                    if (cmd == "sync_state")
                    {
                        return SyncFirewallState();
                    }
                    else if (cmd == "block_app")
                    {
                        string exe = GetStr(req, "exe_path");
                        string pkg = GetStr(req, "package_family");
                        string name = GetStr(req, "app_name");
                        List<string> domains = GetStrList(req, "domains");
                        List<string> companions = GetStrList(req, "companion_exes");
                        string pwaId = GetStr(req, "pwa_app_id");

                        string msg;
                        bool ok = BlockApp(exe, pkg, name, domains, companions, pwaId, out msg);
                        res["ok"] = ok;
                        res["message"] = msg;
                        return res;
                    }
                    else if (cmd == "unblock_app")
                    {
                        string exe = GetStr(req, "exe_path");
                        string pkg = GetStr(req, "package_family");
                        string name = GetStr(req, "app_name");
                        List<string> companions = GetStrList(req, "companion_exes");

                        string msg;
                        bool ok = UnblockApp(exe, pkg, name, companions, out msg);
                        res["ok"] = ok;
                        res["message"] = msg;
                        return res;
                    }
                    else if (cmd == "unblock_all")
                    {
                        string msg;
                        bool ok = UnblockAllManaged(out msg);
                        res["ok"] = ok;
                        res["message"] = msg;
                        return res;
                    }
                    else
                    {
                        res["ok"] = false;
                        res["message"] = "Unknown command";
                        return res;
                    }
                }
            }
            catch (Exception ex)
            {
                res["ok"] = false;
                res["message"] = ex.Message;
                return res;
            }
        }

        private static string GetAppHash(string identifier)
        {
            string norm = (identifier ?? "").Trim().ToLowerInvariant();
            using (MD5 md5 = MD5.Create())
            {
                byte[] hash = md5.ComputeHash(Encoding.UTF8.GetBytes(norm));
                StringBuilder sb = new StringBuilder();
                for (int i = 0; i < 4; i++)
                {
                    sb.Append(hash[i].ToString("x2"));
                }
                return sb.ToString();
            }
        }

        private static string CleanName(string name)
        {
            StringBuilder sb = new StringBuilder();
            foreach (char c in (name ?? ""))
            {
                if (char.IsLetterOrDigit(c) || c == ' ' || c == '-' || c == '_' || c == '.')
                    sb.Append(c);
            }
            string cleaned = sb.ToString().Trim();
            if (cleaned.Length == 0) cleaned = "App";
            return cleaned.Length > 24 ? cleaned.Substring(0, 24) : cleaned;
        }

        private static string DerivePackageSid(string packageFamily)
        {
            if (string.IsNullOrEmpty(packageFamily)) return "";
            IntPtr psid = IntPtr.Zero;
            try
            {
                int hr = DeriveAppContainerSidFromAppContainerName(packageFamily, out psid);
                if (hr == 0 && psid != IntPtr.Zero)
                {
                    string sidStr;
                    if (ConvertSidToStringSid(psid, out sidStr))
                    {
                        return sidStr ?? "";
                    }
                }
            }
            catch { }
            finally
            {
                if (psid != IntPtr.Zero)
                {
                    try { FreeSid(psid); } catch { }
                }
            }
            return "";
        }

        private static string NormalizePath(string path)
        {
            if (string.IsNullOrEmpty(path)) return "";
            try
            {
                return Path.GetFullPath(Environment.ExpandEnvironmentVariables(path)).ToLowerInvariant();
            }
            catch
            {
                return path.Trim().ToLowerInvariant();
            }
        }

        private static string BuildIdentifier(string exePath, string packageFamily, string appName)
        {
            if (!string.IsNullOrEmpty(exePath))
                return NormalizePath(exePath);
            if (!string.IsNullOrEmpty(packageFamily))
                return "pkg:" + packageFamily.ToLowerInvariant();
            return (appName ?? "").ToLowerInvariant();
        }

        private static void FlushDns()
        {
            try { DnsFlushResolverCache(); } catch { }
        }

        private static bool ManageHostsBlock(string appHash, string safeName, List<string> domains, bool block)
        {
            try
            {
                if (!File.Exists(HostsFilePath)) return false;
                try
                {
                    FileAttributes attr = File.GetAttributes(HostsFilePath);
                    if ((attr & FileAttributes.ReadOnly) == FileAttributes.ReadOnly)
                        File.SetAttributes(HostsFilePath, attr & ~FileAttributes.ReadOnly);
                }
                catch { }

                string content = File.ReadAllText(HostsFilePath, Encoding.UTF8);
                int startIdx = content.IndexOf(HostsStart, StringComparison.Ordinal);
                int endIdx = content.IndexOf(HostsEnd, StringComparison.Ordinal);

                string before;
                string managed;
                string after;

                if (startIdx != -1 && endIdx != -1 && endIdx > startIdx)
                {
                    before = content.Substring(0, startIdx).TrimEnd();
                    managed = content.Substring(startIdx + HostsStart.Length, endIdx - (startIdx + HostsStart.Length)).Trim();
                    after = content.Substring(endIdx + HostsEnd.Length).Trim();
                }
                else
                {
                    before = content.TrimEnd();
                    managed = "";
                    after = "";
                }

                string pattern = string.Format(@"# \[app:{0}:.*?\][\s\S]*?# \[/app:{0}\]", Regex.Escape(appHash));
                managed = Regex.Replace(managed, pattern, "", RegexOptions.Singleline).Trim();

                if (block && domains != null && domains.Count > 0)
                {
                    StringBuilder entries = new StringBuilder();
                    foreach (string rawDom in domains)
                    {
                        string d = (rawDom ?? "").Trim().ToLowerInvariant();
                        if (d.Length > 0 && d.Contains("."))
                        {
                            entries.AppendLine("0.0.0.0 " + d);
                        }
                    }
                    if (entries.Length > 0)
                    {
                        string chunk = string.Format("# [app:{0}:{1}]\n{2}# [/app:{0}]", appHash, safeName, entries.ToString());
                        managed = string.IsNullOrEmpty(managed) ? chunk : (managed + "\n\n" + chunk);
                    }
                }

                StringBuilder finalBuf = new StringBuilder();
                if (!string.IsNullOrEmpty(managed))
                {
                    finalBuf.Append(before);
                    finalBuf.Append("\n\n");
                    finalBuf.Append(HostsStart);
                    finalBuf.Append("\n");
                    finalBuf.Append(managed);
                    finalBuf.Append("\n");
                    finalBuf.Append(HostsEnd);
                    finalBuf.Append("\n");
                }
                else if (!string.IsNullOrEmpty(before))
                {
                    finalBuf.Append(before);
                    finalBuf.Append("\n");
                }

                if (!string.IsNullOrEmpty(after))
                {
                    finalBuf.Append("\n");
                    finalBuf.Append(after);
                    finalBuf.Append("\n");
                }

                File.WriteAllText(HostsFilePath, finalBuf.ToString(), new UTF8Encoding(false));
                FlushDns();
                return true;
            }
            catch
            {
                return false;
            }
        }

        private static void ClearAllManagedHosts()
        {
            try
            {
                if (!File.Exists(HostsFilePath)) return;
                string content = File.ReadAllText(HostsFilePath, Encoding.UTF8);
                int startIdx = content.IndexOf(HostsStart, StringComparison.Ordinal);
                int endIdx = content.IndexOf(HostsEnd, StringComparison.Ordinal);
                if (startIdx != -1 && endIdx != -1 && endIdx > startIdx)
                {
                    string before = content.Substring(0, startIdx).TrimEnd();
                    string after = content.Substring(endIdx + HostsEnd.Length).Trim();
                    StringBuilder finalBuf = new StringBuilder();
                    if (!string.IsNullOrEmpty(before)) finalBuf.Append(before).Append("\n");
                    if (!string.IsNullOrEmpty(after)) finalBuf.Append("\n").Append(after).Append("\n");
                    File.WriteAllText(HostsFilePath, finalBuf.ToString(), new UTF8Encoding(false));
                }
                FlushDns();
            }
            catch { }
        }

        private static void AddExeFirewallRule(object rulesCol, Type ruleType, string name, int direction, string exePath)
        {
            object rule = Activator.CreateInstance(ruleType);
            ruleType.InvokeMember("Name", BindingFlags.SetProperty, null, rule, new object[] { name });
            ruleType.InvokeMember("ApplicationName", BindingFlags.SetProperty, null, rule, new object[] { exePath });
            ruleType.InvokeMember("Direction", BindingFlags.SetProperty, null, rule, new object[] { direction });
            ruleType.InvokeMember("Action", BindingFlags.SetProperty, null, rule, new object[] { 0 }); // Block
            ruleType.InvokeMember("Profiles", BindingFlags.SetProperty, null, rule, new object[] { 0x7FFFFFFF });
            ruleType.InvokeMember("Enabled", BindingFlags.SetProperty, null, rule, new object[] { true });
            rulesCol.GetType().InvokeMember("Add", BindingFlags.InvokeMethod, null, rulesCol, new object[] { rule });
        }

        private static void AddPackageFirewallRule(object rulesCol, Type ruleType, string name, int direction, string sidStr)
        {
            object rule = Activator.CreateInstance(ruleType);
            ruleType.InvokeMember("Name", BindingFlags.SetProperty, null, rule, new object[] { name });
            ruleType.InvokeMember("LocalAppPackageId", BindingFlags.SetProperty, null, rule, new object[] { sidStr });
            ruleType.InvokeMember("Direction", BindingFlags.SetProperty, null, rule, new object[] { direction });
            ruleType.InvokeMember("Action", BindingFlags.SetProperty, null, rule, new object[] { 0 }); // Block
            ruleType.InvokeMember("Profiles", BindingFlags.SetProperty, null, rule, new object[] { 0x7FFFFFFF });
            ruleType.InvokeMember("Enabled", BindingFlags.SetProperty, null, rule, new object[] { true });
            rulesCol.GetType().InvokeMember("Add", BindingFlags.InvokeMethod, null, rulesCol, new object[] { rule });
        }

        private static void ToggleMatchingAllowRules(object rulesCol, string packageFamily, string pkgSid, string safeName, string exePath, bool enable)
        {
            string lowSafe = (safeName ?? "").ToLowerInvariant();
            string lowPkg = (packageFamily ?? "").ToLowerInvariant();
            string normExe = NormalizePath(exePath);

            foreach (object rule in (IEnumerable)rulesCol)
            {
                try
                {
                    Type rt = rule.GetType();
                    int action = Convert.ToInt32(rt.InvokeMember("Action", BindingFlags.GetProperty, null, rule, null));
                    if (action != 1) continue; // Only Allow rules (1 = Allow, 0 = Block)

                    string rName = (rt.InvokeMember("Name", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                    if (rName.StartsWith(RulePrefix, StringComparison.OrdinalIgnoreCase)) continue;

                    string rGroup = (rt.InvokeMember("Grouping", BindingFlags.GetProperty, null, rule, null) ?? "").ToString().ToLowerInvariant();
                    string rApp = NormalizePath((rt.InvokeMember("ApplicationName", BindingFlags.GetProperty, null, rule, null) ?? "").ToString());
                    string rPkgSid = "";
                    try
                    {
                        rPkgSid = (rt.InvokeMember("LocalAppPackageId", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                    }
                    catch { }

                    bool match = false;
                    if (!string.IsNullOrEmpty(pkgSid) && rPkgSid.Equals(pkgSid, StringComparison.OrdinalIgnoreCase))
                        match = true;
                    if (!string.IsNullOrEmpty(lowPkg) && rName.ToLowerInvariant().Contains(lowPkg))
                        match = true;
                    if (!string.IsNullOrEmpty(lowSafe) && lowSafe.Length >= 3 && (rGroup.Contains(lowSafe) || rName.ToLowerInvariant().Contains(lowSafe)))
                        match = true;
                    if (!string.IsNullOrEmpty(normExe) && rApp == normExe)
                        match = true;

                    if (match)
                    {
                        rt.InvokeMember("Enabled", BindingFlags.SetProperty, null, rule, new object[] { enable });
                    }
                }
                catch { }
            }
        }

        private static void TerminateAppProcesses(string exePath, string packageFamily, string appName, List<string> companionExes, string pwaAppId)
        {
            try
            {
                HashSet<string> targetExeNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                if (!string.IsNullOrEmpty(exePath))
                    targetExeNames.Add(Path.GetFileNameWithoutExtension(exePath));
                if (companionExes != null)
                {
                    foreach (string ce in companionExes)
                    {
                        if (!string.IsNullOrEmpty(ce))
                            targetExeNames.Add(Path.GetFileNameWithoutExtension(ce));
                    }
                }

                string pkgPrefix = "";
                if (!string.IsNullOrEmpty(packageFamily))
                {
                    string[] parts = packageFamily.Split('_')[0].Split('.');
                    pkgPrefix = parts[parts.Length - 1].ToLowerInvariant();
                }

                foreach (Process p in Process.GetProcesses())
                {
                    try
                    {
                        string pname = p.ProcessName;
                        if (targetExeNames.Contains(pname) ||
                            (pkgPrefix.Length > 2 && pname.ToLowerInvariant().Contains(pkgPrefix)))
                        {
                            p.Kill();
                        }
                    }
                    catch { }
                    finally { p.Dispose(); }
                }

                if (!string.IsNullOrEmpty(pwaAppId))
                {
                    try
                    {
                        using (ManagementObjectSearcher searcher = new ManagementObjectSearcher("SELECT ProcessId, CommandLine FROM Win32_Process"))
                        {
                            foreach (ManagementObject obj in searcher.Get())
                            {
                                try
                                {
                                    object cmdObj = obj["CommandLine"];
                                    if (cmdObj != null && cmdObj.ToString().IndexOf(pwaAppId, StringComparison.OrdinalIgnoreCase) >= 0)
                                    {
                                        int pid = Convert.ToInt32(obj["ProcessId"]);
                                        Process.GetProcessById(pid).Kill();
                                    }
                                }
                                catch { }
                            }
                        }
                    }
                    catch { }
                }

                if (!string.IsNullOrEmpty(appName) && appName.Length >= 3)
                {
                    string lowTitle = appName.ToLowerInvariant();
                    EnumWindows(delegate(IntPtr hWnd, IntPtr lParam)
                    {
                        if (IsWindowVisible(hWnd))
                        {
                            int len = GetWindowTextLength(hWnd);
                            if (len > 0)
                            {
                                StringBuilder sb = new StringBuilder(len + 1);
                                GetWindowText(hWnd, sb, sb.Capacity);
                                if (sb.ToString().ToLowerInvariant().Contains(lowTitle))
                                {
                                    PostMessage(hWnd, WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
                                }
                            }
                        }
                        return true;
                    }, IntPtr.Zero);
                }
            }
            catch { }
        }

        private static bool BlockApp(string exePath, string packageFamily, string appName, List<string> domains, List<string> companionExes, string pwaAppId, out string msg)
        {
            string identifier = BuildIdentifier(exePath, packageFamily, appName);
            string appHash = GetAppHash(identifier);
            string safeName = CleanName(appName);

            string dummyMsg;
            UnblockApp(exePath, packageFamily, appName, companionExes, out dummyMsg);

            bool successAny = false;
            if (domains != null && domains.Count > 0)
            {
                if (ManageHostsBlock(appHash, safeName, domains, true))
                    successAny = true;
            }

            Type policyType = Type.GetTypeFromProgID("HNetCfg.FwPolicy2");
            Type ruleType = Type.GetTypeFromProgID("HNetCfg.FWRule");
            object policy = Activator.CreateInstance(policyType);
            object rulesCol = policyType.InvokeMember("Rules", BindingFlags.GetProperty, null, policy, null);

            string pkgSid = DerivePackageSid(packageFamily);
            if (!string.IsNullOrEmpty(packageFamily))
            {
                ToggleMatchingAllowRules(rulesCol, packageFamily, pkgSid, safeName, exePath, false);
                if (!string.IsNullOrEmpty(pkgSid))
                {
                    try
                    {
                        AddPackageFirewallRule(rulesCol, ruleType, string.Format("{0}-Out-{1}-Pkg-{2}", RulePrefix, safeName, appHash), 2, pkgSid);
                        AddPackageFirewallRule(rulesCol, ruleType, string.Format("{0}-In-{1}-Pkg-{2}", RulePrefix, safeName, appHash), 1, pkgSid);
                        successAny = true;
                    }
                    catch { }
                }
            }

            List<string> allExes = new List<string>();
            if (!string.IsNullOrEmpty(exePath) && File.Exists(exePath))
                allExes.Add(exePath);
            if (companionExes != null)
            {
                foreach (string ce in companionExes)
                {
                    if (!string.IsNullOrEmpty(ce) && File.Exists(ce) && !ce.Equals(exePath, StringComparison.OrdinalIgnoreCase))
                        allExes.Add(ce);
                }
            }

            foreach (string targetExe in allExes)
            {
                string h = GetAppHash(NormalizePath(targetExe));
                try
                {
                    AddExeFirewallRule(rulesCol, ruleType, string.Format("{0} - Out - {1} [exe-{2}]", RulePrefix, safeName, h), 2, targetExe);
                    AddExeFirewallRule(rulesCol, ruleType, string.Format("{0} - In - {1} [exe-{2}]", RulePrefix, safeName, h), 1, targetExe);
                    successAny = true;
                }
                catch { }
            }

            TerminateAppProcesses(exePath, packageFamily, appName, companionExes, pwaAppId);

            msg = successAny ? "Traffic blocked successfully." : "Failed to create firewall rule.";
            return successAny;
        }

        private static bool UnblockApp(string exePath, string packageFamily, string appName, List<string> companionExes, out string msg)
        {
            string identifier = BuildIdentifier(exePath, packageFamily, appName);
            string appHash = GetAppHash(identifier);
            string safeName = CleanName(appName);

            ManageHostsBlock(appHash, safeName, null, false);

            HashSet<string> hashes = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            hashes.Add(appHash);
            if (companionExes != null)
            {
                foreach (string ce in companionExes)
                {
                    if (!string.IsNullOrEmpty(ce))
                        hashes.Add(GetAppHash(NormalizePath(ce)));
                }
            }

            Type policyType = Type.GetTypeFromProgID("HNetCfg.FwPolicy2");
            object policy = Activator.CreateInstance(policyType);
            object rulesCol = policyType.InvokeMember("Rules", BindingFlags.GetProperty, null, policy, null);

            List<string> toRemove = new List<string>();
            foreach (object rule in (IEnumerable)rulesCol)
            {
                try
                {
                    string rName = (rule.GetType().InvokeMember("Name", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                    if (!rName.StartsWith(RulePrefix, StringComparison.OrdinalIgnoreCase)) continue;
                    foreach (string h in hashes)
                    {
                        if (rName.IndexOf(h, StringComparison.OrdinalIgnoreCase) >= 0)
                        {
                            toRemove.Add(rName);
                            break;
                        }
                    }
                }
                catch { }
            }

            foreach (string rName in toRemove)
            {
                try { rulesCol.GetType().InvokeMember("Remove", BindingFlags.InvokeMethod, null, rulesCol, new object[] { rName }); }
                catch { }
            }

            string pkgSid = DerivePackageSid(packageFamily);
            if (!string.IsNullOrEmpty(packageFamily) || !string.IsNullOrEmpty(exePath))
            {
                ToggleMatchingAllowRules(rulesCol, packageFamily, pkgSid, safeName, exePath, true);
            }

            msg = "Network access restored.";
            return true;
        }

        private static bool UnblockAllManaged(out string msg)
        {
            ClearAllManagedHosts();

            Type policyType = Type.GetTypeFromProgID("HNetCfg.FwPolicy2");
            object policy = Activator.CreateInstance(policyType);
            object rulesCol = policyType.InvokeMember("Rules", BindingFlags.GetProperty, null, policy, null);

            List<string> toRemove = new List<string>();
            foreach (object rule in (IEnumerable)rulesCol)
            {
                try
                {
                    Type rt = rule.GetType();
                    string rName = (rt.InvokeMember("Name", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                    if (rName.StartsWith(RulePrefix, StringComparison.OrdinalIgnoreCase))
                    {
                        toRemove.Add(rName);
                    }
                    else
                    {
                        int action = Convert.ToInt32(rt.InvokeMember("Action", BindingFlags.GetProperty, null, rule, null));
                        bool enabled = Convert.ToBoolean(rt.InvokeMember("Enabled", BindingFlags.GetProperty, null, rule, null));
                        string rPkg = "";
                        try { rPkg = (rt.InvokeMember("LocalAppPackageId", BindingFlags.GetProperty, null, rule, null) ?? "").ToString(); } catch { }
                        if (action == 1 && !enabled && !string.IsNullOrEmpty(rPkg))
                        {
                            rt.InvokeMember("Enabled", BindingFlags.SetProperty, null, rule, new object[] { true });
                        }
                    }
                }
                catch { }
            }

            foreach (string rName in toRemove)
            {
                try { rulesCol.GetType().InvokeMember("Remove", BindingFlags.InvokeMethod, null, rulesCol, new object[] { rName }); }
                catch { }
            }

            msg = "All AppNetBlocker rules and host blocks cleared.";
            return true;
        }

        private static Dictionary<string, object> SyncFirewallState()
        {
            List<string> blockedPaths = new List<string>();
            List<string> blockedHashes = new List<string>();
            List<string> disabledSids = new List<string>();
            HashSet<string> pathSet = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            HashSet<string> hashSet = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            HashSet<string> sidSet = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            int total = 0;

            Regex hashRx = new Regex(@"([a-f0-9]{8})", RegexOptions.IgnoreCase);

            Type policyType = Type.GetTypeFromProgID("HNetCfg.FwPolicy2");
            object policy = Activator.CreateInstance(policyType);
            object rulesCol = policyType.InvokeMember("Rules", BindingFlags.GetProperty, null, policy, null);

            foreach (object rule in (IEnumerable)rulesCol)
            {
                total++;
                try
                {
                    Type rt = rule.GetType();
                    string rName = (rt.InvokeMember("Name", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                    int action = Convert.ToInt32(rt.InvokeMember("Action", BindingFlags.GetProperty, null, rule, null));
                    bool enabled = Convert.ToBoolean(rt.InvokeMember("Enabled", BindingFlags.GetProperty, null, rule, null));
                    string appPath = (rt.InvokeMember("ApplicationName", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();

                    if (rName.StartsWith(RulePrefix, StringComparison.OrdinalIgnoreCase))
                    {
                        Match m = hashRx.Match(rName);
                        if (m.Success) hashSet.Add(m.Groups[1].Value.ToLowerInvariant());
                    }

                    if (action == 0 && enabled && !string.IsNullOrEmpty(appPath))
                    {
                        pathSet.Add(NormalizePath(appPath));
                    }

                    if (action == 1 && !enabled)
                    {
                        try
                        {
                            string rPkg = (rt.InvokeMember("LocalAppPackageId", BindingFlags.GetProperty, null, rule, null) ?? "").ToString();
                            if (!string.IsNullOrEmpty(rPkg)) sidSet.Add(rPkg);
                        }
                        catch { }
                    }
                }
                catch { }
            }

            try
            {
                if (File.Exists(HostsFilePath))
                {
                    string hText = File.ReadAllText(HostsFilePath, Encoding.UTF8);
                    foreach (Match m in Regex.Matches(hText, @"# \[app:([a-f0-9]{8}):", RegexOptions.IgnoreCase))
                    {
                        hashSet.Add(m.Groups[1].Value.ToLowerInvariant());
                    }
                }
            }
            catch { }

            blockedPaths.AddRange(pathSet);
            blockedHashes.AddRange(hashSet);
            disabledSids.AddRange(sidSet);

            Dictionary<string, object> res = new Dictionary<string, object>();
            res["ok"] = true;
            res["blocked_paths"] = blockedPaths;
            res["blocked_hashes"] = blockedHashes;
            res["disabled_sids"] = disabledSids;
            res["total_rules"] = total;
            return res;
        }
    }
}
