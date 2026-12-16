using System.Security.Cryptography;
using System.Text.Json;
using helengine.editor;
using helengine.files;
using helengine.projectfile;
using Engrenagens;

string root = args[0];
var version = "1.0.0+" + args[1];
string assets = Path.Combine(root,"assets");
// The editor discovers modules below assets/. Materialize a local copy
// from the same sources used by the native build and the simulation tests.
Directory.CreateDirectory(Path.Combine(assets,"codebase"));
foreach (string name in new[] { "Siege.cs", "RaidComponent.cs", "GameCubeView.cs", "GameCubePad.cs", "CampaignOpening.cs", "CampaignPanel.cs", "code.module.json" }) {
    string source = Path.Combine(root,"codebase",name);
    string dest = Path.Combine(assets,"codebase",name);
    if (!File.Exists(dest) || !File.ReadAllBytes(source).SequenceEqual(File.ReadAllBytes(dest)))
        File.Copy(source,dest,true);
}
Directory.CreateDirectory(Path.Combine(root,"cache"));
Directory.CreateDirectory(Path.Combine(root,"settings"));
Directory.CreateDirectory(Path.Combine(assets,"scenes"));
Directory.CreateDirectory(Path.Combine(assets,"materials"));
var now = DateTime.UtcNow;
const string path = "scenes/Bastiao.helen";
const string id = "b157a000000000000000000000000001";
string projectFile = Path.Combine(root,"project.heproj");
var project = File.Exists(projectFile) ? (await new ProjectFileReader().ReadAsync(projectFile)).Document :
    new ProjectFileDocument { Name="Engrenagens do Passado", Version="1.0.0", Created=now, LastOpened=now };
foreach (var target in new[] { "ps1", "dc", "gamecube", "n64" })
    if (!project.SupportedPlatforms.Contains(target)) project.SupportedPlatforms.Add(target);
project.RequiredEngineVersion=version;
project.SceneRouting ??= new ProjectSceneRoutingDocument { Platforms = new() };
foreach (var target in project.SupportedPlatforms)
    project.SceneRouting.Platforms[target] = new() { BootSceneId = SceneIdUtility.FromPath(target=="gamecube" ? GameCubeScene.ScenePath : path) };
await new ProjectFileWriter().WriteAsync(projectFile,project);
if (!File.Exists(Path.Combine(root,"settings/project.json")))
    File.WriteAllText(Path.Combine(root,"settings/project.json"),"{\"activePlatform\":\"ps1\"}");

