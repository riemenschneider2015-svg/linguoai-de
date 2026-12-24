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
                    "LinguoAI Setup " + AppVersion + "\n" +
                    "  --version       Setup-Version anzeigen\n" +
                    "  --check-only    Systempruefung als JSON ausgeben\n" +
                    "  --silent        Automatische Installation ohne Fenster\n" +
                    "  --dir <Pfad>    Zielordner (Standard: %LOCALAPPDATA%\\LinguoAI)\n" +
                    "  --extras <List> Kommagetrennte Extras (gemini,whisper,parakeet,local)\n" +
                    "  --lang <Code>   Sprache (de,en,ru,uk,tr,es,it,fr,pt,pl,nl)\n" +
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
                string lang = string.IsNullOrWhiteSpace(cli.Lang)
                    ? SetupCatalog.DetectSystemLanguage()
                    : SetupCatalog.NormalizeLanguage(cli.Lang);
                string json = string.Format(
                    CultureInfo.InvariantCulture,
                    "{{\"version\":\"{0}\",\"default_dir\":\"{1}\",\"python\":\"{2}\",\"ffmpeg_dir\":\"{3}\",\"lang\":\"{4}\"}}",
                    SetupEngine.JsonEscape(AppVersion),
                    SetupEngine.JsonEscape(SetupEngine.DefaultInstallDir()),
                    SetupEngine.JsonEscape(py ?? ""),
                    SetupEngine.JsonEscape(ff ?? ""),
                    SetupEngine.JsonEscape(lang)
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
        public string Lang = "";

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
                else if (low == "--lang" && i + 1 < args.Length) opt.Lang = args[++i];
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
            cfg.UiLanguage = string.IsNullOrWhiteSpace(Lang)
                ? SetupCatalog.DetectSystemLanguage()
                : SetupCatalog.NormalizeLanguage(Lang);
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
        public string UiLanguage = "en";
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
                "-m pip install --upgrade \"google-genai>=2,<3\"",
                installDir,
                "Gemini SDK aktualisieren",
                true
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
            ClearPendingUpdates(venvDir);
            EnsureFfmpegInVenv(ffmpegDir, Path.Combine(venvDir, "Scripts"));
            MergeEnvFile(Path.Combine(installDir, ".env"), cfg.GeminiApiKey, cfg.DeepLApiKey);
            if (cfg.RegisterUninstaller)
            {
                SaveDesktopUiLanguage(cfg.UiLanguage);
                WriteUninstallScript(installDir);
                RegisterUninstallEntry(installDir);
            }
            CreateShortcuts(installDir, cfg.CreateDesktopShortcut, cfg.CreateStartMenuShortcut);

            // Schritt 6: Selbsttest
            _report(95, "Schritt 6/6: Installation prüfen …", "Prüfe Import von LinguoAI " + Program.AppVersion);
            string verify = ProbePythonPath(
                venvPython,
                "-c \"import linguoai, sys; from linguoai.config import AppConfig; from linguoai.study_summary import FACT_SUMMARY_SYSTEM_PROMPT; c = AppConfig(); assert linguoai.__version__ == '" + Program.AppVersion + "'; assert c.gemini_model == 'gemini-3.5-flash-lite'; assert 'gemini-2.5-flash-lite' in c.gemini_fallback_models; print(sys.executable)\""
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

        private static void ClearPendingUpdates(string venvDir)
        {
            string updateDir = Path.Combine(venvDir, "linguoai-updates");
            if (Directory.Exists(updateDir))
            {
                try { Directory.Delete(updateDir, true); } catch { }
            }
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

        private static void SaveDesktopUiLanguage(string langCode)
        {
            string normalized = SetupCatalog.NormalizeLanguage(langCode);
            string userHome = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            if (string.IsNullOrWhiteSpace(userHome)) return;
            try
            {
                string dir = Path.Combine(userHome, ".linguoai");
                Directory.CreateDirectory(dir);
                string settingsPath = Path.Combine(dir, "settings.json");
                string existing = File.Exists(settingsPath) ? File.ReadAllText(settingsPath, Encoding.UTF8).Trim() : "";
                string updated;
                if (!string.IsNullOrEmpty(existing) && existing.StartsWith("{") && existing.EndsWith("}"))
                {
                    if (Regex.IsMatch(existing, "\"ui_language\"\\s*:"))
                    {
                        updated = Regex.Replace(
                            existing,
                            "\"ui_language\"\\s*:\\s*\"[^\"]*\"",
                            "\"ui_language\": \"" + normalized + "\""
                        );
                    }
                    else if (existing == "{}")
                    {
                        updated = "{\n  \"ui_language\": \"" + normalized + "\"\n}\n";
                    }
                    else
                    {
                        string inner = existing.Substring(0, existing.Length - 1).TrimEnd();
                        updated = inner + ",\n  \"ui_language\": \"" + normalized + "\"\n}\n";
                    }
                }
                else
                {
                    updated = "{\n  \"ui_language\": \"" + normalized + "\"\n}\n";
                }
                File.WriteAllText(settingsPath, updated, new UTF8Encoding(false));
            }
            catch
            {
                // Optionale Voreinstellung der UI-Sprache
            }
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

    internal static class SetupCatalog
    {
        public static readonly string[] Codes = new[]
        {
            "de", "en", "ru", "uk", "tr", "es", "it", "fr", "pt", "pl", "nl"
        };

        public static readonly Dictionary<string, string> NativeNames = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            { "de", "Deutsch" },
            { "en", "English" },
            { "ru", "Русский" },
            { "uk", "Українська" },
            { "tr", "Türkçe" },
            { "es", "Español" },
            { "it", "Italiano" },
            { "fr", "Français" },
            { "pt", "Português" },
            { "pl", "Polski" },
            { "nl", "Nederlands" }
        };

        private static readonly Dictionary<string, Dictionary<string, string>> Strings = BuildStrings();

        public static string NormalizeLanguage(string raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return "en";
            string code = raw.Trim().ToLowerInvariant().Replace('_', '-');
            int dash = code.IndexOf('-');
            if (dash > 0) code = code.Substring(0, dash);
            return NativeNames.ContainsKey(code) ? code : "en";
        }

        public static string DetectSystemLanguage()
        {
            try
            {
                return NormalizeLanguage(CultureInfo.CurrentUICulture.TwoLetterISOLanguageName);
            }
            catch
            {
                return "en";
            }
        }

        public static string Get(string lang, string key)
        {
            string normalized = NormalizeLanguage(lang);
            Dictionary<string, string> map;
            string val;
            if (Strings.TryGetValue(normalized, out map) && map.TryGetValue(key, out val))
            {
                return val;
            }
            if (Strings["en"].TryGetValue(key, out val))
            {
                return val;
            }
            return key;
        }

        private static Dictionary<string, Dictionary<string, string>> BuildStrings()
        {
            var dict = new Dictionary<string, Dictionary<string, string>>(StringComparer.OrdinalIgnoreCase);
            dict["de"] = Make(
                "LinguoAI " + Program.AppVersion + " · Setup",
                "Vollautomatischer Windows-Installer (Python, FFmpeg, KI & Verknüpfungen)",
                "Sprache:",
                "Automatische Setup-Prüfung (fehlt etwas, lädt Setup es selbst)",
                "Python: Prüfe …",
                "FFmpeg: Prüfe …",
                "Python: Bereit",
                "Python: Wird automatisch installiert",
                "FFmpeg: Bereit",
                "FFmpeg: Wird automatisch installiert",
                "Installationsordner",
                "Wählen …",
                "Komponenten & KI-Funktionen",
                "Basis-Desktop + Video-Dubbing + Fast Gemini + Lernhilfe (PDF/Grafik)",
                "Whisper (Offline-Spracherkennung für Videos ohne Untertitel)",
                "Parakeet (Schnelle Offline-CPU-Spracherkennung)",
                "Parakeet v3 Sprachmodell (~670 MB) gleich vorladen",
                "NLLB (Lokale Offline-Übersetzung ohne Internet)",
                "NVIDIA-GPU (PyTorch CUDA 12.4 für Whisper / NLLB)",
                "Verknüpfungen & optionale API-Schlüssel (.env)",
                "Desktop-Verknüpfung",
                "Startmenü-Eintrag",
                "LinguoAI direkt starten",
                "Gemini Key:",
                "DeepL Key:",
                "Optional: Leer lassen für lokale/kostenlose Dienste oder vorhandene .env.",
                "Setup-Assistent bereit – ein Klick startet die automatische Einrichtung.",
                "Details anzeigen",
                "Details ausblenden",
                "Ordner öffnen",
                "Abbrechen",
                "Jetzt installieren",
                "Installiert …",
                "Installation abgebrochen.",
                "Fehler bei der Einrichtung.",
                "LinguoAI " + Program.AppVersion + " wurde vollständig installiert!\n\nOrdner: {0}",
                "Bitte einen gültigen Zielordner angeben."
            );
            dict["en"] = Make(
                "LinguoAI " + Program.AppVersion + " · Setup",
                "Fully automatic Windows Installer (Python, FFmpeg, AI & shortcuts)",
                "Language:",
                "Automatic system check (missing prerequisites install automatically)",
                "Python: Checking…",
                "FFmpeg: Checking…",
                "Python: Ready",
                "Python: Will install automatically",
                "FFmpeg: Ready",
                "FFmpeg: Will install automatically",
                "Installation folder",
                "Browse…",
                "Components & AI Modules",
                "Core Desktop + Video Dubbing + Fast Gemini + Study Summary (PDF/Graphics)",
                "Whisper (Offline speech recognition for videos without subtitles)",
                "Parakeet (Fast offline CPU speech recognition)",
                "Pre-download Parakeet v3 model (~670 MB)",
                "NLLB (Local offline translation without internet)",
                "NVIDIA GPU acceleration (PyTorch CUDA 12.4 for Whisper / NLLB)",
                "Shortcuts & optional API keys (.env)",
                "Desktop shortcut",
                "Start Menu entry",
                "Launch LinguoAI afterwards",
                "Gemini Key:",
                "DeepL Key:",
                "Optional: leave blank for local/free services or existing .env.",
                "Setup wizard ready — one click installs everything automatically.",
                "Show details",
                "Hide details",
                "Open folder",
                "Cancel",
                "Install now",
                "Installing…",
                "Installation canceled.",
                "Setup failed.",
                "LinguoAI " + Program.AppVersion + " was installed successfully!\n\nFolder: {0}",
                "Please choose a valid installation folder."
            );
            dict["ru"] = Make(
                "LinguoAI " + Program.AppVersion + " · Установка",
                "Полностью автоматический установщик Windows (Python, FFmpeg, ИИ и ярлыки)",
                "Язык:",
                "Автопроверка системы (отсутствующие компоненты загрузятся сами)",
                "Python: проверка…",
                "FFmpeg: проверка…",
                "Python: готов",
                "Python: установится автоматически",
                "FFmpeg: готов",
                "FFmpeg: установится автоматически",
                "Папка установки",
                "Обзор…",
                "Компоненты и модули ИИ",
                "База Desktop + озвучка видео + PDF-конспект (текст и схемы)",
                "Whisper (офлайн-распознавание речи без субтитров)",
                "Parakeet (быстрое офлайн-распознавание на CPU)",
                "Предзагрузить модель Parakeet v3 (~670 МБ)",
                "NLLB (локальный офлайн-перевод без интернета)",
                "Ускорение NVIDIA GPU (PyTorch CUDA 12.4 для Whisper / NLLB)",
                "Ярлыки и необязательные ключи API (.env)",
                "Ярлык на рабочем столе",
                "Значок в меню «Пуск»",
                "Запустить LinguoAI сразу",
                "Gemini Key:",
                "DeepL Key:",
                "Необязательно: оставьте пустым для бесплатных/локальных сервисов.",
                "Мастер готов — установка пройдёт полностью автоматически в один клик.",
                "Показать детали",
                "Скрыть детали",
                "Открыть папку",
                "Отмена",
                "Установить",
                "Установка…",
                "Установка отменена.",
                "Ошибка установки.",
                "LinguoAI " + Program.AppVersion + " успешно установлен!\n\nПапка: {0}",
                "Укажите корректную папку установки."
            );
            dict["uk"] = Make(
                "LinguoAI " + Program.AppVersion + " · Інсталятор",
                "Повністю автоматичний інсталятор Windows (Python, FFmpeg, ШІ та ярлики)",
                "Мова:",
                "Автоперевірка системи (відсутні компоненти встановляться самі)",
                "Python: перевірка…",
                "FFmpeg: перевірка…",
                "Python: готовий",
                "Python: встановиться автоматично",
                "FFmpeg: готовий",
                "FFmpeg: встановиться автоматично",
                "Тека встановлення",
                "Вибрати…",
                "Компоненти та модулі ШІ",
                "Базовий Desktop + озвучення відео + PDF-конспект (текст і схеми)",
                "Whisper (офлайн-розпізнавання мовлення без субтитрів)",
                "Parakeet (швидке офлайн-розпізнавання на CPU)",
                "Попередньо завантажити модель Parakeet v3 (~670 МБ)",
                "NLLB (локальний офлайн-переклад без інтернету)",
                "Прискорення NVIDIA GPU (PyTorch CUDA 12.4 для Whisper / NLLB)",
                "Ярлики та необов’язкові ключі API (.env)",
                "Ярлик на робочому столі",
                "Запис у меню «Пуск»",
                "Запустити LinguoAI одразу",
                "Gemini Key:",
                "DeepL Key:",
                "Необов’язково: залиште порожнім для локальних/безкоштовних сервісів.",
                "Майстер готовий — один клік автоматично встановить усе потрібне.",
                "Показати деталі",
                "Сховати деталі",
                "Відкрити теку",
                "Скасувати",
                "Встановити",
                "Встановлення…",
                "Встановлення скасовано.",
                "Помилка встановлення.",
                "LinguoAI " + Program.AppVersion + " успішно встановлено!\n\nТека: {0}",
                "Вкажіть дійсну теку встановлення."
            );
            dict["tr"] = Make(
                "LinguoAI " + Program.AppVersion + " · Kurulum",
                "Tam otomatik Windows Kurulum Sihirbazı (Python, FFmpeg, Yapay Zekâ)",
                "Dil:",
                "Otomatik sistem denetimi (eksik bileşenler kendiliğinden yüklenir)",
                "Python: Denetleniyor…",
                "FFmpeg: Denetleniyor…",
                "Python: Hazır",
                "Python: Otomatik yüklenecek",
                "FFmpeg: Hazır",
                "FFmpeg: Otomatik yüklenecek",
                "Kurulum klasörü",
                "Gözat…",
                "Bileşenler ve Yapay Zekâ Modülleri",
                "Temel Masaüstü + Video Seslendirme + PDF Çalışma Özeti (Grafikli)",
                "Whisper (Altyazısız videolar için çevrimdışı konuşma tanıma)",
                "Parakeet (Hızlı çevrimdışı CPU konuşma tanıma)",
                "Parakeet v3 dil modelini (~670 MB) şimdiden indir",
                "NLLB (İnternetsiz yerel çevrimdışı çeviri)",
                "NVIDIA GPU hızlandırma (Whisper / NLLB için PyTorch CUDA 12.4)",
                "Kısayollar ve isteğe bağlı API anahtarları (.env)",
                "Masaüstü kısayolu",
                "Başlat Menüsü girişi",
                "Kurulumdan sonra başlat",
                "Gemini Key:",
                "DeepL Key:",
                "İsteğe bağlı: yerel veya ücretsiz servisler için boş bırakın.",
                "Kurulum sihirbazı hazır — tek tık her şeyi otomatik kurar.",
                "Ayrıntıları göster",
                "Ayrıntıları gizle",
                "Klasörü aç",
                "İptal",
                "Şimdi Kur",
                "Kuruluyor…",
                "Kurulum iptal edildi.",
                "Kurulum sırasında hata oluştu.",
                "LinguoAI " + Program.AppVersion + " başarıyla kuruldu!\n\nKlasör: {0}",
                "Lütfen geçerli bir kurulum klasörü seçin."
            );
            dict["es"] = Make(
                "LinguoAI " + Program.AppVersion + " · Instalador",
                "Instalador automático para Windows (Python, FFmpeg, IA y accesos directos)",
                "Idioma:",
                "Comprobación automática del sistema (lo que falte se instala solo)",
                "Python: Comprobando…",
                "FFmpeg: Comprobando…",
                "Python: Listo",
                "Python: Se instalará automáticamente",
                "FFmpeg: Listo",
                "FFmpeg: Se instalará automáticamente",
                "Carpeta de instalación",
                "Examinar…",
                "Componentes y módulos de IA",
                "Escritorio base + doblaje + resumen de estudio (PDF y gráficos)",
                "Whisper (Reconocimiento de voz sin conexión)",
                "Parakeet (Reconocimiento rápido en CPU)",
                "Precargar modelo Parakeet v3 (~670 MB)",
                "NLLB (Traducción local sin conexión)",
                "Aceleración NVIDIA GPU (PyTorch CUDA 12.4)",
                "Accesos directos y claves API opcionales (.env)",
                "Acceso directo escritorio",
                "Menú Inicio",
                "Abrir LinguoAI al finalizar",
                "Gemini Key:",
                "DeepL Key:",
                "Opcional: déjalo vacío si usas servicios gratuitos o locales.",
                "Asistente listo — un clic instala todo automáticamente.",
                "Mostrar detalles",
                "Ocultar detalles",
                "Abrir carpeta",
                "Cancelar",
                "Instalar ahora",
                "Instalando…",
                "Instalación cancelada.",
                "Error durante la instalación.",
                "¡LinguoAI " + Program.AppVersion + " se instaló correctamente!\n\nCarpeta: {0}",
                "Por favor elige una carpeta válida."
            );
            dict["it"] = Make(
                "LinguoAI " + Program.AppVersion + " · Setup",
                "Installer Windows automatico (Python, FFmpeg, IA e collegamenti)",
                "Lingua:",
                "Verifica automatica di sistema (i componenti mancanti vengono installati)",
                "Python: Verifica…",
                "FFmpeg: Verifica…",
                "Python: Pronto",
                "Python: Installato in automatico",
                "FFmpeg: Pronto",
                "FFmpeg: Installato in automatico",
                "Cartella di installazione",
                "Sfoglia…",
                "Componenti e moduli IA",
                "Desktop base + doppiaggio + riassunto studio (PDF e grafici)",
                "Whisper (Riconoscimento vocale offline)",
                "Parakeet (Riconoscimento veloce su CPU)",
                "Precarica modello Parakeet v3 (~670 MB)",
                "NLLB (Traduzione locale offline)",
                "Accelerazione NVIDIA GPU (PyTorch CUDA 12.4)",
                "Collegamenti e chiavi API opzionali (.env)",
                "Collegamento desktop",
                "Menu Start",
                "Avvia LinguoAI subito",
                "Gemini Key:",
                "DeepL Key:",
                "Opzionale: lascia vuoto per i servizi gratuiti o locali.",
                "Setup pronto — un clic installa tutto automaticamente.",
                "Mostra dettagli",
                "Nascondi dettagli",
                "Apri cartella",
                "Annulla",
                "Installa ora",
                "Installazione…",
                "Installazione annullata.",
                "Errore durante l’installazione.",
                "LinguoAI " + Program.AppVersion + " installato con successo!\n\nCartella: {0}",
                "Seleziona una cartella valida."
            );
            dict["fr"] = Make(
                "LinguoAI " + Program.AppVersion + " · Installation",
                "Installateur Windows automatique (Python, FFmpeg, IA et raccourcis)",
                "Langue :",
                "Vérification système automatique (installation auto si nécessaire)",
                "Python : Vérification…",
                "FFmpeg : Vérification…",
                "Python : Prêt",
                "Python : Sera installé automatiquement",
                "FFmpeg : Prêt",
                "FFmpeg : Sera installé automatiquement",
                "Dossier d’installation",
                "Parcourir…",
                "Composants et modules IA",
                "Base Bureau + doublage vidéo + fiche d’étude (PDF & schémas)",
                "Whisper (Reconnaissance vocale hors ligne)",
                "Parakeet (Reconnaissance rapide sur CPU)",
                "Précharger le modèle Parakeet v3 (~670 Mo)",
                "NLLB (Traduction locale hors ligne)",
                "Accélération NVIDIA GPU (PyTorch CUDA 12.4)",
                "Raccourcis et clés API optionnelles (.env)",
                "Raccourci Bureau",
                "Menu Démarrer",
                "Lancer LinguoAI ensuite",
                "Gemini Key :",
                "DeepL Key :",
                "Optionnel : laisser vide pour les services locaux/gratuits.",
                "Assistant prêt — un clic installe tout automatiquement.",
                "Afficher détails",
                "Masquer détails",
                "Ouvrir dossier",
                "Annuler",
                "Installer maintenant",
                "Installation…",
                "Installation annulée.",
                "Erreur lors de l’installation.",
                "LinguoAI " + Program.AppVersion + " a été installé avec succès !\n\nDossier : {0}",
                "Veuillez saisir un dossier valide."
            );
            dict["pt"] = Make(
                "LinguoAI " + Program.AppVersion + " · Setup",
                "Instalador automático Windows (Python, FFmpeg, IA e atalhos)",
                "Idioma:",
                "Verificação automática (componentes em falta serão instalados)",
                "Python: A verificar…",
                "FFmpeg: A verificar…",
                "Python: Pronto",
                "Python: Será instalado automaticamente",
                "FFmpeg: Pronto",
                "FFmpeg: Será instalado automaticamente",
                "Pasta de instalação",
                "Procurar…",
                "Componentes e módulos de IA",
                "Base Desktop + dobragem + resumo de estudo (PDF e gráficos)",
                "Whisper (Reconhecimento de voz offline)",
                "Parakeet (Reconhecimento rápido em CPU)",
                "Pré-carregar modelo Parakeet v3 (~670 MB)",
                "NLLB (Tradução local offline)",
                "Aceleração NVIDIA GPU (PyTorch CUDA 12.4)",
                "Atalhos e chaves API opcionais (.env)",
                "Atalho no Ambiente",
                "Menu Iniciar",
                "Iniciar LinguoAI a seguir",
                "Gemini Key:",
                "DeepL Key:",
                "Opcional: deixe vazio para serviços gratuitos ou locais.",
                "Assistente pronto — um clique instala tudo automaticamente.",
                "Mostrar detalhes",
                "Ocultar detalhes",
                "Abrir pasta",
                "Cancelar",
                "Instalar agora",
                "A instalar…",
                "Instalação cancelada.",
                "Erro na instalação.",
                "LinguoAI " + Program.AppVersion + " instalado com sucesso!\n\nPasta: {0}",
                "Indique uma pasta válida."
            );
            dict["pl"] = Make(
                "LinguoAI " + Program.AppVersion + " · Instalator",
                "Automatyczny instalator Windows (Python, FFmpeg, AI i skróty)",
                "Język:",
                "Automatyczne sprawdzanie systemu (braki pobiorą się same)",
                "Python: Sprawdzanie…",
                "FFmpeg: Sprawdzanie…",
                "Python: Gotowy",
                "Python: Zostanie zainstalowany automatycznie",
                "FFmpeg: Gotowy",
                "FFmpeg: Zostanie zainstalowany automatycznie",
                "Folder instalacji",
                "Wybierz…",
                "Komponenty i moduły AI",
                "Baza Desktop + dubbing wideo + pomoc PDF (tekst i grafika)",
                "Whisper (Rozpoznawanie mowy offline bez napisów)",
                "Parakeet (Szybkie rozpoznawanie offline na CPU)",
                "Wstępnie pobierz model Parakeet v3 (~670 MB)",
                "NLLB (Lokalne tłumaczenie offline bez internetu)",
                "Akceleracja NVIDIA GPU (PyTorch CUDA 12.4)",
                "Skróty i opcjonalne klucze API (.env)",
                "Skrót na pulpicie",
                "Wpis w Menu Start",
                "Uruchom po instalacji",
                "Gemini Key:",
                "DeepL Key:",
                "Opcjonalnie: zostaw puste dla darmowych lub lokalnych usług.",
                "Kreator gotowy — jedno kliknięcie instaluje wszystko automatycznie.",
                "Pokaż szczegóły",
                "Ukryj szczegóły",
                "Otwórz folder",
                "Anuluj",
                "Zainstaluj teraz",
                "Instalowanie…",
                "Instalacja anulowana.",
                "Błąd instalacji.",
                "LinguoAI " + Program.AppVersion + " został pomyślnie zainstalowany!\n\nFolder: {0}",
                "Wybierz prawidłowy folder instalacji."
            );
            dict["nl"] = Make(
                "LinguoAI " + Program.AppVersion + " · Setup",
                "Volautomatische Windows-installer (Python, FFmpeg, AI & snelkoppelingen)",
                "Taal:",
                "Automatische systeemcontrole (ontbrekende onderdelen worden geïnstalleerd)",
                "Python: Controleren…",
                "FFmpeg: Controleren…",
                "Python: Gereed",
                "Python: Wordt automatisch geïnstalleerd",
                "FFmpeg: Gereed",
                "FFmpeg: Wordt automatisch geïnstalleerd",
                "Installatiemap",
                "Bladeren…",
                "Onderdelen & AI-modules",
                "Basis Desktop + nasynchronisatie + studiehulp (PDF & grafiek)",
                "Whisper (Offline spraakherkenning zonder ondertitels)",
                "Parakeet (Snelle offline CPU-spraakherkenning)",
                "Parakeet v3-taalmodel (~670 MB) vooraf downloaden",
                "NLLB (Lokale offline-vertaling zonder internet)",
                "NVIDIA GPU-versnelling (PyTorch CUDA 12.4)",
                "Snelkoppelingen & optionele API-sleutels (.env)",
                "Bureaubladsnelkoppeling",
                "Startmenu-item",
                "LinguoAI direct starten",
                "Gemini Key:",
                "DeepL Key:",
                "Optioneel: leeg laten voor lokale of gratis diensten.",
                "Setupwizard gereed — één klik installeert alles automatisch.",
                "Details tonen",
                "Details verbergen",
                "Map openen",
                "Annuleren",
                "Nu installeren",
                "Installeren…",
                "Installatie geannuleerd.",
                "Fout tijdens installatie.",
                "LinguoAI " + Program.AppVersion + " is volledig geïnstalleerd!\n\nMap: {0}",
                "Geef een geldige installatiemap op."
            );
            return dict;
        }

        private static Dictionary<string, string> Make(
            string title, string subtitle, string langLbl, string sysGrp,
            string pyChk, string ffChk, string pyOk, string pyAuto, string ffOk, string ffAuto,
            string dirGrp, string browse, string modGrp, string mBase, string mWhisp,
            string mPara, string mParaDl, string mNllb, string mCuda, string optGrp,
            string dskLnk, string smLnk, string launchLnk, string gKey, string dKey,
            string keyHint, string readyStatus, string showLog, string hideLog,
            string openDir, string cancel, string installBtn, string installingBtn,
            string canceledStatus, string errStatus, string successFmt, string invalidDir)
        {
            var d = new Dictionary<string, string>(StringComparer.Ordinal);
            d["title"] = title;
            d["subtitle"] = subtitle;
            d["langLbl"] = langLbl;
            d["sysGrp"] = sysGrp;
            d["pyChk"] = pyChk;
            d["ffChk"] = ffChk;
            d["pyOk"] = pyOk;
            d["pyAuto"] = pyAuto;
            d["ffOk"] = ffOk;
            d["ffAuto"] = ffAuto;
            d["dirGrp"] = dirGrp;
            d["browse"] = browse;
            d["modGrp"] = modGrp;
            d["mBase"] = mBase;
            d["mWhisp"] = mWhisp;
            d["mPara"] = mPara;
            d["mParaDl"] = mParaDl;
            d["mNllb"] = mNllb;
            d["mCuda"] = mCuda;
            d["optGrp"] = optGrp;
            d["dskLnk"] = dskLnk;
            d["smLnk"] = smLnk;
            d["launchLnk"] = launchLnk;
            d["gKey"] = gKey;
            d["dKey"] = dKey;
            d["keyHint"] = keyHint;
            d["readyStatus"] = readyStatus;
            d["showLog"] = showLog;
            d["hideLog"] = hideLog;
            d["openDir"] = openDir;
            d["cancel"] = cancel;
            d["installBtn"] = installBtn;
            d["installingBtn"] = installingBtn;
            d["canceledStatus"] = canceledStatus;
            d["errStatus"] = errStatus;
            d["successFmt"] = successFmt;
            d["invalidDir"] = invalidDir;
            return d;
        }
    }

    internal sealed class SetupForm : Form
    {
        private string _uiLang;
        private Label _hdrTitle;
        private Label _hdrSubtitle;
        private Label _langLabel;
        private ComboBox _langCombo;
        private GroupBox _sysGroup;
        private GroupBox _dirGroup;
        private GroupBox _profGroup;
        private GroupBox _optGroup;
        private TextBox _dirBox;
        private Button _browseBtn;
        private Label _pythonStatus;
        private Label _ffmpegStatus;
        private bool _hasPython;
        private bool _hasFfmpeg;
        private string _pythonFolder = "";
        private CheckBox _chkBase;
        private CheckBox _chkWhisper;
        private CheckBox _chkParakeet;
        private CheckBox _chkParakeetModel;
        private CheckBox _chkNllb;
        private CheckBox _chkCuda;
        private CheckBox _chkDesktopLink;
        private CheckBox _chkStartMenuLink;
        private CheckBox _chkLaunchAfter;
        private Label _gLbl;
        private Label _dLbl;
        private Label _hintLbl;
        private TextBox _geminiKeyBox;
        private TextBox _deeplKeyBox;
        private ProgressBar _progress;
        private Label _statusLabel;
        private TextBox _logBox;
        private Button _toggleLogBtn;
        private bool _logVisible;
        private Button _installBtn;
        private Button _cancelBtn;
        private Button _openDirBtn;
        private CancellationTokenSource _cts;
        private bool _installing;

        public SetupForm()
        {
            _uiLang = SetupCatalog.DetectSystemLanguage();
            StartPosition = FormStartPosition.CenterScreen;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            ClientSize = new Size(700, 622);
            Font = new Font("Segoe UI", 9.5F, FontStyle.Regular);
            BackColor = Color.FromArgb(246, 247, 249);
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            BuildUi();
            ApplyTranslations();
            Shown += delegate { RunPreflightAsync(); };
            FormClosing += delegate(object s, FormClosingEventArgs e)
            {
                if (_installing)
                {
                    e.Cancel = true;
                }
            };
        }

        private string T(string key)
        {
            return SetupCatalog.Get(_uiLang, key);
        }

        private void BuildUi()
        {
            var header = new Panel();
            header.Dock = DockStyle.Top;
            header.Height = 82;
            header.BackColor = Color.FromArgb(34, 86, 221);
            header.Padding = new Padding(22, 16, 22, 12);

            _hdrTitle = new Label();
            _hdrTitle.ForeColor = Color.White;
            _hdrTitle.Font = new Font("Segoe UI", 15F, FontStyle.Bold);
            _hdrTitle.AutoSize = true;
            _hdrTitle.Location = new Point(20, 14);

            _hdrSubtitle = new Label();
            _hdrSubtitle.ForeColor = Color.FromArgb(224, 234, 255);
            _hdrSubtitle.AutoSize = true;
            _hdrSubtitle.Location = new Point(22, 46);

            _langLabel = new Label();
            _langLabel.ForeColor = Color.FromArgb(224, 234, 255);
            _langLabel.AutoSize = true;
            _langLabel.Location = new Point(492, 18);

            _langCombo = new ComboBox();
            _langCombo.DropDownStyle = ComboBoxStyle.DropDownList;
            _langCombo.Location = new Point(560, 14);
            _langCombo.Size = new Size(122, 26);
            foreach (string code in SetupCatalog.Codes)
            {
                _langCombo.Items.Add(code.ToUpperInvariant() + " · " + SetupCatalog.NativeNames[code]);
            }
            int initIdx = Array.IndexOf(SetupCatalog.Codes, _uiLang);
            _langCombo.SelectedIndex = initIdx >= 0 ? initIdx : 1;
            _langCombo.SelectedIndexChanged += delegate
            {
                int idx = _langCombo.SelectedIndex;
                if (idx >= 0 && idx < SetupCatalog.Codes.Length)
                {
                    _uiLang = SetupCatalog.Codes[idx];
                    ApplyTranslations();
                }
            };

            header.Controls.AddRange(new Control[] { _hdrTitle, _hdrSubtitle, _langLabel, _langCombo });
            Controls.Add(header);

            int y = 94;

            _sysGroup = CreateGroup("", 18, y, 664, 58);
            _pythonStatus = new Label();
            _pythonStatus.Location = new Point(14, 24);
            _pythonStatus.Size = new Size(310, 22);
            _ffmpegStatus = new Label();
            _ffmpegStatus.Location = new Point(338, 24);
            _ffmpegStatus.Size = new Size(310, 22);
            _sysGroup.Controls.Add(_pythonStatus);
            _sysGroup.Controls.Add(_ffmpegStatus);
            Controls.Add(_sysGroup);
            y += 66;

            _dirGroup = CreateGroup("", 18, y, 664, 58);
            _dirBox = new TextBox();
            _dirBox.Text = SetupEngine.DefaultInstallDir();
            _dirBox.Location = new Point(14, 22);
            _dirBox.Size = new Size(534, 25);
            _browseBtn = new Button();
            _browseBtn.Location = new Point(556, 21);
            _browseBtn.Size = new Size(94, 27);
            _browseBtn.Click += delegate
            {
                using (var dlg = new FolderBrowserDialog())
                {
                    dlg.SelectedPath = _dirBox.Text;
                    if (dlg.ShowDialog(this) == DialogResult.OK) _dirBox.Text = dlg.SelectedPath;
                }
            };
            _dirGroup.Controls.Add(_dirBox);
            _dirGroup.Controls.Add(_browseBtn);
            Controls.Add(_dirGroup);
            y += 66;

            _profGroup = CreateGroup("", 18, y, 664, 174);
            _chkBase = AddCheck(_profGroup, "", 14, 22, true, false);
            _chkWhisper = AddCheck(_profGroup, "", 14, 48, false, true);
            _chkParakeet = AddCheck(_profGroup, "", 14, 74, false, true);
            _chkParakeetModel = AddCheck(_profGroup, "", 36, 98, false, false);
            _chkParakeet.CheckedChanged += delegate
            {
                _chkParakeetModel.Enabled = _chkParakeet.Checked && !_installing;
                if (!_chkParakeet.Checked) _chkParakeetModel.Checked = false;
            };
            _chkNllb = AddCheck(_profGroup, "", 14, 122, false, true);
            _chkCuda = AddCheck(_profGroup, "", 14, 146, false, true);
            Controls.Add(_profGroup);
            y += 182;

            _optGroup = CreateGroup("", 18, y, 664, 114);
            _gLbl = new Label();
            _gLbl.Location = new Point(14, 25);
            _gLbl.AutoSize = true;
            _geminiKeyBox = new TextBox();
            _geminiKeyBox.Location = new Point(116, 22);
            _geminiKeyBox.Size = new Size(204, 24);
            _geminiKeyBox.UseSystemPasswordChar = true;

            _dLbl = new Label();
            _dLbl.Location = new Point(338, 25);
            _dLbl.AutoSize = true;
            _deeplKeyBox = new TextBox();
            _deeplKeyBox.Location = new Point(432, 22);
            _deeplKeyBox.Size = new Size(218, 24);
            _deeplKeyBox.UseSystemPasswordChar = true;

            _chkDesktopLink = AddCheck(_optGroup, "", 14, 56, true, true);
            _chkDesktopLink.Width = 195;
            _chkStartMenuLink = AddCheck(_optGroup, "", 216, 56, true, true);
            _chkStartMenuLink.Width = 185;
            _chkLaunchAfter = AddCheck(_optGroup, "", 408, 56, true, true);
            _chkLaunchAfter.Width = 246;

            _hintLbl = new Label();
            _hintLbl.ForeColor = Color.FromArgb(87, 102, 114);
            _hintLbl.Location = new Point(14, 86);
            _hintLbl.AutoSize = true;
            _optGroup.Controls.AddRange(new Control[] { _gLbl, _geminiKeyBox, _dLbl, _deeplKeyBox, _hintLbl });
            Controls.Add(_optGroup);
            y += 124;

            _statusLabel = new Label();
            _statusLabel.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold);
            _statusLabel.Location = new Point(18, y);
            _statusLabel.Size = new Size(510, 22);

            _toggleLogBtn = new Button();
            _toggleLogBtn.FlatStyle = FlatStyle.Flat;
            _toggleLogBtn.Location = new Point(536, y - 3);
            _toggleLogBtn.Size = new Size(146, 26);
            _toggleLogBtn.Click += delegate { ToggleLog(!_logVisible); };
            Controls.Add(_statusLabel);
            Controls.Add(_toggleLogBtn);
            y += 26;

            _progress = new ProgressBar();
            _progress.Location = new Point(18, y);
            _progress.Size = new Size(664, 20);
            _progress.Maximum = 100;
            Controls.Add(_progress);
            y += 28;

            _openDirBtn = new Button();
            _openDirBtn.Location = new Point(18, y);
            _openDirBtn.Size = new Size(140, 34);
            _openDirBtn.Enabled = false;
            _openDirBtn.Click += delegate
            {
                try { Process.Start("explorer.exe", _dirBox.Text.Trim()); } catch { }
            };

            _cancelBtn = new Button();
            _cancelBtn.Location = new Point(342, y);
            _cancelBtn.Size = new Size(118, 34);
            _cancelBtn.Enabled = false;
            _cancelBtn.Click += delegate
            {
                if (_cts != null) _cts.Cancel();
            };

            _installBtn = new Button();
            _installBtn.BackColor = Color.FromArgb(34, 86, 221);
            _installBtn.ForeColor = Color.White;
            _installBtn.FlatStyle = FlatStyle.Flat;
            _installBtn.Font = new Font("Segoe UI", 9.5F, FontStyle.Bold);
            _installBtn.Location = new Point(468, y);
            _installBtn.Size = new Size(214, 34);
            _installBtn.Click += delegate { StartInstall(); };
            Controls.AddRange(new Control[] { _openDirBtn, _cancelBtn, _installBtn });
            y += 44;

            _logBox = new TextBox();
            _logBox.Multiline = true;
            _logBox.ReadOnly = true;
            _logBox.ScrollBars = ScrollBars.Vertical;
            _logBox.BackColor = Color.White;
            _logBox.Font = new Font("Consolas", 8.5F);
            _logBox.Location = new Point(18, y);
            _logBox.Size = new Size(664, 108);
            _logBox.Visible = false;
            Controls.Add(_logBox);
        }

        private void ToggleLog(bool show)
        {
            _logVisible = show;
            _logBox.Visible = show;
            ClientSize = new Size(700, show ? 746 : 622);
            _toggleLogBtn.Text = T(show ? "hideLog" : "showLog");
        }

        private void ApplyTranslations()
        {
            Text = T("title");
            _hdrTitle.Text = T("title");
            _hdrSubtitle.Text = T("subtitle");
            _langLabel.Text = T("langLbl");
            _sysGroup.Text = T("sysGrp");
            _dirGroup.Text = T("dirGrp");
            _browseBtn.Text = T("browse");
            _profGroup.Text = T("modGrp");
            _chkBase.Text = T("mBase");
            _chkWhisper.Text = T("mWhisp");
            _chkParakeet.Text = T("mPara");
            _chkParakeetModel.Text = T("mParaDl");
            _chkNllb.Text = T("mNllb");
            _chkCuda.Text = T("mCuda");
            _optGroup.Text = T("optGrp");
            _chkDesktopLink.Text = T("dskLnk");
            _chkStartMenuLink.Text = T("smLnk");
            _chkLaunchAfter.Text = T("launchLnk");
            _gLbl.Text = T("gKey");
            _dLbl.Text = T("dKey");
            _hintLbl.Text = T("keyHint");
            _openDirBtn.Text = T("openDir");
            _cancelBtn.Text = T("cancel");
            _installBtn.Text = _installing ? T("installingBtn") : T("installBtn");
            _toggleLogBtn.Text = T(_logVisible ? "hideLog" : "showLog");
            if (!_installing && _progress.Value == 0)
            {
                _statusLabel.Text = T("readyStatus");
            }
            UpdatePreflightLabels();
        }

        private void UpdatePreflightLabels()
        {
            if (_hasPython)
            {
                _pythonStatus.Text = string.IsNullOrEmpty(_pythonFolder) ? T("pyOk") : T("pyOk") + " (" + _pythonFolder + ")";
                _pythonStatus.ForeColor = Color.FromArgb(9, 108, 81);
            }
            else if (string.Equals(_pythonFolder, "__checked__", StringComparison.Ordinal))
            {
                _pythonStatus.Text = T("pyAuto");
                _pythonStatus.ForeColor = Color.FromArgb(34, 86, 221);
            }
            else
            {
                _pythonStatus.Text = T("pyChk");
                _pythonStatus.ForeColor = Color.FromArgb(87, 102, 114);
            }

            if (_hasFfmpeg)
            {
                _ffmpegStatus.Text = T("ffOk");
                _ffmpegStatus.ForeColor = Color.FromArgb(9, 108, 81);
            }
            else if (string.Equals(_pythonFolder, "__checked__", StringComparison.Ordinal) || _hasPython)
            {
                _ffmpegStatus.Text = T("ffAuto");
                _ffmpegStatus.ForeColor = Color.FromArgb(34, 86, 221);
            }
            else
            {
                _ffmpegStatus.Text = T("ffChk");
                _ffmpegStatus.ForeColor = Color.FromArgb(87, 102, 114);
            }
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
                    _hasPython = !string.IsNullOrEmpty(py);
                    _pythonFolder = _hasPython ? Path.GetFileName(Path.GetDirectoryName(py)) : "__checked__";
                    _hasFfmpeg = !string.IsNullOrEmpty(ff);
                    UpdatePreflightLabels();
                });
            });
        }

        private void SetControlsBusy(bool busy)
        {
            _installing = busy;
            _langCombo.Enabled = !busy;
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
            _installBtn.Text = busy ? T("installingBtn") : T("installBtn");
            _cancelBtn.Enabled = busy;
        }

        private void StartInstall()
        {
            if (_installing) return;
            if (string.IsNullOrWhiteSpace(_dirBox.Text))
            {
                MessageBox.Show(this, T("invalidDir"), T("title"), MessageBoxButtons.OK, MessageBoxIcon.Warning);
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
            cfg.UiLanguage = _uiLang;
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
                                string.Format(CultureInfo.InvariantCulture, T("successFmt"), cfg.InstallDir),
                                T("title"),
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
                        _statusLabel.Text = T("canceledStatus");
                        _logBox.AppendText(T("canceledStatus") + Environment.NewLine);
                    });
                }
                catch (Exception ex)
                {
                    BeginInvoke((Action)delegate
                    {
                        SetControlsBusy(false);
                        ToggleLog(true);
                        _statusLabel.Text = T("errStatus");
                        _logBox.AppendText("ERROR: " + ex.Message + Environment.NewLine);
                        MessageBox.Show(this, ex.Message, T("title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
                    });
                }
            });
        }
    }
}
