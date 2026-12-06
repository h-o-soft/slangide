/* Headless model of the parts of a ZX Spectrum Next that SLANG IDE uses.
 * Derived from LSX-Dodgers Next next/tests/machine.c (MIT). It is NOT a
 * NextZXOS ROM emulator: RST 08H services are answered by this file, file
 * names are mapped into a host directory and timing is approximate.
 *
 * Host-call contract checked on every RST 08H (and RST 10H) made by the IDE
 * (the gate page is mapped at MMU4):
 *   MMU0/1 = ROM, MMU2/3/6/7 = the host pages at NEX entry, IY = 5C3AH,
 *   sysvars 5B00-5CCA unchanged since entry, 7FFD/1FFD latches equal to
 *   BANKM (5B5C) / BANK678 (5B67).
 * Calls made by a user program (any other MMU4) are checked only for
 * MMU0/1 = ROM, MMU2 = 10 and MMU3 = 11, like a stand-alone NEX.
 * A violation stops the run with result 4 (see nx_violation()). */
#include "vendor/z80.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <dirent.h>
#include <strings.h>
#include <ctype.h>

static z80 cpu;
static unsigned char ram[256][8192], regs[256], rom[16384], allocated[256];
static unsigned char palettes[8][256][2], palette_phase;
static unsigned char selected, rows[8];
static FILE *files[16];
static char root[2048], printed[8192];
static unsigned print_len;
static int reset_seen, api_count, fail_alloc, fail_open, fail_read;
static unsigned violation, violation_pc;
static unsigned long next_frame, frames_raised;
static unsigned stop_pc, stop_pc2 = 65536;
/* SLANGIDE_IMAGE_LOG (harness.py): nx_run returns 5 at log_pc[0] (kind 1)
 * or log_pc[1] (kind 2), once per arrival (the next nx_run goes on from
 * there), so the harness can record what the IDE produced and go on.
 * log_path is the last NEX the editor's work file (~SLCn.TMP) was renamed
 * to: the harness reads it when the export says it is done (log_pc[1]). */
static unsigned log_pc[2] = {65536, 65536}, log_skip = 65536;
static int log_kind;
static char log_path[2400];
static unsigned char host_map[8];
static unsigned alloc_calls, free_calls, api_hooks[256];
static unsigned dos_major, dos_minor, core_version;
static unsigned char host_sys[0x1cb], latch7ffd, latch1ffd;
static unsigned interrupt_at, natural_frames, user_calls;
/* NMOS Z80: LD A,I (or LD A,R) that takes an interrupt reads P/V = 0 even with
 * interrupts on. The next lai_misreads LD A,I read it so (nx_lai_misread). */
static unsigned lai_misreads;
static unsigned standalone;   /* A: a NEX of its own runs: its calls are a user program's */
/* Fault injection: the nth call of `hook` (counted from nx_fail_hook) fails:
 * mode 0 = error 6 with CF, mode 1 = half the bytes for F_READ / F_WRITE,
 * mode 3 = F_READ reads half the bytes, then error 6 with CF (BC = the bytes read). */
static unsigned fail_hook = 256, fail_nth, fail_mode, fail_count, fail_times = 1;
static unsigned char hit[65536], trace_on;
/* A at each arrival at watch_pc (the runtime's PRT), for comparing runs. */
static unsigned watch_pc = 65536, watch_len;
/* #MODULE: more PRTs (a module's own copy): an address and the page its window must hold. */
static unsigned also_pc[4], also_page[4], also_n;
static unsigned char watched[65536];
/* Minimal Copper / DMA side effects: one scheduled write each, which happens
 * only while the engine is still running (Copper: NextReg 62H bits 7:6 != 0;
 * DMA: last command on port 6BH was not 83H). */
static unsigned long copper_at, dma_at;
static unsigned copper_reg, copper_value, dma_page, dma_offset, dma_value, dma_enabled;
/* zxnDMA (port 6BH), from the Next wiki's DMA page: the write registers
 * WR0-WR6 and their following bytes. ENABLE (87H) after LOAD (CFH) moves the
 * bytes through the MMU as the CPU sees them (rd/wr: ROM pages are not
 * written); a port set as I/O (WR1/WR2 bit 3) is read or written as a port.
 * - Continuous (and byte) mode: all at once at ENABLE, spending the cycles
 *   (cycle lengths from the timing bytes; 3 when no timing byte came: not
 *   stated by the wiki). With a prescaler left over, each byte takes the
 *   prescaler's time instead (the CPU waits).
 * - Burst mode with a prescaler: one byte each prescaler x dma_unit T-states
 *   (875kHz / prescaler; dma_unit = the T-states of 1/875,000 s: 32 at the
 *   model's 28MHz frame of 560,000 T, 4 with nx_frame_length(70000)), while
 *   the CPU runs; each byte spends its cycles. At the end of the block, auto
 *   restart (WR5 bit 5) starts it again from the LOADed addresses, else it
 *   stops.
 * - Reading (BBH: a read mask follows; A7H: start the read sequence again):
 *   each IN from 6BH gives the next masked item (status, counter low/high,
 *   port A low/high, port B low/high), round again after the last. The values
 *   are those of that moment (no copy is taken at A7H), the worse case for a
 *   reader; nx_dma_step_before_in(n) moves the DMA one byte before the nth IN.
 * A length of 0 moves nothing (not stated by the wiki). Every write to a port
 * xxDFH (the DAC) is kept with its time and whether the DMA or an OUT made it
 * (nx_dac_*). */
