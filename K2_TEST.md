# A7 III kit 2 v17: six open-gate tests

**Test 20 is withdrawn.** If you ran test 20 from v16, thank you: please send us what happened (the zip, and one line on what the screen showed). Do not run it again. v17 does not include it. After it was published we found two places in the camera's picture processor that it set wrong.

v17 has two framings, each at three recorded sizes:

| | Squeezed into 3840 x 2160 | 3456 x 2304 (exact 3:2) | 3840 x 2560 (3:2) |
| --- | --- | --- | --- |
| **1.185x crop** (the full 16:9 height, the sides cut to 3:2) | test 22 | test 23 | test 26 |
| **Full frame** (the whole sensor height) | test 24 | test 25 | test 27 |

- **Tests 22 and 24** keep the normal 4K file. The 3:2 picture is squeezed into it: people look about 1.19 times too wide. Stretched vertically by 1.185 in an editor, it is right.
- **Tests 23 and 25** also change the size the camera records: the file should be 3456 x 2304 and look right as it is.
- **Tests 26 and 27** record 3840 x 2560. They also change the memory manager's frame table, which is in the camera's kernel memory (RAM only, like everything else here). They need a fresh start: **battery out, power on, dial on a stills mode, and run the test before you switch to movie even once.**
- **Test 24 has exactly the bytes of v16's test 21.** The dump after it says `READY (test 21 applied)`. That is expected.

We think the chances are modest: about 50 % that test 22 shows a moving picture, 30 % for test 24, and lower for the new recorded sizes. A frozen picture, a black screen, a recording error or a restart is a result too. Please say what happened and run the dump.

**Seven things to get right. Please check each:**

1. **Record Setting must be 24p (NTSC) or 25p (PAL), full frame.** At 30p, or in HD, the camera uses a different mode and the tests do nothing. Also **Super 35mm / APS-C off**.
2. **Lens distortion compensation off** (MENU, Camera settings, Lens Comp., Distortion Comp.: Off). Otherwise the camera bends the picture and we cannot measure the framing.
3. **Before the tests, record a stock reference:** 5 seconds with the camera on a tripod pointing at something with a straight horizontal and vertical edge (a door frame, a bookshelf, a window), after a battery pull. Name it `stock`.
4. **Check the exposure first.** Before each part, look at the normal movie picture and set it so that it looks right (auto ISO is fine). For tests 26 and 27 do this before the battery pull, because you must not switch to movie before the test.
5. **Take the battery out for ten seconds before each part.** It resets the camera, and the log only keeps the first lines after a start.
6. **Leave the dial on movie when you plug USB back in for the dump.**
7. **Keep the camera on the same tripod and framing for all tests and the reference.** If the picture freezes, press record for about 3 seconds anyway.

**For each clip:** hold still for the first 3 seconds, then move the camera slowly for the rest. If the picture moves, record about 10 seconds. If recording stops with a message, write the message down exactly.

Allow about an hour. You can stop after any part; the battery pull puts the camera back to stock. You need the A7 III on firmware 4.04, a charged battery, a memory card, and its USB data cable.

**How to undo it.** Taking the battery out for ten seconds puts the camera back to stock. So does the `putback` step. The power switch alone is **not** enough.

## The steps used

