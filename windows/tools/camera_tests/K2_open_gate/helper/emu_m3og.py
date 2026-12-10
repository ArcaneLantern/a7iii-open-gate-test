# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""Run the built kit-2 helper libraries (32-bit ARM code) in Unicorn against a model camera, and check every level.

    python -I -B emu_m3og.py                 all scenarios against the real 4.04 av-cam.bin (a7m3_map/work/extracted)
    python -I -B emu_m3og.py --show dump     print the dump's result text

The model camera: physical memory with av-cam.bin at 0x035C6000 (its reservation up to 0x048C6000 zero-filled), a
kernel-log ring at 0x035A5000, an application-log ring at 0x03524FC0 and the two areas of the log module's buffer that
hold the camera core's lines (subsystem 3, areas 1 and 3, with the module's headers); the runtime drive table rows of the 4K
full-frame drive filled in for one TV system (they are zero in the file); /dev/mem served by pread64/pwrite64; a small
/proc and /sys; /tmp_network (RAM tmpfs) and /tmp/jiritsu.
v17: the process the helper runs in (im.elf) has libmpr.so's text mapped read-execute at 0x0744e000 (run 14's
/proc/self/maps); a write there faults unless the helper made the page writable with mprotect first, and every page must
be read-execute again when it returns. dmm.ko's .bss sits at a vmalloc address given by /sys/module/dmm/sections/.bss;
the kernel's first-level table at phys 0x104000 maps it through a second-level table onto scattered physical pages, and
one of the two record blocks straddles a page boundary.
v18: libmpr.so has text relocations (DT_TEXTREL), so the model holds its text as the camera does: relocated at 0x0744e000
(R_ARM_RELATIVE words + base, R_ARM_ABS32 words + a made-up symbol address). Run 19 showed that the camera's pages
differ from the file for that reason alone (a7m3_map M3-F081); v17's model held the file's bytes and missed it.
The library is loaded as the dynamic linker would (PT_LOAD segments, R_ARM_RELATIVE relocations) and its DT_INIT_ARRAY
entries are called. Every system call the library makes is handled here; any other one fails the run.

v19 (run 21, a7m3_map M3-F085): two more libmpr blocks (the XAVC sequence's size table at 0x94f884, the movie resource's
width compare at 0x7bbf14) and a sixth identity page (0x94f000, no relocation in it). The dump copies three more memory
ranges and two more of dmm.ko's status files; the model checks that the driver's log and queue files are never opened.
"""
import hashlib
import io
import json
import struct
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_INTR, UC_MODE_ARM, UC_PROT_EXEC, UC_PROT_READ, UC_PROT_WRITE, Uc, UcError
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                               UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AVCAM = ROOT / 'work' / 'extracted' / 'a7m3_404' / '0700_part_image' / 'dev' / 'nflasha3' / 'av-cam.bin'
KEMCO = ROOT / 'work' / 'extracted' / 'a7m3_404' / 'update' / '0800_appli' / 'setting' / 'kemco.txt'
DESIGN = ROOT / 'modding' / 'designs' / 'og_m3_v2.json'
LIBMPR = ROOT / 'work' / 'extracted' / 'a7m3_404' / '0700_part_image' / 'dev' / 'nflasha15' / 'lib' / 'libmpr.so'
DMMCFG = ROOT / 'work' / 'extracted' / 'a7m3_404' / 'update' / '0800_appli' / 'setting' / 'DmmConfig.bin'
MPR_BASE, MPR_TEXT = 0x0744E000, 0xBCA000
KDM_BSS = 0x5F2A16C0                    # not page aligned: record block dmm_u3f1 (.bss + 0x13c908, 0x78 bytes) crosses a page
PGD, L2_PAGE = 0x00104000, 0x00300000   # first-level table; a page holding the second-level table (hardware half at +0x800)
DMM_PAGES = (0x00500000, 0x00403000)    # where the two .bss pages that hold the records sit (not adjacent)
LIBS = {n: HERE / ('libJit_m3og_%s.so' % n) for n in ('dump', 'test1', 'test2', 'test3', 'test4', 'test5', 'test6', 'test7', 'test8', 'test9', 'test10', 'test11', 'test12', 'test13', 'test14', 'test15', 'test16', 'test17', 'test18', 'test19', 'test20', 'test21', 'test22', 'test23', 'test24', 'test25', 'test26', 'test27', 'putback', 'norestart', 'nocheck', 'dfelog')}

BASE, STACK, STACK_SZ, RET = 0x10000000, 0x7E000000, 0x100000, 0x7F000000
AV_PHYS, AV_END, KLOG_PHYS, KLOG_LEN = 0x035C6000, 0x048C6000, 0x035A5000, 0x20000
ALOG_PHYS, ALOG_LEN = 0x03524FC0, 0x60040
MEM_BASE = 0x03162000                   # the model's memory starts just below the camera core's log areas
EEXIST, ENOENT, EBADF, EFAULT, ENOTDIR = 17, 2, 9, 14, 20


class Camera:
    """The model camera's memory and files."""

    def __init__(self, tmpfs=True, devmem=True, system='59.94', mpr=True, dmm=True, mpr_unrelocated=False):
        img = AVCAM.read_bytes()
        self.mem = bytearray(AV_PHYS - MEM_BASE) + bytearray(img) + bytearray(AV_END - AV_PHYS - len(img))
        self.mem_base = MEM_BASE
        klog = (b'<6>[    0.000000] Booting Linux on physical CPU 0\n<6>[    1.234567] wlan0: address 12:34:56:ab:cd:ef\n'
                b'<4>[    2.000000] liro: resume (WBI)\n')
        self.mem[KLOG_PHYS - MEM_BASE:KLOG_PHYS - MEM_BASE + len(klog)] = klog
        alog = (b'\x01\x02\x03\x00\x00[IMG] S-Ele Refresh!\n\xff\xfe\xfdLost CAMOUT_V now[vfc:5 frc:6], camoutv[vfc:4 frc:6]\n'
                b'net aa:bb:cc:dd:ee:01 up\n')
        a0 = ALOG_PHYS - MEM_BASE
        self.mem[a0 + 0x40:a0 + 0x40 + len(alog)] = alog
        # the log module's buffer: the subsystem header of the camera core (id 3) and its two areas, each with the
        # module's 0x24-byte header (data size at +8, data size - 1 at +12) and a few records
        cl = json.loads(DESIGN.read_text())['camera_log']
        sub = int(cl['subsystem_phys'], 16) - MEM_BASE
        self.mem[sub:sub + 12] = struct.pack('<III', 0x53425553, 3, cl['subsystem_total'])
        for key, text in (('first_lines', b'\x02\x00\x03\x00[DrvSgc0Start]mode4,syncMode0,H525,V2860,VdNum1 \x00\x00\x10\x00HVcyc: D0 20c0b2c T0 3430d6c T1        0 T2        0\x00'),
                          ('last_lines', b'\x02\x00\x03\x00Lost CAMOUT_V now[9524 9524], camoutv[9523 9524], sgc2[12 345]\x00\x01\x02lens 11:22:33:44:55:66 ok\x00')):
            p = int(cl[key]['phys'], 16) - MEM_BASE
            size = cl[key]['size']
            # as read from a camera (run 13): "RBUF", the data's address as av-cam sees it, the data size, a count that
            # runs down as lines arrive, start / write / start pointers, 0x24, 0
            start = int(cl[key]['phys'], 16) + 0x24 + 0x60000000
            self.mem[p:p + 0x24] = struct.pack('<9I', 0x46554252, start, size - 0x24, size - 0x25 - 0xA86, start, start + len(text), start, 0x24, 0)
            self.mem[p + 0x24:p + 0x24 + len(text)] = text
        # the runtime drive tables are zero in the file: the firmware builds them at start for the active TV system.
        # The model fills in what the helper reads: HMAX of both 4K full-frame slots, the cycle pair and the derived byte.
        tb = json.loads(DESIGN.read_text())['timing_blocks']
        if system is not None:
            t = tb[system]
            other = tb['50' if system == '59.94' else '59.94']
            row = int(t['runtime_pair_va'], 16) - 0x68 - 0x60000000 - MEM_BASE
            orow = int(other['runtime_pair_va'], 16) - 0x68 - 0x60000000 - MEM_BASE
            self.mem[row + 8:row + 12] = struct.pack('<I', 525)
            self.mem[orow + 8:orow + 12] = struct.pack('<I', 1)
            self.mem[row + 0x68:row + 0x70] = struct.pack('<II', *t['stock_pair'])
            self.mem[int(t['derived_byte_va'], 16) - 0x60000000 - MEM_BASE] = t['stock_derived_byte']
            self.mem[row + 0x50:row + 0x54] = bytes.fromhex(t['size_rt_stock'])
            a = int(t['readout_rt_va'], 16) - 0x60000000 - MEM_BASE
            row1c = bytearray(bytes.fromhex(t['readout_rt_stock']))
            row1c[6:12] = struct.pack('<3H', 3564, 2376, 4283)     # words 3 to 5 are live on a camera (both testers' stock dumps)
            self.mem[a:a + 0x12] = row1c
        self.system = system
        cmdline = ' '.join(ln.strip() for ln in KEMCO.read_text().splitlines()[1:] if ln.strip())
        self.files = {'/proc/cmdline': cmdline.encode() + b'\n', '/proc/version': b'Linux version 3.0.27 (simulated)\n',
                      '/proc/cpuinfo': b'Processor\t: ARMv7 Processor rev 1 (v7l)\nFeatures\t: swp half thumb fastmult vfp edsp vfpv3 vfpv3d16\nSerial\t\t: 0123456789abcdef\n',
                      '/proc/meminfo': b'MemTotal: 1 kB\n', '/proc/uptime': b'12.00 10.00\n',
                      '/sys/module/liro/parameters/adr': b'0x035c6000\n'}
        self.dirs = {'/sys/module/liro/parameters': ['adr'], '/tmp_network': [], '/tmp/jiritsu': ['libJit.so']}
        if not tmpfs:
            del self.dirs['/tmp_network']
        self.devmem = devmem
        self.created = {}
        self.fail_write_at = None
        self.writes = []
        # v17: libmpr.so's text in the helper's process, and the maps file that says where it is (long enough that the
        # helper reads it in several pieces; the libmpr line crosses a 4 KB boundary)
        self.mpr = (bytearray(mpr_file()) if mpr_unrelocated else bytearray(mpr_stock())) if mpr else None
        maps = b'00008000-0000d000 r-xp 00000000 fc:0f 12298      /usr/bin/im.elf\n'
        maps += b'04753000-0478c000 r-xp 00000000 fc:0f 26715      /usr/lib/libmprctrl.so\n'
        k = 0
        while len(maps) < 4096 - 30:
            maps += b'%08x-%08x rw-p 00000000 00:00 0 \n' % (0x05000000 + 0x1000 * k, 0x05001000 + 0x1000 * k)
            k += 1
        if mpr:
            maps += (b'0744e000-08018000 r-xp 00000000 fc:0f 26739      /usr/lib/libmpr.so\n'
                     b'08018000-0801f000 ---p 00bca000 fc:0f 26739      /usr/lib/libmpr.so\n'
                     b'0801f000-08046000 rw-p 00bc9000 fc:0f 26739      /usr/lib/libmpr.so\n')
        maps += b'08b07000-08b08000 r-xp 00000000 fc:0f 26796      /usr/lib/libmprdummy.so\n'
        maps += b'12077000-12082000 r-xp 00004000 fc:06 57         /tmp/jiritsu/libJit.so\n'
        self.files['/proc/self/maps'] = maps
        self.mprotects, self.flushes, self.fail_mprotect = [], [], False
        # dmm.ko: its status files, its .bss address, and the kernel page table that maps the .bss pages
        self.files['/proc/udm/dmm_rule'] = b'rule 0 (simulated)\n'
        self.files['/proc/udm/dmm_units'] = b'id 0x2d9 key 0x3f1 open 0 (simulated)\n'
        self.files['/proc/udm/dmm_units2'] = b'units2 (simulated)\n'
        self.files['/proc/udm/dmm_timer'] = b'timer none (simulated)\n'
        self.extra = {}
        if dmm:
            self.files['/sys/module/dmm/sections/.bss'] = b'0x%08x\n' % KDM_BSS
            pgd = bytearray(0x4000)
            struct.pack_into('<I', pgd, (0x60000000 >> 20) * 4, 0x0000041E)           # the linear map: a section, phys 0
            l2 = bytearray(0x1000)
            va0 = KDM_BSS + 0x13C480
            assert (va0 >> 20) == ((KDM_BSS + 0x13C980) >> 20)
            struct.pack_into('<I', pgd, (va0 >> 20) * 4, (L2_PAGE + 0x800) | 0x11)      # coarse table (domain bits set)
            pages = sorted({(KDM_BSS + 0x13C480) & ~0xFFF, (KDM_BSS + 0x13C980) & ~0xFFF})
            assert len(pages) == 2
            for va, ph in zip(pages, DMM_PAGES):
                struct.pack_into('<I', l2, 0x800 + ((va >> 12) & 0xFF) * 4, ph | 0x33)  # small page
            self.extra = {PGD: pgd, L2_PAGE: l2, DMM_PAGES[0]: bytearray(0x1000), DMM_PAGES[1]: bytearray(0x1000)}
            self.kdm_pages = dict(zip(pages, DMM_PAGES))
            for off, data in dmm_records():
                self.kva_write(KDM_BSS + off, data)

    def kva_write(self, va, data):
        for k, b in enumerate(data):
            v = va + k
            self.extra[self.kdm_pages[v & ~0xFFF]][v & 0xFFF] = b

    def kva_read(self, va, n):
        return bytes(self.extra[self.kdm_pages[(va + k) & ~0xFFF]][(va + k) & 0xFFF] for k in range(n))

    def mpr_diff(self):
        """{offset: byte} where libmpr's text in the process differs from the 4.04 file (compared page by page)"""
        if self.mpr is None:
            return None
        ms, out = mpr_stock(), {}
        for p in range(0, MPR_TEXT, 0x1000):
            if self.mpr[p:p + 0x1000] != ms[p:p + 0x1000]:
                out.update({p + k: self.mpr[p + k] for k in range(0x1000) if self.mpr[p + k] != ms[p + k]})
        return out

    def snapshot(self):
        return (bytes(self.mem), self.mpr_diff(), {k: bytes(v) for k, v in self.extra.items()})

    def untouched(self):
        return not self.writes and not self.mprotects

    def rd(self, phys, n):
        for base, b in self.extra.items():
            if base <= phys and phys + n <= base + len(b):
                return bytes(b[phys - base:phys - base + n])
        o = phys - self.mem_base
        if o < 0 or o + n > len(self.mem):
            return None
        return bytes(self.mem[o:o + n])

    def wr(self, phys, data):
        for base, b in self.extra.items():
            if base <= phys and phys + len(data) <= base + len(b):
                if base in (PGD, L2_PAGE):
                    raise AssertionError('writes the kernel page table')
                b[phys - base:phys - base + len(data)] = data
                return True
        o = phys - self.mem_base
        if o < 0 or o + len(data) > len(self.mem):
            return False
        self.mem[o:o + len(data)] = data
        return True