var serializer = new AutomaticScriptComponentPersistenceDescriptor(new ScriptComponentReflectionSchemaBuilder());
var mesh = new GeneratedSceneComponentAuthoringService();
var cube = EngineSceneAssetReferenceFactory.CreateCubeModel();
var refs = new List<SceneAssetReference>{cube};
var children = new List<SceneEntityAsset>();
uint next=1;
SceneEntityAsset Node(string name) => new() { Id=next++, Name=name, LayerMask=1, LocalScale=float3.One, LocalOrientation=float4.Identity };
var arena=Node("Bastiao");
arena.Components=[serializer.SerializeComponent(new RaidComponent(),0,null)];
var eye=Node("Ombro");
eye.Components=[serializer.SerializeComponent(new CameraComponent {
    FieldOfView=1.04f,LayerMask=1,Viewport=new float4(0,0,1,1), NearPlaneDistance=.10f, FarPlaneDistance=90f,
    ClearSettings=new CameraClearSettings(true,new float4(.49f,.51f,.48f,1),true,1,false,0)
},0,null)];
children.Add(eye);
string[] colors=["#494542","#A9957D","#343E47","#FF7738","#1C2129","#718998","#53EBFA","#9C392C"];
List<int> palette=new();
var paths=new List<string>();
for(int i=0;i<colors.Length;i++){
    string mat="materials/M"+i+EditorFileTemplateRegistry.MaterialExtension;
    var settings=new MaterialAssetImportSettings();
    settings.Importer.ImporterId="helengine.material";
    settings.Importer.SourceChecksum="";
    settings.Importer.ProcessedAssetId=mat;
    var profile=new MaterialAssetProcessorSettings{SchemaId="ps1-opaque-v1"};
    profile.FieldValues["base-color"]=colors[i]+"FF";
    profile.FieldValues["lighting-mode"]="unlit";
    profile.FieldValues["transparency"]="opaque";
    settings.Processor.Platforms["ps1"]=profile;
    var dc=new MaterialAssetProcessorSettings{SchemaId="dc-standard-v1"};
    dc.FieldValues["base-color"]=colors[i]+"FF";
    dc.FieldValues["lighting-mode"]="unlit";
    dc.FieldValues["transparency"]="opaque";
    settings.Processor.Platforms["dc"]=dc;
    var n64=new MaterialAssetProcessorSettings{SchemaId="n64-standard-v1"};
    n64.FieldValues["base-color"]=colors[i]+"FF";
    n64.FieldValues["lighting-mode"]="unlit";
    n64.FieldValues["transparency"]="opaque";
    settings.Processor.Platforms["n64"]=n64;
    var gc=new MaterialAssetProcessorSettings{SchemaId="gamecube-standard-textured"};
    gc.FieldValues["base-color"]=colors[i]+"FF";
    gc.FieldValues["vertex-color-mode"]="ignore";
    gc.FieldValues["lighting-mode"]=i is 3 or 6 ? "unlit" : "lit";
    settings.Processor.Platforms["gamecube"]=gc;
    paths.Add(Path.Combine(assets,mat));
    new MaterialAssetSettingsService(root).Save(paths[i],settings,(i+10).ToString("x32"),Array.Empty<string>());
}
using(var resolver=new EditorAssetReferenceResolver(root)){
    foreach(var file in paths) refs.Add(resolver.CreateFileReference(file,AssetEntryKind.Material));
}
void Box(string name,int mat,float x,float y,float z,float w,float h,float d) {
    var part=Node(name);
    part.LocalPosition=new float3(x,y,-z);
    part.LocalScale=new float3(w,h,d);
    part.Components=[new SceneComponentAssetRecord { ComponentIndex=0,ComponentTypeId="helengine.MeshComponent",Payload=mesh.CreateMeshPayload(cube,refs[1+mat]) }];
    children.Add(part); palette.Add(mat);
}
// Children 1..13 form a segmented infantry rig in local metres.
Box("Colete",2,0,0,0,.72f,.74f,.46f);
Box("Capacete",5,0,0,0,.42f,.4f,.45f);
Box("Gola",4,0,0,0,.57f,.16f,.52f);
Box("Mochila",4,0,0,0,.52f,.56f,.22f);
Box("Insignia",6,0,0,0,.34f,.07f,.04f);
for(int i=0;i<2;i++){
    Box("Ombreira"+i,5,0,0,0,.35f,.4f,.54f);
    Box("Perna"+i,4,0,0,0,.3f,.75f,.37f);
    Box("Bota"+i,2,0,0,0,.34f,.31f,.49f);
}
Box("Indutor",4,0,0,0,.23f,.26f,1.03f);
Box("Arco",6,0,0,0,.29f,.28f,.33f);
var level=new Siege();level.Begin();
for(int i=0;i<Siege.Count;i++){
    float h=i==9?3.9f:(i==15?4.2f:1.36f);
    Box("Blindagem"+i,i==9?4:(i<8?2:1),level.Bx[i]*.01f,h*.5f,level.Bz[i]*.01f,level.W[i]*.02f,h,level.D[i]*.02f);
}
for(int i=0;i<4;i++){
    Box("Carcaca"+i,7,0,0,0,i%2==0?.82f:.58f,i%2==0?.82f:1.25f,.64f);
    Box("Sensor"+i,3,0,0,0,.64f,.21f,.68f);
    Box("Base"+i,4,0,0,0,.54f,.52f,.54f);
    Box("Onda"+i,3,0,0,0,.44f,.26f,.32f);
}
for(int i=0;i<2;i++)Box("Chave"+i,6,i==0?-13.1f:13.1f,1,0,.37f,2,.37f);
Box("Sombra",4,0,.015f,0,.94f,.02f,.77f);
for(int i=0;i<8;i++) Box("Faixa"+i,3,0,1.38f,0,1.9f,.07f,.38f);
for(int i=0;i<2;i++)Box("Trilho"+i,3,0,0,0,3.86f,.12f,.85f);
Box("Piso",0,0,-.11f,0,32,.2f,32);
Box("Norte",2,0,2.5f,16.4f,33,5,.8f);
Box("Sul",2,0,2,-16.4f,33,4,.8f);
foreach(int side in new[]{-1,1}){
    Box("Muralha"+side,2,side*16.4f,2,0,.8f,4,32);
    Box("Torre"+side,4,side*2.28f,3,15.7f,1.2f,6,1.4f);
    Box("Janela"+side,3,side*2.28f,4.7f,14.96f,.27f,1.3f,.1f);
    Box("Guia"+side,1,side*3.6f,.008f,0,.11f,.015f,31);
    Box("Chamine"+side,0,side*11,5,17,1.9f,10,2);
    Box("Doca"+side,4,side*15.8f,2.8f,0,.7f,5.6f,4);
}
Box("Viga",1,0,4.5f,15.5f,5.6f,.68f,1.2f);
Box("Coroa",1,0,3.9f,0,5.4f,.3f,5.4f);
Box("Nucleo",3,0,4.4f,0,2.5f,.8f,2.5f);
arena.Children=children.ToArray();
var scene=new SceneAsset { Id=path,AuthoringAssetId=id,RootEntities=[arena],AssetReferences=refs.ToArray() };
string scenePath=Path.Combine(assets,path);
using(var output=File.Create(scenePath)) helengine.files.AssetSerializer.Serialize(output,scene);
var hash="sha256:"+Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(scenePath))).ToLowerInvariant();
Console.WriteLine("Bastiao "+hash);
if(args.Length>2){
    // Shared native node stream. Each authored mesh retains its transform and material slot.
    using var writer=new BinaryWriter(File.Create(Path.Combine(args[2],"stage.bin")));
    writer.Write(palette.Count);
    for(int index=0;index<palette.Count;index++){
        var node=scene.RootEntities[0].Children[index+1];
        foreach(float v in new float[]{(float)node.LocalPosition.X,(float)node.LocalPosition.Y,-(float)node.LocalPosition.Z,(float)node.LocalScale.X,(float)node.LocalScale.Y,(float)node.LocalScale.Z}) writer.Write((short)Math.Round(v*100));
        writer.Write(Convert.ToUInt32(colors[palette[index]].Substring(1),16));
    }
}
// An isolated native build only needs the shared node stream.
if (args.Length > 3 && args[3] == "--stage-only") return;
var reference=helengine.SceneAssetReferenceFactory.CreateFileSystemReference(id,path,hash);
var gcReference=GameCubeScene.Write(assets,scene);
var config=new EditorProjectBuildConfigDocument { Platforms=[..project.SupportedPlatforms.Select(target=>{
    var boot=target=="gamecube" ? gcReference : reference;
    return new EditorProjectPlatformBuildConfigDocument{
        PlatformId=target,SelectedSceneReferences=[boot],SceneOrders=[new EditorBuildSceneOrderDocument{SceneReference=boot,OrderNumber=1}]
    };
})]};
File.WriteAllText(Path.Combine(root,"settings/build_config.json"),JsonSerializer.Serialize(config,new JsonSerializerOptions{PropertyNamingPolicy=JsonNamingPolicy.CamelCase,WriteIndented=true}));
