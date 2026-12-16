using helengine.gamecube.builder;

// Stage only placeholders, never the local session. Use a fresh layout on every build.
var work = args[0];
var output = Path.Combine(work, "game.gcm");
var options = new GameCubeDiscSystemAreaOptions(Path.Combine(work, "build/packaged-disc/apploader.img"),
    "GEPE01", "Engrenagens do Passado");
var layout = new GameCubeDiscLayoutWriter().Write(Path.Combine(work, "locked"),
    Path.Combine(work, "build/helengine_gc.dol"), Path.Combine(work, Guid.NewGuid().ToString("N")), options);
new GameCubeRawImagePackager().Package(layout, output, CancellationToken.None);