static unsigned char rd(void *unused, unsigned short address);
static void wr(void *unused, unsigned short address, unsigned char value);
static void pout(z80 *z, unsigned char port, unsigned char value);
static unsigned char pin(z80 *z, unsigned char port);
static unsigned dma_a, dma_b, dma_len, dma_wr0, dma_wr1, dma_wr2, dma_wr4, dma_wr5, dma_cyc_a, dma_cyc_b;
static unsigned dma_ca, dma_cb, dma_loaded, dma_follow[8], dma_nfollow, dma_pre, dma_count;
static unsigned dma_live, dma_mask = 0x7f, dma_rindex, dma_in_count, dma_step_in;
static unsigned long dma_bytes, dma_runs, dma_next, frame_length = 560000, dma_writes;
static void dma_reset(void) {
    dma_a = dma_b = dma_len = 0; dma_wr0 = 0; dma_wr1 = dma_wr2 = 0x10;   /* increment */
    dma_cyc_a = dma_cyc_b = 3; dma_loaded = 0; dma_nfollow = 0;
    dma_pre = 0; dma_wr4 = dma_wr5 = 0; dma_live = 0; dma_ca = dma_cb = dma_count = 0;
}
static int dma_step(unsigned address, int mode) {   /* mode: WR1/WR2 bits 5:4 */
    return ((mode & 0x30) == 0x10 ? address + 1 : (mode & 0x30) == 0 ? address - 1 : address) & 65535;
}
/* The DAC: every write to a port xxDFH, with the T-state it came at. */
#define DAC_MAX (1u << 20)
static unsigned char dac_value[DAC_MAX], dac_dma[DAC_MAX], dma_moving;
static unsigned long dac_time[DAC_MAX];
static unsigned dac_n;
static void port_write(unsigned port, unsigned char value) {
    unsigned char b = cpu.b; cpu.b = port >> 8; pout(&cpu, port & 255, value); cpu.b = b;
}
static unsigned char port_read(unsigned port) {
    unsigned char b = cpu.b, v; cpu.b = port >> 8; v = pin(&cpu, port & 255); cpu.b = b; return v;
}
/* One byte: A to B or B to A, as the CPU would see it; the addresses step. */
static void dma_move(void) {
    unsigned a_to_b = dma_wr0 & 4;
    unsigned from = a_to_b ? dma_ca : dma_cb, to = a_to_b ? dma_cb : dma_ca;
    unsigned from_mode = a_to_b ? dma_wr1 : dma_wr2, to_mode = a_to_b ? dma_wr2 : dma_wr1;
    unsigned char v = from_mode & 8 ? port_read(from) : rd(NULL, from);
    dma_moving = 1;
    if (to_mode & 8) port_write(to, v); else wr(NULL, to, v);
    dma_moving = 0;
    from = dma_step(from, from_mode); to = dma_step(to, to_mode);
    if (a_to_b) {dma_ca = from; dma_cb = to;} else {dma_ca = to; dma_cb = from;}
    dma_count++; dma_bytes++;
}
static unsigned long dma_period(void) {return (unsigned long)dma_pre * (frame_length / 17500);}
static void dma_run(void) {
    if (!dma_loaded) return;
    for (unsigned n = 0; n < dma_len; n++) {
        dma_move();
        cpu.cyc += dma_pre ? dma_period() : dma_cyc_a + dma_cyc_b;
    }
    dma_runs++;
    dma_loaded = 0;
}
/* Burst mode: the bytes due by now (the CPU runs between them). */
static void dma_tick(void) {
    dma_move(); cpu.cyc += dma_cyc_a + dma_cyc_b; dma_next += dma_period();
    if (dma_count >= dma_len) {
        dma_count = 0;
        if (dma_wr5 & 0x20) {dma_ca = dma_a; dma_cb = dma_b;} else dma_live = 0;
    }
}
static unsigned char dma_read(void) {
    if (dma_step_in && ++dma_in_count == dma_step_in && dma_live) {dma_tick(); dma_step_in = 0;}
    for (unsigned tries = 0; tries < 7; tries++) {
        unsigned i = dma_rindex; dma_rindex = (dma_rindex + 1) % 7;
        if (!(dma_mask & (1u << i))) continue;
        switch (i) {
        case 0: return 0x1a | (dma_live ? 0 : 0x20) | (dma_count ? 1 : 0);   /* 00E1101T */
        case 1: return dma_count & 255;
        case 2: return dma_count >> 8;
        case 3: return dma_ca & 255;
        case 4: return dma_ca >> 8;
        case 5: return dma_cb & 255;
        default: return dma_cb >> 8;
        }
    }
    return 255;
}
/* The bytes after a base byte: what each one sets (register, part). */
enum {F_ALO, F_AHI, F_LLO, F_LHI, F_T1, F_T2, F_PRE, F_BLO, F_BHI, F_SKIP, F_MASK};
static void dma_write(unsigned char v) {
    dma_writes++;
    if (dma_nfollow) {
        unsigned f = dma_follow[0];
        memmove(dma_follow, dma_follow + 1, sizeof(dma_follow) - sizeof(dma_follow[0])); dma_nfollow--;
        if (f == F_ALO) dma_a = (dma_a & 0xff00) | v;
        else if (f == F_AHI) dma_a = (dma_a & 0xff) | v << 8;
        else if (f == F_LLO) dma_len = (dma_len & 0xff00) | v;
        else if (f == F_LHI) dma_len = (dma_len & 0xff) | v << 8;
        else if (f == F_BLO) dma_b = (dma_b & 0xff00) | v;
        else if (f == F_BHI) dma_b = (dma_b & 0xff) | v << 8;
        else if (f == F_T1 || f == F_T2) {
            unsigned cycles = (v & 3) == 0 ? 4 : (v & 3) == 1 ? 3 : 2;
            if (f == F_T1) dma_cyc_a = cycles; else dma_cyc_b = cycles;
            if (f == F_T2 && (v & 0x20)) dma_follow[dma_nfollow++] = F_PRE;
        }
        else if (f == F_PRE) dma_pre = v;
        else if (f == F_MASK) {dma_mask = v & 0x7f; dma_rindex = 0;}
        return;
    }
    dma_nfollow = 0;
#define FOLLOW(bit, what) if (v & (bit)) dma_follow[dma_nfollow++] = (what)
    if (!(v & 0x80) && (v & 3)) {                      /* WR0 */
        dma_wr0 = v;
        FOLLOW(0x08, F_ALO); FOLLOW(0x10, F_AHI); FOLLOW(0x20, F_LLO); FOLLOW(0x40, F_LHI);
    } else if (!(v & 0x80) && (v & 7) == 4) {          /* WR1 */
        dma_wr1 = v; FOLLOW(0x40, F_T1);
    } else if (!(v & 0x80) && (v & 7) == 0) {          /* WR2 */
        dma_wr2 = v; FOLLOW(0x40, F_T2);
    } else if ((v & 0x83) == 0x80) {                   /* WR3 */
        FOLLOW(0x08, F_SKIP); FOLLOW(0x10, F_SKIP);
    } else if ((v & 0x83) == 0x81) {                   /* WR4 */
        dma_wr4 = v;
        FOLLOW(0x04, F_BLO); FOLLOW(0x08, F_BHI); FOLLOW(0x10, F_SKIP);
    } else if ((v & 0xc7) == 0x82) {                   /* WR5 */
        dma_wr5 = v;
    } else if (v == 0xc3) {dma_reset(); dma_enabled = 0;}
    else if (v == 0xc7) dma_cyc_a = 3;
    else if (v == 0xcb) dma_cyc_b = 3;
    else if (v == 0xcf) {dma_ca = dma_a; dma_cb = dma_b; dma_loaded = 1; dma_count = 0;}
    else if (v == 0xbb) dma_follow[dma_nfollow++] = F_MASK;
    else if (v == 0xa7) dma_rindex = 0;
    else if (v == 0x83) {dma_enabled = 0; dma_live = 0;}
    else if (v == 0x87) {
        dma_enabled = 1;
        if ((dma_wr4 & 0x60) == 0x40 && dma_pre && dma_loaded) {
            dma_live = 1; dma_loaded = 0; dma_next = cpu.cyc + dma_period();
        } else dma_run();
    }
#undef FOLLOW
}
/* NextZXOS may keep directory/FAT updates in memory after F_CLOSE: a file the
 * IDE wrote must get F_SYNC before its close. dirty[] marks handles written
 * since their last F_SYNC; closing a dirty handle from the IDE counts. */
static unsigned char dirty[16];
static unsigned unsynced_kernel_closes, sync_calls;

static unsigned char rd(void *unused, unsigned short address) {
    (void)unused;
    unsigned page = regs[0x50 + (address >> 13)];
    return page == 255 ? rom[address & 16383] : ram[page][address & 8191];
}
static void wr(void *unused, unsigned short address, unsigned char value) {
    (void)unused;
    unsigned page = regs[0x50 + (address >> 13)];
    if (page != 255) ram[page][address & 8191] = value;
}
static unsigned short word(unsigned address) {
    return rd(NULL, address) | (rd(NULL, address + 1) << 8);
}
static void putword(unsigned address, unsigned value) {
    wr(NULL, address, value); wr(NULL, address + 1, value >> 8);
}
static unsigned bc(void) {return cpu.b * 256 + cpu.c;}
static unsigned de(void) {return cpu.d * 256 + cpu.e;}
static void setbc(unsigned v) {cpu.b = v >> 8; cpu.c = v;}
static void setde(unsigned v) {cpu.d = v >> 8; cpu.e = v;}
static void sethl(unsigned v) {cpu.h = v >> 8; cpu.l = v;}
static unsigned char flags(void) {
    return cpu.sf*128 + cpu.zf*64 + cpu.yf*32 + cpu.hf*16 + cpu.xf*8 + cpu.pf*4 + cpu.nf*2 + cpu.cf;
}

