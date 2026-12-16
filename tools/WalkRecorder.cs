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
    int dx, dy;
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
        ClientSize = new Size(510, 250);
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
        help.SetBounds(23, 65, 475, 78);
        help.Text = "No Gears, use F8 para iniciar ou parar. F9 marca o tempo.\nWASD, espaço, E, R, Shift e mouse. Pausa ao sair do jogo.\nInicie o vídeo no OBS antes de apertar F8.";
        info.SetBounds(23, 146, 470, 42);
        info.Text = "Destino local: footage\\inputs";
        stop.SetBounds(22, 194, 202, 37);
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
            if (n >= 44 && n <= raw.Length && BitConverter.ToUInt32(raw, 0) == 0 && (raw[24] & 1) == 0) {
                dx += BitConverter.ToInt32(raw, 36);
                dy += BitConverter.ToInt32(raw, 40);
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
        dx = dy = 0;
        log.WriteLine("ms,event,move_x,move_y,mouse_dx,mouse_dy,space,e,r,shift,left_mouse,right_mouse");
        log.WriteLine("0,start,0,0,0,0,0,0,0,0,0,0");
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
            using (file) file.WriteLine(time.ElapsedMilliseconds + ",stop,0,0,0,0,0,0,0,0,0,0");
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
                dx = dy = 0;
                focus = active;
                held = markHeld = true;
                if (log != null) {
                    log.WriteLine(time.ElapsedMilliseconds + (focus ? ",resume" : ",pause") + ",0,0,0,0,0,0,0,0,0,0");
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
            log.WriteLine(String.Join(",", ms, f9 && !markHeld ? "mark" : "sample",
                Key(Keys.D) - Key(Keys.A), Key(Keys.W) - Key(Keys.S), dx, dy,
                Key(Keys.Space), Key(Keys.E), Key(Keys.R), Key(Keys.ShiftKey), Key(Keys.LButton), Key(Keys.RButton)));
            markHeld = f9;
            dx = dy = 0;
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
