# A7 III open-gate test kits (firmware 4.04)

## Kit 2 v19 (2026-12-10): the recorder's two missing size checks

**What the v18 run showed (one tester, 25p PAL camera):**

- **The library check works.** Every step printed `libmpr: the 4.04 file, reachable`, and tests 25, 26 and 27 were applied.
- **The "no restart" bit:** the first dump found it left over and printed the `NOTE:`; `put back` cleared it; after each ten-second battery pull it read 0x00.
- **Test 25 (full frame, 3456 x 2304):** the same partly refreshed picture as test 24, moving. Record showed "Recovering data" at once and stayed there. No file was written, and the camera was not on USB in that state.
- **Tests 26 and 27 (3840 x 2560):** the screen showed a 3:2 picture on the whole LCD, then stood still. Record: the same.
- No dump exists from a hung camera: USB is gone then, and the battery pull that ends it clears the memory.

**What a trace of the firmware found afterwards:**

- **The recorder library refuses the size at two places the kit did not change.**
  - The XAVC sequence has its own size table (18 rows of width, height, flag, id). It is looked up before a file is created, and a size that is not in it refuses the record start. Its two 3840 x 2160 rows are at `0x94f884` and `0x94f890` of `libmpr.so`.
  - The movie resource has a second width compare (`cmp.w r2,#0xf00` at `0x7bbf12`). It would refuse 3456 next.
- **The encoder side follows the earlier changes.** Its width, height and line pitch come per frame from the recorded frame's own description, and the codec's range check (up to 4096 x 4096) passes both sizes.
- **Not explained:** why the screen then stays on "Recovering data", and why tests 26 and 27 stand still.

**v19:**

- Tests 23 and 25 also change the two table rows and the width compare; tests 26 and 27 the two table rows. Nothing else in the tests changed.
- The helper checks one more page of `libmpr.so` (six identity ranges).
- The dump copies three more memory ranges (the encoder's per-frame size description, the counter and slot table of the picture processor's output buffers) and two more of the memory manager's status files. It does not read the memory manager's log or queue files: reading those changes the driver's state.
- The tester steps ask for a dump **before** Record, for no Record press when the picture stands still, and for the power switch before the battery when Record hangs.
- While test 23 or 25 is applied the camera refuses a normal 3840 x 2160 recording; `put back` or the battery pull restores it.

Nothing in v19 has been run on a camera. **Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v18 (2026-12-08): the recorder library check fixed

**What the v17 runs showed (two testers, one 24p NTSC camera and one 25p PAL camera):**

- **Test 22 (crop, squeezed):** stripes on both cameras. The camera core's output stops near line 100 of every frame (`Lost CAMOUT_V`, then `S-Ele Refresh!`, every 8 frames). Recording still works.
- **Test 24 (full frame, squeezed):**
  - **PAL camera:** the first live full-frame scene from an A7 III. Only the top of each frame is rewritten: 1,492 lines in the left half and about 1,516 in the right half, out of 2,160. Below that, the left half holds a stale picture and the right half repeats its top.
  - **24p camera:** froze when movie opened and hung on Record until the camera restarted.
- **Tests 23, 25, 26 and 27 refused with `libmpr: NOT the 4.04 file`, and that was a bug in the kit.**
  - `libmpr.so` has text relocations (`DT_TEXTREL`): 160,655 of its relocations land in its code, so the loader adds the library's load address to those words.
  - The four pages the helper checks therefore never match the file in RAM.
  - Relocated at the camera's address (`0x0744e000`), the file gives exactly the four hashes both cameras printed. No relocation touches a site.

**v18:**