class Run:
    def __init__(self, lib, cam):
        self.cam = cam
        self.fds = {}
        self.next_fd = 3
        self.bad = None
        self.calls = []
        data = Path(lib).read_bytes()
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        elf = ELFFile(io.BytesIO(data))                              # no open file left behind (Windows deletes)
        hi = max(s['p_vaddr'] + s['p_memsz'] for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD')
        self.uc.mem_map(BASE, (hi + 0xFFFF) & ~0xFFFF)
        for s in elf.iter_segments():
            if s['p_type'] == 'PT_LOAD':
                self.uc.mem_write(BASE + s['p_vaddr'], data[s['p_offset']:s['p_offset'] + s['p_filesz']])
        for sec in elf.iter_sections():
            if sec.name == '.rel.dyn':
                for r in sec.iter_relocations():
                    if r['r_info_type'] != 23:                        # R_ARM_RELATIVE only: the library has no imports
                        raise AssertionError('relocation type %d' % r['r_info_type'])
                    a = BASE + r['r_offset']
                    v = struct.unpack('<I', self.uc.mem_read(a, 4))[0]
                    self.uc.mem_write(a, struct.pack('<I', (v + BASE) & 0xFFFFFFFF))
        dyn = {t.entry.d_tag: t.entry.d_val for t in elf.get_section_by_name('.dynamic').iter_tags()}
        self.init = []
        if 'DT_INIT_ARRAY' in dyn:
            for k in range(dyn['DT_INIT_ARRAYSZ'] // 4):
                self.init.append(struct.unpack('<I', self.uc.mem_read(BASE + dyn['DT_INIT_ARRAY'] + 4 * k, 4))[0])
        self.uc.mem_map(STACK - STACK_SZ, STACK_SZ + 0x1000)
        self.uc.mem_map(RET, 0x1000)
        self.uc.mem_map(0x6F000000, 0x10000)                          # scratch for the model's own strings
        if cam.mpr is not None:                                        # v17: libmpr.so's text, read-execute
            self.uc.mem_map(MPR_BASE, MPR_TEXT, UC_PROT_READ | UC_PROT_EXEC)
            self.uc.mem_write(MPR_BASE, bytes(cam.mpr))
        self.uc.hook_add(UC_HOOK_INTR, self.svc)

    def cstr(self, a):
        b = bytearray()
        while len(b) < 512:
            c = self.uc.mem_read(a + len(b), 1)
            if c == b'\0':
                break
            b += c
        return b.decode()

    def reg(self, r):
        return self.uc.reg_read(r)

    def svc(self, uc, intno, _):
        if intno != 2:
            self.bad = 'interrupt %d' % intno
            uc.emu_stop()
            return
        n = self.reg(UC_ARM_REG_R7)
        a = [self.reg(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)]
        try:
            r = self.sys(n, a)
        except Exception as exc:  # noqa: BLE001
            self.bad = 'syscall %d: %r' % (n, exc)
            uc.emu_stop()
            return
        self.calls.append((n, r))
        uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF)

    def sys(self, n, a):
        cam = self.cam
        if n == 5:                                                    # open
            path, flags = self.cstr(a[0]), a[1]
            fd = self.next_fd
            if path == '/dev/mem':
                if not cam.devmem:
                    return -ENOENT
                self.fds[fd] = ('mem', flags & 3)
            elif flags & 0x40:                                        # O_CREAT
                d = path.rsplit('/', 1)[0]
                if path in cam.created or path in cam.files:
                    return -EEXIST
                if d not in cam.dirs:
                    return -ENOENT
                if path not in ('/tmp_network/m3og_result.txt', '/tmp/jiritsu/m3og_result.txt'):
                    raise AssertionError('creates ' + path)
                cam.created[path] = bytearray()
                self.fds[fd] = ('out', path)
            elif flags & 0x4000:                                      # O_DIRECTORY
                if path not in cam.dirs:
                    return -ENOENT
                self.fds[fd] = ('dir', path, False)
            else:
                if flags & 3:
                    raise AssertionError('opens %s for writing' % path)
                if path not in cam.files:
                    return -ENOENT
                self.fds[fd] = ('file', cam.files[path], 0)
            self.next_fd += 1
            return fd
        if n == 6:                                                    # close
            return 0 if self.fds.pop(a[0], None) else -EBADF
        if n == 3:                                                    # read
            f = self.fds.get(a[0])
            if not f or f[0] != 'file':
                return -EBADF
            chunk = f[1][f[2]:f[2] + a[2]]
            self.uc.mem_write(a[1], chunk)
            self.fds[a[0]] = ('file', f[1], f[2] + len(chunk))
            return len(chunk)
        if n == 4:                                                    # write
            f = self.fds.get(a[0])
            if not f or f[0] != 'out':
                raise AssertionError('write to fd %d (%r)' % (a[0], f and f[0]))
            cam.created[f[1]] += self.uc.mem_read(a[1], a[2])
            return a[2]
        if n in (180, 181):                                           # pread64 / pwrite64 (offset in r4:r5)
            f = self.fds.get(a[0])
            if not f or f[0] != 'mem':
                return -EBADF
            off = a[4] | (a[5] << 32)
            if n == 180:
                b = cam.rd(off, a[2])
                if b is None:
                    return -EFAULT
                self.uc.mem_write(a[1], b)
                return a[2]
            if f[1] != 2:
                raise AssertionError('pwrite on a read-only /dev/mem')
            if cam.fail_write_at is not None and len(cam.writes) == cam.fail_write_at:
                cam.writes.append((off, None))
                return -EFAULT
            data = bytes(self.uc.mem_read(a[1], a[2]))
            if not cam.wr(off, data):
                return -EFAULT
            cam.writes.append((off, data))
            return a[2]
        if n == 217:                                                  # getdents64
            f = self.fds.get(a[0])
            if not f or f[0] != 'dir':
                return -ENOTDIR
            if f[2]:
                return 0
            out = b''
            for name in cam.dirs[f[1]]:
                nm = name.encode() + b'\0'
                rl = (19 + len(nm) + 7) & ~7
                out += struct.pack('<QqHB', 1, 0, rl, 8) + nm + bytes(rl - 19 - len(nm))
            self.uc.mem_write(a[1], out[:a[2]])
            self.fds[a[0]] = ('dir', f[1], True)
            return len(out)
        if n == 125:                                                  # v17: mprotect, libmpr.so's text only, page aligned
            if not (MPR_BASE <= a[0] and a[0] + a[1] <= MPR_BASE + MPR_TEXT and a[0] % 0x1000 == 0 and a[1] % 0x1000 == 0 and a[1] and a[2] in (5, 7)):
                raise AssertionError('mprotect %#x %#x %d' % (a[0], a[1], a[2]))
            if cam.fail_mprotect:
                return -13
            self.uc.mem_protect(a[0], a[1], UC_PROT_READ | UC_PROT_EXEC | (UC_PROT_WRITE if a[2] == 7 else 0))
            cam.mprotects.append((a[0], a[1], a[2]))
            return 0
        if n == 0xF0002:                                              # v17: cacheflush (ARM private call), libmpr.so only
            if not (MPR_BASE <= a[0] < a[1] <= MPR_BASE + MPR_TEXT):
                raise AssertionError('cacheflush %#x %#x' % (a[0], a[1]))
            cam.flushes.append((a[0], a[1]))
            return 0
        if n == 201:
            return 0                                                  # geteuid32: root
        if n == 20:
            return 1234
        if n == 118:
            return 0                                                  # fsync
        raise AssertionError('system call %d is not one the helper may make' % n)

    def go(self):
        for fn in self.init:
            self.uc.reg_write(UC_ARM_REG_SP, STACK - 0x100)
            self.uc.reg_write(UC_ARM_REG_LR, RET)
            try:
                self.uc.emu_start(fn, RET, count=200_000_000)
            except UcError as exc:
                self.bad = 'fault %s at pc %#x' % (exc, self.uc.reg_read(UC_ARM_REG_PC))
            if self.bad:
                break
            if self.uc.reg_read(UC_ARM_REG_PC) != RET:
                self.bad = 'did not return (pc %#x)' % self.uc.reg_read(UC_ARM_REG_PC)
        if self.cam.mpr is not None:
            # v17: libmpr's pages back in the camera; none may be left writable
            for a0, ln, _p in self.cam.mprotects:
                self.cam.mpr[a0 - MPR_BASE:a0 - MPR_BASE + ln] = self.uc.mem_read(a0, ln)
            for b, en, perms in self.uc.mem_regions():
                if MPR_BASE <= b < MPR_BASE + MPR_TEXT and perms != UC_PROT_READ | UC_PROT_EXEC and not self.bad:
                    self.bad = 'libmpr page %#x left with perms %d' % (b, perms)
        return self


def run(level, cam):
    r = Run(LIBS[level], cam).go()
    text = b''.join(bytes(v) for v in cam.created.values()).decode('utf8', 'replace')
    return r, text


def main():
    design = json.loads(DESIGN.read_text())
    stock = Camera().mem
    steps = design['steps']
    tb = design['timing_blocks']
    P = lambda va: (int(va, 16) if isinstance(va, str) else va) - 0x60000000 - MEM_BASE   # noqa: E731  (model offset of a VA)

    fe = design['front_end']

    def blocks(system):
        # [0:3] the list and the two records, [3:10] the seven timing and size blocks, then the front end's blocks
        t = tb[system]
        return [(P(0x646F0320), 5496), (P(0x63E0D798), 0x540), (P(0x63E12B98), 0x540),
                (P(t['rom_pair_va']), 8), (P(t['runtime_pair_va']), 8), (P(t['derived_byte_va']), 1),
                (P(t['size_rom_va']), 4), (P(t['size_rt_va']), 4), (P(t['readout_rt_va']) + 4, 2), (P(t['readout_rt_va']) + 0xE, 2)] + \
               [(P(b['va']), b['len']) for b in fe['blocks']] + [(P(fe['system_blocks'][system]['va']), fe['system_blocks'][system]['len'])] + \
               [(P(b['va']), b['len']) for b in design['v17']['output_blocks']]

    def front_end_ok(mem, name, system):
        # every change of the step holds its new value; a step without front-end changes leaves those blocks stock
        ch = [c for c in steps[name].get('front_end', []) if c.get('system', system) == system]
        for c in ch:
            fmt = '<H' if c.get('size') == 2 else '<I'
            if struct.unpack_from(fmt, mem, P(c['va']))[0] != c['new']:
                return False
        if not ch:
            return all(bytes(mem[p:p + n]) == bytes(stock[p:p + n]) for p, n in blocks(system)[10:])
        return True

    def diff(m, ref=None):
        ref = stock if ref is None else ref
        return [i for i in range(len(m)) if m[i] != ref[i]]

    def in_blocks(offs, system='59.94'):
        return all(any(p <= o < p + n for p, n in blocks(system)) for o in offs)

    def sensor_ok(mem, name):
        return all(mem[P(s['va'])] == int(s['new'], 16) for s in steps[name]['sensor_sites'])

    def records_ok(mem, name):
        return all(struct.unpack_from('<H', mem, P(va) + 2 * w['word'])[0] == w['new']
                   for va, ws in steps[name]['records'].items() for w in ws)

    def timing_ok(mem, name, system):
        t, want = tb[system], steps[name]['timing'][system]
        pair = struct.pack('<II', want['H2'], want['V2'])
        return (bytes(mem[P(t['rom_pair_va']):P(t['rom_pair_va']) + 8]) == pair
                and bytes(mem[P(t['runtime_pair_va']):P(t['runtime_pair_va']) + 8]) == pair
                and mem[P(t['derived_byte_va'])] == want['derived_byte'])

    results = []

    def check(cond, what):
        results.append((bool(cond), what))
        print('%-4s %s' % ('pass' if cond else 'FAIL', what))

    if '--show' in sys.argv:
        _r, text = run(sys.argv[sys.argv.index('--show') + 1], Camera())
        print(text)
        return

    N_BLK = len(blocks('59.94'))
    N_MEM = 23 + N_BLK                                                # 23 read-only ranges (v19: + 3) + the blocks
    # 1. dump on a stock camera
    cam = Camera()
    r, t = run('dump', cam)
    check(not r.bad, 'dump: runs to the end (%s)' % (r.bad or 'ok'))
    build = design.get('build_id', '')
    check(len(build) == 32 and t.split('\n')[1] == 'build ' + build,
          'dump: the second line is the design\'s build id (build %s)' % build)
    check(all(build.encode() in p.read_bytes() for p in LIBS.values()),
          'all %d libraries carry the design\'s build id' % len(LIBS))
    check('VERDICT READY (stock)' in t and t.count('SAME as the 4.04 file') == 3 + 6 and t.count('  matches 4.04') == 16,
          'dump: LIRO header + 2 code ranges SAME, 16 image pages reported, verdict READY (stock)')
    check(N_BLK == 34 and 'tv system 59.94 (slot 28)' in t and t.count('  STOCK\n') == N_BLK + 8,
          'dump: TV system 59.94 found, %d av-cam blocks and the 8 libmpr / dmm blocks STOCK' % N_BLK)
    check(cam.untouched() and diff(cam.mem) == [], 'dump: memory untouched, no pwrite, no mprotect')
    check('libmpr text 0x0744e000 - 0x08018000' in t and t.count('SAME as the 4.04 file') == 3 + 6 and 'libmpr: the 4.04 file, reachable' in t
          and ('dmm .bss va 0x%08x page table 0x00104000 linear-map entry 0x0000041e  as expected; records dmm_u3ef at 0x%08x, dmm_u3f1 at 0x%08x'
               % (KDM_BSS, DMM_PAGES[0] | ((KDM_BSS + 0x13C480) & 0xFFF), DMM_PAGES[0] | ((KDM_BSS + 0x13C908) & 0xFFF))) in t
          and 'rule 0 (simulated)' in t and 'id 0x2d9 key 0x3f1 open 0 (simulated)' in t,
          'dump (v17): libmpr found in /proc/self/maps (read in pieces), its 6 identity ranges SAME; dmm.ko .bss found, page table checked, '
          'both record blocks translated; /proc/udm copied')
    check('units2 (simulated)' in t and 'timer none (simulated)' in t and 'dmm_log' not in t and 'dmm_global_que' not in t
          and 'dmm_local_que' not in t and all('== mem %s va' % n in t for n in ('enc_image_info', 'cc_unit_fail', 'cc_unit_slots')),
          'dump (v19): dmm_units2 and dmm_timer copied; dmm_log / dmm_global_que / dmm_local_que never opened; the three new ranges copied')
    check('0123456789abcdef' not in t and 'not copied by m3og' in t, 'dump: the cpuinfo Serial line is not copied')
    check('12:34:56:ab:cd:ef' not in t and 'xx:xx:xx:xx:xx:xx' in t and 'liro: resume (WBI)' in t, 'dump: kernel log copied as text, MAC address blanked')
    check('== alog' not in t and 'S-Ele Refresh!' not in t, 'dump: the kernel\'s application log (always empty on a camera) is no longer copied')
    check('== dir /sys/module/liro/parameters' in t and '= 0x035c6000' in t, 'dump: liro parameters listed with values')
    first = t[t.index('== camlog_first phys'):t.index('camlog area camlog_last')] if '== camlog_first phys' in t else ''
    last = t[t.index('== camlog_last phys'):t.index('== done')] if '== camlog_last phys' in t else ''
    check(t.count('  as expected') == 3 + 1 and t.count('  as expected, written up to 0x') == 2 and '..' not in last.split('== end')[0] and '[DrvSgc0Start]mode4,syncMode0,H525,V2860,VdNum1' in first and 'HVcyc: D0 20c0b2c T0 3430d6c' in first
          and 'Lost CAMOUT_V now[9524 9524]' in last and '11:22:33:44:55:66' not in t and 'lens xx:xx:xx:xx:xx:xx ok' in last,
          'dump: both areas of the camera core\'s log found by their headers and copied as text, MAC address blanked')
    check('DFELOG flag byte 0x00  front-end status print off' in t and '== mem dfe_flags' in t and '== mem dfe_img0' in t and '== mem dfe_trs_ntsc' in t,
          'dump: the status-print flag reads off; the front end\'s lists are copied out')
    camh = Camera()
    p0 = int(design['camera_log']['first_lines']['phys'], 16) - MEM_BASE
    camh.mem[p0 + 12:p0 + 16] = struct.pack('<I', 0x9599)               # the running count as the camera of run 13 held it
    rh, t2 = run('dump', camh)
    check(not rh.bad and '== camlog_first phys' in t2 and 'NOT AS EXPECTED' not in t2,
          'dump: a log area whose running count has moved (what v10 refused on a camera) is copied')
    camh = Camera()
    camh.mem[p0 + 8] ^= 0x10
    rh, t2 = run('dump', camh)
    check(not rh.bad and 'camlog area camlog_first' in t2 and 'NOT AS EXPECTED, not copied' in t2 and '== camlog_first phys' not in t2
          and '== camlog_last phys' in t2 and 'VERDICT READY (stock)' in t2,
          'dump with a log area header that is not as laid out: that area is not copied, the rest of the dump is unchanged')
    check(t.count('== mem ') == N_MEM and '== mem sgc1_param' in t and '== mem refresh_state' in t and '== mem timing_rt_ntsc' in t
          and '== mem cam_flags' in t and '== mem cam_status' in t and '== mem sync_stamps' in t and '== mem cam_core_state' in t and 'GUARD flag byte 0x00  refresh loop STOCK' in t
          and t.rstrip().split('\n')[-1].startswith('== done'), 'dump: %d memory ranges (new: SGC1 block, refresh state, timing blocks) and the done line' % N_MEM)
    check(list(cam.created) == ['/tmp_network/m3og_result.txt'], 'dump: result on /tmp_network (RAM)')
    # 1b. the first camera run: the first image pages hold live data. They are reported and the run goes on
    cam = Camera()
    for o in (0x200, 0x1004):
        cam.mem[AV_PHYS - MEM_BASE + o] ^= 0x5A
    r, t = run('dump', cam)
    check('VERDICT READY (stock)' in t and t.count('differs from 4.04 (live data, not required)') == 2 and t.count('== mem image_page') == 2,
          'live data in image pages 0 and 1: dump READY (stock), both pages reported and copied out')
    r, t = run('test2', cam_from(bytes(cam.mem)))
    check('DONE: ' in t and 'READY (test 2 applied)' in t, 'live data in image pages 0 and 1: test2 DONE')
    # 1c. a 50-system camera, and one whose slots are not recognised
    cam = Camera(system='50')
    r, t = run('dump', cam)
    check('tv system 50 (slot 27)' in t and 'VERDICT READY (stock)' in t and '== mem timing_rt_pal' in t, 'dump on a 50-system camera: slot 27, READY (stock)')
    pal_stock = bytes(cam.mem)
    for name in ('dump', 'test2'):
        cam = Camera(system=None)
        r, t = run(name, cam)
        check(not r.bad and 'tv system NOT RECOGNISED' in t and 'NOT READY (the TV system slot' in t and not cam.writes
              and (name == 'dump' or 'NOT DONE: the TV system slot' in t),
              '%s with no recognisable TV-system slot: NOT READY, nothing written' % name)
    # 1d. both camera-core log areas full of text (every byte printable): the result stays under the 1 MB tmpfs
    cam = Camera()
    for key in ('first_lines', 'last_lines'):
        p0, sz = int(design['camera_log'][key]['phys'], 16) - MEM_BASE, design['camera_log'][key]['size']
        cam.mem[p0 + 0x24:p0 + sz] = (b'camera core line 0123456789 ' * (sz // 28 + 1))[:sz - 0x24]
    r, t = run('dump', cam)
    size = sum(len(v) for v in cam.created.values())
    check(not r.bad and size < 1024 * 1024 and t.rstrip().split('\n')[-1].startswith('== done') and t.count('== mem ') == N_MEM,
          'dump with both camera log areas full: %d bytes, under the 1 MB RAM disk, done line present' % size)
    # 2. test 1 on stock
    cam = Camera()
    r, t = run('test1', cam)
    d = diff(cam.mem)
    sites = sorted(P(s['va']) for s in steps['test1']['sensor_sites'])
    check(not r.bad and 'DONE: ' in t and 'READY (test 1 applied)' in t, 'test1: DONE, then READY (test 1 applied)')
    check(d == sites and sensor_ok(cam.mem, 'test1'), 'test1: exactly the 7 sensor bytes changed, to the design values')
    mem = {'test1': bytes(cam.mem)}
    # 3. test 2 on top of test 1; then tests 2, 3, 4 on stock
    r, t = run('test2', cam_from(mem['test1']))
    check(not r.bad and 'DONE: ' in t and 'READY (test 2 applied)' in t, 'test2 after test1: DONE, READY (test 2 applied)')
    for n, name in ((2, 'test2'), (3, 'test3'), (4, 'test4'), (5, 'test5'), (6, 'test6'), (7, 'test7'), (8, 'test8'), (9, 'test9'), (10, 'test10'), (11, 'test11'), (12, 'test12'), (13, 'test13'), (14, 'test14'), (15, 'test15'), (16, 'test16'), (17, 'test17'), (18, 'test18'), (19, 'test19'), (20, 'test20'), (21, 'test21')):
        cam = Camera()
        r, t = run(name, cam)
        dn = diff(cam.mem)
        flags = [o for o in dn if o in (P(0x6433CD5E), P(int(design['status_print']['flag_va'], 16)))]
        dn = [o for o in dn if o not in flags]
        check(not r.bad and 'DONE: ' in t and ('READY (test %d applied)' % n) in t and in_blocks(dn),
              '%s on stock: DONE, READY (test %d applied); %d bytes changed, all inside the blocks' % (name, n, len(dn)))
        check((len(flags) == 2 and cam.mem[P(0x6433CD5E)] == 0x40 and cam.mem[P(int(design['status_print']['flag_va'], 16))] == 0x0F
               and 'NO FORCED RESTART' in t.split('after:')[-1] and 'front-end status print ON' in t.split('after:')[-1]) if n >= 9 else not flags,
              '%s: %s' % (name, 'also sets the no-restart bit and the four status-print bits' if n >= 9 else 'touches neither flag byte'))
        check(front_end_ok(cam.mem, name, '59.94'),
              '%s: the front end\'s lists and drive table %s' % (name, 'hold the %d design values' % len([c for c in steps[name]['front_end'] if c.get('system', '59.94') == '59.94'])
                                                                 if 'front_end' in steps[name] else 'stay stock'))
        if 'size' in steps[name]:
            sz = steps[name]['size']['59.94']
            t5 = tb['59.94']
            check(struct.unpack_from('<I', cam.mem, P(t5['size_rom_va']))[0] == sz['inner_rows']
                  and bytes(cam.mem[P(t5['size_rt_va']):P(t5['size_rt_va']) + 4]).hex() == sz['size_rt']
                  and list(struct.unpack_from('<9H', cam.mem, P(t5['readout_rt_va']))) == sz['readout_words'][:3] + [3564, 2376, 4283] + sz['readout_words'][6:],
                  '%s: size row inner height %d in the ROM row and the runtime entry, read-out words 2 and 7 = %d, the live words 3 to 5 untouched' % (name, sz['inner_rows'], sz['readout_words'][2]))
        else:
            t5 = tb['59.94']
            check(struct.unpack_from('<I', cam.mem, P(t5['size_rom_va']))[0] == 3376
                  and list(struct.unpack_from('<9H', cam.mem, P(t5['readout_rt_va']))) == t5['readout_words_stock'][:3] + [3564, 2376, 4283] + t5['readout_words_stock'][6:],
                  '%s: the size row and the read-out row stay stock' % name)
        check(sensor_ok(cam.mem, name) and records_ok(cam.mem, name) and timing_ok(cam.mem, name, '59.94'),
              '%s: sensor window %d rows from %d, 2 x %d record words, timing pair %d / %d and derived byte hold the design values' % (
                  name, steps[name]['rows'], steps[name]['first_row'], steps[name]['record_words_changed'],
                  steps[name]['timing']['59.94']['H2'], steps[name]['timing']['59.94']['V2']))
        check(bytes(cam.mem[P(tb['50']['rom_pair_va']):P(tb['50']['rom_pair_va']) + 8]) == bytes(stock[P(tb['50']['rom_pair_va']):P(tb['50']['rom_pair_va']) + 8]),
              '%s on a 59.94 camera: the 50-system row is not touched' % name)
        mem[name] = bytes(cam.mem)
    cam = cam_from(pal_stock, system='50')
    r, t = run('test2', cam)
    dn = diff(cam.mem, pal_stock)
    pal_t2 = bytes(cam.mem)
    check(not r.bad and 'READY (test 2 applied)' in t and in_blocks(dn, '50') and timing_ok(cam.mem, 'test2', '50'),
          'test2 on a 50-system camera: DONE; the slot-27 pair holds %d / %d' % (steps['test2']['timing']['50']['H2'], steps['test2']['timing']['50']['V2']))
    cam = cam_from(pal_t2, system='50')
    r, t = run('putback', cam)
    check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback on the 50-system camera: memory as before')
    cam = cam_from(pal_stock, system='50')
    r, t = run('test9', cam)
    dn = [o for o in diff(cam.mem, pal_stock) if o not in (P(0x6433CD5E), P(int(design['status_print']['flag_va'], 16)))]
    trs_n, trs_p = fe['system_blocks']['59.94'], fe['system_blocks']['50']
    check(not r.bad and 'READY (test 9 applied)' in t and in_blocks(dn, '50') and timing_ok(cam.mem, 'test9', '50') and front_end_ok(cam.mem, 'test9', '50')
          and bytes(cam.mem[P(trs_n['va']):P(trs_n['va']) + trs_n['len']]) == bytes(pal_stock[P(trs_n['va']):P(trs_n['va']) + trs_n['len']])
          and struct.unpack_from('<I', cam.mem, P(trs_p['va']) + 8 * 3 + 4)[0] == (800 << 16 | 3528),
          'test9 on a 50-system camera: DONE; its transfer list holds 800 / 3528 and the 59.94 list is not touched')
    pal_t9 = bytes(cam.mem)
    cam = cam_from(pal_stock, system='50')
    r, t = run('test11', cam)
    check(not r.bad and 'DONE: ' in t and bytes(cam.mem) == pal_t9 and 'READY (test 11 applied)' in t.split('after:')[-1],
          'test11 on a 50-system camera: the same bytes as test9 there (pair 801 / 1764), and the step names itself')
    r, t = run('dump', cam_from(pal_t9, system='50'))
    check('VERDICT READY (test 9 applied)' in t, 'dump after test11 on a 50-system camera: says test 9 (the same bytes)')
    cam = cam_from(pal_stock, system='50')
    r, t = run('test12', cam)
    pal_t12 = bytes(cam.mem)
    ports = [b for b in fe['blocks'] if b['name'].startswith('dfe_port')]
    check(not r.bad and 'READY (test 12 applied)' in t.split('after:')[-1] and len(ports) == 3
          and all(struct.unpack_from('<H', cam.mem, P(b['va']) + 8)[0] == 3529 for b in ports)
          and [o for o in diff(cam.mem, pal_t9)] == sorted(P(b['va']) + 8 for b in ports),
          'test12 on a 50-system camera: test9 there plus the three port entries at 3529 lines')
    cam = cam_from(pal_stock, system='50')
    r, t = run('test13', cam)
    check(not r.bad and bytes(cam.mem) == pal_t12 and 'READY (test 13 applied)' in t.split('after:')[-1],
          'test13 on a 50-system camera: the same bytes as test12 there, and the step names itself')
    drv_pal = next(b for b in fe['blocks'] if b['name'] == 'dfe_drv')
    for n, name, nwords in ((14, 'test14', 12), (15, 'test15', 10)):
        cam = cam_from(pal_stock, system='50')
        r, t = run(name, cam)
        dpal = diff(cam.mem, pal_t12)
        check(not r.bad and ('READY (test %d applied)' % n) in t.split('after:')[-1] and len(dpal) == nwords
              and all(P(drv_pal['va']) <= o < P(drv_pal['va']) + drv_pal['len'] for o in dpal),
              '%s on a 50-system camera: test12 there plus %d bytes, all in the drive table' % (name, len(dpal)))
        pal_tn = bytes(cam.mem)
        cam = cam_from(pal_tn, system='50')
        r, t = run('putback', cam)
        check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after %s on the 50-system camera: memory as before' % name)
    for n, name in ((16, 'test16'), (17, 'test17')):
        cam = cam_from(pal_stock, system='50')
        r, t = run(name, cam)
        spal = sorted(P(s['va']) for s in steps[name]['sensor_sites'] + steps['test12']['sensor_sites'])
        dpal = diff(cam.mem, pal_t12)
        check(not r.bad and ('READY (test %d applied)' % n) in t.split('after:')[-1] and dpal and all(o in spal for o in dpal) and sensor_ok(cam.mem, name),
              '%s on a 50-system camera: test12 there except %d sensor bytes' % (name, len(dpal)))
        pal_tn = bytes(cam.mem)
        cam = cam_from(pal_tn, system='50')
        r, t = run('putback', cam)
        check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after %s on the 50-system camera: memory as before' % name)
    syn_blk = [b for b in fe['blocks'] if b['name'].startswith('dfe_lnkw')]
    in_syn = lambda o: any(P(b['va']) <= o < P(b['va']) + b['len'] for b in syn_blk)   # noqa: E731
    in_drv = lambda o: P(drv_pal['va']) <= o < P(drv_pal['va']) + drv_pal['len']   # noqa: E731
    for n, name, nbytes in ((18, 'test18', 8), (19, 'test19', 20)):
        cam = cam_from(pal_stock, system='50')
        r, t = run(name, cam)
        dpal = diff(cam.mem, pal_t12)
        check(not r.bad and ('READY (test %d applied)' % n) in t.split('after:')[-1] and len(dpal) == nbytes and len([o for o in dpal if in_syn(o)]) == 8
              and all(in_syn(o) or (n == 19 and in_drv(o)) for o in dpal) and front_end_ok(cam.mem, name, '50'),
              '%s on a 50-system camera: test12 there plus %d bytes (8 in the link window lists%s)' % (name, len(dpal), ', 12 in the drive table' if n == 19 else ''))
        pal_tn = bytes(cam.mem)
        cam = cam_from(pal_tn, system='50')
        r, t = run('putback', cam)
        check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after %s on the 50-system camera: memory as before' % name)
    for n, name in ((20, 'test20'), (21, 'test21')):
        cam = cam_from(pal_stock, system='50')
        r, t = run(name, cam)
        dpal = [o for o in diff(cam.mem, pal_stock) if o not in (P(0x6433CD5E), P(int(design['status_print']['flag_va'], 16)))]
        parts = (not r.bad, ('READY (test %d applied)' % n) in t.split('after:')[-1], in_blocks(dpal, '50'), front_end_ok(cam.mem, name, '50'), sensor_ok(cam.mem, name), records_ok(cam.mem, name))
        if not all(parts):
            print('   parts', name, parts, r.bad)
        check(all(parts),
              '%s on a 50-system camera: DONE, %d bytes changed inside the blocks, front end, sensor and records hold the design values' % (name, len(dpal)))
        pal_tn = bytes(cam.mem)
        cam = cam_from(pal_tn, system='50')
        r, t = run('putback', cam)
        check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after %s on the 50-system camera: memory as before' % name)
    cam = cam_from(pal_t12, system='50')
    r, t = run('putback', cam)
    check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after test12 on the 50-system camera: memory as before')
    cam = cam_from(pal_t9, system='50')
    r, t = run('putback', cam)
    check('READY (stock)' in t and bytes(cam.mem) == pal_stock, 'putback after test9 on the 50-system camera: memory as before')
    # 4. one test over another refuses
    for over, under in (('test1', 'test2'), ('test3', 'test2'), ('test2', 'test4'), ('test4', 'test3'), ('test4', 'test5'), ('test3', 'test5'), ('test6', 'test3'), ('test3', 'test6'), ('test5', 'test6'), ('test7', 'test3'), ('test8', 'test7'), ('test3', 'test8'), ('test3', 'test9'), ('test9', 'test10'), ('test8', 'test9'), ('test9', 'test4'), ('test9', 'test11'), ('test3', 'test11'), ('test11', 'test10'), ('test11', 'test12'), ('test13', 'test11'), ('test9', 'test13'), ('test13', 'test12'), ('test12', 'test10'),
                        ('test15', 'test14'), ('test15', 'test10'), ('test12', 'test14'), ('test12', 'test15'), ('test13', 'test14'), ('test10', 'test14'),
                        ('test11', 'test15'), ('test14', 'test4'),
                        ('test16', 'test12'), ('test17', 'test16'), ('test16', 'test17'), ('test12', 'test16'), ('test14', 'test16'), ('test16', 'test3'),
                        ('test17', 'test6'), ('test9', 'test17'),
                        ('test18', 'test14'), ('test18', 'test15'), ('test18', 'test10'), ('test18', 'test16'), ('test18', 'test17'), ('test18', 'test19'),
                        ('test19', 'test16'), ('test19', 'test17'), ('test12', 'test18'), ('test14', 'test18'), ('test16', 'test18'), ('test12', 'test19'),
                        ('test14', 'test19'), ('test17', 'test19'), ('test18', 'test4'), ('test19', 'test2'),
                        ('test20', 'test18'), ('test20', 'test12'), ('test20', 'test3'), ('test20', 'test21'), ('test21', 'test20'), ('test21', 'test2'),
                        ('test21', 'test18'), ('test21', 'test3'), ('test18', 'test20'), ('test18', 'test21'), ('test12', 'test20'), ('test16', 'test21'),
                        ('test19', 'test20'), ('test1', 'test20'), ('test20', 'test1'), ('test2', 'test21'), ('test14', 'test21'), ('test20', 'test16')):
        cam = cam_from(mem[under])
        r, t = run(over, cam)
        check(not r.bad and 'run the put-back first' in t and not cam.writes and bytes(cam.mem) == mem[under],
              '%s over %s: NOT DONE, nothing written' % (over, under))
    # 5. put back
    for name in ('test1', 'test2', 'test3', 'test4', 'test5', 'test6', 'test7', 'test8', 'test9', 'test10', 'test11', 'test12', 'test13', 'test14', 'test15', 'test16', 'test17', 'test18', 'test19', 'test20', 'test21'):
        cam = cam_from(mem[name])
        r, t = run('putback', cam)
        check(not r.bad and 'DONE: ' in t and 'READY (stock)' in t and bytes(cam.mem) == bytes(stock), 'putback after %s: memory equals 4.04 again' % name)
    cam = Camera()
    r, t = run('putback', cam)
    check('NOTHING TO DO' in t and not cam.writes, 'putback on stock: NOTHING TO DO, no write')
    cam = cam_from(mem['test3'])
    r, t = run('test5', cam)
    check(not r.bad and 'DONE: ' in t and 'READY (test 5 applied)' in t and bytes(cam.mem) == mem['test5'],
          'test5 after test3: DONE, adds only the size blocks, READY (test 5 applied)')
    cam = cam_from(mem['test3'])
    r, t = run('test9', cam)
    check(not r.bad and 'DONE: ' in t and 'READY (test 9 applied)' in t and bytes(cam.mem) == mem['test9'],
          'test9 after test3: DONE, adds only the front end\'s lists, READY (test 9 applied)')
    cam = cam_from(mem['test9'])
    r, t = run('test10', cam)
    d910 = diff(cam.mem, mem['test9'])
    drv = next(b for b in fe['blocks'] if b['name'] == 'dfe_drv')
    check(not r.bad and 'DONE: ' in t and 'READY (test 10 applied)' in t and bytes(cam.mem) == mem['test10']
          and all(P(drv['va']) <= o < P(drv['va']) + drv['len'] for o in d910) and len(d910) >= 12,
          'test10 after test9: DONE, adds only the drive table (%d bytes), READY (test 10 applied)' % len(d910))
    for under in ('test3', 'test9'):
        cam = cam_from(mem[under])
        r, t = run('test11', cam)
        check(not r.bad and 'DONE: ' in t and 'READY (test 11 applied)' in t and bytes(cam.mem) == mem['test11'],
              'test11 after %s: DONE, READY (test 11 applied)' % under)
    t11 = steps['test11']
    trs11 = {c['register']: c['new'] for c in t11['front_end'] if c['block'] == 'dfe_trs' and c['system'] == '59.94'}
    check(t11['timing']['59.94']['H2'] == 814 and t11['timing']['59.94']['V2'] == 1764 and t11['timing']['50'] == steps['test9']['timing']['50']
          and trs11 == {'0xfc0a1520': 813 << 16 | 3528, '0xfc0a1564': 3528 << 16}
          and [c for c in t11['front_end'] if c['block'] != 'dfe_trs'] == [c for c in steps['test9']['front_end'] if c['block'] != 'dfe_trs']
          and t11['sensor_sites'] == steps['test9']['sensor_sites'] and t11['records'] == steps['test9']['records']
          and 814 * 1764 <= 836 * 1718 < 815 * 1764,
          'test11 = test9 with the line period 814 (pair 814 / 1764, transfer 813 / 3528): the largest that keeps the stock end time; the 50 system is unchanged')
    d911 = diff(cam_from(mem['test11']).mem, mem['test9'])
    check(len(d911) == 4, 'test11 differs from test9 in %d bytes on a 59.94 camera (the pair in two places, the byte derived from it, the transfer list)' % len(d911))
    for over, under in (('test12', 'test11'), ('test12', 'test9'), ('test12', 'test3'), ('test12', 'test13'), ('test13', 'test9'), ('test13', 'test3')):
        cam = cam_from(mem[under])
        r, t = run(over, cam)
        n_over = int(over[4:])
        check(not r.bad and 'DONE: ' in t and ('READY (test %d applied)' % n_over) in t and bytes(cam.mem) == mem[over],
              '%s after %s: DONE, READY (test %d applied)' % (over, under, n_over))
    port_ch = lambda name: [c for c in steps[name]['front_end'] if c['block'].startswith('dfe_port')]   # noqa: E731
    rest = lambda name: [c for c in steps[name]['front_end'] if not c['block'].startswith('dfe_port')]   # noqa: E731
    check(rest('test12') == steps['test11']['front_end'] and rest('test13') == steps['test9']['front_end']
          and steps['test12']['timing'] == steps['test11']['timing'] and steps['test13']['timing'] == steps['test9']['timing']
          and port_ch('test12') == port_ch('test13') and [(c['stock'], c['new'], c['size']) for c in port_ch('test12')] == [(3437, 3529, 2)] * 3
          and not port_ch('test11') and not port_ch('test9') and 6080 * 3529 <= 0x1800000,
          'test12 = test11 + the three port entries at 3529 lines; test13 = test9 + the same; 6080 x 3529 bytes fit the 0x1800000 block')
    # v13: tests 14 and 15 = test 12 + the drive table's heights (twelve, or ten without the two inner-window heights)
    for over, under in (('test14', 'test12'), ('test14', 'test11'), ('test14', 'test9'), ('test14', 'test3'), ('test14', 'test13'), ('test14', 'test10'),
                        ('test14', 'test15'), ('test15', 'test12'), ('test15', 'test11'), ('test15', 'test9'), ('test15', 'test3'), ('test15', 'test13')):
        cam = cam_from(mem[under])
        r, t = run(over, cam)
        n_over = int(over[4:])
        check(not r.bad and 'DONE: ' in t and ('READY (test %d applied)' % n_over) in t and bytes(cam.mem) == mem[over],
              '%s after %s: DONE, READY (test %d applied)' % (over, under, n_over))
    drv_ch = lambda name: [c for c in steps[name]['front_end'] if c['block'] == 'dfe_drv']   # noqa: E731
    nodrv = lambda name: [c for c in steps[name]['front_end'] if c['block'] != 'dfe_drv']   # noqa: E731
    inner = [c for c in drv_ch('test14') if c['stock'] == 3376]
    check(nodrv('test14') == steps['test12']['front_end'] and nodrv('test15') == steps['test12']['front_end']
          and steps['test14']['timing'] == steps['test12']['timing'] == steps['test15']['timing']
          and steps['test14']['sensor_sites'] == steps['test12']['sensor_sites'] == steps['test15']['sensor_sites']
          and steps['test14']['records'] == steps['test12']['records'] == steps['test15']['records']
          and drv_ch('test14') == drv_ch('test10') and len(drv_ch('test14')) == 12 and all(c['new'] == c['stock'] + 92 and c['size'] == 2 for c in drv_ch('test14'))
          and sorted(c['word_offset'] for c in inner) == ['0x78', '0x9c'] and drv_ch('test15') == [c for c in drv_ch('test14') if c not in inner]
          and not drv_ch('test12') and not drv_ch('test13'),
          'test14 = test12 + the twelve drive-table heights of test10 (+ 92 each); test15 = test12 + ten of them (the two inner heights 3376 stay)')
    d1214 = diff(cam_from(mem['test14']).mem, mem['test12'])
    d1415 = diff(cam_from(mem['test15']).mem, mem['test14'])
    drv13 = next(b for b in fe['blocks'] if b['name'] == 'dfe_drv')
    words = lambda m: struct.unpack_from('<96H', m, P(drv13['va']))   # noqa: E731
    w14, w15, w0 = words(mem['test14']), words(mem['test15']), words(stock)
    check(len(d1214) == 12 and len(d1415) == 2 and all(P(drv13['va']) <= o < P(drv13['va']) + drv13['len'] for o in d1214 + d1415)
          and sorted(w for w in w14 if 3300 <= w <= 3600) == [3468] * 2 + [3484] * 8 + [3529] * 2
          and sorted(w for w in w15 if 3300 <= w <= 3600) == [3376] * 2 + [3484] * 8 + [3529] * 2
          and [i for i in range(96) if w14[i] != w0[i]] == sorted(int(c['word_offset'], 16) // 2 for c in drv_ch('test14')),
          'test14 differs from test12 in %d bytes and test15 from test14 in %d, all in the drive table: heights 3484 x 8, 3529 x 2, inner 3468 (test14) or 3376 (test15)'
          % (len(d1214), len(d1415)))
    # v14: tests 16 and 17 = test 12 with another sensor window and the block registers the stock columns' rule gives
    sens = lambda name: {int(s['reg'], 16): int(s['new'], 16) for s in steps[name]['sensor_sites']}   # noqa: E731
    sstock = {int(s['reg'], 16): int(s['stock'], 16) for s in steps['test12']['sensor_sites']}
    same = lambda a, b: all(steps[a][k] == steps[b][k] for k in ('front_end', 'records', 'timing', 'rows', 'head_lines', 'picture_rows', 'scaler_step'))   # noqa: E731
    s12, s16, s17 = sens('test12'), sens('test16'), sens('test17')
    first = lambda s: s[0x728] | s[0x729] << 8   # noqa: E731
    rule = lambda s: (s[0x2C], s[0x2E], s[0x12]) == (2 * (first(s) // 164), 21 - s[0x2C], 27 - s[0x2C])   # noqa: E731
    pre = lambda s: first(s) - 82 * s[0x2C]   # noqa: E731
    check(same('test16', 'test12') and same('test17', 'test12')
          and (first(sstock), 2 * (sstock[0x72A] | sstock[0x72B] << 8), pre(sstock)) == (373, 3412, 45) and rule(sstock)
          and (first(s12), pre(s12)) == (327, 327) and not rule(s12)
          and (first(s16), 2 * (s16[0x72A] | s16[0x72B] << 8), pre(s16)) == (329, 3504, 1) and rule(s16)
          and (s16[0x2C], s16[0x2E], s16[0x12]) == (sstock[0x2C], sstock[0x2E], sstock[0x12])
          and (first(s17), 2 * (s17[0x72A] | s17[0x72B] << 8), pre(s17)) == (281, 3504, 117) and rule(s17) and (s17[0x2C], s17[0x2E], s17[0x12]) == (2, 19, 25)
          and first(s17) + 3504 == 373 + 3412 and (373 - first(s16)) % 4 == 0 and (373 - first(s17)) % 4 == 0,
          'test16 / test17 = test12 with first row 329 / 281 and block registers by the stock rule: 1 / 117 rows before the window (stock 45, test12 327)')
    d16 = diff(cam_from(mem['test16']).mem, mem['test12'])
    d17 = diff(cam_from(mem['test17']).mem, mem['test12'])
    sva = sorted(P(s['va']) for s in steps['test12']['sensor_sites'])
    check(len(d16) == 4 and len(d17) == 4 and all(o in sva for o in d16 + d17)
          and len([o for o in diff(cam_from(mem['test16']).mem) if o in sva]) == 2 and len([o for o in diff(cam_from(mem['test17']).mem) if o in sva]) == 5,
          'test16 and test17 each differ from test12 in 4 bytes of the sensor list; against stock test16 changes 2 sensor bytes, test17 5')
    for name in ('test16', 'test17'):
        cam = cam_from(mem[name])
        r, t = run(name, cam)
        check(not r.bad and 'NOTHING TO DO' in t and not cam.writes, '%s again: NOTHING TO DO, no write' % name)
    # v15: tests 18 and 19 = tests 12 and 14 plus the link generator's window for the image generator (M3-F067)
    for over, under in (('test18', 'test12'), ('test18', 'test11'), ('test18', 'test9'), ('test18', 'test3'), ('test18', 'test13'),
                        ('test19', 'test14'), ('test19', 'test18'), ('test19', 'test12'), ('test19', 'test15'), ('test19', 'test10'), ('test19', 'test3')):
        cam = cam_from(mem[under])
        r, t = run(over, cam)
        n_over = int(over[4:])
        check(not r.bad and 'DONE: ' in t and ('READY (test %d applied)' % n_over) in t and bytes(cam.mem) == mem[over],
              '%s after %s: DONE, READY (test %d applied)' % (over, under, n_over))
    syn_ch = lambda name: [c for c in steps[name]['front_end'] if c['block'].startswith('dfe_lnkw')]   # noqa: E731
    nosyn = lambda name: [c for c in steps[name]['front_end'] if not c['block'].startswith('dfe_lnkw')]   # noqa: E731
    rest15 = lambda a, b: all(steps[a][k] == steps[b][k] for k in ('sensor_sites', 'records', 'timing', 'rows', 'first_row', 'head_lines', 'picture_rows', 'scaler_step'))   # noqa: E731
    s18 = syn_ch('test18')
    reg18 = {c['register']: c['new'] & 0xFFFF for c in nosyn('test18') if 'register' in c}
    check(nosyn('test18') == steps['test12']['front_end'] and nosyn('test19') == steps['test14']['front_end'] and rest15('test18', 'test12') and rest15('test19', 'test14')
          and s18 == syn_ch('test19') and not any(syn_ch('test%d' % k) for k in range(9, 18))
          and [(c['block'], c['register']) for c in s18] == [('dfe_lnkw10', '0xfc0a1354'), ('dfe_lnkw11', '0xfc0a2354'), ('dfe_lnkw30', '0xfc0a1354'), ('dfe_lnkw31', '0xfc0a2354')]
          and all(c['stock'] & 0xFFFF == 3505 and c['new'] == c['stock'] + 92 and c['new'] >> 16 == c['stock'] >> 16 and 'size' not in c for c in s18)
          and [c['stock'] >> 16 for c in s18] == [763, 818, 763, 818],
          'test18 = test12 + four words, test19 = test14 + the same four: the link window\'s last line 3505 -> 3597 on both channels, in the records of sync modes 1 and 3')
    # the chain of windows, with the test's values: each window is as long as the next generator's frame
    check((reg18['0xfc0a125c'] - 12 + 1 == reg18['0xfc0a1320'] + 1 == 3598) and (reg18['0xfc0a225c'] - 12 + 1 == reg18['0xfc0a2320'] + 1 == 3598)
          and all((c['new'] & 0xFFFF) - 64 + 1 == reg18['0xfc0a%d420' % (1 + k % 2)] + 1 == 3534 for k, c in enumerate(s18))
          and reg18['0xfc0a143c'] + 1 == reg18['0xfc0ad620'] + 1 == 3529
          and (3505 - 64 + 1) + 92 == 3534,
          'test18 values: receiver window 3598 = link frame 3598; link window 64..3597 = 3534 = image frame 3534 (tests 9 to 17: 3442); image window 3529 = output frame 3529')
    d1218 = diff(cam_from(mem['test18']).mem, mem['test12'])
    d1419 = diff(cam_from(mem['test19']).mem, mem['test14'])
    d1819 = diff(cam_from(mem['test19']).mem, mem['test18'])
    syn15 = [b for b in fe['blocks'] if b['name'].startswith('dfe_lnkw')]
    drv15 = next(b for b in fe['blocks'] if b['name'] == 'dfe_drv')
    insyn = lambda o: any(P(b['va']) <= o < P(b['va']) + b['len'] for b in syn15)   # noqa: E731
    check(len(syn15) == 4 and all(b['len'] == 32 for b in syn15) and d1218 == d1419 and len(d1218) == 8 and all(insyn(o) for o in d1218)
          and sorted(d1819) == sorted(diff(cam_from(mem['test14']).mem, mem['test12'])) and len(d1819) == 12
          and all(P(drv15['va']) <= o < P(drv15['va']) + drv15['len'] for o in d1819)
          and all(struct.unpack_from('<II', mem['test18'], P(b['va']) + 4)[0] in (64, ) and struct.unpack_from('<I', mem['test18'], P(b['va']) + 12)[0] & 0xFFFF == 3597 for b in syn15)
          and all(struct.unpack_from('<I', stock, P(b['va']) + 4)[0] == 64 and struct.unpack_from('<I', stock, P(b['va']) + 12)[0] & 0xFFFF == 3505 for b in syn15),
          'test18 differs from test12, and test19 from test14, in the same %d bytes, all in the four link window lists (first line 64 kept, last line 3597); test19 differs from test18 in the drive table only' % len(d1218))
    for name in ('test18', 'test19', 'test20', 'test21'):
        cam = cam_from(mem[name])
        r, t = run(name, cam)
        check(not r.bad and 'NOTHING TO DO' in t and not cam.writes, '%s again: NOTHING TO DO, no write' % name)
    # v16: test 20 = the 1.185x crop composite, test 21 = the full height with the whole chain (M3-F078)
    cam = cam_from(mem['test1'])
    r, t = run('test21', cam)
    check(not r.bad and 'DONE: ' in t and 'READY (test 21 applied)' in t and bytes(cam.mem) == mem['test21'],
          'test21 after test1: DONE (test 1 wrote the same sensor window), READY (test 21 applied)')
    s20, s21 = steps['test20'], steps['test21']
    fes = lambda n: [c for c in steps[n]['front_end']]   # noqa: E731
    sites20 = {s['reg']: (s['stock'], s['new']) for s in s20['sensor_sites']}
    check(s20['rows_added'] == 0 and s20['first_row'] == 373 and s20['rows'] == 3412 and s20['head_lines'] == 3426 and s20['picture_rows'] == 3376
          and s20['timing'] == steps['test1']['timing'] and s20['scaler_step'] == 5818
          and {k: v for k, v in sites20.items() if v[0] != v[1]} == {'0x0001': ('16', '18'), '0x023c': ('30', '6d')}
          and all(v[0] == v[1] for k, v in sites20.items() if k not in ('0x0001', '0x023c')),
          'test20: the full-frame rows (3412 from 373), stock timing pair and scaler step; the sensor list differs from stock in two registers: 0x0001 22 -> 24 and 0x023c 48 -> 109')
    f20 = {(c['block'], c.get('register') or c.get('word_offset')): c for c in fes('test20')}
    port = lambda b: {c['word_offset']: (c['stock'], c['new']) for c in fes('test20') if c['block'] == b}   # noqa: E731
    check(port('dfe_port5') == {'0x00': (6080, 5056), '0x06': (2816, 2432)} or port('dfe_port5') == {'0x00': (6080, 5056), '0x06': (2816, 2432)},
          'test20 port 5: stride 6080 -> 5056 and width 2816 -> 2432, lines stay 3437')
    check(port('dfe_port6') == {'0x00': (6080, 5056), '0x02': (2816, 2432), '0x06': (3264, 2624)}
          and port('dfe_port9') == {'0x00': (6080, 5056), '0x06': (6080, 5056)},
          'test20 ports 6 and 9: stride 5056, x 2432, widths 2624 and 5056, lines stay 3437')
    h = lambda r: f20[r]['new']   # noqa: E731
    check(not any(k[0] in ('dfe_trs_ntsc', 'dfe_trs_pal') or k[1] in ('0xfc0a1220', '0xfc0a2220', '0xfc0a1320', '0xfc0a1324', '0xfc0a1420', '0xfc0a1424', '0xfc0a1368', '0xfc0a1440') for k in f20)
          and not [c for c in fes('test20') if 'register' in c and (c['new'] & 0xFFFF) != (c['stock'] & 0xFFFF) and 2000 < (c['stock'] & 0xFFFF) < 3600 and c['block'] not in ('dfe_mux0', 'dfe_of0') and c['register'] not in ('0xfc0a2290', '0xfc0a22a0')],
          'test20 keeps the cycles, the event positions and the transfer list (the sensor line time stays that of the full-frame mode) and changes no low half that holds a line count')
    check(h(('dfe_rcv0', '0xfc0a1244')) >> 16 == 634 and h(('dfe_rcv0', '0xfc0a1244')) & 0xFFFF == 3519
          and h(('dfe_lnk0', '0xfc0a1344')) >> 16 == 634 and h(('dfe_lnk0', '0xfc0a1344')) & 0xFFFF == 3505
          and h(('dfe_img0', '0xfc0a1434')) >> 16 == 634 and h(('dfe_img0', '0xfc0a1434')) & 0xFFFF == 3441
          and h(('dfe_lnk1', '0xfc0a2344')) >> 16 == 657 and h(('dfe_img1', '0xfc0a2434')) >> 16 == 657
          and h(('dfe_of0', '0xfc0ad314')) == 79 * 3437 - 1 and h(('dfe_mux0', '0xfc0a7018')) == 632 * 3426
          and h(('dfe_lnkw10', '0xfc0a1354')) >> 16 == 634 and h(('dfe_lnkw10', '0xfc0a1354')) & 0xFFFF == 3505,
          'test20 values: window widths 634 / 657 (stock 762 / 818), line counts unchanged (3519, 3505, 3441), output frame 79 x 3437 - 1, mux 632 x 3426, link window 634 x 3505')
    check(all(fes('test20') and steps['test20']['records'][k] for k in steps['test20']['records'])
          and len(steps['test20']['records']['0x63e0d798']) == 126 and len(steps['test20']['records']['0x63e12b98']) == 157
          and all(w['new'] != w['stock'] for ws in steps['test20']['records'].values() for w in ws)
          and next(w for w in steps['test20']['records']['0x63e0d798'] if w['word'] == 262) == {'word': 262, 'offset': '0x20c', 'stock': 6281, 'new': 5238}
          and next(w for w in steps['test20']['records']['0x63e12b98'] if w['word'] == 264)['new'] == 4128
          and not [w for ws in steps['test20']['records'].values() for w in ws if w['word'] in (263, 261, 5, 1)],
          'test20 records: 126 words of key 0x0a and 157 of key 0x19 take the crop mode\'s horizontal values (step 6281 -> 5238, right strip phase 16184 -> 4128); the vertical step 5818 and the heights stay')
    check(s21['rows_added'] == 624 and s21['first_row'] == 61 and s21['rows'] == 4036 and s21['head_lines'] == 4050 and s21['picture_rows'] == 4000
          and s21['timing']['59.94']['H2'] == 707 and s21['timing']['59.94']['V2'] == 2030 and s21['timing']['50']['H2'] == 696 and s21['timing']['50']['V2'] == 2030
          and s21['sensor_sites'] == steps['test2']['sensor_sites'] and s21['records'] == steps['test2']['records'] and s21['scaler_step'] == 6888,
          'test21: test 2\'s sensor window (4036 rows from 61), both records and step 6888, the pair at the stock frame time (707 / 2030, PAL 696 / 2030)')
    p21 = {c['block']: c for c in fes('test21') if c['block'].startswith('dfe_port')}
    check(all(c['new'] == 4061 and c['stock'] == 3437 for c in p21.values()) and len(p21) == 3 and 6080 * 4061 <= 0x1800000
          and len([c for c in fes('test21') if c['block'] == 'dfe_drv']) == 12 and all(c['new'] == c['stock'] + 624 for c in fes('test21') if c['block'] == 'dfe_drv')
          and all((c['new'] & 0xFFFF) == 3505 + 624 for c in fes('test21') if c['block'].startswith('dfe_lnkw'))
          and f20 is not None and next(c for c in fes('test21') if c['block'] == 'dfe_rcv0' and c['register'] == '0xfc0a1224')['new'] == 3519 + 624,
          'test21: ports 4061 lines (6080 x 4061 fits the 0x1800000 block), the twelve drive-table heights, the link window and the lists all + 624')
    d1112 = diff(cam_from(mem['test12']).mem, mem['test11'])
    check(len(d1112) == 3, 'test12 differs from test11 in %d bytes (one per port entry)' % len(d1112))
    t3, t9 = steps['test3'], steps['test9']
    regs9 = [c for c in t9['front_end'] if c.get('system', '59.94') == '59.94']
    check(t9['sensor_sites'] == t3['sensor_sites'] and t9['records'] == t3['records'] and t9['timing'] == t3['timing'] and len(regs9) == 45
          and all(c['new'] != c['stock'] for c in regs9) and [c for c in steps['test10']['front_end'] if c['block'] != 'dfe_drv'] == t9['front_end']
          and len([c for c in steps['test10']['front_end'] if c['block'] == 'dfe_drv']) == 12,
          'test9 = test3 + 45 front-end registers (per TV system); test10 = test9 + 12 drive-table words; nothing else differs')
    by = {c['register']: c for c in regs9}
    check(by['0xfc0a1520']['new'] == (835 << 16 | 3528) and by['0xfc0a1564']['new'] == 3528 << 16 and by['0xfc0a137c']['new'] & 0xFFFF == 3581
          and by['0xfc0ad63c']['new'] & 0xFFFF == 3518 and by['0xfc0ad314']['new'] == 95 * 3529 - 1 and by['0xfc0a7018']['new'] == 760 * 3518
          and by['0xfc0a2e88']['new'] & 0xFFFF == 3483 and by['0xfc0a1224']['new'] == 3611,
          'test9 values: transfer cycle 835 / 3528, link window end 3581, output head 3518, picture 3484 lines, frame totals 95 x 3529 - 1 and 760 x 3518')
    check(steps['test6']['first_row'] == 281 and steps['test6']['rows'] == 3504 and steps['test3']['first_row'] == 327
          and [s for s in steps['test6']['sensor_sites'] if s['reg'] != '0x0728'] == [s for s in steps['test3']['sensor_sites'] if s['reg'] != '0x0728']
          and steps['test6']['records'] == steps['test3']['records'] and steps['test6']['timing'] == steps['test3']['timing'],
          'test6 differs from test3 in the first-row byte only (row 281 instead of 327)')
    check(steps['test7']['timing']['59.94']['V2'] == 1810 and steps['test7']['timing']['59.94']['H2'] == 815
          and steps['test7']['sensor_sites'] == steps['test3']['sensor_sites'] and steps['test7']['records'] == steps['test3']['records']
          and steps['test8']['rows'] == 3596 and steps['test8']['first_row'] == 327 and steps['test8']['timing'] == steps['test3']['timing']
          and steps['test8']['records'] == steps['test3']['records'],
          'test7 = test3 with the pair 815 / 1810; test8 = test3 with 3596 sensor rows; nothing else differs')
    for n, name in ((2, 'test2'), (3, 'test3'), (4, 'test4'), (5, 'test5'), (6, 'test6'), (7, 'test7'), (8, 'test8'), (9, 'test9'), (10, 'test10'), (11, 'test11'), (12, 'test12'), (13, 'test13'), (14, 'test14'), (15, 'test15'), (16, 'test16'), (17, 'test17'), (18, 'test18'), (19, 'test19'), (20, 'test20'), (21, 'test21')):
        r, t = run('dump', cam_from(mem[name]))
        check(('VERDICT READY (test %d applied)' % n) in t, 'dump after %s: READY (test %d applied)' % (name, n))
    # 5b. the second camera run's state (v2 test 2: sensor + records, timing pair still stock) is reported as partly applied
    cam = cam_from(mem['test2'])
    for p, n in blocks('59.94')[3:10]:
        cam.mem[p:p + n] = stock[p:p + n]
    v2_state = bytes(cam.mem)
    r, t = run('dump', cam)
    check('NOT READY (the design\'s bytes are partly applied' in t, 'v2 test-2 state (timing pair stock): dump says partly applied')
    cam = cam_from(v2_state)
    r, t = run('test2', cam)
    check('READY (test 2 applied)' in t and bytes(cam.mem) == mem['test2'], 'test2 over the v2 test-2 state: completes it')
    # 5c. v4: the refresh loop's switch byte (bit 0x40 = no forced restart, bit 0x02 = loop off); other bits are kept
    G = P(0x6433CD5E)
    for name, bit, word in (('norestart', 0x40, 'refresh loop on, NO FORCED RESTART'), ('nocheck', 0x02, 'refresh loop OFF')):
        cam = cam_from(mem['test4'])
        cam.mem[G] = 0x81
        r, t = run(name, cam)
        check(not r.bad and 'DONE: 0x00000001 bytes' in t and cam.mem[G] == (0x81 | bit) and diff(cam.mem, mem['test4']) == [G]
              and len(cam.writes) == 1 and 'READY (test 4 applied)' in t and t.count('GUARD flag byte') == 2 and word in t,
              '%s over test 4: one byte written, only bit %#04x set, the test bytes untouched' % (name, bit))
        cam2 = cam_from(bytes(cam.mem))
        r, t = run(name, cam2)
        check('NOTHING TO DO' in t and not cam2.writes, '%s again: NOTHING TO DO, no write' % name)
        r, t = run('dump', cam_from(bytes(cam.mem)))
        check(word in t and 'READY (test 4 applied)' in t, 'dump after %s: reports "%s"' % (name, word))
        cam = Camera(system=None)
        r, t = run(name, cam)
        check('DONE: ' in t and cam.mem[G] == bit, '%s needs no TV-system slot: DONE' % name)
        cam = Camera()
        cam.mem[P(0x637B4000)] ^= 0xFF
        r, t = run(name, cam)
        check('NOT DONE: av-cam identity' in t and not cam.writes, '%s with a differing code range: NOT DONE, no write' % name)
    # 5d. v10: the front end's status print. Four bits of one flag byte; put back clears them
    L = P(int(design['status_print']['flag_va'], 16))
    cam = cam_from(mem['test9'])
    cam.mem[L] = 0x40
    r, t = run('dfelog', cam)
    check(not r.bad and 'DONE: 0x00000001 bytes' in t and cam.mem[L] == 0x4F and diff(cam.mem, mem['test9']) == [L] and len(cam.writes) == 1
          and 'READY (test 9 applied)' in t and 'DFELOG flag byte 0x4f  front-end status print ON' in t.split('== write level')[-1],
          'dfelog over test 9: one byte written, only its four bits set, the test bytes untouched')
    cam2 = cam_from(bytes(cam.mem))
    r, t = run('dfelog', cam2)
    check('NOTHING TO DO' in t and not cam2.writes, 'dfelog again: NOTHING TO DO, no write')
    r, t = run('dump', cam_from(bytes(cam.mem)))
    check('front-end status print ON' in t and 'READY (test 9 applied)' in t and 'refresh loop on, NO FORCED RESTART' in t, 'dump after test 9 + dfelog: reports the status print ON and the no-restart bit')
    cam3 = cam_from(bytes(cam.mem))
    cam3.mem[G] = 0x40
    r, t = run('putback', cam3)
    d = diff(cam3.mem)
    check(not r.bad and 'dfelog: status print bits cleared' in t and 'guard: switch bits cleared' in t and 'READY (stock)' in t and d == [L] and cam3.mem[L] == 0x40
          and 'front-end status print off' in t.split('after:')[-1],
          'putback after test 9 + dfelog + norestart: blocks equal 4.04, both flags cleared, the flag byte\'s other bit kept')
    cam = Camera(system=None)
    r, t = run('dfelog', cam)
    check('DONE: ' in t and cam.mem[L] == 0x0F, 'dfelog needs no TV-system slot: DONE')
    cam = Camera()
    cam.mem[P(0x637B4000)] ^= 0xFF
    r, t = run('dfelog', cam)
    check('NOT DONE: av-cam identity' in t and not cam.writes, 'dfelog with a differing code range: NOT DONE, no write')
    cam = cam_from(mem['test4'])
    cam.mem[G] = 0x81 | 0x42
    r, t = run('putback', cam)
    d = diff(cam.mem)
    check(not r.bad and 'guard: switch bits cleared' in t and 'DONE: ' in t and 'READY (stock)' in t and d == [G] and cam.mem[G] == 0x81
          and 'refresh loop STOCK' in t.split('after:')[-1],
          'putback after test 4 + both switches: blocks equal 4.04, both switch bits cleared, the other bits kept')
    cam = Camera()
    cam.mem[G] = 0x40
    r, t = run('putback', cam)
    check('DONE: 0x00000001 bytes written in 0x00000001 runs' in t and bytes(cam.mem) == bytes(stock), 'putback with only a switch set: one byte, memory equals 4.04')
    cam = Camera(system=None)
    cam.mem[G] = 0x02
    r, t = run('putback', cam)
    check('guard: switch bits cleared' in t and cam.mem[G] == 0 and 'NOT DONE: the TV system slot' in t,
          'putback with no recognisable TV-system slot: the switch is still cleared')
    # 6. identity differs -> nothing written; the dump still reads the tables if the header matches
    cam = Camera()
    cam.mem[P(0x637B4000)] ^= 0xFF
    r, t = run('test2', cam)
    check(not r.bad and 'DIFFERS from the 4.04 file' in t and 'NOT DONE: av-cam identity' in t and not cam.writes, 'required code range differs: NOT DONE, no write')
    cam = Camera()
    cam.mem[P(0x637B4000)] ^= 0xFF
    r, t = run('dump', cam)
    check('VERDICT NOT READY' in t and t.count('== mem ') == N_MEM and '== blocks' in t, 'required code range differs: the dump still reads the blocks and tables')
    cam = Camera()
    cam.mem[AV_PHYS + 4 - MEM_BASE] ^= 1
    r, t = run('dump', cam)
    check('VERDICT NOT READY' in t and '== mem ' not in t, 'LIRO header differs: dump reads no av-cam tables')
    # 7. a block byte that is neither stock nor a test byte
    for name, va in (('fe_rec_0a', 0x63E0D798 + 0x100), ('timing_rt_ntsc', int(tb['59.94']['runtime_pair_va'], 16))):
        cam = Camera()
        cam.mem[P(va)] ^= 0x5A
        r, t = run('test2', cam)
        check(('NOT DONE: block ' + name) in t and not cam.writes, 'foreign byte in block %s: NOT DONE, no write' % name)
    # 8. a write fails part-way -> everything written is put back
    for at in (5, 139):
        cam = Camera()
        cam.fail_write_at = at
        r, t = run('test2', cam)
        check(not r.bad and 'putting back' in t and 'everything written was put back' in t and bytes(cam.mem) == bytes(stock),
              'write failure at write %d: rolled back, memory equals 4.04' % at)
    # 9. earlier result present -> does nothing at all
    cam = Camera()
    cam.files['/tmp_network/m3og_result.txt'] = b'old'
    r, t = run('test1', cam)
    check(not r.bad and not cam.created and not cam.writes and not any(n == 180 for n, _ in r.calls), 'result already there: nothing read, nothing written')
    # 10. no /tmp_network -> result in /tmp/jiritsu; no /dev/mem -> NOT READY
    cam = Camera(tmpfs=False)
    r, t = run('dump', cam)
    check(list(cam.created) == ['/tmp/jiritsu/m3og_result.txt'] and 'READY (stock)' in t, 'no /tmp_network: result in /tmp/jiritsu')
    cam = Camera(devmem=False)
    r, t = run('test1', cam)
    check('no /dev/mem' in t and not cam.writes, 'no /dev/mem: NOT READY, nothing written')
    # 10b. v17: tests 22 to 27 (bionz_x_map NEXT_TESTS_PLAN.md). Test 20 stays as it was (withdrawn, no launcher).
    #   22 crop -> 3840 x 2160, 23 crop -> 3456 x 2304, 24 full frame -> 3840 x 2160 (= test 21's bytes),
    #   25 full frame -> 3456 x 2304, 26 crop -> 3840 x 2560, 27 full frame -> 3840 x 2560.
    V17 = design['v17']
    OUTB = [(P(b['va']), int(b['len'])) for b in V17['output_blocks']]
    in_out = lambda o: any(p <= o < p + n for p, n in OUTB)   # noqa: E731
    REC = [(P(0x63E0D798), 0x540), (P(0x63E12B98), 0x540)]
    in_rec = lambda o: any(p <= o < p + n for p, n in REC)   # noqa: E731
    FLG = (P(0x6433CD5E), P(int(design['status_print']['flag_va'], 16)))
    MS = mpr_stock()
    DREC = dmm_records()
    DTGT = dmm_targets()
    V17_TESTS = [(n, 'test%d' % n) for n in range(22, 28)]
    ALLOW = 0x7BB5A8
    SIZETAB = 0x94F884
    check(MS[0x85D7D4] in (0x70, 0x07) and MS[0x85D7DA] in (0x70, 0x07) and MS[0x85D7D4] != MS[0x85D7DA] and MS[0x3D718C] == 0x07 and MS[0x3D7190] == 0x70
          and MS[0x7BD09A] == 0x70 and struct.unpack_from('<I', MS, ALLOW)[0] == 0x08700F00
          and MS[0x7BBF14] == 0x70 and struct.unpack_from('<HHIIHH', MS, SIZETAB) == (3840, 2160, 0, 13, 3840, 2160),
          'libmpr 4.04 sites: picture size pair (imm8 0x70 = 3840, 0x07 = 2160), track size h 0x07 / w 0x70, sample-description width 0x70, '
          'allow-list 0x08700f00; v19: movie-resource width 0x70, size table rows 0 and 1 = 3840 x 2160')

    def mpr_ok(cam, name):
        dd = cam.mpr_diff()
        size = tuple(steps[name]['output']['size'])
        if size == (3840, 2160):
            return dd == {}
        allow = struct.unpack_from('<I', cam.mpr, ALLOW)[0]
        other = {o: v for o, v in dd.items() if not ALLOW <= o < ALLOW + 4 and not SIZETAB <= o < SIZETAB + 16}
        tab = struct.unpack_from('<HHIIHH', cam.mpr, SIZETAB)
        if tab != size + (0, 13) + size:                                # v19: both rows carry the size, flag and id untouched
            return False
        if size == (3456, 2304):
            return (allow == (2304 << 16 | 3456) and set(other) == {0x85D7D4, 0x85D7DA, 0x3D718C, 0x3D7190, 0x7BD09A, 0x7BBF14}
                    and other[0x3D718C] == 0x10 and other[0x3D7190] == 0x58 and other[0x7BD09A] == 0x58 and other[0x7BBF14] == 0x58
                    and sorted([other[0x85D7D4], other[0x85D7DA]]) == [0x10, 0x58]
                    and other[0x85D7D4 if MS[0x85D7D4] == 0x07 else 0x85D7DA] == 0x10 and len(dd) == steps[name]['output']['libmpr_bytes'] == 18)
        hsite = 0x85D7D4 if MS[0x85D7D4] == 0x07 else 0x85D7DA
        return (allow == (2560 << 16 | 3840) and other == {hsite: 0x20, 0x3D718C: 0x20} and len(dd) == steps[name]['output']['libmpr_bytes'] == 8)

    def dmm_ok(cam, name):
        want = DTGT if name in ('test26', 'test27') else dict(DREC)
        return all(cam.kva_read(KDM_BSS + o, len(b)) == b for o, b in want.items())

    def full_eq(a, b):
        return a[0] == b[0] and a[1] == b[1] and a[2] == b[2]

    stock_snap = Camera().snapshot()
    snap = {}
    for n, name in V17_TESTS:
        cam = Camera()
        r, t = run(name, cam)
        dn = [o for o in diff(cam.mem) if o not in FLG]
        flags_ok = cam.mem[FLG[0]] == 0x40 and cam.mem[FLG[1]] == 0x0F
        n_out = len([o for o in dn if in_out(o)])
        parts = (not r.bad, 'DONE: ' in t, ('READY (test %d applied)' % n) in t.split('after:')[-1], in_blocks(dn), flags_ok,
                 front_end_ok(cam.mem, name, '59.94'), sensor_ok(cam.mem, name), records_ok(cam.mem, name), timing_ok(cam.mem, name, '59.94'),
                 n_out == steps[name]['output'].get('avcam_bytes', 0), mpr_ok(cam, name), dmm_ok(cam, name),
                 bytes(cam.mem[P(tb['50']['rom_pair_va']):P(tb['50']['rom_pair_va']) + 8]) == bytes(stock[P(tb['50']['rom_pair_va']):P(tb['50']['rom_pair_va']) + 8]))
        if not all(parts):
            print('   parts', name, parts, r.bad)
        sz = steps[name]['output']['size']
        check(all(parts), '%s on stock: DONE, READY (test %d applied); %d av-cam bytes inside the blocks (%d of them output size), %d libmpr bytes, '
              'dmm records %s; front end, sensor, records, timing and both flags hold the design values; output %d x %d'
              % (name, n, len(dn), n_out, len(cam.mpr_diff()), 'changed' if name in ('test26', 'test27') else 'stock', sz[0], sz[1]))
        lm = [m for m in cam.mprotects]
        check(len(lm) % 2 == 0 and all(lm[k][2] == 7 and lm[k + 1][2] == 5 and lm[k][:2] == lm[k + 1][:2] for k in range(0, len(lm), 2))
              and (len(lm) > 0) == bool(cam.mpr_diff()) and len(cam.flushes) == len(lm) // 2,
              '%s: libmpr written through %d mprotect pairs (read-write-execute, then back to read-execute), each followed by a cache flush' % (name, len(lm) // 2))
        snap[name] = cam.snapshot()
    s = snap
    check(s['test24'][0] == mem['test21'] and s['test24'][1] == {} and s['test24'][2] == stock_snap[2],
          'test24 = test21 byte for byte (full frame squeezed into 3840 x 2160); libmpr and dmm stock')
    d2223, d2425 = diff(s['test23'][0], s['test22'][0]), diff(s['test25'][0], s['test24'][0])
    check(len(d2223) == 100 and all(in_out(o) for o in d2223) and d2223 == d2425 and s['test23'][1] == s['test25'][1] and s['test22'][1] == {},
          'test23 differs from test22, and test25 from test24, in the same 100 av-cam bytes, all output-size sites; libmpr the same 9 bytes')
    d2226, d2427 = diff(s['test26'][0], s['test22'][0]), diff(s['test27'][0], s['test24'][0])
    post = steps['test26']['v17']['post_scaler']
    pw = lambda m, nm: all(struct.unpack_from('<H', m, P(int(va, 16)) + 2 * w)[0] == new   # noqa: E731
                           for va, ws in steps[nm]['v17']['post_scaler']['words'].items() for w, _old, new in ws)
    check(all(in_out(o) or in_rec(o) for o in d2226 + d2427) and len([o for o in d2226 if in_out(o)]) == 50 and len([o for o in d2427 if in_out(o)]) == 50
          and pw(s['test26'][0], 'test26') and pw(s['test27'][0], 'test27') and post['P'] == 2832 and post['D'] == 456
          and sum(len(ws) for ws in post['words'].values()) == 2 * 61 and steps['test27']['v17']['post_scaler']['words'] != post['words'],
          'test26 = test22 and test27 = test24 plus the post-scaler words (2 x 61, P 2832) and 50 output-size bytes')
    check(steps['test22']['records'] == steps['test23']['records'] and steps['test22']['front_end'] == steps['test20']['front_end']
          and steps['test22']['sensor_sites'] == steps['test20']['sensor_sites'] and steps['test22']['timing'] == steps['test20']['timing']
          and all(steps[k]['front_end'] == steps['test21']['front_end'] and steps[k]['sensor_sites'] == steps['test21']['sensor_sites']
                  and steps[k]['timing'] == steps['test21']['timing'] for k in ('test24', 'test25', 'test27'))
          and steps['test24']['front_end'] == steps['test21']['front_end']
          and steps['test27']['front_end'] == steps['test21']['front_end'] and steps['test26']['front_end'] == steps['test20']['front_end']
          and steps['test22']['records'] != steps['test20']['records'],
          'tests 22, 23, 26 keep test 20\'s sensor, front end and timing (records: the register-level crop composite); tests 24, 25, 27 keep test 21\'s')
    for n, name in V17_TESTS:
        r, t = run(name, cam_full(s[name]))
        check(not r.bad and 'NOTHING TO DO' in t and not r.cam.writes and not r.cam.mprotects, '%s again: NOTHING TO DO, no write, no mprotect' % name)
        r, t = run('dump', cam_full(s[name]))
        nn = 21 if name == 'test24' else n
        check(('VERDICT READY (test %d applied)' % nn) in t and 'libmpr: the 4.04 file, reachable' in t and r.cam.untouched(),
              'dump after %s: READY (test %d applied)%s; libmpr still recognised (the sites count as stock there)'
              % (name, nn, ' (the same bytes as test 21)' if name == 'test24' else ''))
        cam = cam_full(s[name])
        r, t = run('putback', cam)
        check(not r.bad and 'DONE: ' in t and 'READY (stock)' in t and full_eq(cam.snapshot(), stock_snap),
              'putback after %s: av-cam, libmpr and dmm records equal 4.04 again' % name)
    # on a 50-system camera
    for n, name in V17_TESTS:
        cam = cam_full((pal_stock, {}, {}), system='50')
        r, t = run(name, cam)
        dpal = [o for o in diff(cam.mem, pal_stock) if o not in FLG]
        parts = (not r.bad, ('READY (test %d applied)' % n) in t.split('after:')[-1], in_blocks(dpal, '50'), front_end_ok(cam.mem, name, '50'),
                 sensor_ok(cam.mem, name), records_ok(cam.mem, name), timing_ok(cam.mem, name, '50'), mpr_ok(cam, name), dmm_ok(cam, name))
        if not all(parts):
            print('   parts', name, parts, r.bad)
        check(all(parts), '%s on a 50-system camera: DONE, %d av-cam bytes inside the blocks, libmpr and dmm as on 59.94' % (name, len(dpal)))
        cam = cam_full(cam.snapshot(), system='50')
        r, t = run('putback', cam)
        check('READY (stock)' in t and bytes(cam.mem) == pal_stock and cam.mpr_diff() == {} and dmm_ok(cam, 'stock'),
              'putback after %s on the 50-system camera: everything as before' % name)
    # one test over another
    for over, under in (('test22', 'test20'), ('test20', 'test22'), ('test23', 'test20'), ('test26', 'test23'), ('test23', 'test26'), ('test27', 'test26'),
                        ('test26', 'test27'), ('test24', 'test22'), ('test22', 'test24'), ('test23', 'test25'), ('test25', 'test23'), ('test22', 'test26'),
                        ('test2', 'test26'), ('test2', 'test23'), ('test21', 'test27'), ('test20', 'test23'), ('test12', 'test25'), ('test27', 'test24'),
                        ('test25', 'test22')):
        cam = cam_full(s[under]) if under in s else cam_from(mem[under])
        before = cam.snapshot()
        r, t = run(over, cam)
        check(not r.bad and 'run the put-back first' in t and cam.untouched() and full_eq(cam.snapshot(), before),
              '%s over %s: NOT DONE, nothing written, no mprotect' % (over, under))
    # test 26 over test 22: the post-scaler words hold their stock values in test 22 (heights at full frame), so test 26 only adds
    for over, under in (('test23', 'test22'), ('test25', 'test24'), ('test25', 'test21'), ('test26', 'test22')):
        cam = cam_full(s[under]) if under in s else cam_from(mem[under])
        r, t = run(over, cam)
        check(not r.bad and 'DONE: ' in t and ('READY (test %s applied)' % over[4:]) in t and full_eq(cam.snapshot(), s[over]),
              '%s after %s: DONE, adds only %s' % (over, under, 'the post-scaler words, the output size and dmm' if over == 'test26' else 'the output size (av-cam and libmpr)'))
    r, t = run('test24', cam_from(mem['test21']))
    check(not r.bad and 'NOTHING TO DO' in t and not r.cam.writes, 'test24 after test21: NOTHING TO DO (the same bytes)')
    # libmpr not mapped in the process / not the 4.04 file; dmm.ko not found / its page table not as expected
    cam = Camera(mpr=False)
    r, t = run('dump', cam)
    check(not r.bad and 'libmpr: NOT MAPPED in this process' in t and t.count('  NOT REACHABLE') == 6 and 'VERDICT READY (stock)' in t and cam.untouched(),
          'dump without libmpr in the process: its 4 blocks NOT REACHABLE, verdict READY (stock)')
    for name, ok in (('test22', True), ('test24', True), ('test23', False), ('test26', False)):
        cam = Camera(mpr=False)
        r, t = run(name, cam)
        if ok:
            check(not r.bad and 'DONE: ' in t and ('READY (test %s applied)' % name[4:]) in t and not cam.mprotects,
                  '%s without libmpr: DONE (it leaves libmpr stock)' % name)
        else:
            check(not r.bad and 'NOT DONE: this test changes block mpr_' in t and 'of libmpr.so, which cannot be reached here' in t and cam.untouched(),
                  '%s without libmpr: NOT DONE, nothing written' % name)
    # v18: the camera's libmpr is relocated (run 19); a text that is NOT relocated (the file's bytes) is not what a camera holds
    cam = Camera(mpr_unrelocated=True)
    r, t = run('dump', cam)
    check(not r.bad and 'libmpr: NOT the 4.04 file' in t and t.count('DIFFERS from the 4.04 file') == 4 and t.count('  NOT REACHABLE') == 6
          and 'VERDICT READY (stock)' in t and cam.untouched(),
          "v18: libmpr holding the file's bytes (not relocated): its 4 relocated page ranges DIFFER (the fifth has no relocation), blocks NOT REACHABLE, nothing written")
    rel = mpr_text_relocs(LIBMPR.read_bytes())
    in_pages = [o for o, _ty, _s in rel if any(q <= o < q + 0x1000 for q in (0x3D7000, 0x7BB000, 0x7BD000, 0x85D000, 0x94F000))]
    ms_, mf_ = mpr_stock(), mpr_file()
    moved = sum(1 for o in range(0, MPR_TEXT, 4) if ms_[o:o + 4] != mf_[o:o + 4])
    check(len(rel) == 160655 and len(in_pages) == 455 and moved > 150000,
          "v18: the model's libmpr is relocated like the camera's: 160,655 relocations in text (%d words moved), 455 in the 5 checked pages (none in 0x94f000)" % moved)
    cam = Camera()
    cam.mpr[0x7BB010] ^= 1
    r, t = run('test23', cam)
    check(not r.bad and 'mpr_page_7bb000' in t and 'libmpr: NOT the 4.04 file' in t and 'NOT DONE: this test changes block mpr_' in t and cam.untouched(),
          'libmpr page differing from the 4.04 file outside the sites: test23 NOT DONE, nothing written')
    cam = Camera()
    cam.files['/proc/self/maps'] = cam.files['/proc/self/maps'].replace(b'0744e000-08018000 r-xp', b'0744e000-08019000 r-xp')
    r, t = run('test25', cam)
    check(not r.bad and 'SIZE DIFFERS from the 4.04 file' in t and 'NOT DONE: this test changes block mpr_' in t and cam.untouched(),
          'libmpr mapping of another size: test25 NOT DONE, nothing written')
    for name, ok in (('test25', True), ('test26', False), ('test27', False)):
        cam = Camera(dmm=False)
        r, t = run(name, cam)
        if ok:
            check(not r.bad and 'NOT READ' in t and 'DONE: ' in t and ('READY (test %s applied)' % name[4:]) in t and mpr_ok(cam, name),
                  '%s without dmm.ko\'s .bss address: DONE (it leaves dmm stock)' % name)
        else:
            check(not r.bad and 'NOT DONE: this test changes block dmm_u3ef of dmm.ko, which cannot be reached here' in t and cam.untouched(),
                  '%s without dmm.ko\'s .bss address: NOT DONE, nothing written' % name)
    cam = Camera()
    cam.extra[PGD][(0x60000000 >> 20) * 4:(0x60000000 >> 20) * 4 + 4] = struct.pack('<I', 0x00300811)
    r, t = run('test26', cam)
    check(not r.bad and 'NOT AS EXPECTED' in t and 'NOT DONE: this test changes block dmm_u3ef' in t and cam.untouched(),
          'kernel page table not where expected (linear-map entry not a section): test26 NOT DONE, nothing written')
    cam = Camera()
    cam.files['/sys/module/dmm/sections/.bss'] = b'0x7f2a16c0\n'
    r, t = run('test27', cam)
    check(not r.bad and 'OUTSIDE the module area' in t and 'NOT DONE: this test changes block dmm_u3ef' in t and cam.untouched(),
          '.bss address outside the module area: test27 NOT DONE, nothing written')
    cam = Camera()
    cam.kva_write(KDM_BSS + 0x13C908 + 0x14 * 2 + 12, struct.pack('<I', 0x7EA000))
    r, t = run('test26', cam)
    check(not r.bad and 'NOT DONE: block dmm_u3f1' in t and cam.untouched(),
          'a dmm record that is neither the file\'s nor the target (another unit size): test26 NOT DONE, nothing written')
    cam = Camera()
    cam.fail_mprotect = True
    r, t = run('test23', cam)
    check(not r.bad and 'putting back' in t and 'everything written was put back' in t and full_eq(cam.snapshot(), stock_snap),
          'mprotect refused: test23 rolled back, av-cam equals 4.04, libmpr untouched')
    cam = Camera()
    run('test26', cam)
    kw = [k for k, (off, _d) in enumerate(cam.writes) if any(b <= off < b + 0x1000 for b in DMM_PAGES)]
    check(len(kw) >= 3, 'test26 writes dmm.ko\'s records in %d pieces (one record block crosses a page)' % len(kw))
    for at in (kw[0], kw[-1]):
        cam = Camera()
        cam.fail_write_at = at
        r, t = run('test26', cam)
        check(not r.bad and 'putting back' in t and 'everything written was put back' in t and full_eq(cam.snapshot(), stock_snap),
              'write failure at write %d (dmm.ko\'s records): rolled back, av-cam, libmpr and dmm equal 4.04' % at)
    # 11. the built files: size, no imports, no FP/SIMD instruction, no system call outside the list
    for n, p in LIBS.items():
        facts = audit(p)
        check(0 < p.stat().st_size <= 65520, '%s: %d bytes, fits one upload packet; sha256 %s' % (p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()[:16]))
        check(not facts['needed'] and not facts['undefined'] and facts['fp_simd'] == 0,
              '%s: no imports; %d instructions, none FP/SIMD (%d literal-pool bytes)' % (p.name, facts['insns'], facts['undecoded']))
        # 0 occurs as r7 zeroed for use as an ordinary register (as a system call it is restart_syscall, which does nothing
        # here); every call actually made in the scenarios above went through Run.sys, which fails on any other number
        allowed = {0, 3, 4, 5, 6, 20, 118, 180, 201, 217} | ({181, 125, 0xF0002} if n != 'dump' else set())
        check(facts['syscalls'] <= allowed and (181 in facts['r7_immediates']) == (n != 'dump')
              and ({125, 0xF0002} <= facts['syscalls']) == (n.startswith('test') or n == 'putback'),
              '%s: %d svc sites, system call numbers %s%s' % (p.name, facts['svc'], sorted(facts['syscalls']),
                                                             '' if n != 'dump' else ' (181 = pwrite64 is never loaded in the read-only build)'))
    bad = [w for ok, w in results if not ok]
    print('\n%d checks, %d failed' % (len(results), len(bad)))
    sys.exit(1 if bad else 0)


def audit(path):
    """Static facts of a built library: imports, every instruction of .text (decoded linearly; the library keeps its
    data in .rodata), FP/SIMD instructions, and the system call numbers loaded into r7 right before each svc."""
    import capstone
    elf = ELFFile(io.BytesIO(Path(path).read_bytes()))
    dyn = elf.get_section_by_name('.dynamic')
    needed = [t.needed for t in dyn.iter_tags() if t.entry.d_tag == 'DT_NEEDED']
    undefined = [s.name for s in elf.get_section_by_name('.dynsym').iter_symbols() if s['st_shndx'] == 'SHN_UNDEF' and s.name]
    text = elf.get_section_by_name('.text')
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    d, base = text.data(), text['sh_addr']
    ins, off, undecoded = [], 0, 0
    while off < len(d):
        got = False
        for i in md.disasm(d[off:], base + off):
            ins.append(i)
            got = True
            off = i.address + i.size - base
        if not got:
            undecoded += 4
            off += 4
    fp = [i for i in ins if i.mnemonic.startswith('v') or i.mnemonic in ('fmrx', 'fmxr', 'mcr', 'mrc', 'cdp', 'ldc', 'stc')]
    # System call numbers. The wrapper is inlined: "mov r7, #n" ... "svc 0". v3: the compiler also uses r7 as an
    # ordinary register (for constants such as 0xAAAB), so two sets are taken:
    #   reach: every immediate moved into r7 that is still in r7 when an svc follows in the listing (walked forward to
    #          the next write to r7 or the end of the function). These are the numbers the library can pass.
    #   all_imm: every immediate ever moved into r7 (a superset; used to show the dump build never loads 181).
    # Every call actually made in the scenarios also went through Run.sys, which fails on any other number.
    def writes_r7(p):
        ops = p.op_str.replace(' ', '')
        if p.mnemonic.startswith(('pop', 'ldm')) and 'r7' in ops:
            return True
        return ops.split(',')[0] == 'r7' and not p.mnemonic.startswith(('cmp', 'cmn', 'tst', 'teq', 'str', 'push', 'b'))

    def imm_r7(p):
        ops = p.op_str.replace(' ', '')
        return int(ops.split('#')[1], 0) if p.mnemonic in ('mov', 'movw') and ops.startswith('r7,#') else None

    def imm_r7_at(k):
        # v17: cacheflush (0xf0002) is loaded as movw r7, #2 ; movt r7, #0xf
        v = imm_r7(ins[k])
        if v is not None and ins[k].mnemonic == 'movw':
            for q in ins[k + 1:k + 8]:
                ops = q.op_str.replace(' ', '')
                if q.mnemonic == 'movt' and ops.startswith('r7,#'):
                    return v | int(ops.split('#')[1], 0) << 16
                if writes_r7(q):
                    break
        return v

    all_imm = {imm_r7_at(k) for k in range(len(ins))} - {None}
    calls = set()
    for k, p in enumerate(ins):
        v = imm_r7_at(k)
        if v is None:
            continue
        for q in ins[k + 1:k + 400]:
            if q.mnemonic == 'movt' and q.op_str.replace(' ', '').startswith('r7,#'):
                continue
            if q.mnemonic == 'svc':
                calls.add(v)
                break
            ops = q.op_str.replace(' ', '')
            if writes_r7(q) or (q.mnemonic in ('bx', 'pop') and ('lr' in ops or 'pc' in ops)):
                break
    # "undecoded" words are the literal pools between functions (ARM state keeps constants next to the code)
    return {'needed': needed, 'undefined': undefined, 'insns': len(ins), 'undecoded': undecoded, 'fp_simd': len(fp), 'syscalls': calls,
            'r7_immediates': all_imm,
            'svc': sum(1 for i in ins if i.mnemonic == 'svc')}


def cam_from(m, system='59.94'):
    cam = Camera(system=system)
    cam.mem[:] = m
    return cam


def cam_full(snap, system='59.94', **kw):
    cam = Camera(system=system, **kw)
    cam.mem[:] = snap[0]
    if snap[1] is not None and cam.mpr is not None:
        for o, v in snap[1].items():
            cam.mpr[o] = v
    for k, v in snap[2].items():
        if k in cam.extra:
            cam.extra[k][:] = v
    return cam


_MPR = []


def mpr_file():
    """libmpr.so's text as in the file (VA = file offset)"""
    return bytes(LIBMPR.read_bytes()[:MPR_TEXT].ljust(MPR_TEXT, b'\0'))


def mpr_text_relocs(d):
    """[(offset, type, symbol)] of the file's dynamic relocations (DT_REL, DT_JMPREL) that land in the text mapping"""
    phoff, = struct.unpack_from('<I', d, 0x1C)
    phentsize, phnum = struct.unpack_from('<HH', d, 0x2A)
    ph = [struct.unpack_from('<8I', d, phoff + i * phentsize) for i in range(phnum)]
    dyn = [q for q in ph if q[0] == 2][0]
    tags = {}
    for off in range(dyn[1], dyn[1] + dyn[4], 8):
        t, v = struct.unpack_from('<iI', d, off)
        if t == 0:
            break
        tags.setdefault(t, v)
    assert 22 in tags                                                   # DT_TEXTREL
    va2off = lambda va: next(va - q[2] + q[1] for q in ph if q[0] == 1 and q[2] <= va < q[2] + q[4])  # noqa: E731
    out = []
    for tab, sz in ((17, 18), (23, 2)):
        if tab in tags:
            o = va2off(tags[tab])
            for i in range(tags[sz] // 8):
                r_off, r_info = struct.unpack_from('<II', d, o + i * 8)
                if r_off + 4 <= MPR_TEXT:
                    out.append((r_off, r_info & 0xFF, r_info >> 8))
    return out


def mpr_stock():
    """libmpr.so's text as the camera holds it (v18): relocated at MPR_BASE, as the dynamic linker does for a library with
    text relocations (read once)"""
    if not _MPR:
        m = bytearray(mpr_file())
        for off, ty, sym in mpr_text_relocs(LIBMPR.read_bytes()):
            w, = struct.unpack_from('<I', m, off)
            if ty == 23:                                                # R_ARM_RELATIVE: + load base
                struct.pack_into('<I', m, off, (w + MPR_BASE) & 0xFFFFFFFF)
            elif ty in (2, 21, 22):                                     # absolute: + a made-up symbol address
                struct.pack_into('<I', m, off, (w + 0x4F000000 + sym * 0x10) & 0xFFFFFFFF)
        _MPR.append(bytes(m))
    return _MPR[0]


def dmm_records():
    """[(.bss offset, bytes)]: dmm.ko's parsed unit records as the camera holds them (the file's 0x14-byte records: key at
    +8, size at +12), found here without the generator's parser: group 0x61's two 0x3ef units of 0x8dd800 (record seq
    889) and group 0x74's six 0x3f1 units of 0x7e9000 (seq 947); the record array starts at .bss + 0x137f0c."""
    d = DMMCFG.read_bytes()

    def run_of(key, size, count):
        pat = struct.pack('<II', key, size)
        hits = [k - 8 for k in range(len(d)) if d.startswith(pat, k)]
        assert len(hits) == count and hits == [hits[0] + 0x14 * k for k in range(count)], (hex(key), hits)
        return hits[0]
    j, i = run_of(0x3EF, 0x8DD800, 2), run_of(0x3F1, 0x7E9000, 6)
    assert struct.unpack_from('<I', d, i + 0x78 + 8)[0] == 0xFFFFFFFF          # the group's terminator follows
    return [(0x13C480, d[j:j + 0x28]), (0x13C908, d[i:i + 0x78])]


def dmm_targets():
    """{.bss offset: bytes} for tests 26 and 27: five 3840 x 2560 frames (0x960000) and the sixth unit's key ended
    (0xffffffff); both 0x3ef units 0xa9e000 (>= 3912 x (2832 + 12))"""
    (o61, s61), (o74, s74) = dmm_records()
    t61, t74 = bytearray(s61), bytearray(s74)
    for k in range(2):
        struct.pack_into('<I', t61, 0x14 * k + 12, 0xA9E000)
    for k in range(5):
        struct.pack_into('<I', t74, 0x14 * k + 12, 3840 * 2560)
    struct.pack_into('<I', t74, 0x14 * 5 + 8, 0xFFFFFFFF)
    assert 0xA9E000 >= 3912 * (2832 + 12) and 5 * 3840 * 2560 <= 48 * 1024 * 1024 < 6 * 3840 * 2560
    return {o61: bytes(t61), o74: bytes(t74)}


if __name__ == '__main__':
    main()
