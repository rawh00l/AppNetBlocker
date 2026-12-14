using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.ServiceProcess;
using System.Threading;
using System.Windows.Forms;
using System.Runtime.InteropServices;

namespace AppNetBlockerSetup
{
    public class SetupForm : Form
    {
        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        private Panel _cardPerm;
        private Panel _cardTemp;
        private RadioButton _rbPerm;
        private RadioButton _rbTemp;
        private CheckBox _chkDesktop;
        private CheckBox _chkLaunch;
        private Button _btnCancel;
        private Button _btnInstall;
        private ProgressBar _progress;
        private Label _lblStatus;

        private const string InstallDir = @"C:\Program Files\AppNetBlocker";

        public SetupForm()
        {
            this.Text = "AppNetBlocker Setup";
            this.FormBorderStyle = FormBorderStyle.FixedDialog;
            this.MaximizeBox = false;
            this.MinimizeBox = true;
            this.StartPosition = FormStartPosition.CenterScreen;
            this.ClientSize = new Size(460, 465);
            this.BackColor = Color.FromArgb(18, 18, 20);
            this.ForeColor = Color.FromArgb(245, 245, 247);
            this.Font = new Font("Segoe UI", 9.5f);

            try
            {
                using (Stream icoStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("app.ico"))
                {
                    if (icoStream != null) this.Icon = new Icon(icoStream);
                }
            }
            catch { }

            try
            {
                int dark = 1;
                DwmSetWindowAttribute(this.Handle, 20, ref dark, sizeof(int));
            }
            catch { }

            InitUi();
        }

