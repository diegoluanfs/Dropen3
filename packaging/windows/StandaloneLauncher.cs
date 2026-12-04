// .NET Framework 4.x, C# 5-compatible. The existing bootstrapper remains authoritative.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;
using System.Linq;

internal static class StandaloneLauncher {
    private const string Resource = "Dropen3.Payload.zip";
    private static string Hash(Stream s) {
        using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(s)).Replace("-", "").ToLowerInvariant();
    }
    private static bool IsLink(string p) {
        return (File.Exists(p) || Directory.Exists(p)) && (File.GetAttributes(p) & FileAttributes.ReparsePoint) != 0;
    }
    private static void CheckDirectory(string p) {
        if (IsLink(p)) throw new IOException("Linked distribution directory: " + p);
    }
    private static string SafePath(string root, string name) {
        if (String.IsNullOrEmpty(name) || name.IndexOf('\\') >= 0 || name.IndexOf(':') >= 0 || name.StartsWith("/"))
            throw new InvalidDataException("Invalid payload path");
        string current = root;
        foreach (string part in name.Split('/')) {
            if (part == "" || part == "." || part == ".." || part.EndsWith(".") || part.EndsWith(" ") || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                throw new InvalidDataException("Unsafe payload path: " + name);
            current = Path.Combine(current, part);
            if (IsLink(current)) throw new IOException("Linked distribution path: " + current);
        }
        string full = Path.GetFullPath(current);
        if (!full.StartsWith(Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Payload path escapes its directory");
        return full;
    }
    private static Stream VerifiedPayload() {
        Stream s = Assembly.GetExecutingAssembly().GetManifestResourceStream(Resource);
        if (s == null) throw new InvalidDataException("Embedded distribution missing");
        try {
            if (Hash(s) != StandaloneInfo.PayloadSha256) throw new InvalidDataException("Embedded distribution hash mismatch. Download a clean copy.");
            s.Position = 0;
            return s;
        } catch { s.Dispose(); throw; }
    }
    private static bool CoreReady(string root) {
        CheckDirectory(root);
        if (!Directory.Exists(root)) return false;
        for (int i = 0; i < StandaloneInfo.Core.GetLength(0); i++) {
            string path = SafePath(root, StandaloneInfo.Core[i, 0]);
            if (!File.Exists(path)) return false;
            using (var s = File.OpenRead(path)) if (Hash(s) != StandaloneInfo.Core[i, 1]) return false;
        }
        return true;
    }
    private static void Prepare(string parent, string target) {
        string stage = Path.Combine(parent, ".stage-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(stage);
        try {
            using (var s = VerifiedPayload()) using (var z = new ZipArchive(s, ZipArchiveMode.Read)) {
                foreach (var entry in z.Entries) {
                    string destination = SafePath(stage, entry.FullName);
                    Directory.CreateDirectory(Path.GetDirectoryName(destination));
                    using (var input = entry.Open()) using (var output = new FileStream(destination, FileMode.CreateNew, FileAccess.Write, FileShare.None)) input.CopyTo(output);
                    if (new FileInfo(destination).Length != entry.Length) throw new InvalidDataException("Incomplete payload entry: " + entry.FullName);
                }
            }
            if (!CoreReady(stage)) throw new InvalidDataException("Extracted distribution verification failed");
            // Never delete an existing release: it may contain user-created files.
            if (Directory.Exists(target)) Directory.Move(target, target + ".preserved-" + Guid.NewGuid().ToString("N"));
            Directory.Move(stage, target);
        } finally {
            if (Directory.Exists(stage)) { try { Directory.Delete(stage, true); } catch { } }
        }
    }
    [STAThread]
    private static int Main(string[] args) {
        bool verify = args.Contains("--verify-payload");
        try {
            if (!Environment.Is64BitOperatingSystem || !Environment.Is64BitProcess ||
                !String.Equals(Environment.GetEnvironmentVariable("PROCESSOR_ARCHITEW6432") ?? Environment.GetEnvironmentVariable("PROCESSOR_ARCHITECTURE"), "AMD64", StringComparison.OrdinalIgnoreCase))
                throw new PlatformNotSupportedException("Dropen3 requires Windows x64 (AMD64).");
            if (verify) { using (var s = VerifiedPayload()) {} return 0; }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            string baseDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Dropen3");
            CheckDirectory(baseDir); Directory.CreateDirectory(baseDir);
            string parent = Path.Combine(baseDir, "versions");
            CheckDirectory(parent); Directory.CreateDirectory(parent);
            string target = Path.Combine(parent, StandaloneInfo.PayloadSha256);
            using (var mutex = new Mutex(false, "Local\\Dropen3Standalone-" + StandaloneInfo.PayloadSha256)) {
                bool held;
                try { held = mutex.WaitOne(0); } catch (AbandonedMutexException) { held = true; }
                if (!held) { MessageBox.Show("This Dropen3 release is already running or preparing.", "Dropen3"); return 0; }
                try {
                    bool fresh = !CoreReady(target);
                    if (fresh) {
                        if (MessageBox.Show("Prepare Dropen3 in your local application data folder? Existing research files will not be overwritten.", "Dropen3", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return 0;
                        Prepare(parent, target);
                    }
                    // Existing bootstrapper checks app integrity, runtime and performs repair from the embedded archive.
                    var start = new ProcessStartInfo(SafePath(target, "Dropen3.exe"), fresh || args.Contains("--diagnose") ? "--diagnose" : "");
                    start.WorkingDirectory = target;
                    start.UseShellExecute = false;
                    using (var child = Process.Start(start)) { child.WaitForExit(); return child.ExitCode; }
                } finally { mutex.ReleaseMutex(); }
            }
        } catch (Exception ex) {
            if (!verify) MessageBox.Show(ex.Message, "Dropen3 — startup failed", MessageBoxButtons.OK, MessageBoxIcon.Error);
            try { string logs = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Dropen3", "logs"); Directory.CreateDirectory(logs); File.AppendAllText(Path.Combine(logs, "standalone.log"), DateTime.UtcNow.ToString("o") + " " + ex + Environment.NewLine); } catch { }
            return 1;
        }
    }
}
