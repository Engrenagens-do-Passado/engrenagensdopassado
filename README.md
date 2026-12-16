# Engrenagens do Passado

Engrenagens do Passado is a **harnessed demake of the original Gears of War**, currently in development with Helengine.

The original PC build is our primary source of game assets and our reference for gameplay and timing. The [shared harness](tools/steps_harness.md) replays recorded PC inputs so we can compare character movement and camera angles across platforms.

Our goal is to bring the entire game to every platform Helengine currently supports. **PlayStation 1 (PS1)** is our primary target, followed by **Nintendo 64 (N64)**, **Dreamcast** and **GameCube**, in that order.

## Current builds

The campaign generator currently supports PS1 and N64. Both consoles render the prison opening in real time using the same scene timing, camera movement and character poses. The PS1 build continues into the first playable section.

Use [gerar-rom.ps1](gerar-rom.ps1) to build a disc image or cartridge from your own Windows installation of the game. PS1 requires the PC installation at build time. Open the exported CUE with its ISO alongside it. Development profiles and N64 still use the local launcher.

## Which version of Gears of War works?

| Release | Support |
| --- | --- |
| Original Gears of War for Windows, **1.0.3340.131** | Verified with the original executable, interface packages and studio videos |
| Other PC builds or modified files | Rejected if any required file differs from the verified build |
| Ultimate Edition, Reloaded and console releases | Incompatible with the required PC files |

### Check your installation

Open PowerShell in the project root with Python 3 available as `python`. Change the path to your installation and run the check before setting up a console toolchain.

```powershell
$game = 'D:\Games\Gears of War'
.\gerar-rom.ps1 -Gears $game -Verificar
```

The folder must contain `Binaries\WarGame-G4WLive.exe` and `Wargame`. You can also pass the full path to the executable. The check compares SHA-256 hashes for the executable, four interface packages and both studio videos, `EpicLogo.bik` and `MGSLogo.bik`.

`-Gears` applies to one command. If you omit it, the script reads `GEARS_HOME` and then tries `C:\Program Files (x86)\Microsoft Games\Gears of War`.

## Build the campaign

Use Windows, PowerShell, Git, Python 3.11 and Docker with Linux containers. Install the Python dependencies from the project root.

```powershell
python -m pip install -r requirements.txt
```

The build expects Helengine and the backend for your target under `C:\dev\helworks`. Pass `-Helworks 'D:\dev\helworks'` to the generator to use a different checkout root.

| Target | Required tools and checkouts |
| --- | --- |
| PlayStation | `helengine-ps1` with the SDK submodules and Docker image specified in its `toolchain.lock.json` |
| Nintendo 64 | MinGW-w64 g++ with C++20 support, .NET 9 SDK, `helengine` with the C# code generator, `helengine-n64` and its `helengine-n64-build` Docker image |

For PS1, set $work to your reserved Sweet Storage directory. Run the command for your target. You can build both images on the same machine. Once the tools are installed, building works without a review server.

```powershell
.\gerar-rom.ps1 -Gears $game -Plataforma PS1 -WorkRoot $work
.\gerar-rom.ps1 -Gears $game -Plataforma N64
```

`-Platform` is an alias for `-Plataforma`. Use `-BuildRoot` to choose a separate directory for intermediate build files.