| Step | Launcher | What it does |
| --- | --- | --- |
| dump | `open_gate_dump` | Read-only. Saves the camera's memory facts, the timing of the last frame, the camera's own log and the memory manager's own status. |
| test 22 | `open_gate_test22` | **New.** 1.185x crop, squeezed into 3840 x 2160. Also sets `no restart` and the log. |
| test 23 | `open_gate_test23` | **New.** 1.185x crop, recorded at 3456 x 2304. |
| test 24 | `open_gate_test24` | **New.** Full frame, squeezed into 3840 x 2160 (= v16's test 21). |
| test 25 | `open_gate_test25` | **New.** Full frame, recorded at 3456 x 2304. |
| test 26 | `open_gate_test26` | **New.** 1.185x crop, recorded at 3840 x 2560. Fresh start, stills mode first. |
| test 27 | `open_gate_test27` | **New.** Full frame, recorded at 3840 x 2560. Fresh start, stills mode first. |
| put back | `open_gate_putback` | Puts the 4.04 bytes back and clears the switches. Not needed in this run: the battery does it. |

**Do not use `open_gate_nocheck` or `open_gate_test10`.** Please take the battery out before each part, as written below.

Windows launchers are `windows/<name>.cmd`. On macOS, type `bash ` (with a trailing space), drag `macos/<name>.command` into Terminal, and press Return. Each new launcher shows `m3kit2_v17` in its first lines; if it does not, you have an old copy. Every step asks for the firmware version (type `4.04`). Every step except dump also asks you to type `YES`.

## Before you start

1. Download the repo again as a ZIP and extract all of it to a new folder. Run `setup` once for that folder, then `selftest`. It must end with `0 failed`.
2. On the camera: **USB Connection: Mass Storage**, **File Format: XAVC S 4K**, **Record Setting: 24p 60M** (25p on a PAL camera), **APS-C/Super 35mm: Off**, **Distortion Comp.: Off**.

## The run

### Part 0: the stock reference

1. **Battery out for ten seconds**, then back in. Turn the camera on, dial to movie, tripod, framing as described above.
2. Record 5 seconds. Do not touch anything else. Keep the camera framed exactly like this for every part.
3. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (stock)`. (This dump tells us how many frames the camera keeps for recording, which tests 26 and 27 depend on.)

### Parts 1 to 4: tests 22, 23, 24 and 25

Do these four parts the same way, one test each, in this order: **22, 23, 24, 25.**

4. **Battery out for ten seconds**, then back in. Turn the camera on. Turn the dial to movie, check the picture is exposed normally, then turn it to a stills mode and plug in USB.
5. Run the test. Check it says `Outcome: DONE`.
6. Unplug USB. Turn the dial to **movie**. Watch for about 15 seconds:
   - does the picture keep moving, or does it stand still;
   - is it narrower or taller than part 0, and does it look squeezed;
   - smooth or stutter;
   - is the bottom edge clean, or is there a black or noisy band;
   - any fine coloured stripes, or a step down the middle.
7. Record about 10 seconds. If the picture stands still, record about 3 seconds anyway. For tests 23 and 25: does recording start, and does it stop with a message?
8. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (test N applied)` (after test 24: `test 21`).

### Parts 5 and 6: tests 26 and 27

Do these two parts the same way, one test each: **26, then 27.**

9. Check the exposure in movie first (the camera remembers it). Then **battery out for ten seconds**, battery in, turn the camera on with the dial **already on a stills mode**. Do not turn it to movie. Plug in USB.
10. Run the test. Check it says `Outcome: DONE`.
11. Unplug USB. Now turn the dial to **movie**. Watch and record as in steps 6 and 7. Does movie mode open at all, or is there a message?
12. Leave the dial on movie. Plug in USB. Run **dump**.
13. **Battery out for ten seconds** to finish.

**If the camera shows no picture or does not respond:** take the battery out for ten seconds and tell us what the screen showed. If USB still works in that state, a **dump** before the battery pull helps a lot.

## Please send back

- The new `M3K2_…` folders in `windows/camera_private`, zipped.
- The clips at their original size, trimmed without re-encoding if they are large: the stock reference and one per test, named so we can tell which is which. For tests 23, 25, 26 and 27, please also tell us the size the computer shows for the file (for example 3456 x 2304).
- One line per part: moving or standing still, narrower or taller or the same, smooth or stuttering, the bottom edge, stripes or a step, any message, anything else you saw.

**Please send the zips privately, not in a public channel.** The dump copies parts of the camera's working memory, its kernel log and the camera's own log as text. MAC addresses are blanked and the processor's serial line is not copied, but the camera's own log may name the camera or the lens by serial number. We cannot promise that nothing in there identifies the camera.

## Results the steps can print

| Line | Meaning |
| --- | --- |
| `VERDICT READY (stock)` | The camera's program is exactly 4.04 and none of the test bytes are changed. |
| `VERDICT READY (test N applied)` | That test's bytes are in place. |
| `VERDICT NOT READY …` | The kit did not find the 4.04 program where it expected it, or the bytes are partly changed. Nothing is written in that state. |
| `Recorder library (libmpr.so): …` | Whether the recorder's library was found and is the 4.04 one. Tests 23 and 25 to 27 need it. |
| `Memory manager (dmm.ko): …` | Whether the memory manager's table was found through the kernel's page table. Tests 26 and 27 need it. |
| `/proc/udm/…: …` | The memory manager's own status. It is for us. |
| `Refresh-loop switch: …` | What the camera's own switch for its picture check is set to. |
| `Front-end log switch: …` | Whether the firmware's front-end status print is on. |
| `Camera log: …` | How much of the camera's own log the dump copied, with a few of its lines. It is for us. |
| `Last frame before USB: …` | The timing the dump read. It is for us. |
| `Outcome: DONE` | The step wrote its bytes and read each back. |
| `Outcome: NOT DONE …` | Nothing was written. The line says why. One test on top of another gives this: take the battery out for ten seconds first. `… which cannot be reached here` means the recorder library or the memory manager was not found; please send the zip. |
| `Outcome: NOTHING TO DO` | The bytes already were what this step writes. |
| `!! UNDO INCOMPLETE` | Take the battery out for ten seconds now. |