/* What the tests set for reads: the sprite status (303BH, 0 after a read)
   and the Kempston mouse (FBDFH X, FFDFH Y, FADFH buttons); writes to 57H are
   counted, FEH's last write kept (the border). */
static unsigned char spr_status, mouse[3], border;
static unsigned spr57_writes;
/* The screen line (NextReg 1EH bit 0: the high bit, 1FH: the low byte), from
 * the time: frame_lines lines (311; nx_frame_lines(264): 60Hz) in each
 * frame_length T-states, line 0 at T-state 0. The line goes on between two
 * reads, so a reader can see the low byte carry into the high bit. */
static unsigned frame_lines = 311;
/* The keys planned in time (nx_key_plan, below). */
#define PLAN_MAX 64
static unsigned long plan_from[PLAN_MAX], plan_to[PLAN_MAX];
static unsigned char plan_ch[PLAN_MAX];
static unsigned plan_n;
static int plan_shown = -1;
static unsigned screen_line(void) {return (unsigned)(cpu.cyc % frame_length * frame_lines / frame_length);}
static unsigned char pin(z80 *z, unsigned char port) {
    if (port == 0x6b) return dma_read();
    if (port == 0x3b && z->b == 0x30) {unsigned char v = spr_status; spr_status = 0; return v;}
    if (port == 0xdf && (z->b == 0xfb || z->b == 0xff || z->b == 0xfa))
        return mouse[z->b == 0xfb ? 0 : z->b == 0xff ? 1 : 2];
    if (port == 0x3b && z->b == 0x25) {
        unsigned bank = (regs[0x43] >> 4) & 7, index = regs[0x40];
        if (selected == 0x41) return palettes[bank][index][0];
        if (selected == 0x44) return palettes[bank][index][1];
        if (selected == 0x1e) return screen_line() >> 8;
        if (selected == 0x1f) return screen_line() & 255;
        return regs[selected];
    }
    if (port == 0xfe) {
        unsigned value = 255;
        for (unsigned n = 0; n < 8; n++) if (!(z->b & (1 << n))) value &= rows[n];
        return value;
    }
    return 255;
}
/* AY: the registers written, per chip; FFFDH with FCH-FFH selects the
   chip (FFH the first), else the register; BFFDH writes it. */
static unsigned char ay_chip, ay_sel, ay_regs[3][16];
/* Sprite attributes: 303BH selects the sprite, 57H writes its bytes in turn
   (4 when bit 6 of byte 3 is 0, else 5), then the next sprite. */
static unsigned char sprites[128][5], spr_slot, spr_byte;
static void pout(z80 *z, unsigned char port, unsigned char value) {
    if (port == 0xfd && z->b == 0xff) {
        if (value >= 0xfc) {if (value != 0xfc) ay_chip = 0xff - value;} else ay_sel = value;
        return;
    }
    if (port == 0xfd && z->b == 0xbf) {if (ay_sel < 16) ay_regs[ay_chip][ay_sel] = value; return;}
    if (port == 0xfd && z->b == 0x7f) {
        /* 128K paging on the Next also maps the selected bank at MMU6/7. */
        latch7ffd = value; regs[0x56] = (value & 7) * 2; regs[0x57] = (value & 7) * 2 + 1;
        return;
    }
    if (port == 0xfd && z->b == 0x1f) {latch1ffd = value; return;}
    if (port == 0x3b && z->b == 0x30) {spr_slot = value & 127; spr_byte = 0; return;}
    if (port == 0xfe) border = value;
    if (port == 0x57) {
        spr57_writes++;
        sprites[spr_slot][spr_byte++] = value;
        if (spr_byte == 4 && !(value & 0x40)) {sprites[spr_slot][4] = 0; spr_byte = 5;}
        if (spr_byte == 5) {spr_byte = 0; spr_slot = (spr_slot + 1) & 127;}
        return;
    }
    if (port == 0x6b) {dma_write(value); return;}
    if (port == 0xdf) {
        if (dac_n < DAC_MAX) {dac_value[dac_n] = value; dac_dma[dac_n] = dma_moving; dac_time[dac_n++] = cpu.cyc;}
        return;
    }
    if (port == 0x3b && z->b == 0x24) selected = value;
    else if (port == 0x3b && z->b == 0x25) {
        unsigned bank = (regs[0x43] >> 4) & 7, index = regs[0x40];
        if (selected == 0x40 || selected == 0x43) palette_phase = 0;
        if (selected == 0x41) {
            palettes[bank][index][0] = value;
            palettes[bank][index][1] = !!(value & 3); palette_phase = 0;
            if (!(regs[0x43] & 128)) regs[0x40]++;
        }
        if (selected == 0x44) {
            palettes[bank][index][palette_phase] = value;
            palette_phase ^= 1;
            if (!palette_phase && !(regs[0x43] & 128)) regs[0x40]++;
        }
        if (selected != 0x41 && selected != 0x44) regs[selected] = value;
        /* the sprite attributes 0-4 of the sprite NextReg 34H selects (35H-39H) */
        if (selected >= 0x35 && selected <= 0x39) sprites[regs[0x34] & 127][selected - 0x35] = value;
        if (selected == 2 && (value & 3)) reset_seen = 1;
    }
}
static void error(unsigned n) {cpu.a = n; cpu.cf = 1;}
static void ok(void) {cpu.a = 0; cpu.cf = 0;}
static int handle(void) {return cpu.a < 16 && files[cpu.a] != NULL;}
static void violate(unsigned code) {
    if (!violation) {violation = code; violation_pc = cpu.pc;
        fprintf(stderr, "HOST CONTRACT %u at %04x\n", code, cpu.pc);}
}
static int host_map_ok(void) {
    if (standalone || regs[0x54] != host_map[4]) {
        /* user program call: stand-alone NEX conditions only */
        user_calls++;
        for (unsigned i = 0; i < 4; i++)
            if (regs[0x50 + i] != host_map[i]) {violate(30 + i); return 0;}
        return 1;
    }
    static const unsigned slots[] = {0, 1, 2, 3, 6, 7};
    for (unsigned i = 0; i < 6; i++)
        if (regs[0x50 + slots[i]] != host_map[slots[i]]) {violate(10 + slots[i]); return 0;}
    if (cpu.iy != 0x5c3a) {violate(2); return 0;}
    if (memcmp(ram[10] + 0x1b00, host_sys, sizeof(host_sys))) {violate(20); return 0;}
    if (latch7ffd != ram[10][0x1b5c] || latch1ffd != ram[10][0x1b67]) {violate(21); return 0;}
    return 1;
}
/* The card: drives C: and D:, host folders root/C and root/D. The IDE
 * starts in C:/SLANGIDE (the NEX's folder). Each drive has its own working
 * folder; F_CHDIR changes the one of the drive named (or the current drive),
 * M_GETSETDRV changes which drive is current, as NextZXOS documents. Names
 * are found ignoring case, as on FAT; names starting with '.' are the
 * model's hidden files. The folder C:/SLANGIDE can be missing
 * (nx_slangide_folder(0)): absolute names in it then fail with error 17, as
 * NextZXOS does, until F_MKDIR makes it (relative names still work). */
