// LinguoAI Windows Profi-Setup (C# 5 / .NET Framework 4.5+)
// Kompiliert ohne externe Abhaengigkeiten ueber scripts/build_setup.py.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace LinguoAISetupApp
{
    internal static class Program
    {
        internal const string AppVersion = "@VERSION@";
        internal const string GithubRepo = "riemenschneider2015-svg/linguoai-de";
        internal static readonly string ReleaseZipUrl =
            "https://github.com/" + GithubRepo + "/releases/download/v" + AppVersion + "/LinguoAI-" + AppVersion + "-source.zip";
        internal static readonly string MirrorZipUrl =
            "https://linguoai.de/downloads/LinguoAI-" + AppVersion + "-source.zip";
        internal static readonly string ReleaseSumsUrl =
            "https://github.com/" + GithubRepo + "/releases/download/v" + AppVersion + "/SHA256SUMS-" + AppVersion + ".txt";
        internal static readonly string MirrorSumsUrl =
            "https://linguoai.de/downloads/SHA256SUMS-" + AppVersion + ".txt";
        internal const string PythonInstallerUrl =
            "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe";
        internal const string FfmpegZipUrl =
            "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip";

        [DllImport("kernel32.dll")]
        private static extern bool AttachConsole(int dwProcessId);

        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [STAThread]
        private static int Main(string[] args)
        {
            ConfigureTls();
            var cli = CliOptions.Parse(args);
            if (cli.ShowVersion || cli.CheckOnly || cli.ShowHelp || cli.Silent)
            {
                if (!Console.IsOutputRedirected)
                {
                    AttachConsole(-1);
                }
            }
            if (cli.ShowHelp)
            {
                Console.WriteLine(
                    "LinguoAI Profi-Setup " + AppVersion + "\n" +
                    "  --version       Setup-Version anzeigen\n" +
                    "  --check-only    Systempruefung als JSON ausgeben\n" +
                    "  --silent        Automatische Installation ohne Fenster\n" +
                    "  --dir <Pfad>    Zielordner (Standard: %LOCALAPPDATA%\\LinguoAI)\n" +
                    "  --extras <List> Kommagetrennte Extras (gemini,whisper,parakeet,local)\n" +
                    "  --cuda          NVIDIA-CUDA-PyTorch installieren\n" +
                    "  --no-shortcuts  Keine Desktop-/Startmenue-Verknuepfungen anlegen\n" +
                    "  --no-register   Keinen Deinstallations-Eintrag in Registry anlegen"
                );
                return 0;
            }
            if (cli.ShowVersion)
            {
                Console.WriteLine("LinguoAI-Setup " + AppVersion);
                return 0;
            }
            if (cli.CheckOnly)
            {
                string py = SetupEngine.FindPythonExecutable();
                string ff = SetupEngine.FindFfmpegDirectory();
                string json = string.Format(
                    CultureInfo.InvariantCulture,
                    "{{\"version\":\"{0}\",\"default_dir\":\"{1}\",\"python\":\"{2}\",\"ffmpeg_dir\":\"{3}\"}}",
                    SetupEngine.JsonEscape(AppVersion),
                    SetupEngine.JsonEscape(SetupEngine.DefaultInstallDir()),
                    SetupEngine.JsonEscape(py ?? ""),
                    SetupEngine.JsonEscape(ff ?? "")
                );
                Console.WriteLine(json);
                return 0;
            }
            if (cli.Silent)
            {
                var config = cli.ToInstallConfig();
                var engine = new SetupEngine(
                    delegate(int pct, string status, string logLine)
                    {
                        if (!string.IsNullOrEmpty(logLine))
                        {
                            Console.WriteLine(string.Format(CultureInfo.InvariantCulture, "[{0}%] {1}", pct, logLine));
                        }
                    },
                    CancellationToken.None
                );
                engine.Run(config);
                return 0;
            }

            try { SetProcessDPIAware(); } catch { }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm());
            return 0;
        }

        private static void ConfigureTls()
        {
            try
            {
                // TLS 1.2 (3072) und optional TLS 1.3 (12288) aktivieren
                ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072 | (SecurityProtocolType)12288;
            }
            catch
            {
                try
                {
                    ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072;
                }
                catch
                {
                    // Fallback ignorieren
                }
            }
        }
    }

    internal sealed class CliOptions
    {
        public bool ShowHelp;
        public bool ShowVersion;
        public bool CheckOnly;
        public bool Silent;
        public bool Cuda;
        public bool NoShortcuts;
        public bool NoRegister;
        public string InstallDir;
        public string Extras = "gemini";

        public static CliOptions Parse(string[] args)
        {
            var opt = new CliOptions();
            opt.InstallDir = SetupEngine.DefaultInstallDir();
            for (int i = 0; i < args.Length; i++)
            {
                string a = (args[i] ?? "").Trim();
                string low = a.ToLowerInvariant();
                if (low == "--help" || low == "-h" || low == "/?") opt.ShowHelp = true;
                else if (low == "--version" || low == "-v") opt.ShowVersion = true;
                else if (low == "--check-only") opt.CheckOnly = true;
                else if (low == "--silent" || low == "/s") opt.Silent = true;
                else if (low == "--cuda") opt.Cuda = true;
                else if (low == "--no-shortcuts") opt.NoShortcuts = true;
                else if (low == "--no-register") opt.NoRegister = true;
                else if (low == "--dir" && i + 1 < args.Length) opt.InstallDir = args[++i];
                else if (low == "--extras" && i + 1 < args.Length) opt.Extras = args[++i];
            }
            return opt;
        }

        public InstallConfig ToInstallConfig()
        {
            var cfg = new InstallConfig();
            cfg.InstallDir = string.IsNullOrWhiteSpace(InstallDir) ? SetupEngine.DefaultInstallDir() : InstallDir;
            var items = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            items.Add("gemini");
            foreach (string raw in (Extras ?? "").Split(new[] { ',' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string cleaned = raw.Trim().ToLowerInvariant();
                if (cleaned == "gemini" || cleaned == "whisper" || cleaned == "parakeet" || cleaned == "local")
                {
                    items.Add(cleaned);
                }
            }
            cfg.InstallWhisper = items.Contains("whisper");
            cfg.InstallParakeet = items.Contains("parakeet");
            cfg.InstallNllb = items.Contains("local");
            cfg.InstallCuda = Cuda;
            cfg.CreateDesktopShortcut = !NoShortcuts;
            cfg.CreateStartMenuShortcut = !NoShortcuts;
            cfg.RegisterUninstaller = !NoRegister;
            cfg.LaunchAfterInstall = false;
            return cfg;
        }
    }

    internal sealed class InstallConfig
    {
        public string InstallDir;
        public bool InstallWhisper;
        public bool InstallParakeet;
        public bool DownloadParakeetModel;
        public bool InstallNllb;
        public bool InstallCuda;
        public bool CreateDesktopShortcut = true;
        public bool CreateStartMenuShortcut = true;
        public bool RegisterUninstaller = true;
        public bool LaunchAfterInstall = true;
        public string GeminiApiKey = "";
        public string DeepLApiKey = "";
    }

    internal sealed class SetupEngine
    {
        private static readonly Regex VersionRegex = new Regex(@"Python\s+(\d+)\.(\d+)\.(\d+)", RegexOptions.IgnoreCase);

        public delegate void ProgressCallback(int percent, string status, string logLine);

        private readonly ProgressCallback _report;
        private readonly CancellationToken _cancel;

        public SetupEngine(ProgressCallback report, CancellationToken cancel)
        {
            _report = report;
            _cancel = cancel;
        }

        public static string DefaultInstallDir()
        {
            string localAppData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (string.IsNullOrWhiteSpace(localAppData))
            {
                localAppData = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            }
            return Path.Combine(localAppData, "LinguoAI");
        }

        public static string JsonEscape(string value)
        {
            if (value == null) return "";
            var sb = new StringBuilder();
            foreach (char c in value)
            {
                if (c == '\\') sb.Append("\\\\");
                else if (c == '"') sb.Append("\\\"");
                else if (c == '\n') sb.Append("\\n");
                else if (c == '\r') sb.Append("\\r");
                else if (c == '\t') sb.Append("\\t");
                else sb.Append(c);
            }
            return sb.ToString();
        }

        public static bool IsWingetAvailable()
        {
            string exe = FindOnPath("winget.exe");
            if (!string.IsNullOrEmpty(exe)) return true;
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string alias = Path.Combine(local, "Microsoft", "WindowsApps", "winget.exe");
            return File.Exists(alias);
        }

        public static string FindPythonExecutable()
        {
            string envPy = Environment.GetEnvironmentVariable("LINGUOAI_PYTHON");
            if (!string.IsNullOrEmpty(envPy) && File.Exists(envPy))
            {
                string resolvedEnv = ProbePythonPath(envPy, "-c \"import sys, venv; assert (3,10) <= sys.version_info[:2] <= (3,13); print(sys.executable)\"");
                if (!string.IsNullOrEmpty(resolvedEnv)) return resolvedEnv;
            }

            // 1. Python Launcher (py.exe) bevorzugen (3.11 -> 3.12 -> 3.13 -> 3.10)
            string pyLauncher = FindOnPath("py.exe");
            if (string.IsNullOrEmpty(pyLauncher))
            {
                string winDir = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
                string candidate = Path.Combine(winDir, "py.exe");
                if (File.Exists(candidate)) pyLauncher = candidate;
            }
            if (!string.IsNullOrEmpty(pyLauncher))
            {
                string[] tags = new[] { "-3.11", "-3.12", "-3.13", "-3.10" };
                foreach (string tag in tags)
                {
                    string resolved = ProbePythonPath(pyLauncher, tag + " -c \"import sys, venv; print(sys.executable)\"");
                    if (!string.IsNullOrEmpty(resolved)) return resolved;
                }
            }

            // 2. Bekannte Installationspfade und PATH durchsuchen
            var candidates = new List<string>();
            string localApp = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string progFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            string[] vers = new[] { "Python311", "Python312", "Python313", "Python310" };
            foreach (string v in vers)
            {
                if (!string.IsNullOrEmpty(localApp))
                    candidates.Add(Path.Combine(localApp, "Programs", "Python", v, "python.exe"));
                if (!string.IsNullOrEmpty(progFiles))
                    candidates.Add(Path.Combine(progFiles, v, "python.exe"));
            }
            string pathPy = FindOnPath("python.exe");
            if (!string.IsNullOrEmpty(pathPy)) candidates.Add(pathPy);

            foreach (string cand in candidates)
            {
                if (string.IsNullOrEmpty(cand) || !File.Exists(cand)) continue;
                // Windows Store zero-byte App Execution Alias ueberspringen, falls nicht installiert
                try
                {
                    if (new FileInfo(cand).Length == 0) continue;
                }
                catch
                {
                    continue;
                }
                string ok = ProbePythonPath(cand, "-c \"import sys, venv; assert (3,10) <= sys.version_info[:2] <= (3,13); print(sys.executable)\"");
                if (!string.IsNullOrEmpty(ok)) return ok;
            }
            return null;
        }

        private static string ProbePythonPath(string exe, string arguments)
        {
            try
            {
                var psi = new ProcessStartInfo(exe, arguments);
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                using (var proc = Process.Start(psi))
                {
                    string stdout = proc.StandardOutput.ReadToEnd().Trim();
                    proc.WaitForExit(8000);
                    if (proc.ExitCode == 0 && !string.IsNullOrEmpty(stdout) && File.Exists(stdout))
                    {
                        return stdout;
                    }
                }
            }
            catch
            {
                // Ignorieren
            }
            return null;
        }

        public static string FindFfmpegDirectory()
        {
            string envFfmpeg = Environment.GetEnvironmentVariable("LINGUOAI_FFMPEG_DIR");
            if (!string.IsNullOrEmpty(envFfmpeg) && File.Exists(Path.Combine(envFfmpeg, "ffmpeg.exe")) && File.Exists(Path.Combine(envFfmpeg, "ffprobe.exe")))
            {
                return envFfmpeg;
            }

            string onPath = FindOnPath("ffmpeg.exe");
            if (!string.IsNullOrEmpty(onPath))
            {
                string dir = Path.GetDirectoryName(onPath);
                if (File.Exists(Path.Combine(dir, "ffprobe.exe"))) return dir;
            }

            string localApp = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (!string.IsNullOrEmpty(localApp))
            {
                string links = Path.Combine(localApp, "Microsoft", "WinGet", "Links");
                if (File.Exists(Path.Combine(links, "ffmpeg.exe")) && File.Exists(Path.Combine(links, "ffprobe.exe")))
                {
                    return links;
                }
                string pkgRoot = Path.Combine(localApp, "Microsoft", "WinGet", "Packages");
                if (Directory.Exists(pkgRoot))
                {
                    try
                    {
                        foreach (string pkg in Directory.GetDirectories(pkgRoot, "*FFmpeg*"))
                        {
                            foreach (string ff in Directory.GetFiles(pkg, "ffmpeg.exe", SearchOption.AllDirectories))
                            {
                                string d = Path.GetDirectoryName(ff);
                                if (File.Exists(Path.Combine(d, "ffprobe.exe"))) return d;
                            }
                        }
                    }
                    catch
                    {
                        // Ignorieren
                    }
                }
            }

            string[] staticDirs = new[] { @"C:\ffmpeg\bin", Path.Combine(DefaultInstallDir(), "tools", "ffmpeg", "bin") };
            foreach (string d in staticDirs)
            {
                if (File.Exists(Path.Combine(d, "ffmpeg.exe")) && File.Exists(Path.Combine(d, "ffprobe.exe")))
                {
                    return d;
                }
            }
            return null;
        }

        private static string FindOnPath(string filename)
        {
            var dirs = new List<string>();
            AddPathDirs(dirs, Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Process));
            AddPathDirs(dirs, Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.User));
            AddPathDirs(dirs, Environment.GetEnvironmentVariable("PATH", EnvironmentVariableTarget.Machine));
            foreach (string dir in dirs)
            {
                try
                {
                    string full = Path.Combine(dir, filename);
                    if (File.Exists(full) && new FileInfo(full).Length > 0) return full;
                }
                catch
                {
                    // Ignorieren
                }
            }
            return null;
        }

        private static void AddPathDirs(List<string> target, string raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return;
            foreach (string part in raw.Split(';'))
            {
                string trimmed = part.Trim().Trim('"');
                if (!string.IsNullOrEmpty(trimmed) && !target.Contains(trimmed))
                {
                    target.Add(trimmed);
                }
            }
        }

        public void Run(InstallConfig cfg)
        {
            string installDir = Path.GetFullPath(cfg.InstallDir.Trim());
            if (installDir.Length < 4 || installDir.EndsWith("\\"))
            {
                installDir = installDir.TrimEnd('\\');
            }

            _report(3, "Schritt 1/6: Systemvoraussetzungen prüfen …", "Zielordner: " + installDir);
            Directory.CreateDirectory(installDir);

            // Schritt 1: Python & FFmpeg
            string pythonExe = EnsurePython(installDir);
            _cancel.ThrowIfCancellationRequested();
            string ffmpegDir = EnsureFfmpeg(installDir);
            _cancel.ThrowIfCancellationRequested();

            // Schritt 2: LinguoAI Source ZIP herunterladen + SHA-256 prüfen + entpacken
            _report(24, "Schritt 2/6: LinguoAI " + Program.AppVersion + " laden & prüfen …", "Lade Quellpaket …");
            string tempWork = Path.Combine(Path.GetTempPath(), "linguoai-setup-" + Guid.NewGuid().ToString("N").Substring(0, 8));
            Directory.CreateDirectory(tempWork);
            try
            {
                string zipPath = ResolveAndVerifySourceZip(tempWork);
                _cancel.ThrowIfCancellationRequested();
                ExtractZipSafely(zipPath, installDir);
            }
            finally
            {
                try { Directory.Delete(tempWork, true); } catch { }
            }

            // Schritt 3: .venv erstellen
            _report(44, "Schritt 3/6: Isolierte Python-Umgebung (.venv) anlegen ...", "Verwende Python: " + pythonExe);
            string venvDir = Path.Combine(installDir, ".venv");
            string venvPython = Path.Combine(venvDir, "Scripts", "python.exe");
            if (!File.Exists(venvPython))
            {
                RunProcess(pythonExe, "-m venv \"" + venvDir + "\"", installDir, "Python-Umgebung wird eingerichtet");
            }
            _cancel.ThrowIfCancellationRequested();
            RunProcess(venvPython, "-m pip install --upgrade pip setuptools wheel", installDir, "pip aktualisieren", true);

            // Schritt 4: Pakete & gewaehlte KI-Profile installieren
            var extrasList = new List<string>();
            extrasList.Add("gemini");
            if (cfg.InstallWhisper) extrasList.Add("whisper");
            if (cfg.InstallParakeet) extrasList.Add("parakeet");
            if (cfg.InstallNllb) extrasList.Add("local");

            if (cfg.InstallCuda && (cfg.InstallWhisper || cfg.InstallNllb))
            {
                _report(54, "Schritt 4/6: NVIDIA-CUDA-PyTorch wird installiert ...", "Lade PyTorch cu124 ...");
                RunProcess(
                    venvPython,
                    "-m pip install torch --index-url https://download.pytorch.org/whl/cu124",
                    installDir,
                    "CUDA PyTorch Installation"
                );
            }
            _cancel.ThrowIfCancellationRequested();

            string extraSpec = string.Join(",", extrasList.ToArray());
            _report(
                venvPython != null ? 64 : 64,
                "Schritt 4/6: LinguoAI & Module [" + extraSpec + "] installieren …",
                "Installiere Paket: .[" + extraSpec + "]"
            );
            RunProcess(
                venvPython,
                "-m pip install -e \".[" + extraSpec + "]\"",
                installDir,
                "Abhängigkeiten installieren"
            );
            _cancel.ThrowIfCancellationRequested();

            if (cfg.InstallParakeet && cfg.DownloadParakeetModel)
            {
                _report(80, "Schritt 4/6: Parakeet-v3-Sprachmodell laden ...", "Lade Parakeet v3 Sprachmodell ...");
                RunProcess(
                    venvPython,
                    "-m linguoai.model_downloader",
                    installDir,
                    "Parakeet v3 Download",
                    true
                );
            }

            // Schritt 5: FFmpeg-Zugriff sicherstellen, .env schreiben, Verknüpfungen & Deinstallation
            _report(88, "Schritt 5/6: Verknüpfungen & Konfiguration einrichten …", "Richte FFmpeg, .env und Verknüpfungen ein …");
            EnsureFfmpegInVenv(ffmpegDir, Path.Combine(venvDir, "Scripts"));
            MergeEnvFile(Path.Combine(installDir, ".env"), cfg.GeminiApiKey, cfg.DeepLApiKey);
            if (cfg.RegisterUninstaller)
            {
                WriteUninstallScript(installDir);
                RegisterUninstallEntry(installDir);
            }
            CreateShortcuts(installDir, cfg.CreateDesktopShortcut, cfg.CreateStartMenuShortcut);

            // Schritt 6: Selbsttest
            _report(95, "Schritt 6/6: Installation prüfen …", "Prüfe Import von LinguoAI " + Program.AppVersion);
            string verify = ProbePythonPath(
                venvPython,
                "-c \"import linguoai, sys; from linguoai.study_summary import FACT_SUMMARY_SYSTEM_PROMPT; assert linguoai.__version__ == '" + Program.AppVersion + "'; print(sys.executable)\""
            );
            if (string.IsNullOrEmpty(verify))
            {
                throw new InvalidOperationException("Selbsttest der installierten Umgebung ist fehlgeschlagen.");
            }

            _report(100, "Fertig! LinguoAI " + Program.AppVersion + " wurde erfolgreich eingerichtet.", "Installation erfolgreich abgeschlossen in: " + installDir);
        }

        private string EnsurePython(string workDir)
        {
            string found = FindPythonExecutable();
            if (!string.IsNullOrEmpty(found))
            {
                _report(8, "Python gefunden.", "Gefundenes Python: " + found);
                return found;
            }

            _report(8, "Python 3.11 wird automatisch installiert ...", "Kein passendes Python gefunden. Starte automatische Einrichtung ...");
            if (IsWingetAvailable())
            {
                RunProcess(
                    "winget",
                    "install --id Python.Python.3.11 --exact --source winget --accept-package-agreements --accept-source-agreements --silent",
                    workDir,
                    "Python 3.11 via winget",
                    true
                );
                found = FindPythonExecutable();
                if (!string.IsNullOrEmpty(found)) return found;
            }

            string installerPath = Path.Combine(Path.GetTempPath(), "python-3.11.9-amd64.exe");
            _report(12, "Lade offiziellen Python 3.11.9 Installer ...", "Download: " + Program.PythonInstallerUrl);
            DownloadFile(Program.PythonInstallerUrl, installerPath);
            try
            {
                RunProcess(
                    installerPath,
                    "/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Shortcuts=0",
                    workDir,
                    "Python 3.11.9 Setup"
                );
            }
            finally
            {
                try { if (File.Exists(installerPath)) File.Delete(installerPath); } catch { }
            }

            found = FindPythonExecutable();
            if (string.IsNullOrEmpty(found))
            {
                throw new InvalidOperationException("Python 3.11 konnte nicht automatisch gefunden oder installiert werden.");
            }
            return found;
        }

        private string EnsureFfmpeg(string installDir)
        {
            string dir = FindFfmpegDirectory();
            if (!string.IsNullOrEmpty(dir))
            {
                _report(18, "FFmpeg gefunden.", "Gefundenes FFmpeg: " + dir);
                return dir;
            }

            _report(18, "FFmpeg wird automatisch installiert ...", "FFmpeg fehlt. Starte automatische Einrichtung ...");
            if (IsWingetAvailable())
            {
                RunProcess(
                    "winget",
                    "install --id Gyan.FFmpeg --exact --source winget --accept-package-agreements --accept-source-agreements",
                    installDir,
                    "FFmpeg via winget",
                    true
                );
                dir = FindFfmpegDirectory();
                if (!string.IsNullOrEmpty(dir)) return dir;
            }

            string ffZip = Path.Combine(Path.GetTempPath(), "ffmpeg-release-essentials.zip");
            string ffTarget = Path.Combine(installDir, "tools", "ffmpeg");
            _report(20, "Lade FFmpeg Paket ...", "Download: " + Program.FfmpegZipUrl);
            DownloadFile(Program.FfmpegZipUrl, ffZip);
            try
            {
                if (Directory.Exists(ffTarget)) Directory.Delete(ffTarget, true);
                ExtractZipSafely(ffZip, ffTarget);
            }
            finally
            {
                try { if (File.Exists(ffZip)) File.Delete(ffZip); } catch { }
            }

            foreach (string ff in Directory.GetFiles(ffTarget, "ffmpeg.exe", SearchOption.AllDirectories))
            {
                string binDir = Path.GetDirectoryName(ff);
                if (File.Exists(Path.Combine(binDir, "ffprobe.exe")))
                {
                    return binDir;
                }
            }
            throw new InvalidOperationException("FFmpeg / ffprobe konnten nicht automatisch installiert werden.");
        }

        private static void EnsureFfmpegInVenv(string ffmpegDir, string venvScripts)
        {
            if (string.IsNullOrEmpty(ffmpegDir) || !Directory.Exists(venvScripts)) return;
            foreach (string tool in new[] { "ffmpeg.exe", "ffprobe.exe" })
            {
                string src = Path.Combine(ffmpegDir, tool);
                string dst = Path.Combine(venvScripts, tool);
                if (File.Exists(src) && !File.Exists(dst))
                {
                    File.Copy(src, dst, true);
                }
            }
            try
            {
                foreach (string dll in Directory.GetFiles(ffmpegDir, "*.dll"))
                {
                    string dst = Path.Combine(venvScripts, Path.GetFileName(dll));
                    if (!File.Exists(dst)) File.Copy(dll, dst, true);
                }
            }
            catch
            {
                // Ignorieren
            }
        }

        private string ResolveAndVerifySourceZip(string tempWork)
        {
            string zipName = "LinguoAI-" + Program.AppVersion + "-source.zip";
            string sumsName = "SHA256SUMS-" + Program.AppVersion + ".txt";
            string setupDir = AppDomain.CurrentDomain.BaseDirectory;
            string localZip = Path.Combine(setupDir, zipName);
            string localSums = Path.Combine(setupDir, sumsName);

            string zipDest = Path.Combine(tempWork, zipName);
            string sumsText = null;

            if (File.Exists(localSums))
            {
                sumsText = File.ReadAllText(localSums, Encoding.UTF8);
            }
            else
            {
                sumsText = DownloadStringWithFallback(Program.ReleaseSumsUrl, Program.MirrorSumsUrl);
            }

            string expectedHash = ExtractExpectedSha256(sumsText, zipName);
            if (string.IsNullOrEmpty(expectedHash))
            {
                throw new InvalidOperationException("Pruefsumme fuer " + zipName + " nicht gefunden.");
            }

            if (File.Exists(localZip) && ComputeSha256(localZip).Equals(expectedHash, StringComparison.OrdinalIgnoreCase))
            {
                _report(30, "Lokales Quellpaket verifiziert.", "Verwende lokales Paket: " + localZip);
                return localZip;
            }

            _report(28, "Lade LinguoAI " + Program.AppVersion + " von GitHub ...", "Download: " + Program.ReleaseZipUrl);
            try
            {
                DownloadFile(Program.ReleaseZipUrl, zipDest);
            }
            catch
            {
                _report(30, "Weiche auf linguoai.de Download-Spiegel aus ...", "Mirror: " + Program.MirrorZipUrl);
                DownloadFile(Program.MirrorZipUrl, zipDest);
            }

            string actualHash = ComputeSha256(zipDest);
            if (!actualHash.Equals(expectedHash, StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    "SHA-256-Pruefung fehlgeschlagen! Erwartet: " + expectedHash + ", erhalten: " + actualHash
                );
            }
            _report(38, "SHA-256-Pruefsumme bestaetigt.", "SHA-256 OK: " + actualHash);
            return zipDest;
        }

        private static string DownloadStringWithFallback(string primaryUrl, string fallbackUrl)
        {
            using (var wc = new WebClient())
            {
                wc.Headers.Add("User-Agent", "LinguoAI-Setup/" + Program.AppVersion);
                wc.Encoding = Encoding.UTF8;
                try
                {
                    return wc.DownloadString(primaryUrl);
                }
                catch
                {
                    return wc.DownloadString(fallbackUrl);
                }
            }
        }

        private static void DownloadFile(string url, string destination)
        {
            using (var wc = new WebClient())
            {
                wc.Headers.Add("User-Agent", "LinguoAI-Setup/" + Program.AppVersion);
                wc.DownloadFile(url, destination);
            }
        }

        private static string ExtractExpectedSha256(string manifest, string filename)
        {
            foreach (string rawLine in manifest.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string line = rawLine.Trim();
                int sep = line.IndexOf("  ", StringComparison.Ordinal);
                if (sep <= 0) sep = line.IndexOf(' ');
                if (sep <= 0) continue;
                string hash = line.Substring(0, sep).Trim();
                string name = line.Substring(sep).Trim();
                if (string.Equals(name, filename, StringComparison.OrdinalIgnoreCase) && hash.Length == 64)
                {
                    return hash;
                }
            }
            return null;
        }

        private static string ComputeSha256(string path)
        {
            using (var sha = SHA256.Create())
            using (var stream = File.OpenRead(path))
            {
                byte[] bytes = sha.ComputeHash(stream);
                var sb = new StringBuilder(bytes.Length * 2);
                foreach (byte b in bytes) sb.Append(b.ToString("x2", CultureInfo.InvariantCulture));
                return sb.ToString();
            }
        }

        private static void ExtractZipSafely(string zipPath, string destinationDir)
        {
            string fullRoot = Path.GetFullPath(destinationDir);
            if (!fullRoot.EndsWith(Path.DirectorySeparatorChar.ToString()))
            {
                fullRoot += Path.DirectorySeparatorChar;
            }
            using (ZipArchive archive = ZipFile.OpenRead(zipPath))
            {
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    string rel = entry.FullName.Replace('/', Path.DirectorySeparatorChar);
                    if (string.IsNullOrEmpty(rel)) continue;
                    string target = Path.GetFullPath(Path.Combine(fullRoot, rel));
                    if (!target.StartsWith(fullRoot, StringComparison.OrdinalIgnoreCase))
                    {
                        throw new InvalidOperationException("Unsicherer Pfad im Archiv blockiert: " + entry.FullName);
                    }
                    if (entry.FullName.EndsWith("/") || entry.FullName.EndsWith("\\"))
                    {
                        Directory.CreateDirectory(target);
                    }
                    else
                    {
                        Directory.CreateDirectory(Path.GetDirectoryName(target));
                        entry.ExtractToFile(target, true);
                    }
                }
            }
        }

        private static void MergeEnvFile(string envPath, string geminiKey, string deeplKey)
        {
            string g = Regex.Replace((geminiKey ?? "").Trim(), "[\r\n]", "");
            string d = Regex.Replace((deeplKey ?? "").Trim(), "[\r\n]", "");
            if (string.IsNullOrEmpty(g) && string.IsNullOrEmpty(d)) return;

            var lines = File.Exists(envPath)
                ? new List<string>(File.ReadAllLines(envPath, Encoding.UTF8))
                : new List<string>();
            if (!string.IsNullOrEmpty(g)) UpsertEnvVar(lines, "GEMINI_API_KEY", g);
            if (!string.IsNullOrEmpty(d)) UpsertEnvVar(lines, "DEEPL_API_KEY", d);
            File.WriteAllLines(envPath, lines.ToArray(), new UTF8Encoding(false));
        }

        private static void UpsertEnvVar(List<string> lines, string key, string value)
        {
            for (int i = 0; i < lines.Count; i++)
            {
                string trimmed = lines[i].Trim();
                if (trimmed.StartsWith(key + "=", StringComparison.Ordinal))
                {
                    lines[i] = key + "=" + value;
                    return;
                }
            }
            lines.Add(key + "=" + value);
        }

        private static void WriteUninstallScript(string installDir)
        {
            string scriptPath = Path.Combine(installDir, "Uninstall-LinguoAI.ps1");
            var sb = new StringBuilder();
            sb.AppendLine("$ErrorActionPreference = 'SilentlyContinue'");
            sb.AppendLine("$desktop = [Environment]::GetFolderPath('DesktopDirectory')");
            sb.AppendLine("Remove-Item -Force (Join-Path $desktop 'LinguoAI.lnk')");
            sb.AppendLine("$programs = [Environment]::GetFolderPath('Programs')");
            sb.AppendLine("Remove-Item -Recurse -Force (Join-Path $programs 'LinguoAI')");
            sb.AppendLine("Remove-Item -Recurse -Force 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\LinguoAI'");
            sb.AppendLine("$root = $PSScriptRoot");
            sb.AppendLine("Start-Process cmd.exe -ArgumentList ('/c ping 127.0.0.1 -n 3 > nul & rmdir /s /q \"' + $root + '\"') -WindowStyle Hidden");
            File.WriteAllText(scriptPath, sb.ToString(), new UTF8Encoding(false));
        }

        private static void RegisterUninstallEntry(string installDir)
        {
            try
            {
                using (RegistryKey key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\LinguoAI"))
                {
                    if (key == null) return;
                    key.SetValue("DisplayName", "LinguoAI " + Program.AppVersion);
                    key.SetValue("DisplayVersion", Program.AppVersion);
                    key.SetValue("Publisher", "LinguoAI");
                    key.SetValue("URLInfoAbout", "https://linguoai.de/");
                    key.SetValue("InstallLocation", installDir);
                    string ico = Path.Combine(installDir, "linguoai.ico");
                    if (File.Exists(ico)) key.SetValue("DisplayIcon", ico);
                    key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                    key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                    string script = Path.Combine(installDir, "Uninstall-LinguoAI.ps1");
                    key.SetValue(
                        "UninstallString",
                        "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + script + "\""
                    );
                }
            }
            catch
            {
                // Optionale Registry-Registrierung
            }
        }

        private void CreateShortcuts(string installDir, bool desktop, bool startMenu)
        {
            string target = Path.Combine(installDir, "start.bat");
            string icon = Path.Combine(installDir, "linguoai.ico");
            if (desktop)
            {
                string link = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "LinguoAI.lnk");
                CreateShortcut(link, target, installDir, icon);
            }
            if (startMenu)
            {
                string menuDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "LinguoAI");
                Directory.CreateDirectory(menuDir);
                CreateShortcut(Path.Combine(menuDir, "LinguoAI.lnk"), target, installDir, icon);
            }
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string workingDir, string iconPath)
        {
            string ps = string.Format(
                CultureInfo.InvariantCulture,
                "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{0}');" +
                "$s.TargetPath='{1}';$s.WorkingDirectory='{2}';$s.Description='LinguoAI Video Dubbing & Lernhilfe';" +
                "{3}$s.Save()",
                shortcutPath.Replace("'", "''"),
                targetPath.Replace("'", "''"),
                workingDir.Replace("'", "''"),
                File.Exists(iconPath) ? "$s.IconLocation='" + iconPath.Replace("'", "''") + ",0';" : ""
            );
            string encoded = Convert.ToBase64String(Encoding.Unicode.GetBytes(ps));
            var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -NonInteractive -EncodedCommand " + encoded);
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            using (var proc = Process.Start(psi))
            {
                proc.WaitForExit(10000);
            }
        }

        private int RunProcess(string fileName, string arguments, string workingDir, string label, bool ignoreNonZero = false)
        {
            var psi = new ProcessStartInfo(fileName, arguments);
            psi.WorkingDirectory = workingDir;
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            psi.RedirectStandardOutput = true;
            psi.RedirectStandardError = true;
            psi.StandardOutputEncoding = Encoding.UTF8;
            psi.StandardErrorEncoding = Encoding.UTF8;

            using (var proc = new Process())
            {
                proc.StartInfo = psi;
                proc.OutputDataReceived += delegate(object s, DataReceivedEventArgs e)
                {
                    if (!string.IsNullOrWhiteSpace(e.Data)) _report(-1, null, e.Data);
                };
                proc.ErrorDataReceived += delegate(object s, DataReceivedEventArgs e)
                {
                    if (!string.IsNullOrWhiteSpace(e.Data)) _report(-1, null, e.Data);
                };
                proc.Start();
                proc.BeginOutputReadLine();
                proc.BeginErrorReadLine();
                while (!proc.WaitForExit(250))
                {
                    if (_cancel.IsCancellationRequested)
                    {
                        try { proc.Kill(); } catch { }
                        _cancel.ThrowIfCancellationRequested();
                    }
                }
                proc.WaitForExit();
                if (!ignoreNonZero && proc.ExitCode != 0)
                {
                    throw new InvalidOperationException(label + " fehlgeschlagen (Exitcode " + proc.ExitCode + ").");
                }
                return proc.ExitCode;
            }
        }
    }

    internal sealed class SetupForm : Form
    {
        private TextBox _dirBox;
        private Button _browseBtn;
        private Label _pythonStatus;
        private Label _ffmpegStatus;
        private CheckBox _chkBase;
        private CheckBox _chkWhisper;
        private CheckBox _chkParakeet;
        private CheckBox _chkParakeetModel;
        private CheckBox _chkNllb;
        private CheckBox _chkCuda;
        private CheckBox _chkDesktopLink;
        private CheckBox _chkStartMenuLink;
        private CheckBox _chkLaunchAfter;
        private TextBox _geminiKeyBox;
        private TextBox _deeplKeyBox;
        private ProgressBar _progress;
        private Label _statusLabel;
        private TextBox _logBox;
        private Button _installBtn;
        private Button _cancelBtn;
        private Button _openDirBtn;
        private CancellationTokenSource _cts;
        private bool _installing;

        public SetupForm()
        {
            Text = "LinguoAI " + Program.AppVersion + " · Profi-Setup";
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            ClientSize = new Size(700, 720);
            Font = new Font("Segoe UI", 9.5F, FontStyle.Regular);
            BackColor = Color.FromArgb(246, 247, 249);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            BuildUi();
            Shown += delegate { RunPreflightAsync(); };
            FormClosing += delegate(object s, FormClosingEventArgs e)
            {
                if (_installing)
                {
                    e.Cancel = true;
                }
            };
        }

        private void BuildUi()
        {
            var header = new Panel();
            header.Dock = DockStyle.Top;
            header.Height = 82;
            header.BackColor = Color.FromArgb(34, 86, 221);
            header.Padding = new Padding(22, 16, 22, 12);

            var title = new Label();
            title.Text = "LinguoAI " + Program.AppVersion + " · Profi-Setup";
            title.ForeColor = Color.White;
            title.Font = new Font("Segoe UI", 15F, FontStyle.Bold);
            title.AutoSize = true;
            title.Location = new Point(20, 14);

            var subtitle = new Label();
            subtitle.Text = "Vollautomatische Einrichtung: Python, FFmpeg, Video-Dubbing, Fakten-PDF & Verknüpfungen";
            subtitle.ForeColor = Color.FromArgb(224, 234, 255);
            subtitle.AutoSize = true;
            subtitle.Location = new Point(22, 46);
            header.Controls.Add(title);
            header.Controls.Add(subtitle);
            Controls.Add(header);

            int y = 96;

            // System-Check Karte
            var sysGroup = CreateGroup("Systemcheck (wird bei Bedarf automatisch nachinstalliert)", 18, y, 664, 62);
            _pythonStatus = new Label();
            _pythonStatus.Text = "Python: Prüfe …";
            _pythonStatus.Location = new Point(14, 26);
            _pythonStatus.Size = new Size(310, 22);
            _ffmpegStatus = new Label();
            _ffmpegStatus.Text = "FFmpeg: Prüfe …";
            _ffmpegStatus.Location = new Point(338, 26);
            _ffmpegStatus.Size = new Size(310, 22);
            sysGroup.Controls.Add(_pythonStatus);
            sysGroup.Controls.Add(_ffmpegStatus);
            Controls.Add(sysGroup);
            y += 72;

            // Zielordner
            var dirGroup = CreateGroup("Installationsordner", 18, y, 664, 62);
            _dirBox = new TextBox();
            _dirBox.Text = SetupEngine.DefaultInstallDir();
            _dirBox.Location = new Point(14, 24);
            _dirBox.Size = new Size(534, 25);
            _browseBtn = new Button();
            _browseBtn.Text = "Wählen …";
            _browseBtn.Location = new Point(556, 23);
            _browseBtn.Size = new Size(94, 27);
            _browseBtn.Click += delegate
            {
                using (var dlg = new FolderBrowserDialog())
                {
                    dlg.SelectedPath = _dirBox.Text;
                    if (dlg.ShowDialog(this) == DialogResult.OK) _dirBox.Text = dlg.SelectedPath;
                }
            };
            dirGroup.Controls.Add(_dirBox);
            dirGroup.Controls.Add(_browseBtn);
            Controls.Add(dirGroup);
            y += 72;

            // Profile
            var profGroup = CreateGroup("Installationsprofile & KI-Funktionen", 18, y, 664, 178);
            _chkBase = AddCheck(profGroup, "Basis-Desktop + Gemini + Lernzusammenfassung (PDF & Grafik/Animation)", 14, 24, true, false);
            _chkWhisper = AddCheck(profGroup, "Whisper (Offline-Spracherkennung für Videos ohne Untertitel)", 14, 50, false, true);
            _chkParakeet = AddCheck(profGroup, "Parakeet (Schnelle Offline-CPU-Spracherkennung)", 14, 76, false, true);
            _chkParakeetModel = AddCheck(profGroup, "Parakeet v3 Sprachmodell (~670 MB) direkt vorladen", 36, 100, false, false);
            _chkParakeet.CheckedChanged += delegate
            {
                _chkParakeetModel.Enabled = _chkParakeet.Checked && !_installing;
                if (!_chkParakeet.Checked) _chkParakeetModel.Checked = false;
            };
            _chkNllb = AddCheck(profGroup, "NLLB (Lokale Offline-Übersetzung ohne Cloud / Internet)", 14, 126, false, true);
            _chkCuda = AddCheck(profGroup, "NVIDIA-GPU-Beschleunigung (PyTorch CUDA 12.4 für Whisper / NLLB)", 14, 150, false, true);
            Controls.Add(profGroup);
            y += 188;

            // Optionale Keys + Verknüpfungen
            var optGroup = CreateGroup("Optionale API-Schlüssel (.env) & Verknüpfungen", 18, y, 664, 118);
            var gLbl = new Label();
            gLbl.Text = "Gemini API-Key:";
            gLbl.Location = new Point(14, 26);
            gLbl.AutoSize = true;
            _geminiKeyBox = new TextBox();
            _geminiKeyBox.Location = new Point(130, 23);
            _geminiKeyBox.Size = new Size(192, 24);
            _geminiKeyBox.UseSystemPasswordChar = true;

            var dLbl = new Label();
            dLbl.Text = "DeepL API-Key:";
            dLbl.Location = new Point(340, 26);
            dLbl.AutoSize = true;
            _deeplKeyBox = new TextBox();
            _deeplKeyBox.Location = new Point(448, 23);
            _deeplKeyBox.Size = new Size(202, 24);
            _deeplKeyBox.UseSystemPasswordChar = true;

            _chkDesktopLink = AddCheck(optGroup, "Desktop-Verknüpfung", 14, 58, true, true);
            _chkDesktopLink.Width = 190;
            _chkStartMenuLink = AddCheck(optGroup, "Startmenü-Eintrag", 214, 58, true, true);
            _chkStartMenuLink.Width = 180;
            _chkLaunchAfter = AddCheck(optGroup, "LinguoAI danach direkt starten", 404, 58, true, true);
            _chkLaunchAfter.Width = 248;
            var hint = new Label();
            hint.Text = "Hinweis: Leer lassen, falls bereits vorhanden oder du nur lokale/kostenlose Dienste nutzt.";
            hint.ForeColor = Color.FromArgb(87, 102, 114);
            hint.Location = new Point(14, 88);
            hint.AutoSize = true;
            optGroup.Controls.AddRange(new Control[] { gLbl, _geminiKeyBox, dLbl, _deeplKeyBox, hint });
            Controls.Add(optGroup);
            y += 128;

            // Fortschritt & Log
            _statusLabel = new Label();
            _statusLabel.Text = "Bereit für die automatische Einrichtung.";
            _statusLabel.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold);
            _statusLabel.Location = new Point(18, y);
            _statusLabel.Size = new Size(664, 22);
            Controls.Add(_statusLabel);
            y += 24;

            _progress = new ProgressBar();
            _progress.Location = new Point(18, y);
            _progress.Size = new Size(664, 20);
            _progress.Maximum = 100;
            Controls.Add(_progress);
            y += 28;

            _logBox = new TextBox();
            _logBox.Multiline = true;
            _logBox.ReadOnly = true;
            _logBox.ScrollBars = ScrollBars.Vertical;
            _logBox.BackColor = Color.White;
            _logBox.Font = new Font("Consolas", 8.5F);
            _logBox.Location = new Point(18, y);
            _logBox.Size = new Size(664, 84);
            Controls.Add(_logBox);
            y += 94;

            // Buttons unten
            _openDirBtn = new Button();
            _openDirBtn.Text = "Ordner öffnen";
            _openDirBtn.Location = new Point(18, y);
            _openDirBtn.Size = new Size(135, 34);
            _openDirBtn.Enabled = false;
            _openDirBtn.Click += delegate
            {
                try { Process.Start("explorer.exe", _dirBox.Text.Trim()); } catch { }
            };

            _cancelBtn = new Button();
            _cancelBtn.Text = "Abbrechen";
            _cancelBtn.Location = new Point(358, y);
            _cancelBtn.Size = new Size(110, 34);
            _cancelBtn.Enabled = false;
            _cancelBtn.Click += delegate
            {
                if (_cts != null) _cts.Cancel();
            };

            _installBtn = new Button();
            _installBtn.Text = "Vollautomatisch installieren";
            _installBtn.BackColor = Color.FromArgb(34, 86, 221);
            _installBtn.ForeColor = Color.White;
            _installBtn.FlatStyle = FlatStyle.Flat;
            _installBtn.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold);
            _installBtn.Location = new Point(476, y);
            _installBtn.Size = new Size(206, 34);
            _installBtn.Click += delegate { StartInstall(); };

            Controls.AddRange(new Control[] { _openDirBtn, _cancelBtn, _installBtn });
        }

        private static GroupBox CreateGroup(string text, int x, int y, int w, int h)
        {
            var g = new GroupBox();
            g.Text = text;
            g.Location = new Point(x, y);
            g.Size = new Size(w, h);
            return g;
        }

        private static CheckBox AddCheck(Control parent, string text, int x, int y, bool check, bool enabled)
        {
            var c = new CheckBox();
            c.Text = text;
            c.Location = new Point(x, y);
            c.Size = new Size(636, 22);
            c.Checked = check;
            c.Enabled = enabled;
            parent.Controls.Add(c);
            return c;
        }

        private void RunPreflightAsync()
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                string py = SetupEngine.FindPythonExecutable();
                string ff = SetupEngine.FindFfmpegDirectory();
                BeginInvoke((Action)delegate
                {
                    if (!string.IsNullOrEmpty(py))
                    {
                        _pythonStatus.Text = "Python: Bereit (" + Path.GetFileName(Path.GetDirectoryName(py)) + ")";
                        _pythonStatus.ForeColor = Color.FromArgb(9, 108, 81);
                    }
                    else
                    {
                        _pythonStatus.Text = "Python: Fehlt -> wird automatisch geladen";
                        _pythonStatus.ForeColor = Color.FromArgb(34, 86, 221);
                    }

                    if (!string.IsNullOrEmpty(ff))
                    {
                        _ffmpegStatus.Text = "FFmpeg: Bereit";
                        _ffmpegStatus.ForeColor = Color.FromArgb(9, 108, 81);
                    }
                    else
                    {
                        _ffmpegStatus.Text = "FFmpeg: Fehlt -> wird automatisch geladen";
                        _ffmpegStatus.ForeColor = Color.FromArgb(34, 86, 221);
                    }
                });
            });
        }

        private void SetControlsBusy(bool busy)
        {
            _installing = busy;
            _dirBox.Enabled = !busy;
            _browseBtn.Enabled = !busy;
            _chkWhisper.Enabled = !busy;
            _chkParakeet.Enabled = !busy;
            _chkParakeetModel.Enabled = !busy && _chkParakeet.Checked;
            _chkNllb.Enabled = !busy;
            _chkCuda.Enabled = !busy;
            _chkDesktopLink.Enabled = !busy;
            _chkStartMenuLink.Enabled = !busy;
            _chkLaunchAfter.Enabled = !busy;
            _geminiKeyBox.Enabled = !busy;
            _deeplKeyBox.Enabled = !busy;
            _installBtn.Enabled = !busy;
            _cancelBtn.Enabled = busy;
        }

        private void StartInstall()
        {
            if (_installing) return;
            if (string.IsNullOrWhiteSpace(_dirBox.Text))
            {
                MessageBox.Show(this, "Bitte einen gültigen Zielordner angeben.", Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            var cfg = new InstallConfig();
            cfg.InstallDir = _dirBox.Text.Trim();
            cfg.InstallWhisper = _chkWhisper.Checked;
            cfg.InstallParakeet = _chkParakeet.Checked;
            cfg.DownloadParakeetModel = _chkParakeetModel.Checked;
            cfg.InstallNllb = _chkNllb.Checked;
            cfg.InstallCuda = _chkCuda.Checked;
            cfg.CreateDesktopShortcut = _chkDesktopLink.Checked;
            cfg.CreateStartMenuShortcut = _chkStartMenuLink.Checked;
            cfg.LaunchAfterInstall = _chkLaunchAfter.Checked;
            cfg.GeminiApiKey = _geminiKeyBox.Text;
            cfg.DeepLApiKey = _deeplKeyBox.Text;

            _logBox.Clear();
            _progress.Value = 0;
            SetControlsBusy(true);
            _cts = new CancellationTokenSource();

            ThreadPool.QueueUserWorkItem(delegate
            {
                try
                {
                    var engine = new SetupEngine(
                        delegate(int pct, string status, string logLine)
                        {
                            BeginInvoke((Action)delegate
                            {
                                if (pct >= 0 && pct <= 100) _progress.Value = pct;
                                if (!string.IsNullOrEmpty(status)) _statusLabel.Text = status;
                                if (!string.IsNullOrEmpty(logLine)) _logBox.AppendText(logLine + Environment.NewLine);
                            });
                        },
                        _cts.Token
                    );
                    engine.Run(cfg);
                    BeginInvoke((Action)delegate
                    {
                        SetControlsBusy(false);
                        _openDirBtn.Enabled = true;
                        if (cfg.LaunchAfterInstall)
                        {
                            string bat = Path.Combine(cfg.InstallDir, "start.bat");
                            if (File.Exists(bat))
                            {
                                try
                                {
                                    var psi = new ProcessStartInfo(bat);
                                    psi.WorkingDirectory = cfg.InstallDir;
                                    psi.UseShellExecute = true;
                                    Process.Start(psi);
                                }
                                catch { }
                            }
                            Close();
                        }
                        else
                        {
                            MessageBox.Show(
                                this,
                                "LinguoAI " + Program.AppVersion + " wurde vollständig eingerichtet!\n\nOrdner: " + cfg.InstallDir,
                                Text,
                                MessageBoxButtons.OK,
                                MessageBoxIcon.Information
                            );
                        }
                    });
                }
                catch (OperationCanceledException)
                {
                    BeginInvoke((Action)delegate
                    {
                        SetControlsBusy(false);
                        _statusLabel.Text = "Installation abgebrochen.";
                        _logBox.AppendText("Vorgang durch Benutzer abgebrochen." + Environment.NewLine);
                    });
                }
                catch (Exception ex)
                {
                    BeginInvoke((Action)delegate
                    {
                        SetControlsBusy(false);
                        _statusLabel.Text = "Fehler bei der Einrichtung.";
                        _logBox.AppendText("FEHLER: " + ex.Message + Environment.NewLine);
                        MessageBox.Show(this, ex.Message, Text + " · Fehler", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    });
                }
            });
        }
    }
}
