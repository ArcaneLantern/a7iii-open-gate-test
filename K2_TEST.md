# A7 III kit 2 v19: the recorded-size tests, with the recorder's two missing size checks

**Thank you for the v18 run.** What it showed (25p PAL camera):

- **The library check works now.** Tests 25, 26 and 27 were applied.
- **Record failed in all three:** "Recovering data. Please wait..." at once, no file, and the camera was not on USB until the battery came out. **That was a gap in our kit.** The camera's recorder has two more places that hold the 4K size, and it refuses any other size before it creates a file. v19 changes both.
- **Tests 26 and 27** showed a 3:2 picture on the whole screen, then stood still. We do not know why yet. v19 asks for a dump in that state, which v18's steps did not.
- **The "no restart" bit** was found left over, cleared by put back, and stayed cleared after every ten-second battery pull.

**The tests are the same four:**

| | 3456 x 2304 (exact 3:2) | 3840 x 2560 (3:2) |
| --- | --- | --- |
| **1.185x crop** | test 23 | test 26 |
| **Full frame** | test 25 | test 27 |

- **25p (PAL) camera: run test 25 first.** It is the one most likely to give a real recorded 3:2 file. Then 23, 26 and 27 if you have time.
- **24p (NTSC) camera: run tests 23 and 26 only.** Tests 25 and 27 contain test 24, which froze a 24p camera.
- **Tests 23 and 26 build on test 22** (stripes), **tests 25 and 27 on test 24** (the partly refreshed picture). What we want to learn is whether the camera **records**, and what size the computer says the file is.
- **Tests 26 and 27** need a fresh start: **battery out, power on, dial on a stills mode, and run the test before you switch to movie even once.**

**Three things are new in the steps. They matter more than anything else:**

1. **Run a dump before you press Record.** With the test applied and the dial on movie, plug in USB and run `dump`, then unplug and carry on. This reads what the camera has set up while it still answers.
2. **If the picture stands still, do not press Record.** Run the dump, then put back. Please note whether the picture moved at all after you turned the dial to movie, and for how long.
3. **If Record hangs on "Recovering data":** wait 30 seconds. Then turn the **power switch off**, wait 5 seconds, and turn it **on**. If the camera comes back, plug in USB and run `dump`, then `put back`. Only if it does not respond, take the battery out for ten seconds.

**Seven things to get right. Please check each:**

1. **Record Setting must be 24p (NTSC) or 25p (PAL), full frame.** At 30p, or in HD, the camera uses a different mode and the tests do nothing. Also **Super 35mm / APS-C off**.
2. **Lens distortion compensation off** (MENU, Camera settings, Lens Comp., Distortion Comp.: Off).
3. **A stock reference clip:** 5 seconds on a tripod, pointing at something with a straight horizontal and vertical edge, after a battery pull. Name it `stock`. If you have sent one with the same framing, skip this.
4. **Check the exposure first.** Before each part, look at the normal movie picture and set it so that it looks right. For tests 26 and 27 do this before the battery pull, because you must not switch to movie before the test.
5. **Take the battery out for ten seconds before each part.**
6. **Leave the dial on movie when you plug USB in for a dump.**
7. **Keep the camera on the same tripod and framing for all tests and the reference.**

**For each clip:** hold still for the first 3 seconds, then move the camera slowly for the rest, about 10 seconds in all. If recording stops with a message, write the message down exactly.

Allow about an hour. You can stop after any part. You need the A7 III on firmware 4.04, a charged battery, a memory card, and its USB data cable.

**How to undo it.** Run `put back`, then take the battery out for ten seconds. **While test 23 or 25 is applied the camera refuses a normal 4K recording:** that is expected, and put back or the battery pull restores it. The power switch alone is **not** enough to undo a test.

**Playing the clips.** The camera may refuse to play a 3840 x 2560 clip (tests 26 and 27), and may show a message when such a recording stops. Please copy the files from the card to the computer in any case (`PRIVATE/M4ROOT/CLIP`), and tell us what the camera showed.

## The steps used

| Step | Launcher | What it does |
| --- | --- | --- |
| dump | `open_gate_dump` | Read-only. Saves the camera's memory facts, the timing of the last frame, the camera's own log and the memory manager's status. |
| test 23 | `open_gate_test23` | 1.185x crop, recorded at 3456 x 2304. |
| test 25 | `open_gate_test25` | Full frame, recorded at 3456 x 2304. **PAL (25p) cameras only.** |
| test 26 | `open_gate_test26` | 1.185x crop, recorded at 3840 x 2560. Fresh start, stills mode first. |
| test 27 | `open_gate_test27` | Full frame, recorded at 3840 x 2560. Fresh start, stills mode first. **PAL (25p) cameras only.** |
| put back | `open_gate_putback` | Puts the 4.04 bytes back and clears the switches. **Run it at the end of every part.** |