static int slangide_folder = 1, path_error, curdrv, no_dots;
static unsigned ram_pages = 96;   /* 8K pages of ZX memory: 96 a 1MB Next, 224 a 2MB one */
static char drive_root[2][2100], drive_cwd[2][512];
/* name at address -> host path, drive, absolute path on that drive ("/A/B").
 * The last part need not exist; the folders before it must. */
static int resolve(unsigned address, char *host, size_t size, int *drive, char *abs) {
    char name[512], work[1024]; unsigned i;
    for (i = 0; i < 511 && rd(NULL, address + i); i++) name[i] = rd(NULL, address + i);
    name[i] = 0;
    const char *p = name; int d = curdrv, absolute = 0;
    path_error = 5;
    if (isalpha((unsigned char)p[0]) && p[1] == ':') {
        int letter = toupper((unsigned char)p[0]);
        if (letter != 'C' && letter != 'D') return 0;
        d = letter - 'C'; p += 2; absolute = 1;
    }
    if (*p == '/' || *p == '\\') {absolute = 1; work[0] = 0;}
    else snprintf(work, sizeof(work), "%s", drive_cwd[d][1] ? drive_cwd[d] : "");
    /* walk the parts */
    char parts[32][256]; int n = 0;
    char *copy = strdup(work), *tok = strtok(copy, "/");
    for (; tok && n < 32; tok = strtok(NULL, "/")) snprintf(parts[n++], 256, "%s", tok);
    free(copy);
    copy = strdup(p);
    for (tok = strtok(copy, "/\\"); tok; tok = strtok(NULL, "/\\")) {
        if (!strcmp(tok, ".")) continue;
        if (!strcmp(tok, "..")) {if (n) n--; continue;}
        if (n < 32) snprintf(parts[n++], 256, "%s", tok);
    }
    free(copy);
    abs[0] = 0;
    for (int k = 0; k < n; k++) {strcat(abs, "/"); strcat(abs, parts[k]);}
    if (!n) strcpy(abs, "/");
    if (d == 0 && !slangide_folder && absolute && n && !strcasecmp(parts[0], "SLANGIDE")) {path_error = 17; return 0;}
    /* host path, each part matched ignoring case */
    snprintf(host, size, "%s", drive_root[d]);
    for (int k = 0; k < n; k++) {
        char try[2400]; struct stat st;
        snprintf(try, sizeof(try), "%s/%s", host, parts[k]);
        if (stat(try, &st) != 0) {
            DIR *dir = opendir(host); struct dirent *e; int found = 0;
            while (dir && (e = readdir(dir))) if (!strcasecmp(e->d_name, parts[k])) {
                snprintf(try, sizeof(try), "%s/%s", host, e->d_name); found = 1; break;}
            if (dir) closedir(dir);
            if (!found && k < n - 1) return 0;
        }
        snprintf(host, size, "%s", try);
    }
    *drive = d;
    return 1;
}
static int hostpath(unsigned address, char *path, size_t size) {
    char abs[1024]; int d;
    return resolve(address, path, size, &d, abs);
}
/* Folders read by F_OPENDIR: the entries chosen, sorted if asked. */
typedef struct {char name[262]; unsigned char attr; unsigned long size;} dentry;
static dentry *dir_entries[16];
static unsigned dir_count[16], dir_next[16];
static int dentry_cmp(const void *a, const void *b) {
    return strcasecmp(((const dentry *)a)->name, ((const dentry *)b)->name);
}
static int freehandle(void) {
    for (int h = 1; h < 16; h++) if (!files[h] && !dir_entries[h]) return h;
    return -1;
}
/* Approximate SD cost: 40 T-states per byte, raising frame interrupts. */
static void spend(unsigned long cycles) {
    cpu.cyc += cycles;
}
static int injected(unsigned hook, unsigned *count) {
    if (hook != fail_hook || ++fail_count < fail_nth) return 0;
    if (fail_count >= fail_nth + fail_times - 1) fail_hook = 256;
    if (fail_mode == 1 && count) {*count /= 2; return 0;}
    if (fail_mode == 2 && count) return 2;   /* F_READ: the data comes back changed */
    if (fail_mode == 3 && hook == 0x9d) {*count /= 2; return 3;}
    error(6);
    return 1;
}
static void api(void) {
    unsigned ret = word(cpu.sp), hook = rd(NULL, ret);
    cpu.sp += 2; cpu.pc = ret + 1; api_count++; api_hooks[hook & 255]++;
    if (!host_map_ok()) return;
    if ((hook == 0x9a || hook == 0x9b || hook == 0xad || hook == 0x9f || hook == 0xb0 || hook == 0xaa) && injected(hook, NULL)) return;
    switch (hook) {
    case 0x88:
        cpu.a = 0; cpu.cf = 0; setbc(0x4e58); setde(dos_major * 256 + dos_minor); sethl(0);
        break;
    case 0x94: {
        if (de() != 0x01bd || cpu.c != 7 || cpu.h_ != 0) {error(2); break;}
        if (injected(hook, NULL)) {cpu.cf = 0; break;}      /* A = 6, CF clear: +3DOS failure */
        unsigned reason = cpu.l_;
        if (reason == 1) {
            alloc_calls++;
            if (fail_alloc > 0 && --fail_alloc == 0) {cpu.cf = 0; cpu.a = 23; break;}
            int page;
            for (page = ram_pages - 1; page >= 18 && allocated[page]; page--);  /* from the top */
            if (page < 18) {cpu.cf = 0; cpu.a = 36; break;}
            allocated[page] = 1; cpu.e = page; cpu.cf = 1;
        } else if (reason == 3) {
            free_calls++;
            if (!allocated[cpu.e_]) {violate(3); break;}
            allocated[cpu.e_] = 0; cpu.cf = 1;
        } else if (reason == 0) {cpu.e = ram_pages; cpu.cf = 1;
        } else if (reason == 2) {                               /* 0-17 are NextZXOS's */
            if (cpu.e_ >= ram_pages) {cpu.cf = 0; cpu.a = 21; break;}
            if (cpu.e_ < 18 || allocated[cpu.e_]) {cpu.cf = 0; cpu.a = 36; break;}
            allocated[cpu.e_] = 1; cpu.cf = 1;
        } else if (reason == 4) {
            unsigned n = 0; for (unsigned p = 18; p < ram_pages; p++) n += !allocated[p];
            cpu.e = n; cpu.cf = 1;
        } else {cpu.cf = 0; cpu.a = 2;}
        break;
    }
    case 0x9a: {
        char path[2400]; struct stat st;
        if (fail_open > 0) {fail_open--; error(5); break;}
        if (!hostpath(cpu.ix, path, sizeof(path))) {error(path_error); break;}
        int exists = stat(path, &st) == 0;
        if ((cpu.b & 4) && exists && !(cpu.b & 8)) {error(18); break;}
        if (!(cpu.b & 4) && !exists) {error(5); break;}
        const char *mode = (cpu.b & 4) ? "wb" : ((cpu.b & 2) ? "r+b" : "rb");
        FILE *f = fopen(path, mode);
        if (!f) {error(5); break;}
        int h = freehandle();
        if (h < 0) {fclose(f); error(23); break;}
        files[h] = f; cpu.a = h; cpu.cf = 0; break;
    }
    case 0x9b:
        if (cpu.a < 16 && dir_entries[cpu.a]) {
            free(dir_entries[cpu.a]); dir_entries[cpu.a] = NULL; ok(); break;}
        if (!handle()) {error(7); break;}
        if (dirty[cpu.a] && regs[0x54] == host_map[4]) unsynced_kernel_closes++;
        dirty[cpu.a] = 0;
        fclose(files[cpu.a]); files[cpu.a] = NULL; ok(); break;
    case 0x9c:
        if (!handle()) {error(7); break;}
        sync_calls++;
        if (injected(hook, NULL)) break;
        fflush(files[cpu.a]); dirty[cpu.a] = 0; ok(); break;
    case 0x9d: {
        if (!handle()) {error(7); break;}
        if (fail_read > 0) {fail_read--; error(6); break;}
        unsigned count = bc(), position = cpu.ix, n = 0;
        int changed = injected(hook, &count);
        if (changed == 1) break;
        for (; n < count; n++) {int b = fgetc(files[cpu.a]); if (b == EOF) break; wr(NULL, position + n, b);}
        if (changed == 2 && n) wr(NULL, position + n / 2, rd(NULL, position + n / 2) ^ 0x20);
        spend(40UL * n);
        setbc(n); setde(n); sethl(position + n);
        if (changed == 3) error(6); else ok();
        break;
    }
    case 0x9e: {
        if (!handle()) {error(7); break;}
        unsigned count = bc(), position = cpu.ix, n = 0;
        if (injected(hook, &count)) break;
        for (; n < count; n++) if (fputc(rd(NULL, position + n), files[cpu.a]) == EOF) break;
        if (n) dirty[cpu.a] = 1;
        spend(40UL * n);
        setbc(n); ok(); break;
    }
    case 0x9f: {
        if (!handle()) {error(7); break;}
        unsigned long offset = ((unsigned long)bc() << 16) | de();
        FILE *f = files[cpu.a]; fseek(f, 0, SEEK_END); unsigned long size = ftell(f);
        if (offset > size) offset = size;
        fseek(f, offset, SEEK_SET); setbc(offset >> 16); setde(offset); ok(); break;
    }
    case 0xad: {
        char path[2400]; struct stat st;
        if (!hostpath(cpu.ix, path, sizeof(path)) || stat(path, &st) || S_ISDIR(st.st_mode) || remove(path)) {
            error(6); break;}
        ok(); break;
    }
    case 0xaa: {    /* F_MKDIR: the IDE only makes C:/SLANGIDE */
        char name[16]; unsigned i;
        for (i = 0; i < 15 && rd(NULL, cpu.ix + i); i++) name[i] = rd(NULL, cpu.ix + i);
        name[i] = 0;
        if (strcmp(name, "C:/SLANGIDE")) {error(7); break;}
        if (slangide_folder) {error(18); break;}
        slangide_folder = 1; ok(); break;
    }
    case 0x89:      /* M_GETSETDRV: bits 7-3 = the letter (C = 2) */
        if (!cpu.a) {cpu.a = (2 + curdrv) << 3; cpu.cf = 0; break;}
        if ((cpu.a >> 3) != 2 && (cpu.a >> 3) != 3) {error(5); break;}
        curdrv = (cpu.a >> 3) - 2; cpu.a = (2 + curdrv) << 3; cpu.cf = 0; break;
    case 0xa3: {    /* F_OPENDIR: B = mode ($10 long names), C = sort / filter */
        char path[2400], abs[1024]; int d; struct stat st;
        if (!resolve(cpu.ix, path, sizeof(path), &d, abs) || stat(path, &st) || !S_ISDIR(st.st_mode)) {
            error(path_error == 17 ? 17 : 5); break;}
        int h = freehandle();
        if (h < 0) {error(23); break;}
        unsigned filter = (cpu.b & 0x80) ? cpu.c : 0, n = 0, room = 16;
        dentry *list = malloc(room * sizeof(dentry));
        DIR *dir = opendir(path); struct dirent *e;
        if (strcmp(abs, "/") && !no_dots) {     /* . and .. (not in a drive's root, as on FAT; some cards: never) */
            const char *dots[] = {".", ".."};
            for (int k = 0; k < 2; k++) if (!(filter & 0x20) && !(filter & 0x40)) {
                memset(&list[n], 0, sizeof(dentry)); strcpy(list[n].name, dots[k]); list[n++].attr = 0x10;}
        }
        while ((e = readdir(dir))) {
            if (e->d_name[0] == '.') {if (filter & 0x10) continue; if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;}
            char full[2700]; struct stat est;
            snprintf(full, sizeof(full), "%s/%s", path, e->d_name);
            if (stat(full, &est)) continue;
            int isdir = S_ISDIR(est.st_mode);
            if ((isdir && (filter & 0x40)) || (!isdir && (filter & 0x80))) continue;
            if (n == room) {room *= 2; list = realloc(list, room * sizeof(dentry));}
            memset(&list[n], 0, sizeof(dentry));
            snprintf(list[n].name, sizeof(list[n].name), "%s", e->d_name);
            list[n].attr = (isdir ? 0x10 : 0x20) | (e->d_name[0] == '.' ? 0x02 : 0);   /* hidden */
            list[n].size = isdir ? 0 : est.st_size; n++;
        }
        closedir(dir);
        if (filter & 0x08) {   /* sorted by name (the dots stay first) */
            unsigned first = 0;
            while (first < n && (!strcmp(list[first].name, ".") || !strcmp(list[first].name, ".."))) first++;
            qsort(list + first, n - first, sizeof(dentry), dentry_cmp);
        }
        dir_entries[h] = list; dir_count[h] = n; dir_next[h] = 0;
        cpu.a = h; cpu.c = (filter & 0x08) ? 1 : 0; cpu.cf = 0; break;
    }
    case 0xa4: {    /* F_READDIR: attribute, name, time, date, size */
        unsigned h = cpu.a;
        if (h >= 16 || !dir_entries[h]) {error(7); break;}
        if (dir_next[h] >= dir_count[h]) {cpu.a = 0; cpu.cf = 0; break;}
        dentry *e = &dir_entries[h][dir_next[h]++];
        unsigned at = cpu.ix, i;
        wr(NULL, at++, e->attr);
        for (i = 0; e->name[i]; i++) wr(NULL, at++, e->name[i]);
        wr(NULL, at++, 0);
        for (i = 0; i < 4; i++) wr(NULL, at++, 0);
        for (i = 0; i < 4; i++) wr(NULL, at++, (e->size >> (8 * i)) & 255);
        cpu.a = 1; cpu.cf = 0; break;
    }
    case 0xa8: {    /* F_GETCWD: the working folder of the drive, without it */
        if (cpu.a != '*') {error(5); break;}
        const char *c = drive_cwd[curdrv][0] ? drive_cwd[curdrv] : "/";
        unsigned i;
        for (i = 0; c[i]; i++) wr(NULL, cpu.ix + i, c[i]);
        wr(NULL, cpu.ix + i, 0); ok(); break;
    }
    case 0xa9: {    /* F_CHDIR: that drive's working folder; the drive stays */
        char path[2400], abs[1024]; int d; struct stat st;
        if (!resolve(cpu.ix, path, sizeof(path), &d, abs) || stat(path, &st) || !S_ISDIR(st.st_mode)) {
            error(path_error == 17 ? 17 : 5); break;}
        snprintf(drive_cwd[d], sizeof(drive_cwd[d]), "%s", strcmp(abs, "/") ? abs : "");
        ok(); break;
    }
    case 0xb0: {    /* F_RENAME: IX = old, DE = new (any folder of the same drive); the
                       new name must not exist */
        char from[2400], to[2400], abs[1024]; struct stat st; int d1, d2;
        if (!resolve(cpu.ix, from, sizeof(from), &d1, abs) || !resolve(de(), to, sizeof(to), &d2, abs)) {
            error(6); break;}
        if (stat(from, &st) != 0 || d1 != d2) {error(6); break;}
        if (stat(to, &st) == 0) {error(18); break;}
        if (rename(from, to)) {error(6); break;}
        size_t n = strlen(to);
        const char *base = strrchr(from, '/');
        base = base ? base + 1 : from;
        /* the editor's work file (~SLCn.TMP) taking a NEX's name: an export (an
           old NEX put back from its aside name ~SLBn.TMP is not) */
        if (log_pc[1] != 65536 && n > 4 && strcasecmp(to + n - 4, ".NEX") == 0 && n < sizeof(log_path)
            && strncasecmp(base, "~SLC", 4) == 0) {
            memcpy(log_path, to, n + 1);
        }
        ok(); break;
    }
    default:
        fprintf(stderr, "unimplemented API %02x at %04x\n", hook, ret);
        violate(99);
    }
}