- The helper takes the load address off the 455 relocated words of those pages (listed from the file's own relocation table) before it hashes them.
- The emulator's model camera now holds `libmpr.so` relocated, as a camera does. Against it, v17's dump library prints the cameras' four hashes and refuses, and v18's prints `SAME` (568 checks).
- No patch byte changed.
- **The "no restart" bit can outlive a battery pull.**
  - Every test sets bit 0x40 of the firmware's switch for its picture check, so that a failed check does not restart the camera.
  - On both cameras the bit came back set after battery pulls while every other byte was stock. Why is not known yet.
  - `put back` clears it. A step that finds it set on an otherwise stock camera now prints a `NOTE:`.
  - The tester steps ask for a put back at the end of every part, and a last check that the bit stays cleared after a power-off and a battery pull.

Tests 23 and 26 contain test 22, and tests 25 and 27 contain test 24. So their picture will look like those tests did. They tell us whether the camera **records** a 3456 x 2304 or 3840 x 2560 file. On a 24p (NTSC) camera, skip 25 and 27.

v18 ran on one camera (see v19 above). K2_TEST.md now describes v19.

### Kit 2 v17 (2026-12-07): six open-gate tests (test 20 withdrawn)

**Test 20 is withdrawn.** It may already have run on a camera. After it was published, the camera core (the picture processor after the front end) was emulated register by register, and that found two places where test 20's values for it were wrong (`bionz_x_map` BX-F004, BX-F013). v17 has no library and no launcher for test 20. The helper keeps its level so that a dump still names its bytes.

| | Squeezed into 3840 x 2160 | Recorded at 3456 x 2304 | Recorded at 3840 x 2560 |
| --- | --- | --- | --- |
| **1.185x crop** (16:9 sensor height, 3:2 width) | test 22 | test 23 | test 26 |
| **Full frame** (4036 sensor rows) | test 24 | test 25 | test 27 |

- **test 22: the crop, squeezed.** Test 20's sensor window, front end and timing. The camera core's two records (672 words each) come from a register-level composite of the camera's own crop mode: every width at that mode's value, every height at full frame. The composite is checked word by word in the camera-core emulator. The Rc engine's input is 3912 x 2376 in two strips of 2048.
- **test 24: the full frame, squeezed.** Exactly v16's test 21 bytes. A dump after it says `READY (test 21 applied)`.
- **tests 23 and 25: recorded at 3456 x 2304 (exact 3:2).** These change every place in the 4.04 program that holds the 4K recording size: 100 bytes of av-cam (the encoder's channel and AVC tables, rows 0 to 5 and 37 to 42, and two immediates) and 9 bytes of the recorder library `libmpr.so` (its picture and track sizes, the sample description's width check, and its size allow-list). `libmpr.so` is mapped in the very process the helper runs in. The helper finds it in `/proc/self/maps`, checks it against the 4.04 file (its ELF header and the four pages holding the sites), writes each site with `mprotect` (read-write-execute for that page, then back to read-execute) and flushes the instruction cache. The pages become the process's private copy, so this is RAM only.
- **tests 26 and 27: recorded at 3840 x 2560.** Tests 22 and 24 plus:
  - the camera core's post-scaler set to 2832 lines per strip, which is 61 words per record (the emulated pipeline moves all 40 size halves per record and leaves none behind);
  - 50 bytes of output size;
  - 4 bytes of `libmpr.so`;
  - 18 bytes of the memory manager `dmm.ko`'s parsed frame table. Five 3840 x 2560 frames of 9.83 MB fit its 48 MiB block; six do not. So the table gets five, and the sixth unit's key ends the group. The camera core's own unit grows to 0xA9E000.

  That table is in the kernel module's `.bss`. The helper reads the address from `/sys/module/dmm/sections/.bss`, then walks the kernel's own page table (read-only, through `/dev/mem`) after checking that the table is where it should be. It writes only bytes that still hold the 4.04 file's values. Because dmm.ko reads that table when a movie mode first opens, these two tests must run after a fresh power-up, in a stills mode, before movie.

If `libmpr.so` or `dmm.ko` cannot be reached, their blocks read `NOT REACHABLE`. The tests that leave them stock still run, and the tests that need them write nothing.

What is and is not established:

- Every site was read in the 4.04 files. The helper was run in the camera emulator (564 checks): all six tests on both TV systems, put-back, every refusal, an unreachable or different `libmpr.so`, an unexpected kernel page table, a foreign table record, and failures part-way through (all rolled back).
- **Not known:** where the encoder's start argument (input width, height and pitch) is written. The camera core's log prints it, so a dump after a recording shows it. Also not known: whether the 4K movie mode keeps all six recording frames at once. The dump now copies dmm.ko's own status files (`/proc/udm`) to tell.
- The kernel page table's address (`0x104000`) is inferred from the kernel's layout, not read on a camera. If it is wrong, tests 26 and 27 refuse and write nothing.
- Nothing in v17 has been run on a camera.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v16 (2026-12-01): the 1.185x crop and the full height

**Test 20 below is withdrawn in v17.**

**v16, after the v15 run.** Tests 18 and 19 ran with a live, steady picture and none of the stall messages of the earlier tests: the link generator's window for the image generator was the cause of the freeze, and a taller frame runs when every frame and window of the front end's chain is raised. They add 92 rows (2.7 %), so the picture looks like stock; they were never an open-gate test.

Two tests that can show an open-gate picture:

- **test 20, the 1.185x crop (3:2 at the 16:9 height).** The firmware has its own 1.2x crop mode (drive 0x13, 59.94 system only, 5056 pixels wide, 59.94p). Compared register by register with the 4K full-frame mode it differs in widths (window widths, strides, port widths, the camera core's strip widths, the first scaler's horizontal step 6281 -> 5238) and in heights and timing. Test 20 takes the crop mode's widths and keeps the full-frame heights and timing:
  - sensor: 0x0001 = 24 and 0x023c = 109 (the two registers that differ between the two modes outside the vertical window);
  - front end: window widths 762 / 818 -> 634 / 657 (units of 4 pixels), stride 6080 -> 5056, port widths, the drive table's widths; cycles, event positions and the transfer list stay (the sensor's line time stays the full-frame mode's);
  - camera core: 126 words of the key 0x0a record and 157 of the key 0x19 record;
  - the firmware's own set-up code, run in an emulator, writes exactly these values in all 56 list registers that change (24p and 25p); 8 more are derived by code.
  - The file stays 3840 x 2160, the 3:2 picture stretched 1.187 across it; de-squeezed in post it is 3240 x 2160.
- **test 21, the full height with the whole chain.** Test 2's sensor window (4036 rows from row 61) and records, the pair at the stock frame time (707 / 2030, PAL 696 / 2030), every list, the three ports at 4061 lines (6080 x 4061 = 24.7 MB of the 25.17 MB block), the drive table and the link window, all + 624. Squeezed 1.185. The earlier +624 tests were all run before the front end's tables were known.

What is and is not established:

- The crop mode's numbers are the camera's own, and the emulated set-up confirms the patches land. That a mix of the two modes works is untested. About 104 differing register halves are kept at the full-frame value by judgement (cycles, event positions, line counts), and about 10 words and registers were not understood (listed in `modding/CROP_OG_M3.md`).
- The test 21 line rate is 15 % (PAL 18 %) above any stock mode's.
- Nothing here has been run on a camera.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v15 (2026-11-28): the link generator's window (the freeze)

**v15, after the v14 run.** Tests 16 and 17 stood still exactly like tests 12 to 15: the link generator at line 156, column 53. So the sensor window is not the cause, and the reading given for v14 ("the frame is late") was wrong.

This time the front end's set-up code was followed from the mode change to the register writes, and run in an emulator that logs every register it writes (1,324 for 4K 24p). That gave a rule and one place where the tests break it.

1. **The rule.** Each generator of the front end opens a window for the next one, and the window is exactly as many lines long as the next generator's frame. This holds in 148 of 148 places in the 24 stock tables.
2. **The break.** Tests 9 to 17 made every frame and every window 92 lines longer, except the link generator's window for the image generator. That window is not in the main register lists. It is written from a separate list, chosen by the "sync mode", which no test had changed.

   | From → to | Stock 4K | Tests 9 to 17 | Tests 18 and 19 |
   | --- | --- | --- | --- |
   | receiver → link | window 3506 = frame 3506 | 3598 = 3598 | 3598 = 3598 |
   | link → image | window 3442 = frame 3442 | **3442 against 3534** | 3534 = 3534 |
   | image → output | window 3437 = frame 3437 | 3529 = 3529 | 3529 = 3529 |

3. **It gives the stall position with no free number.** The image generator gets 3442 of its 3534 lines in the first frame and the last 92 when the window opens again at line 64 of the second: 64 + 92 = 156. Test 11 stood at the opening itself, link line 64 with the image generator at line 3442.

The two new tests:

- **test 18** = test 12 with the window's last line raised from 3505 to 3597: four words (both channels, in the lists of sync modes 1 and 3). The camera's log shows 4K movie running in sync mode 1.
- **test 19** = test 14 (test 12 + the drive table's twelve heights) with the same four words.

What is and is not established:

- The rule and the unraised register are read from the firmware. That the image generator counts only while the window is open is inferred from the numbers. Two earlier readings of the same numbers were wrong (v13, v14).
- The emulated set-up of tests 18 and 19 leaves no 4K line count at the stock value, on 24p and 25p, apart from two crop registers of a block the 4K movie mode does not run. The generator now refuses to build a design that fails this check.
- The emulation covers the mode set-up, not the per-frame calls.
- **Not explained:** the 12 black rows at the bottom of the frozen frames, and the fine red-blue row stripes (they were there in test 16, which wrote the stock sensor block registers).

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v14 (2026-11-28): the sensor window (not the cause)

**v14, after the v13 run.** Tests 14 and 15 stood still exactly like tests 12 and 13: the link generator at line 156, column 53, in every print. So the drive table is not the cause, and the reading given for v13 ("the image stage ends each frame 92 lines short") was wrong.

What the logs and the frozen clip show instead:

1. **Nothing is short of lines.** The frozen clip is one complete sensor frame: no noise band, white picture to row 2147, then 11 clean black rows.
2. **The link and image generators run locked to the pixel** (link 53 columns ahead). In test 11 and in tests 12 to 15 the image generator's line is the link generator's line + 3378.
3. **So the link generator was restarted after 3442 of its 3597 lines,** with the sensor's frame still arriving, 155 lines before its end. The image stage went on, finished its 3533 lines at the new link line 155, and then missed its own start: the stall.
4. **The restart is on time; the frame is late.** The firmware asks every stage to start once per frame at a fixed time. In stock the input frame is over by then.

Why the frame is late: every test since test 3 writes the sensor's block registers `0x2c / 0x2e / 0x12` as 0 / 21 / 27 with a first row of 327. That is the full-height stills setting, chosen because it had run on a camera. In every stock mode the sensor skips `0x2c` × 82 rows and the window starts less than 164 rows later; the stock 4K mode reads 45 rows before its window, the tests read 327. If each of those rows costs a line time, the tests' frame ends 374 lines later than stock's, and stock's ends 219 lines before the restart.

| Step | Sensor window | Block registers | Rows before the window |
| --- | --- | --- | --- |
| stock 4K | rows 373 to 3784 | 4 / 17 / 23 | 45 |
| tests 3 to 15 | rows 327 to 3830 | 0 / 21 / 27 | 327 |
| test 16 | rows 329 to 3832 | 4 / 17 / 23 (stock) | 1 |
| test 17 | rows 281 to 3784 | 2 / 19 / 25 (the stock rule's values) | 117 |

- Everything else in both tests is test 12. Both first rows keep the stock row phase.
- That each row before the window costs one line time is not checked on a camera. If a test stands still, the link generator's line in the status print says how late its frame still is.
- The same three registers are the one named candidate for the fine red-blue row stripes in every test clip since test 3.
- **Not explained:** the 11 black rows at the bottom of the frozen frame.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v13 (2026-11-27): the drive table (not the cause)

**v13, after the v12 run.** Tests 12 and 13 froze the picture after one frame. The camera stayed responsive and the dumps were taken in that state.

What v12 was for worked: the log no longer has `Lost CAMOUT_V`, `Ofmt_Mwrap::Deactivate() status wait failed` or `S-Ele Refresh`, the refresh counter is 0, and the write ports reach the end of a 3529-line frame. The new fault, the same in both tests:

1. The first frame passes every stage of the front end.
2. In the second frame the image generator does not start. Its start request stays pending.
3. The link generator before it stands at line 156.
4. Error interrupts of both input channels come once per line (`camIntHandler1: fact=c0`).
5. The output side keeps running and sends the stored frame again and again.

The image stage starts at link line 64, and 156 = 64 + 92, the rows the tests add. So the image stage ends the first frame 92 lines short and finishes it with the next frame's first lines, missing its own start. The log of test 11 has the same thing from the other side: a status print with the image generator standing at line 3442 of 3533 while the next frame's link generator is at line 64.

The front end's drive table is the one front-end table tests 12 and 13 left at the stock height: crops of 3392 lines and an output size of 3437 lines per strip, where every list says 3484 and 3529. That it is what holds the 92 lines back is by elimination, not read from code.

| Step | What it changes |
| --- | --- |
| test 14 | test 12 plus the drive table's twelve heights raised by 92 (the words of test 10) |
| test 15 | test 12 plus ten of them: the two inner-window heights (3376) stay stock |

- Test 10 changed the same twelve words and showed a brightness step between the two strips. It still had the stock ports and the restart of every frame, so it says nothing about the stall. Test 15 is there to see whether the two inner heights made that step.
- If both tests stall, the status print gives the link generator's line again: 156 means the drive table is not it.
- **Still open:** fine red-blue row stripes in every test clip since test 3.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v12 (2026-11-27): the frame-memory ports

**v12, after the v11 run.** Test 11 (the lines sent 2.7 % faster) recorded the same frame as test 9: picture to row 2119, noise below. So the line period was not the cause, and the time budget given for v11 is withdrawn. It was a coincidence of two numbers, one of them from a row-to-line conversion that was off by nine lines.

The dump's copy of the camera's own log worked this time, and the log names the cause. With a test applied the firmware writes, for every frame:

1. error interrupts in the camera core (`camIntHandler1: fact=100000`), none of which appear in the stock log;
2. `Lost CAMOUT_V … sgc2[hq:0x05f7 vq:0x0d6a]`: the camera core gives the frame up at line 3434;
3. `Ofmt_Mwrap::Deactivate() status wait failed !!!`: the front end's output stage cannot close its memory reader;
4. `S-Ele Refresh!`: the retry that shows as stutter.

Its status print shows the front end's output-format generator resting at line 3437 while the transfer generator still runs. 3437 is the line count of the front end's three frame-memory port entries (two write ports, one read port). Tests 9 to 11 raised every other count in the front end to 3529 and left these three stock, because it was not known whether movie mode uses them. The log shows the ports started and running.

| Step | What it changes |
| --- | --- |
| test 12 | test 11 plus the three port entries at 3529 lines |
| test 13 | test 9 plus the same three entries (the stock line period on a 59.94 camera; on a PAL camera the same bytes as test 12) |

- The memory behind the ports is block 0x324 of the camera core's memory manager. The settings file gives it 0x1800000 bytes, which is 4139 lines of 6080 bytes; 3529 lines need 21.5 MB of the 25.2 MB. If that were wrong the firmware would log `DfeCamAif… memSize…<rawSize…`, and the dump would show it.
- **Still open:** fine red-blue row stripes in every test clip since test 3.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v11 (2026-11-27): the line period (withdrawn)

**v11, after the v10 run.** Test 9 removed the black bar and the strip under it in every frame. So the front end's stock frame was what caused them.

The test 9 frame then ran out of time. The front end sends the frame one line every 11.6 µs and starts 1.64 ms after the frame start, so 3,451 lines fit before the next frame begins. The clip shows 3,453 arrived; test 9 asked for 3,518. The last 40 rows of the recorded frame were never written and show stale memory as coloured noise. Stock has only 25 lines to spare, and the design had kept the stock line period on purpose since v6.

| Step | What it changes | What it tests |
| --- | --- | --- |
| test 11 | test 9 with the line period at 814 instead of 836, in the camera core's timing pair and in the front end's transfer list. The 3,518 lines then end 0.30 ms before the next frame, as stock's do. On a PAL camera test 9 already holds that value (801): the same bytes. | whether the missing rows were only a matter of time, and whether the stutter goes with them |

- **The log copy is corrected.** v10's dump found both areas of the camera's own log where the kit computed them, then refused to copy them: it required a header word that changes while the camera runs. v11 checks the marker, the start address and the size.
- **Test 10 is withdrawn.** It made the picture darker and put a brightness step between the left and right halves.
- **Still open:** fine red-blue row stripes in every test clip since test 3. They have another cause.
- **A limit this run showed:** the whole sensor height at 24p needs lines about 15 % shorter than stock, which is below what the front end's lists allow (761 words per line). Full open gate will need a longer frame time or a further change there.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v10 (2026-11-27): the front end

**v10, after the v9 run and a trace of the picture path.** Tests 7 and 8 recorded test 3's frame again, so neither the timing pair's line count nor the sensor's row count moves the cut.

The trace found a stage that none of the eight tests had written. The picture goes sensor → front end → camera core. The front end is programmed from its own register lists for each drive mode, and for 4K full frame those still describe the stock frame: 3436 lines per frame, of which 34 head lines and 3392 picture lines. Its transfer generator holds the stock timing pair. A camera core that asks for a taller frame gets the next frame's dark head lines and then the top of the picture again, which is the bar and the strip in every clip.

| Step | What it adds | What it tests |
| --- | --- | --- |
| test 9 | test 3 plus the front end's lists: 43 line counts + 92, two frame totals, the transfer cycle (45 register fields per TV system) | whether the front end's stock frame is what cuts the picture |
| test 10 | test 9 plus the front end's geometry table (12 height words + 92) | whether a later stage takes the picture height from that table |
| log (`dfelog`) | four bits of one flag byte: the firmware's own status print for its front end | what the front end really runs, stock and with a test |

- Tests 9 and 10 set the no-restart bit and the log themselves, so each is one session.
- The dump now copies the camera core's own log lines out of RAM. That is where the status print goes, and where the firmware writes why it refreshed a frame.
- Not known before the run: whether the front end accepts the taller frame at all. If it does not, the camera may show no picture until the battery is taken out.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v9 (2026-11-27): which count has a twin

**v9, after the v8 run.** Test 6 (test 3 with the first sensor row at 281) recorded the same frame as tests 3 and 5: picture rows 0 to 2136, black to 2155, four strip rows. So the first row does not matter, and the reading that the last sensor row is pinned is wrong.

Four clips (tests 3, 4, 5, 6) now agree on one count: the stream holds the stock 3426 head lines plus half the added rows. That is the same number as (our line-pair count + the stock line-pair count) − 10 lines: 1764 + 1718 − 10 = 3472 for test 3, 1796 + 1718 − 10 = 3504 for test 4. One new count plus one stock count. Two things were always raised by that same amount, so either could be the one with a stale twin:

| Step | What is doubled | Whole frame if |
| --- | --- | --- |
| test 7 | the timing pair's line count: 1810 instead of 1764 (period 815 / 781 to keep the blank) | a stock copy of that count is still used somewhere (1810 + 1718 − 10 = 3518 lines) |
| test 8 | the sensor's row-count register: 1798 instead of 1752 (3596 rows from row 327) | a second sensor row count stays at 1706 (1798 + 1706 = 3504 rows) |

Each is otherwise test 3. If neither gives a whole frame, the measured last row of each clip still says which of the two moves it.

A second tester's test 6 run could not be used: `norestart` was not run, so the camera restarted in movie mode and the dump reads stock.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v8 (2026-11-27): the first row

**v8, after the v7 run.** Test 5 (test 3 plus the size row) wrote cleanly and recorded the same frame as test 3: picture rows 0 to 2136, black to 2155, four strip rows. The refresh loop ran as before (129 retries). So the size row does not set the last row, and that idea is closed.

What all three measured clips share: the valid picture ends at the stock last sensor row (3785). Each test starts half the added rows higher and asks for all of them, and only the rows gained at the top arrive. **Test 6** is test 3 with the first row moved up by the whole 92 rows (281 instead of 327; one byte differs from test 3). Rows 281 to 3785 are exactly the 3504 rows its records expect.

- If the frame is whole (picture to row 2159, no band): the last row is pinned, the rest of the design is sound, and what is left is finding what pins it. Until then about 314 extra rows are available above the stock window (picture about 3690 rows).
- If it ends early again: only half of the row-count change takes effect, and the row-count register is the thing to look at.

A second tester's test 5 run could not be used: the camera was at 30p (the dump shows the 4K 30p crop window, 2830 rows from row 665), which is a different drive mode that the tests do not touch, and `norestart` was not run.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v7 (2026-11-27): the size row

**v7, after the v6 run.** Test 3 (92 more rows, line period stock) still stutters, so the shortened line period is cleared. The tester's camera clips gave the next clue. Each recorded frame ends early: picture, a black band, then the top rows of the picture again.

| Clip | Picture rows (of 2160) | Black rows | Top-of-picture strip |
| --- | --- | --- | --- |
| test 3 (+92 rows) | 0 to 2136 | 2137 to 2155 | 2156 to 2159 |
| test 4 (+156 rows) | 0 to 2117 | 2118 to 2133 | 2134 to 2159 |

Both match one rule to the row: the picture is valid for the stock crop plus **half** the added rows. Every test moves the first sensor row up by half the added rows, so the valid data ends at the same sensor row as in stock. The rows asked for below it do not arrive, and the short frame is what the refresh loop reacts to.

The camera staged every window register the tests set, and the register list holds no other one. So the last row is set from something else. The camera core's size row for this drive still says 3376 picture rows; every test so far left it stock. **Test 5** is test 3 plus that height (3376 → 3468) in three places: the ROM size row, the runtime entry, and the two read-out time words the firmware derives from it (6302 → 6474, taken from an emulation of the firmware's own table build). That the size row is the cause is an inference from the measurements, not a traced code path.

Checked before building: three other words of that read-out row hold live values on a camera (3564, 2376, 4283 in both testers' stock dumps), which the emulation does not produce. The helper's blocks cover only the two words that change; a block over the whole row would have made every step refuse.

**Tester steps: [K2_TEST.md](K2_TEST.md).** The answer is in the clip: picture down to row 2159 means the size row was it.

### Kit 2 v6 (2026-11-27): the line count alone

**v6, after the timing read.** The first tester ran v5 (59.94 system): three dumps with the dial on movie.

| | Stock | Test 4 (+156 rows) | Test 2 (+624 rows) |
| --- | --- | --- | --- |
| Output sync after frame start | 22.491 ms | 22.502 ms | 22.538 ms |
| Refresh count in about 10 s | 0 | 86 | 115 |
| The sequence's two frame counters | equal | one apart | one apart |
| On screen | normal | stutter | stutter, top strip of the picture at the bottom |

So the output sync does not follow the picture height, and the idea that it arrives too late is wrong. A second tester (50 system) ran v4 in full: test 4 stuttered with either switch, and test 2 with the refresh loop off froze the camera hard (battery pull). **Do not use `nocheck` with test 2.**

What is left: tests 2 and 4 change the line count of the second cycle pair and shorten its line period in the same step. v6 redefines **test 3** to change the line count only: 92 more rows, pair 836 / 1764, which still fits the frame with the stock period on the 59.94 system. If that runs clean, the shortened period is what the camera cannot take, and full height at 24p would need a longer frame instead. If it stutters too, the line count itself (or the record heights) is the problem. The 50 system has no room for such a step.

All eight libraries were rebuilt (the design header changed); only test 3 behaves differently.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v5 (2026-11-27): the timing read

**v5, after the fourth run.** The first tester ran v4 (test 4 only; test 2 was refused because put back was skipped). The switch byte held its value. With the forced restart off the camera stayed on and stuttered. With the refresh loop off the picture was jittery and very dark. The dump shows the loop's "lost output sync" path did run. So the loop is not a false alarm: the output sync of each frame is stamped in a different frame than the firmware expects, and with the loop off the per-frame sequence (exposure among it) runs out of step.

The dumps also showed that the imaging pipeline stops when USB starts, and that the firmware's time stamps of the last frame stay in memory. So a dump taken with the dial left on movie holds the timing of the last movie frame. v5 changes only the dump library (it also copies the imaging sequence's state objects) and the tester page: three dumps with the dial on movie, for stock, test 4 and test 2, give the position of the output sync in the frame at three heights. The other seven libraries are the v4 ones, byte for byte.

**Tester steps: [K2_TEST.md](K2_TEST.md).**

### Kit 2 v4 (2026-11-27): the refresh loop's switches

**v4, after the third run.** A second tester ran v3 on a 50-system (PAL) camera. Tests 2, 3 and 4 each wrote correctly and each showed the open-gate picture on the screen for about a second after the dial went to movie. Then the camera restarted itself at the same place as in the earlier run (`0x639357b0`), and was stock again. So with the timing pair matched, the picture path works at all three heights, and the line rate is not what stops it. What stops it is the firmware's output-sync refresh loop: something starts it every frame, and after ten retries in a row it forces the restart.

The firmware has two switches of its own for that loop, in one byte it reads every frame: bit 0x40 = retry but never force the restart, bit 0x02 = do nothing. v4 adds them as steps:

| Step | Launcher | Writes to RAM | What it does |
| --- | --- | --- | --- |
| no restart | `open_gate_norestart` | 1 bit | The loop keeps retrying; the camera stays on. The next dump reads how often it retried and whether its lost-sync latch was set. |
| no check | `open_gate_nocheck` | 1 bit | The loop is off. Shows whether the picture and the clip are good when it is left alone. |

Put back clears both. The dump now also copies the object holding that byte, the status byte that can start the loop, and the firmware's own time stamps of the sensor frame, the output sync and its stand-in. The application log copy of v3 came back empty on the camera (the ring holds no av-cam text), so it tells us nothing; it is still copied.

What is still not known is which of the loop's three triggers fires, and why. The v4 run is built to answer the first.

### What v3 changed (still in the kit)

**v3, after the second run.** On the first tester's camera, v2's test 1 (the sensor reads its whole height) ran with no fault. v2's test 2 restarted the camera when movie mode started. The dump taken right after the restart holds the fault in the kernel log: the firmware's own forced stop, `S-Ele Refresh ng force exception`, which it runs after ten failed attempts to restart a lost output sync. The restart reloaded the camera's program, so everything was stock again without a battery pull.

The firmware shows a likely cause. Test 2 made the front-end records 624 lines taller, but the camera core keeps its own cycle pair for that drive mode: a line count of 1718 line pairs (the stock 3426-line head plus 10) and a line period of 836. Test 2 left that pair stock, so the two halves of the pipeline disagreed about the frame. v3 moves the pair with the records. A taller frame in the same frame time needs a shorter line period, so the camera has to process lines faster than in any stock mode. Whether it can is what this run answers, which is why there are three heights.

**Tester steps: [K2_TEST.md](K2_TEST.md).** Everything is changed only in the camera's working memory (RAM). The put-back step, a restart, or a battery pull undoes it.

Each step is one service session that loads a small helper library on the camera (`windows/tools/camera_tests/K2_open_gate/helper/m3og.c`, built twenty-six times). The library is written to the service work partition at `/tmp/jiritsu/libJit.so`. The camera loads it, which runs the helper once. The kit then deletes the library. The helper writes its result to a RAM disk (`/tmp_network`; `/tmp/jiritsu` if that fails), from where it is read back and deleted.

| Step | Launcher | Picture rows | Squeeze | Line period (59.94 / 50 system) | Line rate above stock |
| --- | --- | --- | --- | --- | --- |
| stock | | 3376 | none | 836 / 823 | |
| test 2 | `open_gate_test2` | 4000 (full 3:2) | 1.185 | 726 / 696 | 15 % / 18 % |
| test 3 (v6) | `open_gate_test3` | 3468 | 1.027 | 836 / 801 | 0 / 3 % |
| test 4 | `open_gate_test4` | 3532 | 1.046 | 821 / 787 | 2 % / 5 % |

The other steps:

| Step | Launcher | Writes to RAM | What it does |
| --- | --- | --- | --- |
| dump | `open_gate_dump` | nothing | Kernel facts, the kernel log and the application log, where the imaging program `av-cam` sits in memory (checked against the 4.04 file), what every test byte holds, copies of the sensor, front-end and timing tables, and the state of the firmware's refresh loop |
| test 1 | `open_gate_test1` | 7 bytes | The sensor change alone: 4036 rows from row 61 instead of 3412 from row 373. Passed on a camera. |
| put back | `open_gate_putback` | the 4.04 bytes | Undoes any test |

Tests 2 to 4 each write three parts: the sensor window (up to 7 bytes), 65 words in each of the two front-end records, and the timing pair in three places (17 bytes: the table row the firmware reads, the copy it builds at start, and one byte it derives from the pair). The helper finds the camera's TV system from that copy and uses the matching row.

**Safety rules built into the helper:**
- It writes nothing unless the program header and two code ranges (96 KB) in memory equal the 4.04 file. The first 64 KB of the program are only reported, because they hold live data.
- Every byte of the six blocks it touches must hold either its 4.04 value or the step's target. One test over another is refused: put back first.
- It writes nothing if it cannot tell the camera's TV system from the camera's own drive table.
- It writes only where those two differ, reads each write back, and puts everything back on any mismatch.
- The read-only dump build contains no write call at all.

**Safety rules in the PC script:**
- Before a byte is sent, the guard refuses everything except READ_HASP, Jiritsu MOUNT/unmount, `SET_FILE_PATH` to listed paths, `GET_FILE2`, one `SET_FILE2` of the pinned library onto `/tmp/jiritsu/libJit.so`, and `FILE_DELETE2` of the library or the result.
- Each library is pinned by SHA-256 in `m3og.py`.

The test design (`og_m3_v2`) comes from the 4.04 firmware:
- The IMX410 register list sets each drive mode's vertical window (registers 0x0728–0x072B).
- The front-end record of the 4K full-frame mode holds 65 height fields and the vertical scaler step.
- The camera core's drive table holds the cycle pair. In every movie and live-view mode that has one, its line count covers the whole sensor frame and the pair fits inside the frame time. The new line periods leave the gap the 50 system leaves in stock.
- The firmware's own code, run in an emulator, programs the new window and builds the drive table from the new pair. The one extra byte it changes is written too.
- The twenty-six helper builds were run in an emulator against the 4.04 memory image: 457 checks, including both TV systems, roll-back, every refusal, the state v2's test 2 left, the two switch steps (one bit each, other bits kept, cleared by put back), and a full application log staying under the RAM disk's size.

What is not known: whether the pair is the only thing the camera core needs, and whether the front end keeps up with the shorter line period. If a test restarts the camera, the dump taken right after now includes the application log, where the firmware writes which check gave up.

On the A7 III so far: v1 confirmed the location and wrote nothing. v2 test 1 passed; v2 test 2 restarted the camera. v3 tests 2 to 4 (second tester, 50 system) each gave a picture for about a second, then the forced restart. v4 (first tester, test 4): no restart with the switch set, but a stuttering picture, and a jittery dark one with the loop off. v5 (first tester): the timing read worked, see the table at the top. v6 test 3 (first tester): still stutters; the clips show the picture valid for half the added rows only. v7 test 5 (first tester): the same frame as test 3, so the size row is not it. v8 test 6 (first tester): the same frame again, so the first row does not matter. The v9 tests 7 and 8 have not run yet.

Commands, from `windows` (after `setup.cmd`):

    .venv\Scripts\python.exe -I -B tools\camera_tests\K2_open_gate\m3og.py --selftest
    .venv\Scripts\python.exe -I -B tools\camera_tests\K2_open_gate\m3og.py test2 --dry-run
    .venv\Scripts\python.exe -I -B tools\camera_tests\K2_open_gate\m3og.py dump --go --firmware-shown 4.04

## Kit 1 v2: service-mode file check (done: `4.04 CONFIRMED` on the first tester's camera)

**Kit 1 v2 (2026-11-26).** The first run of kit 1 logged in to service mode, then its first file read answered `0x10000004`. The 4.04 firmware explains why. Every service file command mounts the camera's service work area (`/dev/nflasha6` on `/tmp/jiritsu`). Only Sony's own Jiritsu MOUNT command creates that folder, and kit 1 v1 never sent it, because the A7 IV kits it came from do not need it. v2 sends MOUNT before the reads and always sends the matching unmount afterwards. Short tester steps: [K1V2_TEST.md](K1V2_TEST.md). The [public USB file check](PMHOME_TEST.md) has already been done (`control_match`).

This is the first camera step of a study of the Sony A7 III (ILCE-7M3) firmware 4.04. The study's goals are open gate (full-height 3:2 video), the video encoder, and 10-bit recording.

**This kit writes no camera file, setting or memory.** For the length of the run, the camera's service work area is mounted, as Sony's own service software does. At the end it is unmounted and its folder removed.

It answers four questions before anything else is built for this camera:

1. Does the A7 III accept the USB service-mode login used by the A7 IV and A7S III kits?
2. Do its file-read commands answer?
3. Is the camera's software byte for byte the 4.04 update the study was made from?
4. Which memory configuration file is installed?

Everything later (memory reads, then any patch) depends on these answers.

## What it does

One USB session with the camera in Mass Storage mode:

1. It switches the camera to service mode and logs in. This uses the public procedure from Sony-PMCA-RE, the same as the A7 IV and A7S III kits.
2. It reads the product information (`READ_HASP`).
3. It mounts the service work area (Jiritsu MOUNT): this creates the folder `/tmp/jiritsu` and mounts `/dev/nflasha6` there.
4. It reads these files and compares each with the 4.04 update (size and SHA-256 checksum):

   | File | Why |
   |---|---|
   | `/usr/share/pmbp/DeviceInfo.xml` | known answer: if it differs, nothing more is read |
   | `/usr/lib/libJiritsu.so`, `/usr/lib/libsencore.so` | the service-mode libraries |
   | `/usr/codec/vcd_firmware.bin` | the video codec's firmware |
   | `/system/av-cam.bin` (18 MB) | the imaging and recording program |
   | `/setting/DmmConfig.bin` | memory configuration; may be missing |
   | `/proc/cpuinfo`, `/proc/iomem` | expected to come back empty |

5. It always unmounts the work area and removes `/tmp/jiritsu` (Jiritsu MOUNT, unmount form), even if a read failed.
6. It always ends with the stop request. The camera then leaves service mode; switch it off and on if it does not return to normal.

Only four service commands can be sent:
- `READ_HASP`;
- Jiritsu MOUNT, with exactly the mount and unmount payloads for the work area (never the memory card);
- `SET_FILE_PATH`, for the paths above only;
- `GET_FILE2`.

The script refuses anything else before a byte leaves the PC: write, delete, format, firmware, settings and memory commands. `selftest.cmd` shows this.

The settings backup is **not** read, because it would carry personal data. Large files are not saved, only their size and checksum.

## Before you start

1. The camera's menu must show **Ver. 4.04** (MENU → Setup → Version). On any other version, stop and tell us the version.
2. **USB Connection Mode: Mass Storage** (MENU → Setup → USB Connection). Note your current setting so you can put it back.
3. A charged battery and a memory card in the camera.
4. Unplug other Sony USB devices from the PC.

## Windows, once

1. Install Python 3.10 or later from python.org, with the "py launcher".
2. Run `windows/setup.cmd`.
3. Run `windows/selftest.cmd`. It needs no camera and must end with `0 failed`. It also prints every packet the real run would send.
4. Install the libusb-win32 driver for the camera with [Zadig](https://zadig.akeo.ie):
   - Connect the camera (Mass Storage), then in Zadig: Options → List All Devices, pick the camera, choose libusb-win32, Replace Driver.
   - The first run switches the camera to service mode, where it shows up as a new device, probably `054C:0336`. It does not stay there long enough to do this by hand. So beforehand, in Zadig: Device → Create New Device, any name, USB ID `054C` `0336`, libusb-win32, Install Driver.
   - `windows/list_devices.cmd` shows what Windows and libusb see. It sends nothing.

## macOS users

1. You must have python 3.10 or later (if you have Xcode Tools that works too, run xcode-select --install in terminal if you're unsure)
2. Run macos/setup.command by dragging it into your terminal window, running it directly from finder usually results in a ton of permissions errors.
3. Run macos/selftest.command the same way.
4. Run macos/list_devices.command the same way too.
5. Run macos/check_readonly.command. This runs kit 1 v2 (the service-mode file check).

## The run

1. Camera on, Mass Storage mode, connected.
2. Run `windows/check_readonly.cmd` and type the version the camera's menu shows (`4.04`).
3. On a first run it may stop with "EXPECTED on a first run: … no libusb driver yet". Leave the camera on and connected, do the Zadig step for the service device, and run again.
4. The end of the output shows the verdict: `4.04 CONFIRMED`, `NOT MATCHING: <files>` or `UNVERIFIED: …`.

## Please send back

The newest folder in `windows/camera_private` (zip it), and one line on what the camera's screen showed during and after the run. The folder holds:
- `transcript.jsonl` (everything printed and every USB exchange);
- `manifest.json` (results);
- the small files read.

Serial numbers are masked in the device listings.

## What is known so far (static analysis of the 4.04 update)

- The A7 III's service library holds the same login keys as the A7 IV's. Its file commands have the same command numbers.
- Its video codec is the A7 IV's codec family. The codec firmware has a complete 10-bit path, and the camera's encoder tables already contain 10-bit 4:2:2 rows that its menus never use.
- The sensor's 4K 24p full-width read-out takes about 25 ms. A full-height read-out would fit a 24p frame.

On the first tester's camera, the service-mode login and `READ_HASP` worked (kit 1 v1). The built-in PMHOME volume matches 4.04 (public USB file check). Kit 1 v2 confirmed 4.04 and the service file route. Kit 2 is the next step.

## Licence and credit

Copyright (C) 2026 Arcane Lantern — https://github.com/ArcaneLantern

Licensed under the GNU General Public License, version 3 only (GPL-3.0-only), with additional terms under section 7. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

If you use this work, or anything taken from it (code, designs, patch sites and values, helper libraries, findings), including a port to another camera:

- keep the copyright line and the link above, and the LICENSE and NOTICE files;
- credit **Arcane Lantern** with a link to https://github.com/ArcaneLantern, in your source, your README and where your program shows its legal notices;
- mark your changes, and don't present this work, or a work based on it, as your own original work or claim copyright in it;
- keep the licence: a work based on this one stays GPL-3.0-only with the NOTICE terms, so it can't be relicensed (MIT, Apache or closed source);
- don't use the name Arcane Lantern, or our contributors' names, to promote your work or in its name: "based on Arcane Lantern's work" with the link is the credit to give.

Contributors keep the copyright in their own contributions (see NOTICE): thank you to slicey64 (brennan) for the first macOS layer, and to Maximapple for keeping the device serial number out of the session log. Not affiliated with Sony. This kit comes with ABSOLUTELY NO WARRANTY; patching a camera is at your own risk.

### Third-party code and what the kit carries

`windows/tools/third_party/sony-pmca-re` holds the unmodified USB transport files of [Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE) by ma1co (MIT licence), pinned by checksum (`PINNED.json`). The `CT1_usb_first_contact` scripts are the A7 IV / A7S III kits' guarded USB layer, copied with a licence header added and Maximapple's serial-number fix (`PROVENANCE.json`). No Sony firmware file is included. Kit 1 carries only sizes and checksums. Kit 2's helper (`m3og_design.h`, and the libraries built from it) carries the 4.04 contents of the small tables and code bytes it checks and changes (the sensor register list, front-end and camera-core records, timing rows, encoder tables, and the few recorder-library and memory-manager bytes of tests 23 and 25 to 27), plus checksums of two code ranges and 16 pages.