Tests 22 and 24 are still in the kit, but you do not need to run them again. **Do not use `open_gate_nocheck` or `open_gate_test10`.**

Windows launchers are `windows/<name>.cmd`. On macOS, type `bash ` (with a trailing space), drag `macos/<name>.command` into Terminal, and press Return. Each launcher shows `m3kit2_v19` in its first lines; if it does not, you have an old copy. Every step asks for the firmware version (type `4.04`). Every step except dump also asks you to type `YES`.

## Before you start

1. Download the repo again as a ZIP and extract all of it to a new folder. Run `setup` once for that folder, then `selftest`. It must end with `0 failed`.
2. On the camera: **USB Connection: Mass Storage**, **File Format: XAVC S 4K**, **Record Setting: 24p 60M** (25p on a PAL camera), **APS-C/Super 35mm: Off**, **Distortion Comp.: Off**.

## The run

### Part 0: the stock dump

1. **Battery out for ten seconds**, then back in. Turn the camera on, dial to movie, tripod, framing as described above. (Record the 5-second stock reference now if you need one.)
2. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (stock)`. If it also prints a `NOTE:` about the refresh-loop switch, run **put back** now, then carry on.

### Tests 25 and 23 (test 25 on PAL only; one part each)

3. **Battery out for ten seconds**, then back in. Turn the camera on. Turn the dial to movie, check the picture is exposed normally, then turn it to a stills mode and plug in USB.
4. Run the test. Check it says `Outcome: DONE` and that the `Recorder library (libmpr.so)` line says `the 4.04 file, reachable`.
5. Unplug USB. Turn the dial to **movie**. Watch for about 15 seconds: does the picture move, and what does it look like?
6. **Dump before Record:** leave the dial on movie, plug in USB, run **dump** (`VERDICT READY (test N applied)`), then unplug USB.
7. **If the picture moves:** record about 10 seconds. Does recording start? Does it stop normally, or with a message?
   - **If it hangs on "Recovering data":** wait 30 seconds, then power switch off, 5 seconds, on. If the camera comes back, go on with step 8. If not, battery out for ten seconds, and start the next part.
   - **If the picture stands still:** do not press Record.
8. Leave the dial on movie. Plug in USB. Run **dump**, then **put back** (`Outcome: DONE`).

### Tests 26 and 27 (test 27 on PAL only; one part each)

9. Check the exposure in movie first (the camera remembers it). Then **battery out for ten seconds**, battery in, turn the camera on with the dial **already on a stills mode**. Do not turn it to movie. Plug in USB.
10. Run the test. Check it says `Outcome: DONE`.
11. Unplug USB. Now turn the dial to **movie** and watch: **does the picture move at all, and for how long?** A message?
12. **Dump before Record:** leave the dial on movie, plug in USB, run **dump**, then unplug USB.
13. **Only if the picture moves:** record about 10 seconds, as in step 7 (with the same power-switch step if it hangs). **If the picture stands still, do not press Record.**
14. Leave the dial on movie. Plug in USB. Run **dump** (if you recorded), then **put back**.

### Last part: the stock check

15. After the last put back: **battery out for ten seconds**, back in, camera on, dial on movie. Plug in USB. Run **dump**. Write down its `Refresh-loop switch:` line (it should say `flag byte 0x00  refresh loop STOCK`). Record a few seconds of normal 4K to see that the camera is back to normal.

**If the camera shows no picture or does not respond:** take the battery out for ten seconds and tell us what the screen showed. If USB still works in that state, a **dump** before the battery pull helps a lot.

**If a dump stops with "the camera did not come back as a service device within 5 seconds":** unplug USB, wait ten seconds, plug it in again and run the dump once more.

## Please send back

- The new `M3K2_…` folders in `windows/camera_private`, zipped.
- The clips at their original size: one per test, named so we can tell which is which, and the size the computer shows for each file (for example 3456 x 2304).
- One line per part: moving or standing still (and for how long it moved), what it looked like, any message, whether Record started, what the power switch did if you used it, anything else you saw.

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
