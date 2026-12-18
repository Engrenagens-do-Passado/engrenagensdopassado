<a id="comparador-de-engrenagens"></a>

# Engrenagens comparator

Links use the local server on port 8794. To serve at another address, set `ENGRENAGENS_BIND` on Linux for the server and importer. See the [private configuration](../README.md#configure-the-review-host) for PC tests.

The [Footage](http://localhost:8794/#footage) tab opens the server's recording archive. Filter by demo, choose a take and use **Baixar MP4** (download MP4) to edit outside the comparator. Each take's address can be shared on the local network. The **Comparar** (compare) tab preserves the reference position when you return. The list refreshes every two seconds while visible.

The server reads MP4s archived by `tools/footage.py` in the Linux project's `footage` directory. Paths listed in `diagnostics.txt` appear under **Testes de diagnóstico** (diagnostic tests). Thumbnails in `thumbs/` are generated from the videos themselves. The server does not expose Google Drive contents.

The [comparator](http://localhost:8794/) opens directly at the Gears of War title screen, at frame 931 (00:31.065). The cut skips boot and studio idents while keeping the complete longplay on disk. Times and frame numbers remain relative to the original file.

Open [Menu principal](http://localhost:8794/#menu) (main menu), [Campanha](http://localhost:8794/#campaign) (campaign), [Primeira cutscene](http://localhost:8794/#intro) (first cutscene) or [Movimento e cobertura](http://localhost:8794/#cover) (movement and cover) on the local network. Links use the target identifier. The chain icon beside the count filters targets with a linked capture.

<a id="revisão"></a>

## Review

In **Footage**, the **Wretch** filter groups previews of the five prison-opening animations [with panel](http://localhost:8794/#footage/wretch/20261216-140635Z-wretch-9f126b5fee30.mp4) and [without panel](http://localhost:8794/#footage/wretch/20261216-140636Z-wretch-clean-a40f17f5359b.mp4). The video shows the isolated model. The grate animations begin at 3.53 s for `Prison_A` and at 11.23 s for `Prison_B`.

In **Campanha** (campaign), select [OBS · Segunda sala](http://localhost:8794/#features/passage) (OBS · second room) to compare the traversal from 1:38 to 2:08 of the [complete PC recording](http://localhost:8794/#footage/obs/20261216-132557Z-obs-pc-d9f4c21852ab.mp4) with the two DuckStation profiles. The segment starts at zero on the timeline. The [approach](http://localhost:8794/#features/passage@6360) and [inside the room](http://localhost:8794/#features/passage@6660) links use the original reference's frame number at 60 fps. While the route is being chosen on PC, PS1 keeps Marcus and Dom in the room. The sequence uses `data/passage.json`. The route [without characters or panel](http://localhost:8794/#footage/walk/20261216-134438Z-walk-passage-clean-7c9095af0f98.mp4) is in **Footage**.

The [initial prison room](http://localhost:8794/#footage/walk/20261216-125221Z-walk-prison-clean-15ee4365b674.mp4) has a camera route without a character in **Footage → Locomoção** (locomotion). The [version with panel](http://localhost:8794/#footage/walk/20261216-125219Z-walk-prison-38935283f82c.mp4) shows the same room and route. Dom's wait at the door has its own take [with panel](http://localhost:8794/#footage/walk/20261216-131724Z-walk-dom-46ab2ffc14bb.mp4) and [without panel](http://localhost:8794/#footage/walk/20261216-131726Z-walk-dom-clean-281feef13d86.mp4). In **Campanha**, replays include Marcus and Dom. To display the third column, the comparator checks the scene identifier and command sequence.

[Campanha](http://localhost:8794/#features/steps) begins with [Epic Games](http://localhost:8794/#features/steps@epic) and continues to [Microsoft Game Studios](http://localhost:8794/#features/steps@microsoft). The first 20 seconds come from OBS `fd6bc7fb1dd6`, starting at frame 612. The second ident begins at frame 965. During this interval, PS1 uses the selected profile's latest studio-ident recording with the FPS panel validated from frame zero. The `panelFrames` field counts verified frames in each capture. At the [menu](http://localhost:8794/#features/steps@463), playback automatically switches to OBS `f4b3c5228738` and the selected continuous take. The comparison covers all commands up to the frame 9113 boundary. Complete files, including the synchronization marker after the replay, remain available in Footage. Frame links retain campaign numbering, including the [scene trigger](http://localhost:8794/#features/steps@1567) and [fade](http://localhost:8794/#features/steps@1571).

On PS1, **Última · 100% · 8 MiB** (latest · 100% · 8 MiB) follows only synchronized captures from that profile. A new recording at 800% or with **Diagnóstico de câmera** (camera diagnostic) remains available in the selector while preserving the preference for the normal replay at 100%. Other consoles follow the latest available synchronized recording. Choose a date to pin a version in the address. **Abrir em Footage** (open in Footage) opens the recording in use at that instant. The **Testes e brutos** (tests and raw recordings) section lets you watch attempts without PC synchronization. The keyboard on the left shows events recorded from the menu onward. The DualShock follows input conversion in synchronized takes.

In the [Nintendo 64 campaign](http://localhost:8794/?emulator=gopher64#features/steps), the first track shows the studio idents. The second follows the title, menu, opening and **Combate** (combat) until the camera returns. [D-pad down](http://localhost:8794/?emulator=gopher64#features/steps@7177) corresponds to Q on PC. Check [the ceiling](http://localhost:8794/?emulator=gopher64#features/steps@7327) and [the return of control](http://localhost:8794/?emulator=gopher64#features/steps@7423). After the last available frame, **Prévia do PC** (PC preview) shows commands converted from the reference. Older recordings retain their own coverage.

At [frame 5119](http://localhost:8794/?emulator=gopher64#features/steps@5119), the analog stick indicates forward and left, and the right C button indicates camera input. At [frame 5217](http://localhost:8794/?emulator=gopher64#features/steps@5217), Z also lights up. The preview uses A for Space, B to interact, L to walk, Z to aim and R to fire. At the route choice, Z and R correspond to the left and right sides. The D-pad indicates objective (↑) and look (↓).

The [hall event](http://localhost:8794/#features/steps@7177) uses the camera directed by Q or R3. The [earlier 840-tick cut](http://localhost:8794/#features/steps-cut@4728) preserves the 800% and 100% DuckStation profiles, both with 8 MiB.

The PS1, Nintendo 64, Dreamcast and GameCube tabs preserve the reference frame. Yellow bands show the synchronized segments available for each console. Standalone Bastião recordings in Flycast and Dolphin play independently while OBS remains paused. Verify each recording with the [harness](../tools/steps_harness.md).

The upper-right label identifies the configured CPU and memory of each review build. The comparison clock remains at 60 Hz and the command track at 30 Hz.

**Ver OBS inteiro** (view full OBS) preserves the position when switching from the 82.77 s cut to the [5 min 44 s recording](http://localhost:8794/#features/steps-full@0). The yellow bands lead to the three intervals that already have PS1 footage. Before the opening, during the pause and loading, and after entering the hall, PC continues alone. If sound is enabled, PC audio plays during those intervals. The OBS clock controls the videos, keyboard, both controllers and counters. To return, use **Ver só os trechos sincronizados** (view only synchronized segments).

[First steps in the cut](http://localhost:8794/#features/steps-cut@3286) and [in full OBS](http://localhost:8794/#features/steps-full@6562) point to the same PS1 frame. Links use the reference frame number at 60 Hz, starting from zero. The `STEPS_RANGES` table in `native/obs.py` stores each inclusive-start and exclusive-end pair. When extending the scene, update these intervals and the simulation duration together.

To check the published comparator, run `node comparador/test_steps.js` with Chrome and the `playwright-core` module available. The test reads the network library without modifying its data. It checks both sides of every cut, controller positions, audio switching, playback speeds and campaign take selection.

Use [Dom](http://localhost:8794/#features/steps-cut@3690) to see the camera switch shoulders. At the [route choice](http://localhost:8794/#features/steps-cut@4290), the left click on PC corresponds to LT on Xbox and L2 on PS1. The right option corresponds to RT and R2. [Combate](http://localhost:8794/#features/steps-cut@4370) (combat) shows the command recorded in the reference.

[Movimentação e câmera](http://localhost:8794/#features/obs) (movement and camera) preserves the previous replay's 120.05 s. Use [Controle](http://localhost:8794/#features/obs@4470) (control) or [Avanço](http://localhost:8794/#features/obs@4572) (advance) to reach the first commands. Indicators show the PC keyboard and mouse and the corresponding DualShock axes.

At [Mira L2](http://localhost:8794/#features/obs@6096) (L2 aim), the right mouse button and both DualShock L2 triggers light up together. The marker indicates the beginning of the first extended aiming segment. Camera and pose transitions take 200 ms. At [Disparo R2](http://localhost:8794/#features/obs@6412) (R2 fire), the left button lights up together with R2.

The **Com painel** (with panel) or **Sem painel** (without panel) selector changes both captures. **Sobrepor** (overlay) compares PC with the main PS1 profile. Return to **Lado a lado** (side by side) to see all three columns. Cuts are aligned using the simulation's start and end markers. The file's 60 frames per second include repeated frames.

Use the values beneath each capture to compare engine performance. FPS, RAM, Update and Draw come from the game log. Each `data/metrics-<hash>.json` file corresponds to the first 12 digits of the video's SHA-256. Times in milliseconds are per-frame averages over windows of about half a second. Draw measures CPU work in rendering, without isolating GPU time.

The PC profile is available when the Linux archive contains the OBS reference and `data/obs.json` contains the sequence generated by `native/obs.py`. The API publishes the converted timeline and each capture's metrics. The CSV remains on PC. The HVID preview is another recording in **Footage → Sessão OBS** (OBS session), separate from the 3D replay.

The left selector also contains [the walkway at 29:34](http://localhost:8794/#features/passarela) and [the gate at 1:25:04](http://localhost:8794/#features/portao). These longplay segments last 20.7 seconds. On the right, switch between the version with FPS and RAM and the clean capture of the same route.

The Xbox 360 controller shows axes estimated from the longplay. The DualShock reproduces the same values. In `motion.json`, each `pad` row contains the time at 30 Hz and the X and Y axes of the left and right analog sticks. The demo holds each command until the next one. Axes range from −127 to 127, with right and up positive. No buttons are inferred. The PS1 simulation uses a test track.

After changing commands, run `.\capture.ps1 -Match` and publish the same `motion.json` alongside the comparator. The tab selects the latest recording for each route and variant in the Linux archive. Choices preserve cuts, notes and the **Comparar** position.

The reference is LongplayArchive's 2006 longplay, ID bdvhRpvruEI. It lasts 4 h 36 min 27 s at 30000/1001 fps. The initial 41 targets combine manual cuts of the opening and the beginning of Act 1 with the other embedded chapters. The menu opens paused after the flash. The restart button returns to the exact start of the target. The first cutscene includes the transition from loading to the dark image.

1. Select the target. Use Space to play and pause, comma and period to step through reference frames, and horizontal arrow keys to skip one second.
2. Use the pencil to adjust boundaries in seconds. Neighbors share the same cut point. To create a new target, pause on the desired frame and choose **Dividir alvo** (split target). The new part inherits the previous one's thumbnail and starts without a capture. The minimum segment is 0.1 s.
3. Choose the capture using the folder in the PS1 header. An MP4 from the device opens as a temporary preview. To share it, copy the H.264 MP4 with a unique name to the Linux media folder and link it using the server selector.
4. The PS1 instant is the elapsed time within the target plus the offset in seconds. A positive offset advances video B. Before and after its duration, the frame stays still and a warning appears. Audio comes from the reference. In **Sobrepor**, control PS1 opacity. The player preserves video aspect ratios.
5. The comparator checks Linux every two seconds while the tab is visible and when you return to it. The MP4 list, targets, notes, offsets and videos update automatically. The reference retains its position, speed and playback state. A local preview stays open until you change targets or choose another file. If someone edits the target while you are editing it, the server rejects the outdated save and keeps the draft in the window.

The `.\capture.ps1 -Video` command publishes the validated movement recording in [Movimento e cobertura](http://localhost:8794/#cover) (movement and cover). The importer retains the offset and previous recording. Automatic publishing recognizes `dev8.mp4` and `dev8-<hash>.mp4`. A link with another name is preserved. The technical capture uses CPU at 400% and 8 MiB. The 60 fps in the caption indicates the file rate. The upper-left panel reports the rate measured by the game and estimated RAM in KiB.

In **Footage**, the **Locomoção** (locomotion) filter groups the automatic route from `.\capture.ps1 -Walk`, its version without a panel and sessions from `.\capture.ps1 -Play`. The interactive option opens a window on Linux. Close the window to finish recording.

<a id="quadros-de-revisão"></a>

## Review frames

Use the buttons below the player or the `[` and `]` keys to jump between points within the target. Copy the address with the video paused to share that frame. The number after @ counts reference frames from zero. If someone splits the target, the link continues locating the frame in the segment containing it.

- [Stable menu](http://localhost:8794/#menu@1031)
- [Initial shot](http://localhost:8794/#intro@1647)
- [Dialogue](http://localhost:8794/#intro@3090)
- [Return to gameplay](http://localhost:8794/#control@3284)

<a id="animações-entre-o-título-e-o-carregamento"></a>

## Animations between title and loading

The numbers below are longplay frames at 30000/1001 fps. Durations are visual estimates. PS1 uses the menu's 30 Hz clock to animate textures from the PC packages. The longplay image serves to compare movement. The executable draws the interface and responds to the controller.

| Segment | Observed movement | PS1 adaptation |
|---|---|---|
| [Title → menu](http://localhost:8794/#menu@1014) | The list enters at frame 1011. The skull changes scale and the background alternates between light, black and red until approximately 1029. | Animated crop of `T_UI_GameOver_Omen` over 18 steps. Color composition is approximate. |
| [Menu → campaign](http://localhost:8794/#campaign@1093) | The horizontal glow appears at 1093. A diagonal beam reaches the upper-left heading and the title changes at 1099. | `UI_Transition_Glow01` and eight streak textures, with a screen change on the sixth step. |
| [Campaign → new game](http://localhost:8794/#newgame@1157) | Repeats the glow at 1151 and changes the heading at 1157. | The same 14-step sequence. |
| [New game → difficulty](http://localhost:8794/#difficulty@1207) | The flash begins at 1201 and the panel appears at 1207. | The skull starts on the previous screen. The panel appears after 0.2 s. |
| [Casual](http://localhost:8794/#difficulty@1230), [Hardcore](http://localhost:8794/#difficulty@1260) and [Insane](http://localhost:8794/#difficulty@1276) | The highlight changes rows and the previous image blends into the next. | Additive blending of the `UI_Difficulty_Normal`, `Hard` and `Insane` images for 0.2 s. |
| [Loading](http://localhost:8794/#loading@1300) | From frame 1294 to 1569, the logo remains still and the cog rotates clockwise. | Ring drawn for PS1 over the animated background, with a 276-step wait. Start or X skips the wait. |

The original background has smoke, points of light and flashes independent of navigation. On PS1, the background uses moving lights and particles. The capture does not show navigation in **Opções** (options), and the original animation curves have not been recovered.

<a id="entrada-de-capturas-da-harness"></a>

## Harness capture import

On Linux, from the comparator folder, run the command after a game recording in H.264 MP4 has finished. An example for the existing technical test follows.

```sh
python3 -B app/import_capture.py cover ../dev8/dev8.mp4
```

The first argument is the target identifier after #, without the frame suffix. The second points to the completed video. The tool verifies the video, copies it to media and links it through the local API. The open page detects the change automatically. Repeating the same recording preserves the offset. To replace an existing link with another file, add `--replace`. This resets the offset and preserves the previous video. The importer does not start emulators or monitor other folders. To repeat automatic publishing of the technical scene after a network failure, add `--auto-cover` to the command above.

<a id="marcas-nas-abas"></a>

## Tab branding

SVGs are stored in `media/logos/` in the installed comparator, outside Git. Reference files are [PlayStation, Sony and Manabu Sakamoto](https://commons.wikimedia.org/wiki/File:Playstation_logo_colour.svg), [Nintendo 64](https://worldvectorlogo.com/logo/nintendo-64-2), [Dreamcast, Sega and Kenji Eno](https://commons.wikimedia.org/wiki/File:Dreamcast_swirl.svg) under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) and [GameCube, Yoshii Lizcano](https://commons.wikimedia.org/wiki/File:Nintendo_GameCube_symbol_logo.svg).

## Linux

Run from the comparator's installation directory in the Linux review account. Replace the placeholder with that directory.

```sh
cd /path/to/comparador
sh app/start.sh
systemctl --user status engrenagens-review.service
```

The script starts or restarts only the comparator. The service is transient and must be started again after rebooting the machine or stopping the user's service manager. To stop it, use `systemctl --user stop engrenagens-review.service`. The service listens on loopback by default and requires no authentication. To share the tab on the network, set the interface address in ENGRENAGENS_BIND before starting the service. Any device with access to the port can read videos and edit targets. Use only on a trusted network.

For a fresh installation, use Python 3, FFmpeg, ffprobe and user systemd. Inside the directory above, copy the files from this folder to app/, the longplay to media/reference.mp4 and the technical capture to media/dev8.mp4. Run `python3 -B app/prepare.py` and then `sh app/start.sh`. Preparation preserves an existing index. Back up data/targets.json before replacing the index. Run `python3 -B app/test_server.py` to validate the API in a temporary directory.
