#if CHECK_LODS
// Logic.csproj also includes *.cs. Keep this harness independent of that build.
using helengine;
using helengine.animation;
using helengine.animation.runtime;
using System.Text.Json;
using AssetSerializer = helengine.files.AssetSerializer;

// Input is a sequence of length-prefixed assets for a single model variant.
helengine.files.EditorAssetPayloadSerializerRegistry.Register(new HierarchyAnimationClipPayloadSerializer());
using var input = new BinaryReader(Console.OpenStandardInput());
var ids = new HashSet<string>();
var references = new HashSet<string>();
string[] paths = null;
int vertices = 0;
int modelCount = 0;
int clipCount = 0;
while (true) {
    int size = input.ReadInt32();
    if (size == 0) break;
    byte[] data = input.ReadBytes(size);
    var editor = AssetSerializer.DeserializeFromBytes(data);
    var encoded = AssetSerializer.SerializeToBytes(editor, NumericPrecisionPolicy.Default);
    if (!data.AsSpan().SequenceEqual(encoded))
        throw new InvalidDataException($"Editor round trip changed {editor.Id}");
    if (editor is HierarchyAnimationClipAsset clip) {
        // This extension has a dedicated packaged reader and no stored identity.
        using var played = HierarchyAnimationClipReader.Deserialize(
            new MemoryStream(AssetSerializer.SerializeToBytes(clip), false));
        var channels = played.Tracks.Select(track => track.TargetPath).ToArray();
        if (paths != null && !paths.SequenceEqual(channels))
            throw new InvalidDataException("Animation channels do not share a skeleton");
        paths = channels;
        clipCount++;
        if (played.Duration <= 0 || paths.Length == 0 || paths.Distinct().Count() != paths.Length)
            throw new InvalidDataException("Invalid hierarchy animation");
        Console.WriteLine($"Clip with {paths.Length} joint tracks, {played.Duration:F3} seconds");
        continue;
    }
    if (!ids.Add(editor.Id) || editor.RuntimeAssetId != RuntimeAssetIdGenerator.Generate(editor.Id))
        throw new InvalidDataException($"Invalid or duplicate identity {editor.Id}");
    var runtime = PackagedAssetBinarySerializer.Deserialize(new MemoryStream(encoded, false),
        NumericPrecisionPolicy.Default);
    if (runtime.GetType() != editor.GetType() || runtime.RuntimeAssetId != editor.RuntimeAssetId)
        throw new InvalidDataException($"Runtime identity mismatch for {editor.Id}");

    if (runtime is ModelAsset model) {
        vertices = model.Positions.Length;
        // The authoring host may itself run with a different numeric policy.
        var hostData = AssetSerializer.SerializeToBytes(model);
        using var hostModel = (ModelAsset)PackagedAssetBinarySerializer.Deserialize(
            new MemoryStream(hostData, false));
        var indices = ModelAssetIndexData.Resolve(model);
        var ranges = ModelSubmeshResolver.BuildRuntimeSubmeshes(model);
        if (ModelAssetIndexData.Resolve(hostModel).IndexCount != indices.IndexCount ||
            ranges.Sum(part => part.IndexCount) != indices.IndexCount ||
            model.Positions.Length != model.Normals.Length ||
            model.Positions.Length != model.TexCoords.Length)
            throw new InvalidDataException($"Invalid model streams for {editor.Id}");
        foreach (var range in ranges) {
            string slot = model.Id[..^".model".Length] + "/" + range.MaterialSlotName.ToLowerInvariant();
            references.Add(slot + ".material");
            references.Add(slot + ".texture");
        }
        // Exercise the actual engine writer and runtime reader for a second
        // storage precision without selecting a platform or generating a build.
        var policy = new NumericPrecisionPolicy(16, 32);
        byte[] cooked = AssetSerializer.SerializeToBytes(model, policy);
        using var compact = (ModelAsset)PackagedAssetBinarySerializer.Deserialize(
            new MemoryStream(cooked, false), policy);
        if (ModelAssetIndexData.Resolve(compact).IndexCount != indices.IndexCount ||
            ModelSubmeshResolver.BuildRuntimeSubmeshes(compact).Length != ranges.Length)
            throw new InvalidDataException($"Invalid reduced precision model {model.Id}");
        modelCount++;
        Console.WriteLine($"{model.Id}  {indices.IndexCount/3} triangles, {ranges.Length} submeshes");
    } else if (runtime is TextureAsset texture && texture.Colors.Length != texture.Width * texture.Height * 4) {
        throw new InvalidDataException($"Invalid RGBA texture size for {texture.Id}");
    } else if (runtime is TextAsset skin) {
        using var doc = JsonDocument.Parse(skin.Text);
        var root = doc.RootElement;
        references.Add(root.GetProperty("model").GetString());
        if (root.TryGetProperty("attachment", out var attachment)) {
            references.Add(attachment.GetProperty("model").GetString());
            if (paths == null || !paths.Contains(attachment.GetProperty("joint").GetString()))
                throw new InvalidDataException("Missing attachment joint");
        } else if (root.GetProperty("clips").EnumerateObject().Count() != clipCount ||
                   root.GetProperty("boneNames").GetArrayLength() != paths?.Length) {
            throw new InvalidDataException("Missing cinematic channels");
        }
        if (paths == null || !paths.SequenceEqual(root.GetProperty("paths").EnumerateArray().Select(x => x.GetString())) ||
            root.GetProperty("inverseBind").GetArrayLength() != paths.Length ||
            root.GetProperty("joints").GetArrayLength() != vertices ||
            root.GetProperty("weights").GetArrayLength() != vertices)
            throw new InvalidDataException("Inconsistent model, skin and clip");
    }
}
if (modelCount == 0 || !references.IsSubsetOf(ids))
    throw new InvalidDataException("Missing model, material or diffuse texture");
Console.WriteLine($"Helengine validated {ids.Count + clipCount} assets in memory.");
#endif
