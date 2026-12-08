# A7 III kit 2 v18: the recorded-size tests, with the recorder check fixed

**Thank you to both testers of v17.** What it showed:

- **Test 22 (1.185x crop, squeezed):** violet and grey stripes on both cameras, the right half offset from the left. The camera's picture processor stops sending its picture after about 100 lines of each frame. Recording still works.
- **Test 24 (full frame, squeezed):** on the PAL camera, **the first live full-frame picture from an A7 III**, but only the top two thirds of each frame are new: below that the picture stands still (left half) or repeats the top (right half). On the 24p (NTSC) camera it froze when movie opened and hung on Record until the camera restarted itself.
- **Tests 23, 25, 26 and 27 refused** with `libmpr: NOT the 4.04 file`. **That was our mistake, not your camera.** The recorder library is rewritten with its memory address when it loads (its code holds about 160,000 such addresses), so the pages the kit checks never equal the file. The page values both cameras reported are exactly the 4.04 file loaded at that address. v18 takes the address off before comparing. Nothing else in the tests changed: every byte they write is the same as in v17.

v18 therefore asks for the four tests that could not run:

| | 3456 x 2304 (exact 3:2) | 3840 x 2560 (3:2) |
| --- | --- | --- |
| **1.185x crop** | test 23 | test 26 |
| **Full frame** | test 25 | test 27 |

- **Tests 23 and 26 build on test 22, tests 25 and 27 on test 24.** So we expect the same picture as those (stripes for 23 and 26; the partly refreshed picture for 25 and 27 on PAL). What we want to learn is about the **file**: does recording start, and what size does the computer say the file is?
- **On a 24p (NTSC) camera, skip tests 25 and 27.** They contain test 24, which froze that camera. Run 23 and 26 only.
- **Tests 26 and 27** also change the memory manager's frame table, which is in the camera's kernel memory (RAM only, like everything else here). They need a fresh start: **battery out, power on, dial on a stills mode, and run the test before you switch to movie even once.**

**One new thing to check: the "no restart" switch.** Every test sets one bit in the camera's memory that stops the camera from restarting itself when its picture check fails. On both cameras this bit was still set after a battery pull, while everything else was back to stock. We do not yet know why. It only matters when the picture check fails, which a stock camera does not normally do, but we want it cleared. `put back` clears it. So v18 asks you to **run put back at the end of every session**, and adds a last part that checks it stays cleared. A step that finds the bit set on an otherwise stock camera now prints a `NOTE:` line saying so.

**Seven things to get right. Please check each:**

1. **Record Setting must be 24p (NTSC) or 25p (PAL), full frame.** At 30p, or in HD, the camera uses a different mode and the tests do nothing. Also **Super 35mm / APS-C off**.
2. **Lens distortion compensation off** (MENU, Camera settings, Lens Comp., Distortion Comp.: Off).
3. **Record a stock reference first:** 5 seconds on a tripod, pointing at something with a straight horizontal and vertical edge (a door frame, a bookshelf, a window), after a battery pull. Name it `stock`. If you sent one with v17, you can skip this.
4. **Check the exposure first.** Before each part, look at the normal movie picture and set it so that it looks right (auto ISO is fine). For tests 26 and 27 do this before the battery pull, because you must not switch to movie before the test.
5. **Take the battery out for ten seconds before each part.**
6. **Leave the dial on movie when you plug USB back in for the dump.**
7. **Keep the camera on the same tripod and framing for all tests and the reference.** If the picture freezes, press record for about 3 seconds anyway.

**For each clip:** hold still for the first 3 seconds, then move the camera slowly for the rest. If the picture moves, record about 10 seconds. If recording stops with a message, write the message down exactly.

Allow about 45 minutes. You can stop after any part. You need the A7 III on firmware 4.04, a charged battery, a memory card, and its USB data cable.

**How to undo it.** Run `put back`, then take the battery out for ten seconds. The battery pull alone undoes the tests themselves, but (see above) not always the "no restart" bit; put back clears it. The power switch alone is **not** enough.

## The steps used

| Step | Launcher | What it does |
| --- | --- | --- |
| dump | `open_gate_dump` | Read-only. Saves the camera's memory facts, the timing of the last frame, the camera's own log and the memory manager's own status. |
| test 23 | `open_gate_test23` | 1.185x crop, recorded at 3456 x 2304. |
| test 25 | `open_gate_test25` | Full frame, recorded at 3456 x 2304. **PAL (25p) cameras only.** |
| test 26 | `open_gate_test26` | 1.185x crop, recorded at 3840 x 2560. Fresh start, stills mode first. |
| test 27 | `open_gate_test27` | Full frame, recorded at 3840 x 2560. Fresh start, stills mode first. **PAL (25p) cameras only.** |
| put back | `open_gate_putback` | Puts the 4.04 bytes back and clears the switches. **Run it at the end of every part.** |