int nx_init(const char *directory, const char *nexname) {
    for (unsigned n = 0; n < 16; n++) if (files[n]) {fclose(files[n]); files[n] = NULL;}
    memset(ram, 0, sizeof(ram)); memset(regs, 0, sizeof(regs)); memset(allocated, 0, sizeof(allocated));
    memset(rows, 255, sizeof(rows)); memset(api_hooks, 0, sizeof(api_hooks));
    palette_phase = 0; fail_alloc = fail_open = fail_read = 0;
    violation = violation_pc = 0; alloc_calls = free_calls = 0;
    dos_major = 2; dos_minor = 9; core_version = 0x31;
    for (unsigned b = 0; b < 8; b++) for (unsigned i = 0; i < 256; i++) {
        palettes[b][i][0] = (i * 17 + b * 13) & 255; palettes[b][i][1] = (i + b) & 1;
    }
    /* ROM: RST 08H and RST 10H are trapped; everything else is HALT, but
       for the IM 1 frame interrupt: EI, RET (a NEX runs in IM 1). */
    memset(rom, 0x76, sizeof(rom));
    rom[0x38] = 0xFB; rom[0x39] = 0xC9;
    ay_chip = ay_sel = 0; memset(ay_regs, 0, sizeof(ay_regs));
    spr_slot = spr_byte = 0; memset(sprites, 0, sizeof(sprites));
    spr_status = border = 0; spr57_writes = 0; memset(mouse, 0, sizeof(mouse));
    strncpy(root, directory, sizeof(root) - 1);
    /* directory = the card: C/ and D/ in it; the NEX is in C/SLANGIDE */
    snprintf(drive_root[0], sizeof(drive_root[0]), "%s/C", root);
    snprintf(drive_root[1], sizeof(drive_root[1]), "%s/D", root);
    strcpy(drive_cwd[0], "/SLANGIDE"); drive_cwd[1][0] = 0; curdrv = 0; no_dots = 0; ram_pages = 96; standalone = 0;
    for (unsigned n = 0; n < 16; n++) if (dir_entries[n]) {free(dir_entries[n]); dir_entries[n] = NULL;}
    char path[2300]; snprintf(path, sizeof(path), "%s/C/SLANGIDE/%s", root, nexname);
    FILE *f = fopen(path, "rb"); if (!f) return 0;
    unsigned char header[512]; if (fread(header, 1, 512, f) != 512) {fclose(f); return 0;}
    if (fread(ram[4], 1, 8192, f) != 8192 || fread(ram[5], 1, 8192, f) != 8192) {fclose(f); return 0;}
    files[0] = f;
    regs[1] = core_version; regs[0xe] = 10; regs[0x07] = 0; regs[0x05] = 0;
    regs[0x43] = 0x80; regs[0x40] = 23; regs[0x14] = 0xe3;
    const unsigned char map[] = {255, 255, 10, 11, 4, 5, 0, 1};
    memcpy(regs + 0x50, map, 8); memcpy(host_map, map, 8);
    latch7ffd = 0x10; latch1ffd = 4;
    for (unsigned i = 0; i < sizeof(host_sys); i++) host_sys[i] = (i * 29 + (i >> 3) + 0x53) & 255;
    host_sys[0x5c] = latch7ffd; host_sys[0x67] = latch1ffd;
    memcpy(ram[10] + 0x1b00, host_sys, sizeof(host_sys));
    interrupt_at = 65536; natural_frames = 1; user_calls = 0; lai_misreads = 0;
    fail_hook = 256; trace_on = 0; copper_at = dma_at = 0; dma_enabled = 0; dma_reset(); dma_bytes = dma_runs = 0;
    dma_mask = 0x7f; dma_rindex = dma_in_count = dma_step_in = 0; dac_n = 0; frame_length = 560000;
    frame_lines = 311; plan_n = 0; plan_shown = -1;
    dma_writes = 0;
    watch_pc = 65536; watch_len = 0; also_n = 0; stop_pc2 = 65536;
    memset(dirty, 0, sizeof(dirty)); unsynced_kernel_closes = sync_calls = 0;
    slangide_folder = 1;
    z80_init(&cpu); cpu.read_byte = rd; cpu.write_byte = wr; cpu.port_in = pin; cpu.port_out = pout;
    cpu.pc = header[14] | header[15] << 8; cpu.sp = header[12] | header[13] << 8; cpu.c = 0;
    cpu.iy = 0x5c3a;
    reset_seen = 0; api_count = 0; print_len = 0; printed[0] = 0;
    next_frame = frame_length; frames_raised = 0; stop_pc = 65536;
    return 1;
}
/* Keys in time, for the ROM's KEY_SCAN (028EH), KEY_TEST (031EH) and
 * KEY_CODE (0333H), which the model has not: nx_key_plan(from, to, ch) holds
 * the key ch (what KEY_CODE gives) from T-state `from` until before `to`.
 * While a plan is set, stand-ins at those addresses give the key held as
 * KEY_SCAN is entered (no key between the plan's keys), as test_pcm's do: the
 * keys are read there, as the ROM reads the matrix there, and the stand-ins
 * stay as they are until the next KEY_SCAN (never rewritten while they run). */
