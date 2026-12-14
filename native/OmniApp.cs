using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Win32;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: System.Reflection.AssemblyTitle("OMNI")]
[assembly: System.Reflection.AssemblyDescription("Lanceur de jeux et applications")]
[assembly: System.Reflection.AssemblyProduct("OMNI")]
[assembly: System.Reflection.AssemblyCompany("OMNI")]
[assembly: System.Reflection.AssemblyVersion("1.5.0.0")]
[assembly: System.Reflection.AssemblyFileVersion("1.5.0.0")]

namespace Omni
{
    internal static class Program
    {
        private const string AppUserModelId = "OMNI.Launcher";

        [DllImport("shell32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        private static extern int SetCurrentProcessExplicitAppUserModelID(string appId);

        [STAThread]
        private static void Main()
        {
            SetCurrentProcessExplicitAppUserModelID(AppUserModelId);

            bool createdNew;
            using (Mutex mutex = new Mutex(true, "OMNI.Launcher.SingleInstance", out createdNew))
            using (EventWaitHandle showEvent = new EventWaitHandle(false, EventResetMode.AutoReset, "OMNI.Launcher.Show"))
            {
                if (!createdNew)
                {
                    showEvent.Set();
                    return;
                }

                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.Run(new MainForm(showEvent));
            }
        }
    }

    internal sealed class MainForm : Form
    {
        private const int BasePort = 7420;
        private const int LastPort = 7429;
        private const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";

        private readonly string baseDir;
        private readonly string windowStatePath;
        private readonly string nativeLogPath;
        private readonly EventWaitHandle showEvent;
        private readonly Label loading;
        private readonly System.Windows.Forms.Timer healthTimer;

        private static readonly object LogLock = new object();

        private WebView2 webView;
        private NotifyIcon tray;
        private ToolStripMenuItem autostartItem;
        private Process server;
        private int port;
        private bool startedServer;
        private bool closing;
        private bool trayHintShown;
        private int healthFailures;

        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        public MainForm(EventWaitHandle showEvent)
        {
            this.showEvent = showEvent;
            baseDir = Path.GetDirectoryName(Application.ExecutablePath);
            windowStatePath = Path.Combine(baseDir, "cache", "window.txt");
            nativeLogPath = Path.Combine(baseDir, "logs", "native.log");

            Text = "OMNI";
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(6, 7, 11);
            ForeColor = Color.FromArgb(244, 245, 249);
            Icon = LoadAppIcon();
            ShowIcon = true;
            ShowInTaskbar = true;
            MinimumSize = new Size(980, 640);

            Rectangle area = Screen.PrimaryScreen.WorkingArea;
            int width = Math.Min(1440, Math.Max(1040, area.Width - 140));
            int height = Math.Min(920, Math.Max(680, area.Height - 120));
            ClientSize = new Size(width, height);
            RestoreWindowState();

            loading = new Label();
            loading.Dock = DockStyle.Fill;
            loading.TextAlign = ContentAlignment.MiddleCenter;
            loading.Font = new Font("Segoe UI Semibold", 17f, FontStyle.Regular);
            loading.ForeColor = Color.FromArgb(244, 245, 249);
            loading.BackColor = Color.FromArgb(6, 7, 11);
            loading.Text = "OMNI\r\nPréparation de ton univers…";
            Controls.Add(loading);

            healthTimer = new System.Windows.Forms.Timer();
            healthTimer.Interval = 3000;
            healthTimer.Tick += HealthTimer_Tick;

            CreateTray();

            Shown += MainForm_Shown;
            FormClosing += MainForm_FormClosing;

            Thread activation = new Thread(ActivationLoop);
            activation.IsBackground = true;
            activation.Start();
        }

        private Icon LoadAppIcon()
        {
            string path = Path.Combine(baseDir, "omni.ico");
            try
            {
                if (File.Exists(path))
                {
                    return new Icon(path);
                }
            }
            catch
            {
            }
            return SystemIcons.Application;
        }

        private void CreateTray()
        {
            tray = new NotifyIcon();
            tray.Icon = Icon;
            tray.Text = "OMNI";
            tray.Visible = true;

            ContextMenuStrip menu = new ContextMenuStrip();
            ToolStripMenuItem openItem = new ToolStripMenuItem("Ouvrir OMNI");
            openItem.Click += delegate { BringToFrontWindow(); };

            autostartItem = new ToolStripMenuItem("Lancer au démarrage de Windows");
            autostartItem.CheckOnClick = true;
            autostartItem.Checked = IsAutostartEnabled();
            autostartItem.Click += AutostartItem_Click;

            ToolStripMenuItem quitItem = new ToolStripMenuItem("Quitter OMNI");
            quitItem.Click += delegate { closing = true; Close(); };

            menu.Items.Add(openItem);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(autostartItem);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(quitItem);
            tray.ContextMenuStrip = menu;
            tray.DoubleClick += delegate { BringToFrontWindow(); };
        }

        private void Log(string message)
        {
            try
            {
                lock (LogLock)
                {
                    string directory = Path.GetDirectoryName(nativeLogPath);
                    if (!string.IsNullOrEmpty(directory))
                    {
                        Directory.CreateDirectory(directory);
                    }
                    if (File.Exists(nativeLogPath) && new FileInfo(nativeLogPath).Length > 512 * 1024)
                    {
                        string previous = nativeLogPath + ".1";
                        if (File.Exists(previous))
                        {
                            File.Delete(previous);
                        }
                        File.Move(nativeLogPath, previous);
                    }
                    File.AppendAllText(
                        nativeLogPath,
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + message + Environment.NewLine,
                        Encoding.UTF8);
                }
            }
            catch
            {
            }
        }

        private void AutostartItem_Click(object sender, EventArgs e)
        {
            try
            {
                SetAutostart(autostartItem.Checked);
            }
            catch (Exception ex)
            {
                autostartItem.Checked = !autostartItem.Checked;
                MessageBox.Show(
                    "Impossible de modifier le démarrage automatique.\r\n\r\n" + ex.Message,
                    "OMNI",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning);
            }
        }

        private static bool IsAutostartEnabled()
        {
            try
            {
                using (RegistryKey key = Registry.CurrentUser.OpenSubKey(RunKey, false))
                {
                    return key != null && key.GetValue("OMNI") != null;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void SetAutostart(bool enabled)
        {
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(RunKey))
            {
                if (key == null)
                {
                    throw new InvalidOperationException("La clé de démarrage est inaccessible.");
                }
                if (enabled)
                {
                    key.SetValue("OMNI", "\"" + Application.ExecutablePath + "\"");
                }
                else
                {
                    key.DeleteValue("OMNI", false);
                }
            }
        }

        private void RestoreWindowState()
        {
            try
            {
                if (!File.Exists(windowStatePath))
                {
                    return;
                }

                string[] parts = File.ReadAllText(windowStatePath, Encoding.UTF8).Split(';');
                if (parts.Length < 5)
                {
                    return;
                }

                int x;
                int y;
                int width;
                int height;
                int maximized;
                if (!int.TryParse(parts[0], out x) ||
                    !int.TryParse(parts[1], out y) ||
                    !int.TryParse(parts[2], out width) ||
                    !int.TryParse(parts[3], out height) ||
                    !int.TryParse(parts[4], out maximized))
                {
                    return;
                }

                if (width < MinimumSize.Width || height < MinimumSize.Height)
                {
                    return;
                }

                Rectangle bounds = new Rectangle(x, y, width, height);
                bool visible = false;
                foreach (Screen screen in Screen.AllScreens)
                {
                    Rectangle intersection = Rectangle.Intersect(screen.WorkingArea, bounds);
                    if (intersection.Width >= 200 && intersection.Height >= 120)
                    {
                        visible = true;
                        break;
                    }
                }
                if (!visible)
                {
                    return;
                }

                StartPosition = FormStartPosition.Manual;
                Bounds = bounds;
                if (maximized == 1)
                {
                    WindowState = FormWindowState.Maximized;
                }
            }
            catch
            {
            }
        }

        private void SaveWindowState()
        {
            try
            {
                Rectangle bounds = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
                if (bounds.Width < 200 || bounds.Height < 200)
                {
                    return;
                }

                string directory = Path.GetDirectoryName(windowStatePath);
                if (!string.IsNullOrEmpty(directory))
                {
                    Directory.CreateDirectory(directory);
                }

                string text = string.Format(
                    "{0};{1};{2};{3};{4}",
                    bounds.X,
                    bounds.Y,
                    bounds.Width,
                    bounds.Height,
                    WindowState == FormWindowState.Maximized ? 1 : 0);
                File.WriteAllText(windowStatePath, text, Encoding.UTF8);
            }
            catch
            {
            }
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            int dark = 1;
            if (DwmSetWindowAttribute(Handle, 20, ref dark, sizeof(int)) != 0)
            {
                DwmSetWindowAttribute(Handle, 19, ref dark, sizeof(int));
            }
        }

        private void ActivationLoop()
        {
            while (true)
            {
                showEvent.WaitOne();
                if (closing || IsDisposed)
                {
                    return;
                }
                try
                {
                    BeginInvoke(new Action(BringToFrontWindow));
                }
                catch
                {
                    return;
                }
            }
        }

        private void BringToFrontWindow()
        {
            if (WindowState == FormWindowState.Minimized)
            {
                WindowState = FormWindowState.Normal;
            }
            Show();
            Activate();
            SetForegroundWindow(Handle);
        }

        private async void MainForm_Shown(object sender, EventArgs e)
        {
            try
            {
                port = FindRunningOmni();
                if (port == 0)
                {
                    port = FindFreePort();
                    if (port == 0)
                    {
                        throw new InvalidOperationException("Aucun port local disponible entre 7420 et 7429.");
                    }
                    StartServer(port);
                    startedServer = true;
                    Log("Serveur démarré sur le port " + port + ".");
                    if (!await WaitForServer(port, 30000))
                    {
                        throw new InvalidOperationException(
                            "Le serveur OMNI n'a pas démarré. Consulte logs\\omni.log pour le détail.");
                    }
                }
                else
                {
                    Log("Serveur OMNI existant réutilisé sur le port " + port + ".");
                }

                await CreateWebViewAsync();
                Log("Interface WebView2 chargée.");
            }
            catch (Exception ex)
            {
                Log("Erreur au démarrage : " + ex);
                loading.ForeColor = Color.FromArgb(251, 113, 133);
                loading.Text = "OMNI n'a pas pu démarrer.\r\n\r\n" + ex.Message;
                if (startedServer && server != null)
                {
                    try
                    {
                        if (!server.HasExited)
                        {
                            server.Kill();
                        }
                    }
                    catch
                    {
                    }
                }
            }
        }

        private int FindRunningOmni()
        {
            for (int candidate = BasePort; candidate <= LastPort; candidate++)
            {
                if (IsOmni(candidate))
                {
                    return candidate;
                }
            }
            return 0;
        }

        private static int FindFreePort()
        {
            for (int candidate = BasePort; candidate <= LastPort; candidate++)
            {
                TcpListener listener = null;
                try
                {
                    listener = new TcpListener(IPAddress.Loopback, candidate);
                    listener.Start();
                    return candidate;
                }
                catch
                {
                }
                finally
                {
                    if (listener != null)
                    {
                        try
                        {
                            listener.Stop();
                        }
                        catch
                        {
                        }
                    }
                }
            }
            return 0;
        }

        private void StartServer(int serverPort)
        {
            ProcessStartInfo info = new ProcessStartInfo();
            string bundledServer = Path.Combine(baseDir, "OMNI-Server.exe");
            if (File.Exists(bundledServer))
            {
                info.FileName = bundledServer;
                info.Arguments = "--port " + serverPort + " --no-browser --no-watchdog";
            }
            else
            {
                string appPy = Path.Combine(baseDir, "app.py");
                if (!File.Exists(appPy))
                {
                    throw new FileNotFoundException(
                        "OMNI-Server.exe et app.py sont introuvables dans " + baseDir + ".");
                }

                string interpreter = FindPython();
                if (interpreter == null)
                {
                    throw new FileNotFoundException(
                        "Python est introuvable. Installe Python 3 ou vérifie le PATH.");
                }

                info.FileName = interpreter;
                info.Arguments = "\"" + appPy + "\" --port " + serverPort + " --no-browser --no-watchdog";
            }

            info.WorkingDirectory = baseDir;
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.WindowStyle = ProcessWindowStyle.Hidden;
            server = Process.Start(info);
            if (server == null)
            {
                throw new InvalidOperationException("Le processus du serveur OMNI n'a pas pu être lancé.");
            }
        }

        private static string FindPython()
        {
            string path = Environment.GetEnvironmentVariable("PATH");
            if (!string.IsNullOrEmpty(path))
            {
                string[] dirs = path.Split(new char[] { ';' }, StringSplitOptions.RemoveEmptyEntries);
                string fallback = null;
                for (int i = 0; i < dirs.Length; i++)
                {
                    string dir = dirs[i].Trim().Trim('"');
                    if (dir.Length == 0)
                    {
                        continue;
                    }
                    string candidate = Path.Combine(dir, "pythonw.exe");
                    if (File.Exists(candidate))
                    {
                        if (dir.IndexOf("WindowsApps", StringComparison.OrdinalIgnoreCase) < 0)
                        {
                            return candidate;
                        }
                        if (fallback == null)
                        {
                            fallback = candidate;
                        }
                    }
                }
                if (fallback != null)
                {
                    return fallback;
                }
            }

            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string[] extra = new string[]
            {
                Path.Combine(local, "Python", "bin", "pythonw.exe"),
                Path.Combine(local, "Programs", "Python", "Python313", "pythonw.exe"),
                Path.Combine(local, "Programs", "Python", "Python312", "pythonw.exe"),
                Path.Combine(local, "Programs", "Python", "Python311", "pythonw.exe"),
                Path.Combine(local, "Programs", "Python", "Python310", "pythonw.exe")
            };
            for (int i = 0; i < extra.Length; i++)
            {
                if (File.Exists(extra[i]))
                {
                    return extra[i];
                }
            }
            return null;
        }

        private async Task<bool> WaitForServer(int serverPort, int timeoutMs)
        {
            int waited = 0;
            while (waited < timeoutMs)
            {
                if (IsOmni(serverPort))
                {
                    return true;
                }
                if (server != null && server.HasExited)
                {
                    return false;
                }
                await Task.Delay(250);
                waited += 250;
            }
            return false;
        }

        private async Task CreateWebViewAsync()
        {
            Directory.CreateDirectory(Path.Combine(baseDir, "cache", "webview2"));

            webView = new WebView2();
            webView.Dock = DockStyle.Fill;
            webView.Visible = false;
            webView.DefaultBackgroundColor = Color.FromArgb(6, 7, 11);
            Controls.Add(webView);

            CoreWebView2Environment environment = await CoreWebView2Environment.CreateAsync(
                null,
                Path.Combine(baseDir, "cache", "webview2"));

            await webView.EnsureCoreWebView2Async(environment);
            CoreWebView2 core = webView.CoreWebView2;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = true;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.AreBrowserAcceleratorKeysEnabled = true;
            core.Settings.IsZoomControlEnabled = true;
            core.Settings.IsPasswordAutosaveEnabled = false;
            core.Settings.IsGeneralAutofillEnabled = false;

            core.NavigationStarting += Core_NavigationStarting;
            core.NewWindowRequested += Core_NewWindowRequested;
            core.NavigationCompleted += Core_NavigationCompleted;
            core.WindowCloseRequested += Core_WindowCloseRequested;

            webView.Source = new Uri("http://127.0.0.1:" + port + "/");
        }

        private void Core_NavigationCompleted(object sender, CoreWebView2NavigationCompletedEventArgs e)
        {
            if (closing)
            {
                return;
            }
            if (e.IsSuccess)
            {
                Text = "OMNI";
                loading.Visible = false;
                webView.Visible = true;
                webView.BringToFront();
                healthTimer.Start();
            }
            else
            {
                loading.ForeColor = Color.FromArgb(251, 113, 133);
                loading.Text = "Impossible de charger l'interface OMNI.\r\n" + e.WebErrorStatus;
            }
        }

        private void Core_NavigationStarting(object sender, CoreWebView2NavigationStartingEventArgs e)
        {
            Uri uri;
            if (!Uri.TryCreate(e.Uri, UriKind.Absolute, out uri))
            {
                e.Cancel = true;
                return;
            }

            if (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps)
            {
                if (string.Equals(uri.Host, "127.0.0.1", StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(uri.Host, "localhost", StringComparison.OrdinalIgnoreCase))
                {
                    return;
                }
                e.Cancel = true;
                OpenExternal(e.Uri);
                return;
            }

            if (uri.Scheme == "about" || uri.Scheme == "data" || uri.Scheme == "blob")
            {
                return;
            }

            e.Cancel = true;
            OpenExternal(e.Uri);
        }

        private void Core_NewWindowRequested(object sender, CoreWebView2NewWindowRequestedEventArgs e)
        {
            e.Handled = true;
            OpenExternal(e.Uri);
        }

        private void Core_WindowCloseRequested(object sender, object e)
        {
            Log("Fermeture demandée par l'interface web.");
            closing = true;
            Close();
        }

        private static void OpenExternal(string url)
        {
            try
            {
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            }
            catch
            {
            }
        }

        private void HealthTimer_Tick(object sender, EventArgs e)
        {
            if (closing || port == 0)
            {
                return;
            }
            if (IsOmni(port))
            {
                healthFailures = 0;
                return;
            }

            healthFailures++;
            if (healthFailures >= 2)
            {
                Log("Serveur OMNI injoignable, fermeture de la fenêtre.");
                closing = true;
                Close();
            }
        }

        private void MainForm_FormClosing(object sender, FormClosingEventArgs e)
        {
            Log("FormClosing : raison=" + e.CloseReason + ", closing=" + closing + ", startedServer=" + startedServer + ".");
            if (!closing && e.CloseReason == CloseReason.UserClosing)
            {
                e.Cancel = true;
                Hide();
                Log("Fenêtre masquée dans la zone de notification.");
                if (!trayHintShown && tray != null)
                {
                    trayHintShown = true;
                    tray.ShowBalloonTip(
                        3000,
                        "OMNI",
                        "OMNI continue de tourner ici. Clic droit sur l'icône pour quitter.",
                        ToolTipIcon.Info);
                }
                return;
            }

            closing = true;
            healthTimer.Stop();
            SaveWindowState();
            Log("Arrêt propre : état de fenêtre sauvegardé.");

            if (tray != null)
            {
                tray.Visible = false;
                tray.Dispose();
                tray = null;
            }

            try
            {
                if (webView != null)
                {
                    webView.Dispose();
                }
            }
            catch
            {
            }

            if (port > 0)
            {
                QuitServer(port);
                if (server != null)
                {
                    try
                    {
                        if (!server.WaitForExit(2000))
                        {
                            server.Kill();
                        }
                    }
                    catch
                    {
                    }
                }
            }
        }

        private static bool IsOmni(int serverPort)
        {
            try
            {
                string body = HttpGet("http://127.0.0.1:" + serverPort + "/api/health", 500);
                return body != null && Regex.IsMatch(body, "\"app\"\\s*:\\s*\"omni\"");
            }
            catch
            {
                return false;
            }
        }

        private static string HttpGet(string url, int timeoutMs)
        {
            try
            {
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
                request.Proxy = null;
                request.Timeout = timeoutMs;
                request.ReadWriteTimeout = timeoutMs;
                request.UserAgent = "OMNI";
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                using (StreamReader reader = new StreamReader(response.GetResponseStream(), Encoding.UTF8))
                {
                    return reader.ReadToEnd();
                }
            }
            catch
            {
                return null;
            }
        }

        private static void QuitServer(int serverPort)
        {
            try
            {
                string html = HttpGet("http://127.0.0.1:" + serverPort + "/", 1200);
                if (html == null)
                {
                    return;
                }

                Match match = Regex.Match(html, "name=\"omni-token\" content=\"([^\"]+)\"");
                if (!match.Success)
                {
                    return;
                }

                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(
                    "http://127.0.0.1:" + serverPort + "/api/quit");
                request.Method = "POST";
                request.Proxy = null;
                request.Timeout = 1500;
                request.ReadWriteTimeout = 1500;
                request.ContentType = "application/json";
                request.Headers["X-Omni-Token"] = match.Groups[1].Value;

                byte[] body = Encoding.UTF8.GetBytes("{}");
                request.ContentLength = body.Length;
                using (Stream stream = request.GetRequestStream())
                {
                    stream.Write(body, 0, body.Length);
                }
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                {
                }
            }
            catch
            {
            }
        }
    }
}