Tests 22 and 24 are still in the kit, but you do not need to run them again. **Do not use `open_gate_nocheck` or `open_gate_test10`.**

Windows launchers are `windows/<name>.cmd`. On macOS, type `bash ` (with a trailing space), drag `macos/<name>.command` into Terminal, and press Return. Each launcher shows `m3kit2_v18` in its first lines; if it does not, you have an old copy. Every step asks for the firmware version (type `4.04`). Every step except dump also asks you to type `YES`.

## Before you start

1. Download the repo again as a ZIP and extract all of it to a new folder. Run `setup` once for that folder, then `selftest`. It must end with `0 failed`.
2. On the camera: **USB Connection: Mass Storage**, **File Format: XAVC S 4K**, **Record Setting: 24p 60M** (25p on a PAL camera), **APS-C/Super 35mm: Off**, **Distortion Comp.: Off**.

## The run

### Part 0: the stock dump

1. **Battery out for ten seconds**, then back in. Turn the camera on, dial to movie, tripod, framing as described above. (Record the 5-second stock reference now if you have not sent one.)
2. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (stock)`. If it also prints a `NOTE:` about the refresh-loop switch, run **put back** now, then carry on.

### Parts 1 and 2: test 23, then test 25 (test 25 on PAL only)

3. **Battery out for ten seconds**, then back in. Turn the camera on. Turn the dial to movie, check the picture is exposed normally, then turn it to a stills mode and plug in USB.
4. Run the test. Check it says `Outcome: DONE` and that the `Recorder library (libmpr.so)` line says `the 4.04 file, reachable`.
5. Unplug USB. Turn the dial to **movie**. Watch for about 15 seconds: does the picture move, and what does it look like?
6. Record about 10 seconds (3 seconds if the picture stands still). Does recording start, and does it stop with a message?
7. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (test N applied)`.
8. Run **put back**. It should say `Outcome: DONE`.

### Parts 3 and 4: test 26, then test 27 (test 27 on PAL only)

9. Check the exposure in movie first (the camera remembers it). Then **battery out for ten seconds**, battery in, turn the camera on with the dial **already on a stills mode**. Do not turn it to movie. Plug in USB.
10. Run the test. Check it says `Outcome: DONE`.
11. Unplug USB. Now turn the dial to **movie**. Watch and record as in steps 5 and 6. Does movie mode open at all, or is there a message?
12. Leave the dial on movie. Plug in USB. Run **dump**, then **put back**.

### Part 5: does the switch stay cleared?

13. After the last put back, turn the camera **off with the power switch**. Then take the **battery out for ten seconds**, put it back, and turn the camera on. Dial on movie.
14. Plug in USB. Run **dump**. Write down its `Refresh-loop switch:` line (it should say `flag byte 0x00  refresh loop STOCK`).

**If the camera shows no picture or does not respond:** take the battery out for ten seconds and tell us what the screen showed. If USB still works in that state, a **dump** before the battery pull helps a lot.

## Please send back

- The new `M3K2_…` folders in `windows/camera_private`, zipped.
- The clips at their original size: one per test, named so we can tell which is which, and the size the computer shows for each file (for example 3456 x 2304).
- One line per part: moving or standing still, what it looked like, any message, anything else you saw; and the `Refresh-loop switch:` line from part 5.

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
| `NOTE: the refresh loop's switch byte reads …` | The "no restart" bit is set although no test is applied. Run put back. |
| `Front-end log switch: …` | Whether the firmware's front-end status print is on. |
| `Camera log: …` | How much of the camera's own log the dump copied, with a few of its lines. It is for us. |
| `Last frame before USB: …` | The timing the dump read. It is for us. |
| `Outcome: DONE` | The step wrote its bytes and read each back. |
| `Outcome: NOT DONE …` | Nothing was written. The line says why. One test on top of another gives this: run put back or take the battery out first. `… which cannot be reached here` means the recorder library or the memory manager was not found; please send the zip. |
| `Outcome: NOTHING TO DO` | The bytes already were what this step writes. |
| `!! UNDO INCOMPLETE` | Take the battery out for ten seconds now. |