static void rom_bytes(unsigned address, const unsigned char *data, unsigned n) {
    memcpy(rom + address, data, n);
}
static void plan_show(void) {
    int ch = 0;
    for (unsigned i = 0; i < plan_n; i++)
        if (cpu.cyc >= plan_from[i] && cpu.cyc < plan_to[i]) {ch = plan_ch[i]; break;}
    if (ch == plan_shown) return;
    plan_shown = ch;
    if (!ch) {
        static const unsigned char none[] = {0x26, 0x12, 0xF6, 0x01, 0xC9};   /* LD H,12H; OR 1; RET */
        rom_bytes(0x028E, none, sizeof(none));
        return;
    }
    static const unsigned char scan[] = {0xAF, 0xC9};                        /* XOR A; RET */
    unsigned char test[] = {0x3E, (unsigned char)ch, 0x37, 0xC9};            /* LD A,ch; SCF; RET */
    unsigned char code[] = {0x21, (unsigned char)ch, 0x02, 0x7D, 0xC9};      /* LD HL,02chH; LD A,L; RET */
    rom_bytes(0x028E, scan, sizeof(scan));
    rom_bytes(0x031E, test, sizeof(test));
    rom_bytes(0x0333, code, sizeof(code));
}
void nx_key_plan(unsigned long from, unsigned long to, unsigned ch) {
    if (plan_n < PLAN_MAX) {plan_from[plan_n] = from; plan_to[plan_n] = to; plan_ch[plan_n++] = ch & 255;}
    plan_shown = -1;
}
void nx_key_plan_clear(void) {plan_n = 0; plan_shown = -1;}
void nx_frame_lines(unsigned n) {frame_lines = n;}
/* 0 = steps used up, 1 = HALT (if requested), 2 = soft reset, 3 = stop PC,
 * 4 = host contract violation. */
