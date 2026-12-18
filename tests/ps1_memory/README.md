<a id="memória-do-passeio-pelo-bloco-de-celas"></a>

# Cell-block tour memory

Continuous CD reading during Steps, with the soundtrack in RAM, is documented in [STREAMING.md](STREAMING.md). For the earlier comparison, with the character and rooms resident, see [PLAYER.md](PLAYER.md).

This report records direct entry into the block. The later Steps comparison, from the opening through the room change, is in [CAMPAIGN.md](CAMPAIGN.md). It includes new measurements of creation, disposal and page reads. The historical values below were obtained in other builds.

Measurements were taken locally on December 16, 2026 in the development version of PSoXide, with CPU at 100%, 32 MiB of RAM and DMA in the first 8 MiB. The test checks all 16 banks before starting. The linker map says `development-8MiB` because it describes the lower window. Execution uses the 32 MiB profile. Neither physical hardware nor the 2 MiB profile was tested.

<a id="entrada-direta"></a>

## Direct entry

A local Gears for PC installation is required for building and launching. The executables on disk contain empty placeholders. The launcher supplies session resources in memory. The campaign retains its audio bank, opening and room changes.

| 600-step route | RAM panel | Static reservation in bytes | .text code in bytes | Average FPS | Average Draw |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous direct entry, with campaign reservation | 1,877 KiB | 6,538,909 | 137,872 | 24.56 | 35.26 ms |
| Compact direct entry | 266 KiB | 271,445 | 49,888 | 28.71 | 31.12 ms |
| Compact direct entry from CD | 192 KiB | 195,496 | 59,984 | 29.12 | 30.81 ms |

The panel adds resident memory and the stack observed at the sampling instant. Previously, it subtracted 4,620,288 bytes declared reusable, even though the linker still reserved them. The static column measures the span from the start of the program to the end of data and zeroed areas. It already includes code. It excludes the stack, free heap space and the system reservation below the program. The code column corresponds to the instruction section, excluding constant data. FPS and drawing times are averages over 39 panel windows of approximately half a second, excluding initial loading. The camera updates at 30 Hz.

The CD tour's static reservation consists of 100,392 bytes for the two lists and their tables, 59,984 bytes of instructions and 35,120 bytes of other data, buffers and alignment. The stack is outside those 195,496 bytes. The reader reuses the list area during initialization, so adding another 32 KiB for reading would count the same memory twice. The static difference from the previous direct entry is 6,343,413 bytes, approximately 6.05 MiB.

The tour uses only the session identifier, room data and 46,896 bytes of ambient audio. Descriptors stay in the same location after the pixels are uploaded. The panel reports 458,304 bytes in VRAM and 55,088 bytes in the SPU, including the initial 8,192-byte area. The 24 MiB extension does not store descriptors in this profile.

- In direct mode, the texture input region becomes two command lists after upload. They occupy 130,088 bytes within that region.
- On CD, the lists occupy 100,392 bytes. Each supports 1,536 triangles. The peak over the 600 positions was 1,450, with no drops. The remaining 86 slots provide headroom for this particular route. A different route or geometry requires a new measurement.
- Only two rows of vertices remain live. Fully visible cells reuse projections. The others undergo clipping in camera coordinates.
- The single-list variant took 1,829 video intervals in an initial attempt. The best variant with a shared area took 1,294, compared with 1,289 for two lists at the same optimization stage. The pair was retained, one per DMA parity. Both video framebuffers remain in VRAM.

<a id="referência-de-campanha-na-data-do-passeio"></a>

## Campaign reference at the time of the tour

In this version's 32 MiB campaign, the panel reached 6,037 KiB during the opening, reported 2,188 KiB at the first sample after control was handed over and 1,879 KiB at the last sample. Static reservation was 6,661,773 bytes, including 149,008 bytes of instructions. Audio ended with 1,841,336 samples and zero underruns. The replay's 840 steps produced the expected signature, 2216468728, with no drops.

In the tour with the camera controlled by the test, the previous executable took 1,561 video intervals. Compact direct entry took 1,283 and the CD version took 1,274. All frames matched the reference. The audio signature was `15138afe`. Real-time CD tests were repeated three times per mode with CPU at 100%. All three logs matched within each mode.

The measurement table, timings, binary signatures and experiment results are stored in `memory/results.json` under the private build output directory. The compression diagnostic and campaign replay measure different scenarios. The replay uses the campaign's two-environment version and Helengine PS1 at commit 31bd62e. Direct entry uses the same ambient segment as the campaign. The 192 KiB result is specific to the CD tour.