        private void InitUi()
        {
            Label lblTitle = new Label();
            lblTitle.Text = "Install AppNetBlocker";
            lblTitle.Font = new Font("Segoe UI", 15f, FontStyle.Bold);
            lblTitle.ForeColor = Color.White;
            lblTitle.Location = new Point(24, 20);
            lblTitle.AutoSize = true;
            this.Controls.Add(lblTitle);

            Label lblSub = new Label();
            lblSub.Text = "Installs cleanly to Program Files and registers in Windows Installed Apps.";
            lblSub.ForeColor = Color.FromArgb(174, 174, 178);
            lblSub.Location = new Point(24, 52);
            lblSub.Size = new Size(412, 22);
            this.Controls.Add(lblSub);

            // Option 1: Permanent Service
            _cardPerm = new Panel();
            _cardPerm.BackColor = Color.FromArgb(27, 27, 31);
            _cardPerm.Location = new Point(24, 88);
            _cardPerm.Size = new Size(412, 92);
            this.Controls.Add(_cardPerm);

            _rbPerm = new RadioButton();
            _rbPerm.Text = "Permanent Background Service (Recommended)";
            _rbPerm.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            _rbPerm.ForeColor = Color.White;
            _rbPerm.Checked = true;
            _rbPerm.Location = new Point(14, 12);
            _rbPerm.AutoSize = true;
            _cardPerm.Controls.Add(_rbPerm);

            Label descPerm = new Label();
            descPerm.Text = "Grants permission once now. All future launches & toggles run silently with zero UAC prompts and zero console popups.";
            descPerm.ForeColor = Color.FromArgb(174, 174, 178);
            descPerm.Font = new Font("Segoe UI", 8.75f);
            descPerm.Location = new Point(32, 38);
            descPerm.Size = new Size(368, 44);
            _cardPerm.Controls.Add(descPerm);

            // Option 2: Temporary Access
            _cardTemp = new Panel();
            _cardTemp.BackColor = Color.FromArgb(27, 27, 31);
            _cardTemp.Location = new Point(24, 192);
            _cardTemp.Size = new Size(412, 86);
            this.Controls.Add(_cardTemp);

            _rbTemp = new RadioButton();
            _rbTemp.Text = "Temporary Session Access";
            _rbTemp.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            _rbTemp.ForeColor = Color.White;
            _rbTemp.Location = new Point(14, 12);
            _rbTemp.AutoSize = true;
            _cardTemp.Controls.Add(_rbTemp);

            Label descTemp = new Label();
            descTemp.Text = "Does not install a background service. Prompts Windows UAC when you elevate for a session.";
            descTemp.ForeColor = Color.FromArgb(174, 174, 178);
            descTemp.Font = new Font("Segoe UI", 8.75f);
            descTemp.Location = new Point(32, 38);
            descTemp.Size = new Size(368, 38);
            _cardTemp.Controls.Add(descTemp);

            _rbPerm.CheckedChanged += delegate(object s, EventArgs e) { if (_rbPerm.Checked) _rbTemp.Checked = false; };
            _rbTemp.CheckedChanged += delegate(object s, EventArgs e) { if (_rbTemp.Checked) _rbPerm.Checked = false; };
            _cardPerm.Click += delegate(object s, EventArgs e) { _rbPerm.Checked = true; };
            descPerm.Click += delegate(object s, EventArgs e) { _rbPerm.Checked = true; };
            _cardTemp.Click += delegate(object s, EventArgs e) { _rbTemp.Checked = true; };
            descTemp.Click += delegate(object s, EventArgs e) { _rbTemp.Checked = true; };

            _chkDesktop = new CheckBox();
            _chkDesktop.Text = "Create Desktop shortcut";
            _chkDesktop.ForeColor = Color.White;
            _chkDesktop.Checked = true;
            _chkDesktop.Location = new Point(26, 294);
            _chkDesktop.AutoSize = true;
            this.Controls.Add(_chkDesktop);

            _chkLaunch = new CheckBox();
            _chkLaunch.Text = "Launch AppNetBlocker after installation";
            _chkLaunch.ForeColor = Color.White;
            _chkLaunch.Checked = true;
            _chkLaunch.Location = new Point(26, 322);
            _chkLaunch.AutoSize = true;
            this.Controls.Add(_chkLaunch);

            _lblStatus = new Label();
            _lblStatus.Text = "";
            _lblStatus.ForeColor = Color.FromArgb(174, 174, 178);
            _lblStatus.Location = new Point(24, 358);
            _lblStatus.Size = new Size(412, 20);
            this.Controls.Add(_lblStatus);

            _progress = new ProgressBar();
            _progress.Style = ProgressBarStyle.Marquee;
            _progress.Location = new Point(24, 382);
            _progress.Size = new Size(412, 8);
            _progress.Visible = false;
            this.Controls.Add(_progress);

            _btnCancel = new Button();
            _btnCancel.Text = "Cancel";
            _btnCancel.FlatStyle = FlatStyle.Flat;
            _btnCancel.FlatAppearance.BorderSize = 0;
            _btnCancel.BackColor = Color.Transparent;
            _btnCancel.ForeColor = Color.FromArgb(174, 174, 178);
            _btnCancel.Location = new Point(236, 408);
            _btnCancel.Size = new Size(88, 34);
            _btnCancel.Click += delegate(object s, EventArgs e) { this.Close(); };
            this.Controls.Add(_btnCancel);

            _btnInstall = new Button();
            _btnInstall.Text = "Install";
            _btnInstall.FlatStyle = FlatStyle.Flat;
            _btnInstall.FlatAppearance.BorderSize = 0;
            _btnInstall.BackColor = Color.FromArgb(10, 132, 255);
            _btnInstall.ForeColor = Color.White;
            _btnInstall.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
            _btnInstall.Location = new Point(332, 408);
            _btnInstall.Size = new Size(104, 34);
            _btnInstall.Click += OnInstallClick;
            this.Controls.Add(_btnInstall);
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            bool usePerm = _rbPerm.Checked;
            bool createDesk = _chkDesktop.Checked;
            bool launchAfter = _chkLaunch.Checked;

            _btnInstall.Enabled = false;
            _btnCancel.Enabled = false;
            _progress.Visible = true;
            _lblStatus.Text = "Stopping any existing service and extracting files...";

            Thread worker = new Thread(delegate()
            {
                string err = "";
                bool ok = RunInstall(usePerm, createDesk, launchAfter, out err);
                this.BeginInvoke((Action)delegate()
                {
                    _progress.Visible = false;
                    if (ok)
                    {
                        _lblStatus.ForeColor = Color.FromArgb(52, 199, 89);
                        _lblStatus.Text = "Installation complete.";
                        this.Close();
                    }
                    else
                    {
                        _btnInstall.Enabled = true;
                        _btnCancel.Enabled = true;
                        _lblStatus.ForeColor = Color.FromArgb(255, 90, 82);
                        _lblStatus.Text = "Setup failed.";
                        MessageBox.Show(err, "AppNetBlocker Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                });
            });
            worker.IsBackground = true;
            worker.Start();
        }

        private static void StopExistingProcessesAndService()
        {
            try
            {
                using (ServiceController sc = new ServiceController("AppNetBlockerSvc"))
                {
                    if (sc.Status != ServiceControllerStatus.Stopped && sc.Status != ServiceControllerStatus.StopPending)
                    {
                        sc.Stop();
                        sc.WaitForStatus(ServiceControllerStatus.Stopped, TimeSpan.FromSeconds(5));
                    }
                }
            }
            catch { }

            try
            {
                foreach (Process p in Process.GetProcessesByName("AppNetBlocker"))
                {
                    try { p.Kill(); p.WaitForExit(2000); } catch { }
                }
            }
            catch { }
        }

        private static void ExtractResource(string resName, string destPath)
        {
            using (Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(resName))
            {
                if (s == null) throw new Exception("Missing bundled setup resource: " + resName);
                using (FileStream fs = new FileStream(destPath, FileMode.Create, FileAccess.Write, FileShare.None))
                {
                    s.CopyTo(fs);
                }
            }
        }

        private bool RunInstall(bool usePerm, bool createDesk, bool launchAfter, out string error)
        {
            error = "";
            try
            {
                StopExistingProcessesAndService();
                Directory.CreateDirectory(InstallDir);

                string destExe = Path.Combine(InstallDir, "AppNetBlocker.exe");
                string destSvc = Path.Combine(InstallDir, "AppNetBlockerService.exe");
                string destIco = Path.Combine(InstallDir, "app.ico");

                ExtractResource("AppNetBlocker.exe", destExe);
                ExtractResource("AppNetBlockerService.exe", destSvc);
                ExtractResource("app.ico", destIco);

                this.BeginInvoke((Action)delegate() { _lblStatus.Text = "Registering Installed Apps & firewall service..."; });

                string modeFlag = usePerm ? "--perm" : "--temp";
                string deskFlag = createDesk ? "--desktop" : "--no-desktop";
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = destExe;
                psi.Arguments = "--finalize-install " + modeFlag + " " + deskFlag;
                psi.WorkingDirectory = InstallDir;
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                using (Process p = Process.Start(psi))
                {
                    p.WaitForExit(45000);
                    if (p.ExitCode != 0)
                    {
                        error = "Registration exited with code " + p.ExitCode;
                        return false;
                    }
                }

                if (launchAfter)
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo("explorer.exe", "\"" + destExe + "\""));
                    }
                    catch { }
                }
                return true;
            }
            catch (Exception ex)
            {
                error = ex.Message;
                return false;
            }
        }

        [STAThread]
        public static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm());
        }
    }
}
