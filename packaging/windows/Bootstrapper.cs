// Dropen3 Windows bootstrapper. No Python or scientific DLL imports here.
// Compile with Windows .NET Framework C# compiler (x64, C# 5-compatible).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class ReleaseFile {
    internal string Name, Hash;
    internal long Size;
    internal bool Fast;
}

internal sealed class Diagnosis {
    internal List<ReleaseFile> Damaged = new List<ReleaseFile>();
    internal bool RuntimeMissing;
    internal bool Ready { get { return !RuntimeMissing && Damaged.Count == 0; } }
}

internal static class Bootstrap {
    internal static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    internal static readonly string App = Path.Combine(Root, "app");
    internal static readonly string Logs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Dropen3", "logs");
    internal static readonly string Log = Path.Combine(Logs, "bootstrap.log");
    internal static readonly string Exe = Path.Combine(App, "Dropen3App.exe");
    internal static List<ReleaseFile> Files;
    internal static readonly string[] RuntimeNames = { "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll" };

    internal static void Write(string message) {
        try { Directory.CreateDirectory(Logs); File.AppendAllText(Log, DateTime.UtcNow.ToString("o") + " " + message + Environment.NewLine); }
        catch (IOException) { } catch (UnauthorizedAccessException) { }
    }
    internal static string Hash(string file) {
        using (var sha = SHA256.Create()) using (var stream = File.OpenRead(file))
            return BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
    }
    internal static bool SameHash(string a, string b) { return String.Equals(a, b, StringComparison.OrdinalIgnoreCase); }

