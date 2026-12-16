using helengine;
using helengine.editor;

// The portable CLI omits audio. Register the editor's WAV importer with the same headless runner.
if (!EditorCliArgumentParser.TryParseBuildOptions(args[1..], out var options, out string error))
    throw new ArgumentException(error);
var importers = PortableImporterFactory.CreateDefault().ToList();
importers.Add(new AudioImporterRegistration("naudio-source", new NAudioSourceAudioImporter(), [".wav"]));
using var face = File.OpenRead(args[0]);
using var font = new PortableFontImporter().ImportFont(face, new FontAssetProcessorSettings {
    PixelSize = 17, Characters = FontCharacterSet.BasicLatin.Union(FontCharacterSet.PortugueseAccents)
});
var result = new EditorCliBuildRunner(importers, font).Run(options);
Console.WriteLine(result.Message);
return result.Succeeded ? 0 : 1;
