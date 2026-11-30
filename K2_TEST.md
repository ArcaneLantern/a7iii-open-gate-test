# A7 III kit 2 v16: two new tests that can show an open-gate picture

**If you ran kit 2 v15:** thank you. Both tests ran with a live picture, which closes the freeze problem. They only added 92 sensor rows (2.7 % more height), so they were never going to look like open gate. The two tests below can.

**Test 20: a 3:2 crop.** The camera already has a crop mode of its own (about 1.2x, used at 60p on the 59.94 system). Its width is almost exactly what we want: 30 mm of the sensor across instead of 36, at the full 20 mm height, which is 3:2. Test 20 gives the normal 4K mode that mode's sideways numbers and keeps its own heights. **What you should see:** a picture about 1.19 times tighter side to side, the same top to bottom, and looking stretched sideways by about 1.19 (people look too wide). The file stays 3840 x 2160.

**Test 21: the full height.** The earlier full-height tests were made before we understood the front end. This one raises every height and every table by the full 624 rows (4036 sensor rows). **What you should see if it works:** more above and below than normal, everything looking about 1.19 times too wide and short.

We think each has a fair but not high chance (about 40 % and 30 %). If the picture freezes, goes black or the camera restarts, that is a result too: please say what happened and run the dump.

**Six things to get right. Please check each:**

1. **Record Setting must be 24p (NTSC) or 25p (PAL), full frame.** At 30p, or in HD, the camera uses a different mode and the tests do nothing. Also **Super 35mm / APS-C off**.
2. **Before the tests, record a stock reference:** 5 seconds with the camera on a tripod pointing at something with a straight horizontal and vertical edge (a door frame, a bookshelf, a window), after a battery pull. Name it `stock`. We need it to measure how much each test changes the field of view.
3. **Check the exposure first.** Before each part, look at the normal movie picture and set it so that it looks right (auto ISO is fine).
4. **Take the battery out for ten seconds before each part.** It resets the camera, and the log only keeps the first lines after a start.
5. **Leave the dial on movie when you plug USB back in for the dump.**
6. **Keep the camera on the same tripod and framing for both tests and the reference.** If the picture freezes, press record for about 3 seconds anyway.

**For each clip:** hold still for the first 3 seconds, then move the camera slowly for the rest. If the picture moves, record about 10 seconds.

Allow about 25 minutes. You need the A7 III on firmware 4.04, a charged battery, a memory card, and its USB data cable.

**How to undo it.** Taking the battery out for ten seconds puts the camera back to stock. So does the `putback` step. The power switch alone is **not** enough.

## The steps used

| Step | Launcher | What it does |
| --- | --- | --- |
| dump | `open_gate_dump` | Read-only. Saves the camera's memory facts, the timing of the last frame and the camera's own log. |
| test 20 | `open_gate_test20` | **New.** The 1.185x crop. Also sets `no restart` and the log. |
| test 21 | `open_gate_test21` | **New.** The full height with every table raised. Also sets `no restart` and the log. |
| put back | `open_gate_putback` | Puts the 4.04 bytes back and clears the switches. Not needed in this run: the battery does it. |

**Do not use `open_gate_nocheck` or `open_gate_test10`.** Please take the battery out before each part, as written below.

Windows launchers are `windows/<name>.cmd`. On macOS, type `bash ` (with a trailing space), drag `macos/<name>.command` into Terminal, and press Return. Every step asks for the firmware version (type `4.04`). Every step except dump also asks you to type `YES`.

## Before you start

1. Download the repo again as a ZIP and extract all of it to a new folder. Run `setup` once for that folder, then `selftest`. It must end with `0 failed`.
2. On the camera: **USB Connection: Mass Storage**, **File Format: XAVC S 4K**, **Record Setting: 24p 60M** (25p on a PAL camera), **APS-C/Super 35mm: Off**.

## The run

### Part 0: the stock reference

1. **Battery out for ten seconds**, then back in. Turn the camera on, dial to movie, tripod, framing as described above.
2. Record 5 seconds. Do not touch anything else. Do not run any step. Keep the camera framed exactly like this for parts 1 and 2.

### Part 1: test 20

3. **Battery out for ten seconds**, then back in. Turn the camera on. Turn the dial to movie, check the picture is exposed normally, then turn it to a stills mode and plug in USB.
4. Run **test 20**. Check it says `Outcome: DONE`.
5. Unplug USB. Turn the dial to **movie**. Watch for about 15 seconds:
   - does the picture keep moving, or does it stand still;
   - is it narrower and stretched sideways compared with part 0;
   - smooth or stutter;
   - is the bottom edge clean, or is there a black or noisy band;
   - any fine coloured stripes, or a step down the middle.
6. Record about 10 seconds. If the picture stands still, record about 3 seconds anyway.
7. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (test 20 applied)`.

### Part 2: test 21

8. **Battery out for ten seconds**, then back in. Turn the camera on, check the exposure in movie as in step 3, dial on a stills mode, plug in USB.
9. Run **test 21**. Check it says `Outcome: DONE`.
10. Unplug USB. Turn the dial to **movie**. Watch and record as in steps 5 and 6. Is it taller (more above and below) and squashed?
11. Leave the dial on movie. Plug in USB. Run **dump**. It should say `VERDICT READY (test 21 applied)`.
12. **Battery out for ten seconds** to finish.

**If the camera shows no picture or does not respond:** take the battery out for ten seconds and tell us what the screen showed. If USB still works in that state, a **dump** before the battery pull helps a lot.

## Please send back

- The new `M3K2_…` folders in `windows/camera_private`, zipped.
- Three clips at full 3840 x 2160, trimmed without re-encoding if they are large: the stock reference, test 20 and test 21, named so we can tell which is which.
- One line per part: moving or standing still, narrower or taller or the same, smooth or stuttering, the bottom edge, stripes or a step, anything else you saw.

**Please send the zips privately, not in a public channel.** The dump copies parts of the camera's working memory, its kernel log and the camera's own log as text. MAC addresses are blanked and the processor's serial line is not copied, but the camera's own log may name the camera or the lens by serial number. We cannot promise that nothing in there identifies the camera.

## Results the steps can print

| Line | Meaning |
| --- | --- |
| `VERDICT READY (stock)` | The camera's program is exactly 4.04 and none of the test bytes are changed. |
| `VERDICT READY (test N applied)` | That test's bytes are in place. |
| `VERDICT NOT READY …` | The kit did not find the 4.04 program where it expected it, or the bytes are partly changed. Nothing is written in that state. |
| `Refresh-loop switch: …` | What the camera's own switch for its picture check is set to. |
| `Front-end log switch: …` | Whether the firmware's front-end status print is on. |
| `Camera log: …` | How much of the camera's own log the dump copied, with a few of its lines. It is for us. |
| `Last frame before USB: …` | The timing the dump read. It is for us. |
| `Outcome: DONE` | The step wrote its bytes and read each back. |
| `Outcome: NOT DONE …` | Nothing was written. The line says why. One test on top of another gives this: take the battery out for ten seconds first. |
| `Outcome: NOTHING TO DO` | The bytes already were what this step writes. |
| `!! UNDO INCOMPLETE` | Take the battery out for ten seconds now. |