<a id="leitura-e-compressão"></a>

## Reading and compression

The launcher mounts an in-memory disc on Linux. It uses 2,048-byte data sectors, in mode 2 for the emulator, starting at LBA 32. Packaging does not generate physical media with EDC and ECC. A 16-byte manifest identifies the CD session, useful length, total uncompressed size and page checksum.

The first page contains descriptors and the palette. Another 24 send 16-row strips to VRAM. The final six send ADPCM audio to the SPU. The 16 KiB ring and two 8 KiB pages occupy the space of the future lists. Transfer ends before the game creates the lists. Room loading finishes before camera movement begins. The long-stream diagnostic checks continuous reading separately. The campaign does not yet switch regions in the background during the tour.

Each page has two 16-bit lengths and a 32-bit checksum in little-endian order. Equal lengths indicate raw data. The token's high bit indicates repetition and its lower seven bits store the count minus one. The tour uses one-byte values and up to 128 per token. A page is compressed only when it shrinks by at least 1/16. The checksum uses the page position as its seed and detects accidental corruption. It is not a cryptographic signature.

| Measurement at 2× | Bytes including headers | Time after reset | Time including reset |
| --- | ---: | ---: | ---: |
| Room and audio without compression | 199,240 | 818.88 ms | 960.70 ms |
| Room and audio, 14 of 31 pages compressed | 177,416 | 745.73 ms | 887.55 ms |
| Same compressed data, CPU at 800% | 177,416 | 744.70 ms | 886.40 ms |

Times use the panel's approximation of 64 µs per HSync. They include reading, verification, strip transfers, audio and closing. Session preparation on the PC and uploads after closing fall outside the interval. The ring reached 8,784 bytes with compression, with no stalls due to lack of space and no lost sectors. At 800%, the panel reported 54.07 FPS and 12.12 ms of draw time.

In the room-only trial with uniform pages, time fell from 584.06 ms to 510.91 ms with repetitions of up to 32 bytes, and to 504.26 ms with 128. In another test, 36 MiB of incompressible synthetic data passed through the reader in 4,608 pages, with a peak of 10,232 bytes in the ring, approximately 122.9 seconds and no lost sectors.

For the 3 MiB opening, combining 16-bit pose differences and 128-byte repetitions reduced reading from 10.35 s to 7.46 s with a 32 KiB ring. This variant spent approximately 2.36 s on processing overlapping with reading and reached 9.09 ms on one page. With a 16 KiB ring there was one stall. The variant remained in the diagnostic.

<a id="criação-e-descarte"></a>

## Creation and disposal

The trial uses 50 warmed-up batches of 200 trivial 64-byte records. The paged version allocates 32 slots at a time, invalidates references using a generation and frees empty pages during explicit shrinking. The test does not alter campaign entities. No code from this allocator enters the tour executable.

| Operation per batch | SDK allocator | Pages of 32 |
| --- | ---: | ---: |
| Create for later disposal in alternating order | 0.918 ms | 0.499 ms |
| Dispose in alternating order, stride 73 | 2.134 ms | 0.489 ms |
| Dispose in creation order | 0.416 ms | 0.490 ms |

Over 1,000 cycles, 150 records remained live and another 50 were replaced per cycle. Page reservation reached 15,316 bytes for 200 records, fell to 2,188 with one record and reached zero after the last release and shrinking. The control structure occupies another 44 bytes. The figures exclude the caller's references and the internal cost of each SDK allocation. A page with one live record remains reserved.

<a id="como-reproduzir"></a>

## Reproduction

Run in PowerShell with the project dependencies, pinned SDK, Docker and authorized SSH access to the Linux test host. Measurement commands use only logs in private directories and discard video and PCM output after verification. Run from the repository root.

```powershell
& '.\ps1.ps1' -Dev32
& '.\ps1.ps1' -Dev32 -Stream
& '.\tests\ps1_memory\measure.ps1' -Case All
```

The `-Case` parameter also accepts `Tour`, `Synthetic`, `Long`, `Installed` and `Poses`. For the campaign, use `.\ps1.ps1 -Dev32 -Steps`. The measurement prints the path of the report generated under `memory` in the private build output directory.

Image verification advances one position per submission and excludes the variable panel. It compares the 600 FNV checksums in order and the checksum of the first 450,560 stereo samples starting at the first sound. The real-time trial is separate and may advance several positions between frames. The tests also require both empty executables and two sessions with corrupted data to remain blocked for 180 video intervals.