static unsigned long long total_steps;   /* every step nx_run has made */
unsigned long long nx_total_steps(void) {return total_steps;}
unsigned long long nx_cycles(void) {return cpu.cyc;}       /* T-states so far (the editor's speed) */
int nx_run(unsigned steps, int stop_on_halt) {
    for (unsigned n = 0; n < steps; n++, total_steps++) {
        if (violation) return 4;
        if (reset_seen) return 2;
        if (cpu.pc == log_pc[0] || cpu.pc == log_pc[1]) {   /* once per arrival, even across stops there */
            if (log_skip != cpu.pc) {log_skip = cpu.pc; log_kind = cpu.pc == log_pc[0] ? 1 : 2; return 5;}
        } else log_skip = 65536;
        if (cpu.pc == stop_pc || cpu.pc == stop_pc2) return 3;
        if (plan_n && cpu.pc == 0x028E && regs[0x50] == 255) plan_show();   /* KEY_SCAN entered */
        if (cpu.pc == 8 && regs[0x50] == 255) {api(); continue;}
        if (cpu.pc == 0x10 && regs[0x50] == 255) {
            if (!host_map_ok()) return 4;
            if (print_len < sizeof(printed) - 1) {printed[print_len++] = cpu.a; printed[print_len] = 0;}
            cpu.pc = word(cpu.sp); cpu.sp += 2; continue;
        }
        if (stop_on_halt && cpu.halted) return 1;
        while (dma_live && dma_pre && cpu.cyc >= dma_next) dma_tick();
        if (cpu.cyc >= next_frame) {
            next_frame = cpu.cyc + frame_length;
            if (cpu.iff1 && natural_frames) {z80_gen_int(&cpu, 255); frames_raised++;}
        }
        if (cpu.pc == interrupt_at && cpu.iff1) {
            interrupt_at = 65536; z80_gen_int(&cpu, 255); frames_raised++;
        }
        if (copper_at && cpu.cyc >= copper_at) {
            copper_at = 0;
            if (regs[0x62] & 0xc0) regs[copper_reg] = copper_value;
        }
        if (dma_at && cpu.cyc >= dma_at) {
            dma_at = 0;
            if (dma_enabled) ram[dma_page][dma_offset & 8191] = dma_value;
        }
        if (trace_on) hit[cpu.pc] = 1;
        if (watch_len < sizeof(watched)) {
            int seen = cpu.pc == watch_pc;
            for (unsigned i = 0; i < also_n && !seen; i++)
                seen = cpu.pc == also_pc[i] && regs[0x50 + (cpu.pc >> 13)] == also_page[i];
            if (seen) watched[watch_len++] = cpu.a;
        }
        if (rd(NULL, cpu.pc) == 0xED && rd(NULL, (cpu.pc + 1) & 65535) == 0x94) {
            /* Z80N PIXELAD (the vendored core has no Z80N): HL = ULA pixel
             * address of y = D, x = E. */
            unsigned d = cpu.d, e = cpu.e;
            sethl(0x4000 | ((d & 0xC0) << 5) | ((d & 7) << 8) | ((d & 0x38) << 2) | (e >> 3));
            cpu.pc = (cpu.pc + 2) & 65535; cpu.cyc += 8;
            continue;
        }
        if (rd(NULL, cpu.pc) == 0xED && (rd(NULL, (cpu.pc + 1) & 65535) == 0x91 ||
                                         rd(NULL, (cpu.pc + 1) & 65535) == 0x92)) {
            /* Z80N NEXTREG reg,n (ED 91) and NEXTREG reg,A (ED 92): as a
             * write to 253BH, the selected register (243BH) kept. */
            unsigned imm = rd(NULL, (cpu.pc + 1) & 65535) == 0x91;
            unsigned reg = rd(NULL, (cpu.pc + 2) & 65535);
            unsigned value = imm ? rd(NULL, (cpu.pc + 3) & 65535) : cpu.a;
            unsigned char b = cpu.b, sel = selected;
            cpu.b = 0x25; selected = reg; pout(&cpu, 0x3b, value); cpu.b = b; selected = sel;
            cpu.pc = (cpu.pc + 3 + imm) & 65535; cpu.cyc += imm ? 20 : 17;
            continue;
        }
        if (lai_misreads && rd(NULL, cpu.pc) == 0xED && rd(NULL, (cpu.pc + 1) & 65535) == 0x57) {
            z80_step(&cpu); cpu.pf = 0; lai_misreads--;
            continue;
        }
        z80_step(&cpu);
    }
    return 0;
}
void nx_lai_misread(unsigned n) {lai_misreads = n;}
void nx_fail_hook(unsigned hook, unsigned nth, unsigned mode) {
    fail_hook = hook; fail_nth = nth; fail_mode = mode; fail_count = 0; fail_times = 1;
}
/* Like nx_fail_hook, but `times` consecutive calls fail. */
void nx_fail_hook_n(unsigned hook, unsigned nth, unsigned mode, unsigned times) {
    nx_fail_hook(hook, nth, mode); fail_times = times;
}
void nx_copper_arm(unsigned delay, unsigned reg, unsigned value) {
    copper_at = cpu.cyc + delay; copper_reg = reg & 255; copper_value = value & 255;
}
void nx_dma_arm(unsigned delay, unsigned page, unsigned offset, unsigned value) {
    dma_at = cpu.cyc + delay; dma_page = page & 255; dma_offset = offset; dma_value = value & 255;
}
unsigned nx_dma_enabled(void) {return dma_enabled;}
unsigned nx_dma_live(void) {return dma_live;}           /* a burst transfer is going on */
unsigned nx_dma_prescaler(void) {return dma_pre;}
void nx_dma_step_before_in(unsigned n) {dma_step_in = n; dma_in_count = 0;}
/* The next address of port A (0) or B (1), or A's start (2); n bytes of a burst transfer now
   (the transfer then waits as long before its next byte); writes to 6BH. */
unsigned nx_dma_addr(unsigned which) {return which == 2 ? dma_a : which ? dma_cb : dma_ca;}
void nx_dma_advance(unsigned n) {while (n-- && dma_live) dma_tick();}
unsigned long nx_dma_writes(void) {return dma_writes;}
/* 1/50 s in T-states (560,000: 28MHz; 70,000: 3.5MHz): the frame interrupts
 * and the DMA's prescaler time. Set after nx_init. */
