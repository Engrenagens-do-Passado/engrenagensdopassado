#if CHECK_GAMECUBE
using helengine;
using Engrenagens;

void Check(bool condition, string name) {
    if (!condition) throw new Exception(name);
}
var pad = new InputGamepadState { Connected = true };
foreach (int value in new[] { 0, 63, 64, 127, 128, 255 }) {
    pad.LeftTrigger = (short)(value << 8);
    pad.RightTrigger = (short)((255 - value) << 8);
    int expected = (value >= 64 ? Siege.L2 : 0) | (255 - value >= 64 ? Siege.R2 : 0);
    Check(GameCubePad.Actions(pad) == expected, "Analog travel " + value);
}
pad.LeftTrigger = pad.RightTrigger = 0;
pad.SetButtonDown(InputGamepadButton.LeftShoulder, true);
pad.SetButtonDown(InputGamepadButton.RightShoulder, true);
pad.SetButtonDown(InputGamepadButton.Select, true);
pad.SetButtonDown(InputGamepadButton.DPadUp, true);
Check(GameCubePad.Actions(pad) == (Siege.L2 | Siege.R2 | Siege.L3 | Siege.L1), "Clicks, Z, D-pad");
pad.Buttons = 0;
pad.SetButtonDown(InputGamepadButton.South, true);
pad.SetButtonDown(InputGamepadButton.East, true);
pad.SetButtonDown(InputGamepadButton.West, true);
pad.SetButtonDown(InputGamepadButton.North, true);
pad.SetButtonDown(InputGamepadButton.Start, true);
Check(GameCubePad.Actions(pad) == (Siege.X | Siege.Circle | Siege.Square | Siege.Triangle | Siege.Start), "Face buttons");
var game = new Siege();
game.Tick(GameCubePad.Actions(pad));
Check(game.Mode == Siege.Battle, "Start");
game.Tick(0);
pad.Buttons = 0;
pad.SetButtonDown(InputGamepadButton.Select, true);
game.Tick(GameCubePad.Actions(pad), 0, GameCubePad.Axis(80 * 256, 80), 0, GameCubePad.Axis(70 * 256, 70));
Check(game.Sprint == 1 && game.Pz > -1350 && game.Pitch > 0, "Z, movement, C-stick");
Check(GameCubePad.Axis(-32768, 80) == -127 && GameCubePad.Axis(0, 70) == 0, "Stick limits");
string pixels = string.Concat(Enumerable.Range(0, 1024).Select(i => (char)(65 + i % 32)));
string header = "GCS1:" + pixels.Select((value, i) => (i + 1) * value).Sum().ToString("D9");
Check(GameCubeView.ValidTile(header + pixels), "Session");
Check(!GameCubeView.ValidTile("ENG:GC:TILE:1:" + new string('.', 1024)), "Standalone lock");
Check(!GameCubeView.ValidTile(header + pixels[..1023] + "A"), "Corruption");
Check(!GameCubeView.ValidTile(header + pixels[..1023]), "Truncation");
using var core = new Core(new CoreInitializationOptions {
    ContentStreamSource = new HostFileSystemContentStreamSource(AppContext.BaseDirectory)
});
core.Initialize(null, null, null, new PlatformInfo("gamecube", "test"));
var node = core.EntityFactory.Create("Painel");
node.InitComponents();
node.Enabled = false;
// RuntimeSceneLoadService installs this component before any authored text, shape or sound.
node.AddComponent(new SceneEntityRuntimeIdComponent { SceneEntityId = 27 });
var label = new TextComponent();
var bar = new RoundedRectComponent();
var cue = new AudioSourceComponent { PlayOnStart = false };
node.AddComponent(label);
node.AddComponent(bar);
node.AddComponent(cue);
Check(GameCubeView.Required<TextComponent>(node) == label, "Runtime ID precedes the title");
Check(GameCubeView.Required<RoundedRectComponent>(node) == bar, "Health and heat bars");
Check(GameCubeView.Required<AudioSourceComponent>(node) == cue, "Audio events");
// Exercise the same calls as the first updates on Dolphin, including the title and pause paths.
Entity Child(Entity parent, Component component = null) {
    var child = core.EntityFactory.CreateChild(parent, "Part");
    child.InitChildren();
    child.InitComponents();
    child.AddComponent(new SceneEntityRuntimeIdComponent { SceneEntityId = (uint)parent.Children.Count });
    if (component != null) child.AddComponent(component);
    return child;
}
node.InitChildren();
for (int i = 0; i < 48; i++) Child(node);
var rotor = Child(node);
for (int i = 0; i < 5; i++) Child(rotor);
Child(node);
var canvas = Child(node);
for (int i = 0; i < 12; i++) {
    Child(canvas, i switch {
        2 or 3 or 4 or 7 or 10 or 11 => new TextComponent(),
        5 => null,
        _ => new RoundedRectComponent()
    });
}
var ui = canvas.Children;
var title = GameCubeView.Required<TextComponent>(ui[2]);
var message = GameCubeView.Required<TextComponent>(ui[3]);
var hint = GameCubeView.Required<TextComponent>(ui[11]);
game = new Siege();
GameCubeView.Draw(node, game, true);
Check(title.Text == "ENGRENAGENS" && ui[2].Enabled && !ui[7].Enabled, "Title card");
game.Tick(Siege.Start);
game.Tick(Siege.R2);
GameCubeView.Draw(node, game, true);
Check(!ui[2].Enabled && ui[7].Enabled && ui[9].Enabled && hint.Text.Contains("Cobertura"), "Battle layout");
game.Phase = 93;
GameCubeView.Draw(node, game, true);
Check(rotor.Children[4].Enabled && hint.Text.Contains("girar"), "Wheel warning");
game.Tick(Siege.Start);
GameCubeView.Draw(node, game, true);
Check(title.Text == "PAUSA" && !ui[7].Enabled, "Pause card");
GameCubeView.Draw(node, game, false);
Check(message.Text.Contains("controle"), "Reconnect controller");
game.Mode = Siege.Lost;
GameCubeView.Draw(node, game, true);
Check(title.Text == "FIM DE JOGO", "Defeat");
game.Mode = Siege.Won;
GameCubeView.Draw(node, game, true);
Check(title.Text.Contains("ABERTO"), "Victory");
Console.WriteLine("OK GameCube input, movement, lock, tile integrity, runtime components and HUD states");
#endif