    // Exact manifest path only; reject traversal and reparse points before reading/writing.
    internal static string SafePath(string root, string name) {
        if (String.IsNullOrWhiteSpace(name) || name.IndexOf('\\') >= 0 || name.IndexOf(':') >= 0 || name.StartsWith("/"))
            throw new InvalidDataException("Invalid release path.");
        string[] parts = name.Split('/');
        string result = Path.GetFullPath(root);
        CheckLink(result);
        foreach (string part in parts) {
            if (part.Length == 0 || part == "." || part == ".." || part.EndsWith(".") || part.EndsWith(" ") || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                throw new InvalidDataException("Invalid release path component.");
            result = Path.Combine(result, part);
            CheckLink(result);
        }
        return result;
    }
    private static void CheckLink(string path) {
        if ((File.Exists(path) || Directory.Exists(path)) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Linked application paths are not supported: " + path);
    }
    internal static List<ReleaseFile> ReadManifest() {
        string path = Path.Combine(Root, "release-manifest.tsv");
        if (!File.Exists(path) || !SameHash(Hash(path), BuildInfo.ManifestSha256))
            throw new InvalidDataException("Release manifest missing or modified. Extract a verified copy of the same Dropen3 release.");
        var files = new List<ReleaseFile>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (string line in File.ReadAllLines(path, Encoding.UTF8)) {
            string[] p = line.Split('\t'); long size;
            if (p.Length != 4 || p[0].Length != 64 || !p[0].All(Uri.IsHexDigit) || !Int64.TryParse(p[1], out size) || size < 0 || (p[2] != "0" && p[2] != "1") || !seen.Add(p[3]))
                throw new InvalidDataException("Invalid release manifest record.");
            // Lexical validation only here, not one filesystem probe per DLL.
            if (p[3].StartsWith("/") || p[3].Contains("\\") || p[3].Contains(":") || p[3].Split('/').Any(x => x.Length == 0 || x == "." || x == ".." || x.EndsWith(".") || x.EndsWith(" ") || x.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0))
                throw new InvalidDataException("Invalid release manifest path.");
            files.Add(new ReleaseFile { Hash = p[0], Size = size, Fast = p[2] == "1", Name = p[3] });
        }
        if (!files.Any(f => f.Name == "Dropen3App.exe" && f.Fast)) throw new InvalidDataException("Missing application manifest record.");
        return files;
    }
    private static bool Intact(ReleaseFile f, bool deep) {
        string path = SafePath(App, f.Name);
        return File.Exists(path) && new FileInfo(path).Length == f.Size && (!deep || SameHash(Hash(path), f.Hash));
    }
    internal static bool RuntimePresent() {
        // A bundled app-local DLL is sufficient; do not require global Python or a registry entry.
        // This checks presence, not binary compatibility. The actual application probe checks loading.
        return RuntimeNames.All(name => File.Exists(Path.Combine(App, name)) || File.Exists(Path.Combine(App, "_internal", name)) || File.Exists(Path.Combine(Environment.SystemDirectory, name)));
    }
    internal static Diagnosis Check(bool deep, Action<string> report) {
        var d = new Diagnosis();
        var selection = deep ? Files : Files.Where(f => f.Fast).ToList();
        report(deep ? "Checking release file hashes..." : "Checking essential files...");
        int count = 0;
        foreach (var f in selection) {
            if (!Intact(f, deep)) d.Damaged.Add(f);
            count++;
            if (deep && (count % 100 == 0 || count == selection.Count)) report("Verified " + count + " / " + selection.Count + " release file records.");
        }
        d.RuntimeMissing = !RuntimePresent();
        report("Release files requiring repair: " + d.Damaged.Count);
        report(d.RuntimeMissing ? "Microsoft Visual C++ runtime: files missing." : "Microsoft Visual C++ runtime: required DLLs found.");
        return d;
    }
    internal static void Repair(string archive, Diagnosis d, Action<string> report) {
        if (!SameHash(Hash(archive), BuildInfo.RepairSha256))
            throw new InvalidDataException("Recovery archive does not match this build. No files were changed.");
        // Stage and validate ALL requested members before modifying any application file.
        string stage = Path.Combine(Root, ".repair-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(stage);
        try {
            using (var z = ZipFile.OpenRead(archive)) {
                foreach (ReleaseFile f in d.Damaged) {
                    var entry = z.GetEntry(f.Name);
                    if (entry == null || entry.Length != f.Size) throw new InvalidDataException("Recovery entry missing: " + f.Name);
                    string tmp = SafePath(stage, f.Name);
                    Directory.CreateDirectory(Path.GetDirectoryName(tmp));
                    entry.ExtractToFile(tmp, false);
                    if (!SameHash(Hash(tmp), f.Hash)) throw new InvalidDataException("Recovery hash mismatch: " + f.Name);
                }
            }
            var changed = new List<ReleaseFile>();
            string backup = Path.Combine(stage, "backup-" + Guid.NewGuid().ToString("N"));
            try {
                foreach (ReleaseFile f in d.Damaged) {
                    string target = SafePath(App, f.Name), tmp = SafePath(stage, f.Name);
                    string old = SafePath(backup, f.Name);
                    Directory.CreateDirectory(Path.GetDirectoryName(target));
                    Directory.CreateDirectory(Path.GetDirectoryName(old));
                    if (File.Exists(target)) File.Replace(tmp, target, old);
                    else File.Move(tmp, target);
                    changed.Add(f);
                    report("Restored " + f.Name);
                }
                foreach (var f in changed) if (!Intact(f, true)) throw new IOException("Post-repair verification failed: " + f.Name);
            } catch {
                foreach (var f in changed.AsEnumerable().Reverse()) {
                    try {
                        string target = SafePath(App, f.Name), old = SafePath(backup, f.Name);
                        if (File.Exists(old)) File.Replace(old, target, null);
                        else if (File.Exists(target)) File.Delete(target);
                    } catch (Exception e) { Write("Rollback failed: " + e.Message); }
                }
                // Keep backups and staging evidence for manual recovery.
                Write("Recovery staging retained: " + stage);
                throw;
            }
            try { Directory.Delete(stage, true); } catch (IOException e) { Write("Recovery cleanup failed: " + e.Message); } catch (UnauthorizedAccessException e) { Write("Recovery cleanup failed: " + e.Message); }
        } catch { Write("Recovery staging retained if present: " + stage); throw; }
    }
    private static bool VerifiedMicrosoftSignature(string file) {
        string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        var start = new ProcessStartInfo(powershell, "-NoLogo -NoProfile -NonInteractive -Command \"$s = Get-AuthenticodeSignature -LiteralPath $env:DROPEN3_VERIFY_FILE; if ($s.Status -eq 'Valid' -and $s.SignerCertificate.GetNameInfo([System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName,$false) -eq 'Microsoft Corporation') { exit 0 }; exit 1\"");
        start.UseShellExecute = false; start.CreateNoWindow = true;
        start.EnvironmentVariables["DROPEN3_VERIFY_FILE"] = file;
        using (var p = Process.Start(start)) {
            if (!p.WaitForExit(60000)) { try { p.Kill(); } catch { } return false; }
            return p.ExitCode == 0;
        }
    }
    internal static void InstallRuntime(Action<string> report) {
        string source = Path.Combine(Root, "prerequisites", "vc_redist.x64.exe");
        if (!File.Exists(source)) throw new FileNotFoundException("The pinned Microsoft installer is missing. Extract the complete distribution again.", source);
        string temp = Path.Combine(Path.GetTempPath(), "Dropen3-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        string installer = Path.Combine(temp, "vc_redist.x64.exe");
        try {
            File.Copy(source, installer, false);
            report("Verifying Microsoft installer hash and Authenticode signature...");
            if (!SameHash(Hash(installer), BuildInfo.RedistSha256) || !VerifiedMicrosoftSignature(installer))
                throw new InvalidDataException("Microsoft installer verification failed. Installation refused.");
            report("Installing Microsoft Visual C++ Redistributable (x64). Approve the Windows UAC prompt if requested.");
            var start = new ProcessStartInfo(installer, "/install /passive /norestart");
            start.UseShellExecute = true; start.Verb = "runas";
            using (var p = Process.Start(start)) {
                p.WaitForExit(); Write("VC installer exit code: " + p.ExitCode);
                if (p.ExitCode == 3010 || p.ExitCode == 1641) throw new InvalidOperationException("Windows reports that a restart is required. Restart manually before opening Dropen3 again.");
                // 1638 can mean a newer version exists; check actual required files again.
                if ((p.ExitCode != 0 && p.ExitCode != 1638) || !RuntimePresent()) throw new InvalidOperationException("Runtime installation did not resolve the missing files (exit " + p.ExitCode + ").");
            }
            report("Microsoft Visual C++ runtime files found after installation.");
        } finally { try { Directory.Delete(temp, true); } catch { } }
    }
    internal static int RunApp(bool probe) {
        var start = new ProcessStartInfo(Exe, probe ? "--preflight-probe" : "");
        start.WorkingDirectory = App; start.UseShellExecute = false; start.CreateNoWindow = true;
        using (var p = Process.Start(start)) {
            if (probe && !p.WaitForExit(90000)) { try { p.Kill(); } catch { } throw new TimeoutException("Application smoke check exceeded 90 seconds."); }
            if (!probe) p.WaitForExit();
            return p.ExitCode;
        }
    }
    [STAThread]
    private static void Main(string[] args) {
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false);
        try {
            if (!Environment.Is64BitOperatingSystem || !Environment.Is64BitProcess) throw new PlatformNotSupportedException("Dropen3 requires a supported 64-bit Windows environment.");
            string architecture = Environment.GetEnvironmentVariable("PROCESSOR_ARCHITEW6432") ?? Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE");
            if (!String.Equals(architecture, "AMD64", StringComparison.OrdinalIgnoreCase)) throw new PlatformNotSupportedException("This release targets Windows x64 (AMD64). ARM64 has not been validated.");
            using (var sha = SHA256.Create()) {
                string mutexName = "Local\\Dropen3-" + BitConverter.ToString(sha.ComputeHash(Encoding.UTF8.GetBytes(Root.ToUpperInvariant()))).Replace("-", "");
                bool first;
                using (var mutex = new Mutex(true, mutexName, out first)) {
                    if (!first) { MessageBox.Show("Dropen3 is already running or preparing this installation.", "Dropen3"); return; }
                    Files = ReadManifest();
                    var initial = Check(false, Write);
                    bool diagnose = args.Contains("--diagnose");
                    if (diagnose || !initial.Ready) {
                        using (var form = new SetupWindow()) if (form.ShowDialog() != DialogResult.OK) return;
                    }
                    int result;
                    try { result = RunApp(false); } catch (System.ComponentModel.Win32Exception e) { Write(e.ToString()); result = 72; }
                    Write("Application exit code: " + result);
                    if (result != 0) {
                        using (var form = new SetupWindow()) if (form.ShowDialog() == DialogResult.OK) {
                            result = RunApp(false); Write("Application retry exit code: " + result);
                            if (result != 0) MessageBox.Show("Dropen3 could not start. See logs in:\n" + Logs, "Dropen3", MessageBoxButtons.OK, MessageBoxIcon.Error);
                        }
                    }
                }
            }
        } catch (Exception ex) { Write(ex.ToString()); MessageBox.Show(ex.Message + "\n\nLogs: " + Logs, "Dropen3 — Startup error", MessageBoxButtons.OK, MessageBoxIcon.Error); }
    }
}

internal sealed class SetupWindow : Form {
    private readonly Label status = new Label();
    private readonly TextBox details = new TextBox();
    private readonly ProgressBar progress = new ProgressBar();
    private readonly Button action = new Button(), retry = new Button(), close = new Button();
    private Diagnosis diagnosis;
    private bool busy;
    internal SetupWindow() {
        Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Text = "Dropen3 — Environment Setup"; StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(680, 465); MinimumSize = new Size(620, 420); BackColor = Color.FromArgb(24, 27, 33); ForeColor = Color.White;
        Font = new Font("Segoe UI", 10); AutoScaleMode = AutoScaleMode.Dpi;
        var heading = new Label { Text = "Dropen3", Font = new Font("Segoe UI", 23, FontStyle.Bold), AutoSize = true, Location = new Point(82, 16) };
        var subtitle = new Label { Text = "Scientific Wettability & Droplet Impact Analysis", AutoSize = true, Location = new Point(86, 60), ForeColor = Color.Silver };
        status.SetBounds(26, 100, 628, 48); status.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right; status.Text = "Preparing your environment...";
        progress.SetBounds(26, 153, 628, 12); progress.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right;
        details.SetBounds(26, 184, 628, 208); details.Anchor = AnchorStyles.Top | AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right;
        details.Multiline = true; details.ReadOnly = true; details.ScrollBars = ScrollBars.Vertical; details.BackColor = Color.FromArgb(13, 15, 19); details.ForeColor = Color.Gainsboro;
        action.Text = "Install / repair"; action.SetBounds(26, 409, 162, 34); action.Anchor = AnchorStyles.Bottom | AnchorStyles.Left;
        retry.Text = "Check again"; retry.SetBounds(200, 409, 132, 34); retry.Anchor = AnchorStyles.Bottom | AnchorStyles.Left;
        close.Text = "Close"; close.SetBounds(542, 409, 112, 34); close.Anchor = AnchorStyles.Bottom | AnchorStyles.Right;
        foreach (Button b in new[] { action, retry, close }) { b.FlatStyle = FlatStyle.Flat; b.BackColor = Color.FromArgb(36, 73, 112); b.ForeColor = Color.White; }
        var logo = new PictureBox { Image = Icon.ToBitmap(), SizeMode = PictureBoxSizeMode.Zoom, Location = new Point(25, 22), Size = new Size(46, 46) };
        Controls.AddRange(new Control[] { logo, heading, subtitle, status, progress, details, action, retry, close });
        Shown += async delegate { await Diagnose(); };
        retry.Click += async delegate { await Diagnose(); };
        action.Click += async delegate { await Proceed(); };
        close.Click += delegate { if (!busy) Close(); };
        FormClosing += delegate(object sender, FormClosingEventArgs e) { if (busy) e.Cancel = true; };
    }
    private void Report(string text) {
        Bootstrap.Write(text);
        if (IsDisposed) return;
        if (InvokeRequired) { BeginInvoke(new Action<string>(ReportUi), text); } else ReportUi(text);
    }
    private void ReportUi(string text) { status.Text = text; details.AppendText(text + Environment.NewLine); }
    private void Busy(bool value) {
        busy = value; progress.Style = value ? ProgressBarStyle.Marquee : ProgressBarStyle.Blocks;
        progress.Value = 0; action.Enabled = retry.Enabled = close.Enabled = !value;
    }
    private async Task Diagnose() {
        Busy(true); diagnosis = null;
        try {
            diagnosis = await Task.Run(() => Bootstrap.Check(true, Report));
            if (diagnosis.Ready) {
                Report("Running a basic application smoke check...");
                int code = await Task.Run(() => Bootstrap.RunApp(true));
                if (code != 0) throw new InvalidOperationException("Application smoke check failed (exit " + code + "). See application.log: " + Bootstrap.Logs);
                Report("Environment ready. Click Open Dropen3."); action.Text = "Open Dropen3";
            } else { Report("Required components need attention. Installation or file restoration requires your consent."); action.Text = "Install / repair"; }
        } catch (Exception e) { diagnosis = null; Report("[ERROR] " + e.Message); }
        finally { Busy(false); action.Enabled = diagnosis != null; }
    }
    private async Task Proceed() {
        if (diagnosis == null || busy) return;
        if (diagnosis.Ready) { DialogResult = DialogResult.OK; Close(); return; }
        string archive = null;
        if (diagnosis.Damaged.Count > 0) {
            archive = Path.Combine(Bootstrap.Root, "repair.zip");
            if (!File.Exists(archive)) {
                using (var picker = new OpenFileDialog { Title = "Select the matching Dropen3 repair archive", Filter = "ZIP archive (*.zip)|*.zip", InitialDirectory = Bootstrap.Root }) {
                    if (picker.ShowDialog(this) != DialogResult.OK) return; archive = picker.FileName;
                }
            }
        }
        string summary = "Dropen3 will restore " + diagnosis.Damaged.Count + " release file(s)." + (diagnosis.RuntimeMissing ? "\nThe signed Microsoft Visual C++ Redistributable will be installed (Windows UAC may appear)." : "") + "\nNo research files will be changed. Continue?";
        if (MessageBox.Show(this, summary, "Confirm setup", MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        Busy(true);
        bool succeeded = false;
        try {
            var current = diagnosis;
            await Task.Run(() => {
                if (current.Damaged.Count > 0) { Report("Verifying and restoring matching release files..."); Bootstrap.Repair(archive, current, Report); }
                if (!Bootstrap.RuntimePresent()) Bootstrap.InstallRuntime(Report);
            });
            succeeded = true;
        } catch (Exception e) { Report("[ERROR] " + e.Message); }
        finally { Busy(false); action.Enabled = false; }
        if (succeeded) {
            await Diagnose();
            if (diagnosis != null && diagnosis.Ready) { DialogResult = DialogResult.OK; Close(); }
        } else { Report("Setup stopped. Check the log, then select Check again when the issue is resolved."); }
    }
}