void nx_frame_length(unsigned long t) {frame_length = t; next_frame = cpu.cyc + t;}
unsigned nx_dac_count(void) {return dac_n;}
unsigned nx_dac_value(unsigned i) {return i < dac_n ? dac_value[i] : 0;}
unsigned long long nx_dac_time(unsigned i) {return i < dac_n ? dac_time[i] : 0;}
unsigned nx_dac_by_dma(unsigned i) {return i < dac_n ? dac_dma[i] : 0;}   /* 0: an OUT */
void nx_dac_clear(void) {dac_n = 0;}
unsigned long nx_dma_bytes(void) {return dma_bytes;}
unsigned long nx_dma_runs(void) {return dma_runs;}
unsigned nx_unsynced_kernel_closes(void) {return unsynced_kernel_closes;}
unsigned nx_sync_calls(void) {return sync_calls;}
void nx_trace(unsigned on) {trace_on = on; if (on) memset(hit, 0, sizeof(hit));}
unsigned nx_hit(unsigned address) {return hit[address & 65535];}
void nx_break_at(unsigned address) {stop_pc = address;}
void nx_break_also(unsigned address) {stop_pc2 = address;}
void nx_log_at(unsigned compiled, unsigned exported) {
    log_pc[0] = compiled; log_pc[1] = exported; log_skip = 65536; log_kind = 0; log_path[0] = 0;
}
/* After nx_run returned 5: 1 = at log_pc[0], 2 = at log_pc[1]. Clears it. */
int nx_log_take(void) {int kind = log_kind; log_kind = 0; return kind;}
const char *nx_log_path(void) {return log_path;}
void nx_watch(unsigned address) {watch_pc = address; watch_len = 0; also_n = 0;}
void nx_watch_also(unsigned address, unsigned page) {
    if (also_n < 4) {also_pc[also_n] = address; also_page[also_n++] = page;}
}
unsigned nx_watch_len(void) {return watch_len;}
unsigned nx_watched(unsigned i) {return i < watch_len ? watched[i] : 0;}
void nx_keys(unsigned row, unsigned mask) {
    memset(rows, 255, sizeof(rows)); if (row < 8) rows[row] = mask;
}
void nx_key_add(unsigned row, unsigned mask) {if (row < 8) rows[row] &= mask;}
void nx_interrupt_at(unsigned address) {interrupt_at = address;}
void nx_natural_frames(unsigned on) {natural_frames = on;}
unsigned nx_ay(unsigned chip, unsigned reg) {return ay_regs[chip % 3][reg & 15];}
void nx_sprite_show(unsigned n) {sprites[n & 127][3] = 0x80;}
unsigned nx_sprite_attr(unsigned n, unsigned i) {return sprites[n & 127][i % 5];}
void nx_set_spr_status(unsigned v) {spr_status = v;}
void nx_set_mouse(unsigned i, unsigned v) {mouse[i % 3] = v;}
unsigned nx_spr57_writes(void) {return spr57_writes;}
unsigned nx_border(void) {return border;}
unsigned nx_sprites_visible(void) {
    unsigned count = 0;
    for (unsigned n = 0; n < 128; n++) count += sprites[n][3] >> 7;
    return count;
}
unsigned nx_user_calls(void) {return user_calls;}
void nx_set_iy(unsigned v) {cpu.iy = v;}
void nx_set_im(unsigned m) {cpu.interrupt_mode = m;}
void nx_set_pc(unsigned v) {cpu.pc = v & 65535;}
void nx_set_sp(unsigned v) {cpu.sp = v & 65535;}
void nx_standalone(void) {standalone = 1;}   /* calls are a user program's, not the IDE gate's */
void nx_set_mmu(unsigned slot, unsigned page) {regs[0x50 + (slot & 7)] = page & 255;}
void nx_set_nextreg(unsigned reg, unsigned value) {regs[reg & 255] = value & 255;}
unsigned nx_latch(unsigned n) {return n ? latch1ffd : latch7ffd;}
void nx_fault(unsigned n, unsigned count) {
    switch (n) {case 0: fail_alloc = count; break; case 1: fail_open = count; break;
    case 2: fail_read = count; break;}
}
void nx_dos_version(unsigned major, unsigned minor) {dos_major = major; dos_minor = minor;}
void nx_core_version(unsigned v) {regs[1] = v;}
void nx_close_handle(unsigned h) {if (h < 16 && files[h]) {fclose(files[h]); files[h] = NULL;}}
unsigned nx_open_handles(void) {unsigned n = 0; for (unsigned h = 0; h < 16; h++) n += !!files[h]; return n;}
unsigned nx_allocated(void) {unsigned n = 0; for (unsigned i = 0; i < 256; i++) n += !!allocated[i]; return n;}
unsigned nx_alloc_calls(void) {return alloc_calls;}
unsigned nx_free_calls(void) {return free_calls;}
unsigned nx_api_hook(unsigned hook) {return api_hooks[hook & 255];}
void nx_no_dots(int on) {no_dots = on;}
void nx_take_page(unsigned page) {allocated[page & 255] = 1;}     /* in use before the IDE starts */
void nx_ram_2mb(void) {ram_pages = 224;}                           /* call before the IDE starts */
void nx_set_cwd(const char *path) {snprintf(drive_cwd[0], sizeof(drive_cwd[0]), "%s", path);}
unsigned nx_slangide_folder(int there) {if (there >= 0) slangide_folder = there; return slangide_folder;}
unsigned nx_violation(void) {return violation;}
unsigned nx_frames_raised(void) {return frames_raised;}
unsigned nx_reg(unsigned n) {
    switch (n) {case 0: return cpu.pc; case 1: return cpu.sp; case 2: return cpu.a * 256 + flags();
    case 3: return bc(); case 4: return de(); case 5: return cpu.h * 256 + cpu.l;
    case 6: return cpu.ix; case 7: return cpu.iy; case 8: return cpu.iff1; case 9: return cpu.interrupt_mode;
    case 10: return cpu.i; default: return 0;}
}
unsigned nx_peek(unsigned address) {return rd(NULL, address);}
void nx_poke(unsigned address, unsigned value) {wr(NULL, address, value);}
/* Stand-ins for ROM routines (until the next nx_init). */
void nx_rom_poke(unsigned address, unsigned value) {rom[address & 16383] = value;}
unsigned nx_phys(unsigned page, unsigned offset) {return ram[page & 255][offset & 8191];}
unsigned nx_nextreg(unsigned reg) {return regs[reg & 255];}
unsigned nx_palette(unsigned bank, unsigned index) {return palettes[bank & 7][index & 255][0] * 2 + palettes[bank & 7][index & 255][1];}
int nx_reset_seen(void) {return reset_seen;}
const char *nx_output(void) {return printed;}
void nx_putword(unsigned address, unsigned value) {putword(address, value);}
/* Call a routine with the current memory map. The return address points at
 * `ret_stop`, which must be mapped; the run stops there (result 3). */
int nx_call(unsigned address, unsigned af, unsigned bc_, unsigned de_, unsigned hl_,
            unsigned sp_, unsigned ret_stop, unsigned steps) {
    cpu.sp = sp_; cpu.sp -= 2; putword(cpu.sp, ret_stop); stop_pc = ret_stop;
    cpu.pc = address; cpu.a = af >> 8; cpu.cf = af & 1; cpu.zf = (af >> 6) & 1;
    setbc(bc_); setde(de_); sethl(hl_); cpu.halted = 0;
    unsigned logging[2] = {log_pc[0], log_pc[1]};  /* no log stops inside a call */
    log_pc[0] = log_pc[1] = 65536;
    int result = nx_run(steps, 1); stop_pc = 65536;
    log_pc[0] = logging[0]; log_pc[1] = logging[1]; return result;
}
void nx_phys_poke(unsigned page, unsigned offset, unsigned value) {ram[page & 255][offset & 8191] = value;}
