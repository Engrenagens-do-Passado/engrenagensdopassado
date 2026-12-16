using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

// Only fixed gameplay actions in the foreground game. No keyboard hook or text input.
sealed class WalkRecorder : Form {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out uint pid);
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int key);
    [StructLayout(LayoutKind.Sequential)]
    struct Device { public ushort page, usage; public uint flags; public IntPtr target; }
    [DllImport("user32.dll")] static extern bool RegisterRawInputDevices(Device[] devices, uint count, uint size);
    [DllImport("user32.dll")] static extern uint GetRawInputData(IntPtr h, uint cmd, [Out] byte[] data, ref uint size, uint header);
    readonly string game, folder;
    readonly Label status = new Label(), info = new Label();
    readonly Button stop = new Button();
    readonly Timer timer = new Timer { Interval = 10 };
    readonly Stopwatch time = new Stopwatch();
    readonly byte[] raw = new byte[128];
    Process process;
    StreamWriter log;
    int dx, dy, wheel, wheelX;
    // Physical bindings in WarGame/Config/DefaultInput.ini. Keep the original
    // twelve columns in place so archived takes and current readers agree.
    internal const string Header = "ms,event,move_x,move_y,mouse_dx,mouse_dy,space,e,r,shift,left_mouse,right_mouse" +
        ",q,g,c,f,t,ctrl,one,two,three,four,middle_mouse,mouse4,mouse5,wheel,wheel_x" +
        ",w,a,s,d,tab,enter,escape,pause,up,down,left,right";
    internal static string Sample(long ms, string kind, Func<Keys,int> key, int mx, int my, int vertical, int horizontal) {
        int w = key(Keys.W), a = key(Keys.A), s = key(Keys.S), d = key(Keys.D);
        return String.Join(",", ms, kind, d-a, w-s, mx, my,
            key(Keys.Space), key(Keys.E), key(Keys.R), key(Keys.ShiftKey), key(Keys.LButton), key(Keys.RButton),
            key(Keys.Q), key(Keys.G), key(Keys.C), key(Keys.F), key(Keys.T), key(Keys.LControlKey),
            key(Keys.D1), key(Keys.D2), key(Keys.D3), key(Keys.D4),
            key(Keys.MButton), key(Keys.XButton1), key(Keys.XButton2), vertical, horizontal,
            w, a, s, d, key(Keys.Tab), key(Keys.Enter), key(Keys.Escape), key(Keys.Pause),
            key(Keys.Up), key(Keys.Down), key(Keys.Left), key(Keys.Right));
    }
    void ResetMouse() { dx = dy = wheel = wheelX = 0; }
    static string Boundary(long ms, string kind) {
        return Sample(ms, kind, delegate(Keys k) { return 0; }, 0, 0, 0, 0);
    }
    bool focus, held = true, markHeld;
    long refresh;
    string name;
    protected override bool ShowWithoutActivation { get { return true; } }
    static bool Down(Keys k) { return (GetAsyncKeyState((int)k) & 0x8000) != 0; }

    WalkRecorder(string path, string output) {
        game = path;
        folder = output;
        Text = "Engrenagens | Gravador de comandos";
        Font = new Font("Segoe UI", 11);
        ClientSize = new Size(540, 270);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        BackColor = Color.FromArgb(25, 28, 32);
        ForeColor = Color.White;
        status.SetBounds(22, 18, 470, 43);
        status.Font = new Font(Font.FontFamily, 17, FontStyle.Bold);
        status.ForeColor = Color.LightGreen;
        status.Text = "Pronto para gravar";
        Label help = new Label();
        help.SetBounds(23, 65, 500, 93);
        help.Text = "F8 inicia ou encerra no Gears. F9 marca o tempo.\nComandos do jogo, incluindo Q, G, E, botões e roda do mouse.\nA gravação pausa ao sair do jogo.\nInicie o vídeo no OBS antes de apertar F8.";
        info.SetBounds(23, 162, 490, 42);
        info.Text = "Destino local: footage\\inputs";
        stop.SetBounds(22, 212, 202, 37);
        stop.Text = "Parar e salvar";
        stop.Enabled = false;
        stop.Click += delegate { Finish(); };
        Controls.AddRange(new Control[] { status, help, info, stop });
        timer.Tick += Tick;
        FormClosing += delegate { timer.Stop(); Finish(); };
        timer.Start();
    }

    bool InGame() {
        uint pid;
        GetWindowThreadProcessId(GetForegroundWindow(), out pid);
        if (process != null && !process.HasExited) return pid == process.Id;
        if (process != null) { process.Dispose(); process = null; }
        foreach (Process p in Process.GetProcessesByName("WarGame-G4WLive")) {
            try {
                if (String.Equals(p.MainModule.FileName, game, StringComparison.OrdinalIgnoreCase)) {
                    process = p;
                    return pid == p.Id;
                }
            } catch (InvalidOperationException) {} catch (System.ComponentModel.Win32Exception) {}
            p.Dispose();
        }
        return false;
    }

    bool MouseInput(bool enable) {
        Device d = new Device { page = 1, usage = 2, flags = enable ? 0x100u : 1u, target = enable ? Handle : IntPtr.Zero };
        return RegisterRawInputDevices(new Device[] { d }, 1, (uint)Marshal.SizeOf(d));
    }
    protected override void WndProc(ref Message m) {
        if (m.Msg == 0xff && log != null && focus && InGame()) {
            uint size = (uint)raw.Length;
            // RAWINPUTHEADER is 24 bytes on x64. Only relative RAWMOUSE counts.
            uint n = GetRawInputData(m.LParam, 0x10000003, raw, ref size, 24);
            if (n >= 44 && n <= raw.Length && BitConverter.ToUInt32(raw, 0) == 0) {
                if ((raw[24] & 1) == 0) {
                    dx += BitConverter.ToInt32(raw, 36);
                    dy += BitConverter.ToInt32(raw, 40);
                }
                ushort flags = BitConverter.ToUInt16(raw, 28);
                short delta = BitConverter.ToInt16(raw, 30);
                if ((flags & 0x400) != 0) wheel += delta;
                if ((flags & 0x800) != 0) wheelX += delta;
            }
        }
        base.WndProc(ref m);
    }

    void StartTake() {
        name = DateTime.UtcNow.ToString("yyyyMMdd-HHmmssfff'Z'") + "-gears.csv";
        log = new StreamWriter(new FileStream(Path.Combine(folder, name), FileMode.CreateNew, FileAccess.Write, FileShare.Read));
        if (!MouseInput(true)) throw new IOException("Falha ao iniciar o mouse.");
        time.Restart();
        refresh = 0;
        ResetMouse();
        log.WriteLine(Header);
        log.WriteLine(Boundary(0,"start"));
        stop.Enabled = true;
        System.Media.SystemSounds.Asterisk.Play();
    }
    void Finish() {
        if (log == null) return;
        MouseInput(false);
        time.Stop();
        var file = log;
        log = null;
        stop.Enabled = false;
        try {
            using (file) file.WriteLine(Boundary(time.ElapsedMilliseconds,"stop"));
            status.ForeColor = Color.LightGreen;
            status.Text = "Salvo   " + time.Elapsed.ToString(@"hh\:mm\:ss");
            info.Text = "footage\\inputs\\" + name;
            System.Media.SystemSounds.Exclamation.Play();
        } catch (IOException e) { Error(e); }
    }
    void Error(Exception e) {
        status.Text = "Erro na gravação";
        status.ForeColor = Color.Salmon;
        info.Text = e.Message;
    }
    static int Key(Keys key) { return Down(key) ? 1 : 0; }
    void Tick(object sender, EventArgs args) {
        try {
            bool active = InGame();
            if (active != focus) {
                ResetMouse();
                focus = active;
                held = markHeld = true;
                if (log != null) {
                    log.WriteLine(Boundary(time.ElapsedMilliseconds,focus ? "resume" : "pause"));
                    log.Flush();
                    if (!focus) { status.Text = "Pausado fora do Gears"; status.ForeColor = Color.Gold; }
                    refresh = 0;
                }
            }
            if (!focus) {
                if (process == null && log != null) Finish();
                return;
            }
            bool f8 = Down(Keys.F8), toggle = f8 && !held;
            held = f8;
            if (toggle) {
                if (log != null) { Finish(); return; }
                StartTake();
            }
            if (log == null) return;
            long ms = time.ElapsedMilliseconds;
            bool f9 = Down(Keys.F9);
            log.WriteLine(Sample(ms, f9 && !markHeld ? "mark" : "sample", Key, dx, dy, wheel, wheelX));
            markHeld = f9;
            ResetMouse();
            if (ms >= refresh) {
                log.Flush();
                refresh = ms + 250;
                status.ForeColor = Color.Salmon;
                status.Text = "Gravando   " + time.Elapsed.ToString(@"hh\:mm\:ss");
                info.Text = name;
            }
        } catch (Exception e) { Finish(); Error(e); }
    }
    [STAThread] static void Main(string[] args) {
        if (args.Length != 2 || !File.Exists(args[0]) ||
            !String.Equals(Path.GetFileName(args[0]), "wargame-g4wlive.exe", StringComparison.OrdinalIgnoreCase)) return;
        Application.EnableVisualStyles();
        Application.Run(new WalkRecorder(args[0], args[1]));
    }
}