| Target | Files under `output\` | Current campaign coverage |
| --- | --- | --- |
| PlayStation | ps1/Console-2MiB/Engrenagens.cue and .iso | Stock 2 MiB profile. Menu, opening and playable section. Use -Dev8 for the locked development image. |
| Nintendo 64 | `n64\Engrenagens-Campanha.z64` | 4 MiB profile. Studio videos, menu, prison opening, textured gameplay, dialogue, HUD and live controls. The campaign review follows the Combat route through the ceiling camera and back to player control. |

After building both targets, run `python -B tests/test_gerar_rom.py` to verify path handling, disc hashes, the PlayStation executable and the empty cartridge slots.

## Run a development session

The current launchers use a Linux emulator host with SSH access, the local campaign inputs and FFmpeg. Keep the game installed on the build machine. Set `GEARS_HOME` in the PowerShell session used for testing.

```powershell
$env:GEARS_HOME = $game
```

- **PlayStation** uses DuckStation. Follow the [campaign launch guide](CAMPANHA.md) to prepare the session directory and run `.\campanha.ps1 -WorkRoot $work -Play`.
- **Nintendo 64** uses Gopher64. Run `.\n64.ps1 -Opening -Test` to verify the cartridge you built. The test plays Epic Games and Microsoft Game Studios in order, navigates the shared menu, selects Hardcore and opens the prison. The frontend reads the PC textures, Chrom24 glyphs, six navigation cues and the full menu score. Menu pages reuse the memory reserved for the prison scene. On a connected controller, A or Start confirms and B returns. The D-pad and analog stick navigate. Controller input takes over from the automated menu test.

### Campaign video conversion

Both launchers automatically convert `EpicLogo.bik` and `MGSLogo.bik` from the verified PC installation. The shared [movie catalogue](native/campaign_video.py) selects the sources and mixes their six audio tracks. Helvideo writes one HVID v1 container per movie, including audio, timestamps, packet checksums and a seek index. Each backend selects its codecs.

| Target | Video | Audio | Epic / Microsoft frames |
| --- | --- | --- | --- |
| PlayStation | MDEC BS v2, 320 × 240 at 15 fps | SPU ADPCM, 22050 Hz mono | 90 / 132 |
| Nintendo 64 | MPEG-1 I pictures, 256 × 144 at 24 fps | Signed PCM16 big-endian, 22050 Hz mono | 143 / 212 |

To prepare the clips once for repeated tests, set `$work` to the session directory. Install FFmpeg and FFprobe on PATH. PlayStation encoding also uses psxavenc from the Helengine PS1 toolchain.

```powershell
.\harness.ps1 -Hvid -WorkRoot $work
.\harness.ps1 -Studios -WorkRoot $work
```

The first command works offline. It writes `EPIC.HVD` and `MGS.HVD` under `hvid\ps1` and `hvid\n64` and reports each source and output hash. Add `-Platform PS1` or `-Platform N64` to prepare one target. The second command builds the N64 cartridge and tests the two movies on the configured Gopher64 host without preparing the prison scene.

`campanha.ps1 -WorkRoot $work` also reads this cache. For a prebuilt cartridge use `n64.ps1 -Opening -Test -HvidRoot "$work\hvid\n64"`. Without a cache the N64 launcher converts in memory. The launchers check the originals, profile, duration and HVID integrity even on cache hits. The generated disc and cartridge stay locked and contain no converted movies.

### Configure the review host

Set `ENGRENAGENS_SSH` to your SSH alias or `user@host`. The browser test also accepts `ENGRENAGENS_REVIEW_URL`. For example, if your SSH config defines an alias named `review-box` and your viewer runs locally, use the following settings.

```powershell
$env:ENGRENAGENS_SSH = 'review-box'
$env:ENGRENAGENS_REVIEW_URL = 'http://localhost:8794/'
```

To reuse these settings, create `settings/review.local.json` with the keys `ssh` and `url`. Git ignores this file. Environment variables take precedence. The viewer binds to loopback by default. See the [viewer guide](comparador/README.md) for setup and network access.

## Check a campaign segment

The [shared harness](tools/steps_harness.md) checks camera data, mesh geometry, timing and recorded input before comparing a port with the reference run. Replay comparisons require the corresponding local recordings and input logs.

| PowerShell command | What it checks |
| --- | --- |
| `.\harness.ps1 -Opening` | Validates the shared scene and writes signatures to `output\harness\opening.json`. |
| `.\harness.ps1 -Studios` | Builds the N64 cartridge and checks the two studio videos, audio timing and frame counts. |
| `.\harness.ps1 -Opening -N64` | Runs the full opening in Gopher64 through tick 1,643 at 30 Hz. |
| `.\harness.ps1 -Campaign -N64 -WorkRoot $work -Video` | Builds and records the menu, opening and first 1,260 gameplay ticks. Requires the local PC input recording identified by `native/door.py`. Omit `-Video` to run the checks without recording. |
| `.\n64.ps1 -CheckPad` | Runs the campaign through the handoff and checks movement and release through Gopher64 on an isolated X server. Requires the built cartridge and libXtst on the emulator host. |
| `python -B tools/check_n64_opening.py output/n64/Engrenagens-Campanha.json` | After capture, checks the archived loading icon, frame count and soundtrack against the original game. |
| `.\harness.ps1 -Opening -N64 -Video` | Records the isolated emulator window and audio, archives the take and indexes the prison segment in the viewer. |
| `.\harness.ps1` | Checks the 840-tick input replay against the two PlayStation reference runs. |
| `.\harness.ps1 -FullReplay -WorkRoot $work` | Checks the 2,064 commands and the movement and camera state across DuckStation, Gopher64, Flycast and Dolphin. The PS1 run records the campaign. The other three use silent diagnostic builds with simplified materials. |
| `.\harness.ps1 -Frame 3482 -Lod 'heater=texture','door=lod2'` | Compares two levels of detail from the same camera position. |

On Nintendo 64, move with the analog stick and look with the C buttons. A runs, B interacts, L walks, Z aims and R fires. Use D-pad up for objectives and down to inspect. At the route prompt, Z selects Combat and R selects Training. Start toggles pause.

In the viewer, open **Campanha** and select a platform. Yellow ranges mark recorded console footage. The [N64 ceiling view](http://localhost:8794/?emulator=gopher64#features/steps@7327) follows the recorded D-pad press at frame 7177. The player regains camera control at frame 7423. The PC reference continues after frame 7504. The upper-left panel reports measured performance. The upper-right label shows the configured CPU percentage and available memory. Nintendo 64 uses shared video and system memory.

## Add another platform

Keep game rules in [CampaignOpening.cs](codebase/CampaignOpening.cs) and panel formatting in [CampaignPanel.cs](codebase/CampaignPanel.cs). The [campaign harness](native/campaign_harness.py) supplies the same scene and timing data to each backend. The N64 build also creates `output/n64/n64_frames.exe`. At launch this host tool uses the shared poses, camera and visibility rules to prepare indexed 3D meshes for each fixed-camera tick. The N64 streams one pose at a time, renders it with Helengine and follows the audio clock. The generated geometry stays in memory. [campaign-codegen.ps1](campaign-codegen.ps1) runs Helengine's C# converter for the N64 target.

To add a campaign target, connect its Helengine backend and launcher to `gerar-rom.ps1`. Reuse the installation check, keep game content in memory and test that the on-disk image stays locked.

[Development notes in Portuguese](DEVELOPMENT.pt-BR.md) cover the experimental profiles, controls, asset pipeline, audio measurements and earlier capture results. Game files, generated images, executable files and recordings stay outside Git.
