using System.Diagnostics;
using System.Security.Cryptography;
using Engrenagens;
using helengine.editor;

/// <summary>Builds a 4:3 overlay around the authored arena without changing the native node stream.</summary>
static class GameCubeScene {
    public const string ScenePath = "scenes/BastiaoGC.helen";
    const string Id = "b157a000000000000000000000000002";

    /// <summary>Store a locked controller and a fixed-size space for the local grayscale tile in the scene.</summary>
    public static SceneAssetReference Write(string assets, SceneAsset source) {
        var serializer = new AutomaticScriptComponentPersistenceDescriptor(new ScriptComponentReflectionSchemaBuilder());
        var original = source.RootEntities[0];
        var arena = new SceneEntityAsset {
            Id = original.Id, Name = original.Name, LayerMask = 1, LocalScale = float3.One, LocalOrientation = float4.Identity,
            Components = [serializer.SerializeComponent(new RaidComponent {
                SessionTile = "ENG:GC:TILE:1:" + new string('.', 1024)
            }, 0, null)]
        };
        uint next = 1000;
        SceneEntityAsset Node(string name, int x, int y, int layer, Component component, EntityComponentSaveState state = null) {
            return new SceneEntityAsset {
                Id = next++, Name = name, LayerMask = 1, LocalScale = float3.One, LocalOrientation = float4.Identity,
                LocalPosition = new float3(x, y, layer),
                Components = component == null ? [] : [serializer.SerializeComponent(component, 0, state)]
            };
        }
        var viewport = Node("Painel", 0, 0, 0, new ViewportComponent {
            BindingMode = ViewportComponent.ScreenBindingMode, ScalingMode = ViewportComponent.ReferenceCanvasScalingMode,
            ReferenceWidth = 640, ReferenceHeight = 480,
            FixedSize = new int2(640, 480)
        });
        var fontRef = EditorSceneAssetReferenceFactory.CreateEditorUiFont();
        var font = new FontAsset(new FontInfo("UI", 16, 8f), null, new Dictionary<char, FontChar>(), 16f, 64, 64);
        SceneEntityAsset Label(string name, string value, int x, int y, int width, float scale, byte4 color) {
            var save = new EntityComponentSaveState();
            save.SetAssetReference(nameof(TextComponent.Font), fontRef);
            return Node(name, x, y, 5, new TextComponent {
                Font = font, FontScale = scale, Text = value, Color = color, Size = new int2(width, 56),
                Alignment = TextAlignment.Center, ShadowOffset = new float2(1, 2), ShadowColor = new byte4(0, 0, 0, 230)
            }, save);
        }
        SceneEntityAsset Bar(string name, int x, int y, int width, int height, byte4 color, int depth) =>
            Node(name, x, y, depth, new RoundedRectComponent { Size = new int2(width, height), Radius = 0, FillColor = color });
        var white = new byte4(244, 241, 220, 255);
        var amber = new byte4(255, 170, 57, 255);
        var ice = new byte4(98, 238, 252, 255);
        var dark = new byte4(12, 19, 25, 235);
        viewport.Children = [
            Bar("Cartao", 62, 150, 516, 180, dark, 1),
            Bar("Filete", 62, 150, 516, 4, amber, 2),
            Label("Titulo", "ENGRENAGENS", 62, 174, 516, 1.65f, white),
            Label("Missao", "GEARS PC REQUIRED", 62, 231, 516, 1f, amber),
            Label("Comandos", "Use gamecube.ps1 -Play", 62, 271, 516, 1f, ice),
            Node("Placa", 80, 178, 3, null),
            Bar("Fundo", 30, 26, 580, 48, dark, 1),
            Label("Estado", "", 39, 32, 562, 1f, white),
            Bar("Vida", 40, 61, 235, 5, ice, 2),
            Bar("Calor", 365, 61, 235, 5, amber, 2),
            Label("Mira", "", 285, 228, 70, 1.25f, ice),
            Label("Dica", "", 28, 410, 584, 1f, amber)
        ];
        for (int i = 6; i < viewport.Children.Length; i++) viewport.Children[i].Enabled = false;
        var sun = Node("Sol", 0, 4, 0, new DirectionalLightComponent {
            Color = new float4(1f, .88f, .70f, 1f), Intensity = .85f, ShadowsEnabled = false
        });
        float4.CreateFromYawPitchRoll(-.65f, -.85f, 0f, out float4 direction);
        sun.LocalOrientation = direction;
        var ambient = Node("Ceu", 0, 0, 0, new AmbientLightComponent {
            Color = new float4(.69f, .85f, 1f, 1f), Intensity = .65f
        });
        var audio = Node("Efeitos", 0, 0, 0, null);
        var sounds = Sounds(assets);
        audio.Children = sounds.Select((sound, index) => {
            var save = new EntityComponentSaveState();
            save.SetAssetReference(nameof(AudioSourceComponent.Clip), sound);
            return Node("Efeito" + (index + 1), 0, 0, 0, new AudioSourceComponent {
                Clip = new AudioAsset(), BusId = "sfx", Gain = .65f, PlayOnStart = false
            }, save);
        }).ToArray();
        var rotor = Node("Transmissao", 0, 0, 0, null);
        var mesh = new GeneratedSceneComponentAuthoringService();
        var rails = new List<SceneEntityAsset>();
        for (int i = 0; i < 5; i++) {
            bool warning = i == 4;
            var part = Node(warning ? "Aviso" : "Braco" + i, 0, 0, 0, null);
            part.LocalPosition = new float3(0, warning ? 4.05f : .035f, 0);
            part.LocalScale = warning ? new float3(4.6f, .14f, 4.6f) : new float3(.55f, .08f, 11.7f);
            float4.CreateFromYawPitchRoll(i * MathF.PI / 4, 0, 0, out float4 angle);
            part.LocalOrientation = angle;
            part.Components = [new SceneComponentAssetRecord {
                ComponentTypeId = "helengine.MeshComponent",
                Payload = mesh.CreateMeshPayload(source.AssetReferences[0], source.AssetReferences[warning ? 4 : 2])
            }];
            rails.Add(part);
        }
        rotor.Children = rails.ToArray();
        arena.Children = [..original.Children, sun, ambient, rotor, audio, viewport];
        var variant = new SceneAsset {
            Id = ScenePath, AuthoringAssetId = Id, RootEntities = [arena], AssetReferences = [..source.AssetReferences, fontRef, ..sounds]
        };
        string file = Path.Combine(assets, ScenePath);
        using (var stream = File.Create(file)) helengine.files.AssetSerializer.Serialize(stream, variant);
        var hash = "sha256:" + Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(file))).ToLowerInvariant();
        return helengine.SceneAssetReferenceFactory.CreateFileSystemReference(Id, ScenePath, hash);
    }

    /// <summary>Resolve the same ten deterministic effects as the PS1 before Helengine cooks the audio.</summary>
    static SceneAssetReference[] Sounds(string assets) {
        string root = Directory.GetParent(assets).FullName;
        string folder = Path.Combine(assets, "audio", "bastiao");
        using var process = Process.Start(new ProcessStartInfo("python") {
            UseShellExecute = false, ArgumentList = { "-B", Path.Combine(root, "native", "gamecube.py"), "--sounds", folder }
        });
        process.WaitForExit();
        if (process.ExitCode != 0) throw new InvalidOperationException("Failed to generate Bastião sounds.");
        var metadata = new AssetIdentityMetadataService(root);
        var files = Enumerable.Range(1, 10).Select(i => Path.Combine(folder, $"{i}.wav")).ToArray();
        for (int i = 0; i < files.Length; i++) metadata.LoadOrCreate(files[i], (100 + i).ToString("x32"));
        using var resolver = new EditorAssetReferenceResolver(root);
        return files.Select(file => resolver.CreateFileReference(file, AssetEntryKind.Audio)).ToArray();
    }
}
