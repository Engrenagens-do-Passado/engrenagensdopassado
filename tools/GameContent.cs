// One in-memory import request. Only values obtained from ContentManager reach the target cook.
using System.Text;
using helengine;
using helengine.animation.runtime;
using Editor = helengine.files.AssetSerializer;

helengine.files.EditorAssetPayloadSerializerRegistry.Register(new helengine.animation.HierarchyAnimationClipPayloadSerializer());
try {
    Import();
} catch (Exception error) {
    Console.Error.WriteLine(error.Message);
    return 1;
}
return 0;

static void Import() {
    using var input = new BinaryReader(Console.OpenStandardInput());
    using var output = new BinaryWriter(new BufferedStream(Console.OpenStandardOutput(), 65536));
    var source = new GameSource();
    int count = input.ReadInt32();
    if (count is < 1 or > 4096) throw new InvalidDataException("Invalid asset count");
    for (int i = 0; i < count; i++) {
        string id = Encoding.UTF8.GetString(ReadBytes(4096));
        byte[] data = ReadBytes(128 << 20);
        var asset = Editor.DeserializeFromBytes(data);
        try {
            bool validId = asset is HierarchyAnimationClipAsset ? id.EndsWith(".hanimclip", StringComparison.Ordinal) :
                asset.Id == id && asset.RuntimeAssetId == RuntimeAssetIdGenerator.Generate(id);
            if (!validId) throw new InvalidDataException("Incorrect HELE identity for " + id);
            // Match the host's Real precision before using runtime content processors.
            data = Editor.SerializeToBytes(asset);
        } finally {
            (asset as IDisposable)?.Dispose();
        }
        source.Files.Add(id, data);
    }
    if (input.BaseStream.ReadByte() != -1) throw new InvalidDataException("Trailing asset data");

    using var content = new ContentManager(source);
    RuntimeContentManagerConfiguration.ConfigureSharedAssetContentManager(content, null);
    content.RegisterProcessor("hierarchy", new BinaryContentProcessor<HierarchyAnimationClipAsset>(
        HierarchyAnimationClipReader.Deserialize));
    foreach (var id in source.Files.Keys) {
        switch (Path.GetExtension(id)) {
            case ".model": {
                using var model = content.Load<ModelAsset>(id, RuntimeContentProcessorIds.ModelAsset);
                var indices = ModelAssetIndexData.Resolve(model);
                var parts = ModelSubmeshResolver.BuildRuntimeSubmeshes(model);
                int n = model.Positions.Length;
                if (n != model.TexCoords.Length || n != model.Normals.Length)
                    throw new InvalidDataException("Incomplete vertex streams in " + id);
                output.Write(n);
                foreach (var p in model.Positions) Vector(p);
                foreach (var normal in model.Normals) Vector(normal);
                foreach (var uv in model.TexCoords) { output.Write((float)uv.X); output.Write((float)uv.Y); }
                output.Write(indices.IndexCount);
                if (indices.Uses32BitIndices) {
                    foreach (uint index in indices.Indices32) output.Write(index);
                } else {
                    foreach (ushort index in indices.Indices16) output.Write((uint)index);
                }
                output.Write(parts.Length);
                foreach (var part in parts) {
                    string slot = id[..^6] + "/" + part.MaterialSlotName.ToLowerInvariant();
                    if (!source.Files.ContainsKey(slot+".texture") || !source.Files.ContainsKey(slot+".material"))
                        throw new InvalidDataException("Missing material or texture for " + slot);
                    Text(part.MaterialSlotName);
                    output.Write(part.IndexStart);
                    output.Write(part.IndexCount);
                }
                break;
            }
            case ".texture": {
                using var texture = content.Load<TextureAsset>(id, RuntimeContentProcessorIds.TextureAsset);
                if (texture.Colors.Length != texture.Width * texture.Height * 4)
                    throw new InvalidDataException("Expected RGBA8 in " + id);
                output.Write((int)texture.Height);
                output.Write((int)texture.Width);
                output.Write(texture.Colors);
                break;
            }
            case ".material": {
                using var material = content.Load<MaterialAsset>(id, RuntimeContentProcessorIds.MaterialAsset);
                output.Write((int)material.RenderState.BlendMode);
                output.Write((int)material.RenderState.CullMode);
                break;
            }
            case ".json": {
                var text = content.Load<TextAsset>(id, RuntimeContentProcessorIds.TextAsset);
                Text(text.Text);
                break;
            }
            case ".hanimclip": {
                using var clip = content.Load<HierarchyAnimationClipAsset>(id, "hierarchy");
                int frames = clip.Tracks[0].PositionValues.Length - 1;
                output.Write(clip.Tracks.Length);
                output.Write(frames);
                output.Write(clip.Duration);
                foreach (var track in clip.Tracks) {
                    if (track.PositionValues.Length != frames+1 || track.RotationValues.Length != frames+1 ||
                        track.ScaleValues.Length != 0 || !track.PositionTimes.SequenceEqual(track.RotationTimes))
                        throw new InvalidDataException("Expected dense rigid tracks in " + id);
                    Text(track.TargetPath);
                    for (int f = 0; f < frames; f++) {
                        if (Math.Abs(track.PositionTimes[f] - f*clip.Duration/frames) > 1e-7)
                            throw new InvalidDataException("Nonuniform keys in " + id);
                        Vector(track.PositionValues[f]);
                        var q = track.RotationValues[f];
                        output.Write((float)q.X); output.Write((float)q.Y);
                        output.Write((float)q.Z); output.Write((float)q.W);
                    }
                }
                break;
            }
            default: throw new InvalidDataException("Unsupported game content " + id);
        }
    }

    byte[] ReadBytes(int limit) {
        int length = input.ReadInt32();
        if (length <= 0 || length > limit) throw new InvalidDataException("Invalid content size");
        byte[] bytes = input.ReadBytes(length);
        if (bytes.Length != length) throw new EndOfStreamException();
        return bytes;
    }

    void Text(string value) {
        byte[] bytes = Encoding.UTF8.GetBytes(value);
        output.Write(bytes.Length);
        output.Write(bytes);
    }

    void Vector(float3 p) {
        output.Write((float)p.X); output.Write((float)p.Y); output.Write((float)p.Z);
    }

}

sealed class GameSource : IContentStreamSource {
    public readonly Dictionary<string, byte[]> Files = new(StringComparer.Ordinal);
    public Stream OpenRead(string assetPath) => new MemoryStream(Files[assetPath], false);
}
