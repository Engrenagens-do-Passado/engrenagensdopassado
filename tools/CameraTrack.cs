// In-memory bridge from the level reader to the Helengine authoring sampler.
using helengine;

using var input = new BinaryReader(Console.OpenStandardInput());
using var output = new BinaryWriter(Console.OpenStandardOutput());
int rate = input.ReadInt32(), frames = input.ReadInt32(), count = input.ReadInt32();
if (rate <= 0 || frames is < 1 or > 65536 || count is < 1 or > 1024)
    throw new InvalidDataException("Invalid camera timeline");
const int channels = 7;
var track = new float[frames * channels];
var cue = new float[channels * 3];
for (int eventIndex = 0; eventIndex < count; eventIndex++) {
    int start = input.ReadInt32();
    float seconds = input.ReadSingle();
    for (int i = 0; i < cue.Length; i++)
        cue[i] = input.ReadSingle();
    int ticks = CameraShakeTimeline.Accumulate(track, rate, start, seconds,
        cue.AsSpan(0, channels), cue.AsSpan(channels, channels), cue.AsSpan(2 * channels));
    output.Write(ticks);
}
if (input.BaseStream.ReadByte() != -1)
    throw new InvalidDataException("Unexpected camera data");
foreach (float value in track)
    output.Write(value);
