/* A small model of an X1 running LSX-Dodgers, for the x1 host's tests
 * (tests/x1/, docs/x1.md). Not an emulator: it has what the IDE's kernel
 * touches, and the tests choose how it answers.
 *
 * - 64K of RAM. Page 0 holds LSX's jumps (0000H JP <warm boot>, 0005H JP
 *   <BDOS>) in ordinary memory; the model answers or stops only when the PC
 *   reaches those bodies (TPA top), as on the real machine. On LSX-Dodgers
 *   1.62c (0006H) is D706H (D106H with hdd.com) and points at a JP to the
 *   body (DC62H); (0001H) is EE03H (CPM_WBOOT, in LSX's work area: 1.62c to
 *   1.64), a JP to D709H. The model answers at the (0006H) address itself;
 *   (0001H) is EE03H with a JP to (0006H) + 3, where it stops (CSCP).
 * - LSX-Dodgers 1.64 (6FH's DE 0164H or later, x1_lsx_version): its folder
 *   calls as 1.64's source has them (lsx164()).
 * - I/O addresses are 16 bits: B is the high byte for IN r,(C) and OUT (C),r
 *   (the kernel's), A for IN A,(n) and OUT (n),A (slang's lib/x1_ide.asm).
 * - BDOS: the calls the kernel makes, on a temporary folder per drive.
 *
 * The Z80 is superzazu/z80 (tests/vendor, MIT). */
#include "../vendor/z80.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <dirent.h>
#include <sys/stat.h>

static z80 cpu;
static unsigned char typeahead[16];
static unsigned typeahead_n;
static unsigned bdos_calls[256];
static unsigned opens_with_copy;     /* 0FH while 11H's copy of an entry is live (LSX may use it) */
static unsigned char ei_mask[256];
static unsigned cpu_function;
/* Fault injection: the n-th call of a function (and `times` - 1 after it)
 * fails: A = 0FFH, HL = 0, nothing done. */
/* Failures to give: per function, the nth call and the times after it. On a
 * failure A = 0FFH; HL = 0, or left as it was (fail_keep_hl: a hard error that
 * does not touch HL). */
static unsigned fail_nth[256], fail_times[256], fail_count[256];
/* A warm boot instead of a call: the nth call of a function from now and
 * the times - 1 after it (LSX's "Error!" inside it). */
static unsigned wboot_fn = 256, wboot_nth, wboot_times, wboot_count;
static int fail_keep_hl;
/* 1BH's A:-D: (2 sectors of 512 a cluster): 1000 clusters, a 1MB disk as an
 * FD's; x1_disk_size makes them a hard disk's (2MB or more). */
static unsigned disk_clusters = 1000, disk_free = 800;
static unsigned lsx_bc = 0x011d, lsx_de = 0x0162, lsx_hl = 0;   /* 6FH's answer */
/* LSX-Dodgers 1.64's folder calls (its LDFILE.ASM, LDOS.ASM; 1.62c and 1.63
 * have the others): a folder it cannot read, or a cluster in FCB+0EH that is
 * not a folder's, is an error (A = 0FFH; 1.63 used the root instead: SDIRX0);
 * 5AH answers 0FFH for a folder that is not there and moves to the root by
 * "\" right after a COM starts too. */
#define LSX_PATH 0xed5c
static int lsx164(void) {return lsx_de >= 0x0164;}
/* LSX's work area: a page (EEH on the X1's 1.62c-1.64; F4H on 1.61a and
 * 1.61b), the page of (0001H), the I register's; the places in it are the
 * same in every version (x1_lsx_page) */
static unsigned lsx_page = 0xee;
#define LW(offset) (lsx_page << 8 | (offset))
/* Lookups that search the root (LSX does when it cannot read the current
 * folder's first sector): per function, the nth call and the
 * times after it. */
static unsigned fb_nth[256], fb_times[256], fb_count[256];
static unsigned fail_a = 0xff;            /* A on a failure (5AH: LSX says 0 and does not move) */
static unsigned char ram[65536];
static unsigned wboot_body, bdos_body, stop_pc = 65536;
static int wboot_seen, wboot_iff, violation;
static char console[8192];
static unsigned console_len;
static unsigned long long total_steps;
static unsigned long long prof[65536];   /* T-states spent at each address (x1_prof) */
static int prof_on;

static unsigned char rd(void *u, unsigned short a) {(void)u; return ram[a];}
static void wr(void *u, unsigned short a, unsigned char v) {(void)u; ram[a] = v;}
/* Text VRAM (I/O 3000H-37FFH) and attributes (2000H-27FFH): what was
 * written, and how many writes each of the 25 rows had. */
static unsigned char tvram[0x800], avram[0x800];
static unsigned row_writes[25];
/* The sub CPU: E6H at 1900H queues the held key's flags and ASCII; 8255
 * port B (1A01H) bit6 0 = it takes a byte, bit5 0 = it has one, bit0 0 =
 * BREAK. mute: it never answers (the kernel must give up). */
static unsigned char key_flags = 0xff, key_ascii, sub_out[8];
static unsigned sub_n, sub_mute, breaking, sub_commands;
static unsigned long long break_from;      /* x1_break_from: BREAK held from this clock count (0: not) */
#define WATCH_MAX 65536                     /* x1_watch: the clock counts at which the PC reached an */
static unsigned watch_at = 0x10000, watch_n;            /*  address (as the MSX model's msx_watch) */
static unsigned watch_if_at = 0x10000, watch_if_value;  /* x1_watch_if: only while RAM there is that */
static unsigned watch_also = 0x10000;                   /* x1_watch_also: a second address (no condition) */
static unsigned long long watch_cycles[WATCH_MAX];
/* Its key interrupt, as on the machine (X1CHECK on the X1turboZIII):
 * LSX-Dodgers 1.62c gives it vector C8H (E4H n; 0 = none). With a vector, a
 * change of the key is sent as an interrupt: the vector, the flags and the
 * ASCII wait at 1900H (port B bit5 0) and the sub CPU takes no command until
 * all three are read (a byte written meanwhile stays in its latch: bit6 1
 * from the write; before it, bit6 0, as X1CHECK 1's W=1 C=1 on the machine
 * says: the E6H went in, then nothing): the vector by the interrupt's acknowledge,
 * the other two by LSX's handler (SUB_ISR here: EEC8H points to it), or all
 * three by IN (then the request is withdrawn). stuck: it never takes one. */
#define SUB_ISR 0xdf60
static unsigned sub_vec, sub_e4, sub_busy, sub_req, sub_event, sub_ints, sub_stuck, sub_stuck_e4, sub_hold_e4;
static unsigned char sub_events[8][2];      /* the changes not sent yet (flags, ASCII): sub_event of them */
/* A byte written to 1900H waits in its latch (port B bit6 1) until the sub
 * CPU takes it: at once when it is free, else when its key's three bytes
 * are read (the machine: X1CHECK 1's W=1 C=1). */
static unsigned sub_latched;
static unsigned char sub_latch;
/* x1_vsync: 1A01H bit7 goes up and down 60 times a second (at 4MHz); else 1. */
static unsigned vsync_on;
/* CRTC writes (register, value), 8255 C and 1FD0H; 1FF0H bit0. */
static unsigned char crtc_log[64][2], ppi_c = 0xff, crt_mode = 0xff, crt_switch = 0xff;
/* The CRTC's registers as last written, the priority (1300H) and the
 * turbo's 1FB0H (value, writes), the graphics' three planes (I/O 4000H-FFFFH)
 * in two banks (1FD0H bit 4: the bank the CPU reaches, as CSCP's iobus.cpp;
 * bit 3 is the one shown). g_disk: G: holds LSX's RAM disk (1BH answers). */
static unsigned char crtc_reg[18], prio = 0xff, zmode = 0xff, gram[2][0xc000];
static unsigned prio_writes, zmode_writes, g_disk;
/* the turbo's Kanji selectors (3800H-3FFFH) and text transparency (1FE0H);
 * the turboZ's analog mode (1FB0H bit 7) takes 1000H-12FFH from the palette */
static unsigned char kanji[0x800], tmask = 0xff;
static unsigned crtc_n;
static unsigned char crtc_sel;
/* A run's hardware: the last word to CTC channel 1 (1FA1H; 0FFFFH
 * none), the PSG's registers (1C00H select, 1B00H data), the palette. */
static unsigned ctc1 = 0xffff;
static unsigned char psg_sel, psg[16], palette[3];
static int psg7_at_read = -1;              /*) register 7 when a joystick port was read */
static unsigned palette_writes;             /* ("not touched" counted) */

/* The EMM (I/O 0D00H-0D03H): +0..+2 the address, +3 the data (the address
 * then + 1). emm_size 0: none (reads 0FFH). Addresses wrap at the size, as
 * a board's do, which is how LSX's measuring finds its end. */
static unsigned char *emm;
static unsigned emm_size, emm_addr;
static unsigned emm_top;                   /* past the highest address read or written through the port */
static unsigned long long emm_reads, emm_writes;

/* The high byte of an I/O address: A for IN A,(n) / OUT (n),A (DB n, D3 n:
 * the PC is past n), B - 1 for OUTI, OUTD, OTIR, OTDR (ED A3/AB/B3/BB: the
 * Z80 puts B on the bus after the decrement; the core calls port_out
 * before it), else B. */
static unsigned io_high(z80 *z) {
    unsigned char op = ram[(z->pc - 2) & 0xffff], op2 = ram[(z->pc - 1) & 0xffff];
    if (op == 0xdb || op == 0xd3) return z->a;
    if (op == 0xed && (op2 == 0xa3 || op2 == 0xab || op2 == 0xb3 || op2 == 0xbb)) return (z->b - 1) & 0xff;
    return z->b;
}
/* The turbo's CTC channel 0 (1FA0H) and Z80 DMA (1F80H-1F8FH).
 * ctc_at: what LSX's _CTC (EE8CH) says at start (1FA2H turbo, 0 none). */
static unsigned ctc_at;
static unsigned ctc0_word, ctc0_tc, ctc0_vec = 0xc0, ctc0_on, ctc0_wanttc, ctc0_ius, ctc0_ints, ctc0_req;
static unsigned long ctc0_next;
static unsigned tick_at = 0x10000;     /* a tick asked for just after LD A,I there (NMOS: P/V 0) */
static unsigned tick_bdos = 0x100, tick_release;   /* a tick with BREAK down as that BDOS call
                                                      returns; BREAK up at its RETI */
static void ctc0_write(unsigned char v) {
    if (ctc0_wanttc) {ctc0_tc = v ? v : 256; ctc0_wanttc = 0; ctc0_on = 1; ctc0_next = cpu.cyc + 256ul * ctc0_tc; return;}
    if (!(v & 1)) {ctc0_vec = v & 0xf8; return;}            /* a vector (channel 0's) */
    ctc0_word = v;
    if (v & 2) {ctc0_on = 0; if (ctc0_req && cpu.int_pending) cpu.int_pending = 0; ctc0_req = 0;}   /* reset: no request left
                                       (ctc0_req: the pending request is the CTC's, never the sub CPU's) */
    if (v & 4) ctc0_wanttc = 1;
}
static void ctc0_tick(void) {
    if (!ctc0_on || cpu.cyc < ctc0_next) return;
    ctc0_next += 256ul * ctc0_tc;
    if ((ctc0_word & 0x80) && !ctc0_ius && !cpu.int_pending) {   /* one request at a time, none while in service */
        z80_gen_int(&cpu, ctc0_vec); ctc0_req = 1;
    }
}
/* DMA: the subset the IDE and LSX use (WR0-WR6, LOAD, FORCE READY, ENABLE,
 * READ STATUS). dma_mode 0: no DMA (writes ignored, reads 0FFH: a plain X1),
 * 1: DMA, 2: DMA but the EMM does not answer its I/O cycles. LOAD loads the
 * source port's counter only (dma_loadboth 1: both). A block of N moves N + 1
 * bytes (dma_exact 1: N, 2: N + 2, 3: N + 1 but its 100th RAM write lost, 4: its
 * 300th EMM write lost, the EMM's address moving on; 5: a block not to or from the EMM loses its
 * 1000th write; 6: writes to the attribute VRAM (I/O 2000H-27FFH) lost; 7: an address set to
 * go down goes up; 8: one set to go up goes down (not with the EMM); 9: reads of the text VRAM
 * (I/O 3000H-37FFH) give the attribute VRAM's: the editor's scroll). Port writes are
 * counted whether anything
 * is there or not (dma_outs, ctc0_outs). */
static unsigned dma_mode, dma_loadboth, dma_exact, dma_transfers, dma_outs, ctc0_outs;
static unsigned dma_want[8], dma_wn, dma_wi, dma_cur;
static unsigned dma_a, dma_b, dma_len, dma_ab, dma_aio, dma_ainc, dma_bio, dma_binc, dma_actr, dma_bctr;
static unsigned dma_ready, dma_status = 0x38, dma_readstatus;
static unsigned char pin_at(unsigned address);
static void pout_at(unsigned address, unsigned char value);
static void sub_take(void);
static void dma_move(void) {
    unsigned n = dma_exact == 1 ? dma_len : dma_exact == 2 ? dma_len + 2 : dma_len + 1;
    for (unsigned i = 0; i < n; i++) {
        unsigned from = dma_ab ? dma_actr : dma_bctr, to = dma_ab ? dma_bctr : dma_actr;
        int fio = dma_ab ? dma_aio : dma_bio, tio = dma_ab ? dma_bio : dma_aio;
        unsigned char v;
        if (fio) v = (dma_mode == 2 && from == 0x0d03) ? 0xff
                     : pin_at(dma_exact == 9 && from >= 0x3000 && from < 0x3800 ? from - 0x1000 : from);
        else v = ram[from & 0xffff];
        int emm_side = (fio && from == 0x0d03) || (tio && to == 0x0d03);
        if (tio && dma_exact == 4 && i == 300 && to == 0x0d03) emm_addr = (emm_addr + 1) & 0xffffff;
        else if (dma_exact == 5 && i == 1000 && !emm_side) ;
        else if (tio && dma_exact == 6 && to >= 0x2000 && to < 0x2800) ;
        else if (tio) {if (!(dma_mode == 2 && to == 0x0d03)) pout_at(to, v);}
        else if (!(dma_exact == 3 && i == 100)) ram[to & 0xffff] = v;
        int up_down = dma_exact == 8 && !emm_side;
        if ((dma_ainc == 1 && !up_down) || (dma_ainc == 0 && dma_exact == 7)) dma_actr++;
        else if (dma_ainc == 0 || dma_ainc == 1) dma_actr--;
        if ((dma_binc == 1 && !up_down) || (dma_binc == 0 && dma_exact == 7)) dma_bctr++;
        else if (dma_binc == 0 || dma_binc == 1) dma_bctr--;
        dma_actr &= 0xffff; dma_bctr &= 0xffff;
        cpu.cyc += 7;
    }
    dma_transfers++;
    dma_status = 0x19;
}
static void dma_write(unsigned char v) {
    if (dma_wn) {                                    /* a following byte */
        unsigned what = dma_want[dma_wi++];
        switch (what) {
        case 1: dma_a = (dma_a & 0xff00) | v; break;  case 2: dma_a = (dma_a & 0xff) | v << 8; break;
        case 3: dma_len = (dma_len & 0xff00) | v; break; case 4: dma_len = (dma_len & 0xff) | v << 8; break;
        case 5: dma_b = (dma_b & 0xff00) | v; break;  case 6: dma_b = (dma_b & 0xff) | v << 8; break;
        default: break;                              /* timing, mask, match, interrupt: not used */
        }
        if (dma_wi == dma_wn) dma_wn = dma_wi = 0;
        return;
    }
    dma_wn = dma_wi = 0;
    if (!(v & 0x80) && (v & 3)) {                    /* WR0 */
        dma_ab = (v >> 2) & 1;
        if (v & 0x08) dma_want[dma_wn++] = 1; if (v & 0x10) dma_want[dma_wn++] = 2;
        if (v & 0x20) dma_want[dma_wn++] = 3; if (v & 0x40) dma_want[dma_wn++] = 4;
    } else if (!(v & 0x80) && (v & 7) == 4) {        /* WR1: port A */
        dma_aio = (v >> 3) & 1; dma_ainc = (v >> 4) & 3; if (dma_ainc > 1) dma_ainc = 2;
        if (v & 0x40) dma_want[dma_wn++] = 9;
    } else if (!(v & 0x80) && (v & 7) == 0) {        /* WR2: port B */
        dma_bio = (v >> 3) & 1; dma_binc = (v >> 4) & 3; if (dma_binc > 1) dma_binc = 2;
        if (v & 0x40) dma_want[dma_wn++] = 9;
    } else if ((v & 0x83) == 0x80) {                 /* WR3 */
        if (v & 0x08) dma_want[dma_wn++] = 9; if (v & 0x10) dma_want[dma_wn++] = 9;
    } else if ((v & 0x83) == 0x81) {                 /* WR4 */
        if (v & 0x04) dma_want[dma_wn++] = 5; if (v & 0x08) dma_want[dma_wn++] = 6;
        if (v & 0x10) dma_want[dma_wn++] = 9;
    } else if ((v & 0xc7) == 0x82) {                 /* WR5 */
    } else if ((v & 0x83) == 0x83) {                 /* WR6: commands */
        switch (v) {
        case 0xc3: dma_ready = 0; dma_status = 0x38; dma_readstatus = 0; break;
        case 0xcf:
            if (dma_ab || dma_loadboth) dma_actr = dma_a;
            if (!dma_ab || dma_loadboth) dma_bctr = dma_b;
            dma_status = 0x38; break;
        case 0xb3: dma_ready = 1; break;
        case 0x87: if (dma_ready) dma_move(); break;
        case 0xbf: dma_readstatus = 1; break;
        case 0xbb: dma_want[dma_wn++] = 9; break;
        default: break;
        }
    }
}
static unsigned char pin(z80 *z, unsigned char port) {return pin_at(io_high(z) << 8 | port);}
static unsigned char pin_at(unsigned address) {
    if (address >= 0x1f80 && address <= 0x1f8f)
        return dma_mode && dma_readstatus ? (dma_readstatus = 0, dma_status) : 0xff;
    if (address >= 0x3000 && address < 0x3800) return tvram[address - 0x3000];
    if (address >= 0x2000 && address < 0x2800) return avram[address - 0x2000];
    if (address == 0x1a01) return (0xff & ~(sub_latched || sub_stuck ? 0 : 0x40) & ~(sub_n && !sub_mute ? 0x20 : 0)
                                   & ~(breaking || (break_from && cpu.cyc >= break_from) ? 1 : 0)
                                   & ~(vsync_on && (cpu.cyc / 33333) & 1 ? 0x80 : 0));
    if (address == 0x1ff0) return crt_switch;
    if (address == 0x1b00)                 /* the PSG: registers 14 and 15 are the
                                              joystick ports, two levers held; others as written */
        return psg_sel == 14 ? (psg7_at_read = psg[7], 0xfe) : psg_sel == 15 ? (psg7_at_read = psg[7], 0xfd)
                                                                         : psg[psg_sel];
    if (address >= 0x0d00 && address <= 0x0d02) return emm_addr >> ((address - 0x0d00) * 8);
    if (address == 0x0d03) {
        if (!emm_size) return 0xff;
        emm_reads++;
        if (emm_addr >= emm_top) emm_top = emm_addr + 1;
        unsigned char v = emm[emm_addr % emm_size];
        emm_addr = (emm_addr + 1) & 0xffffff;
        return v;
    }
    if (address == 0x1900) {
        unsigned char v = sub_n ? sub_out[0] : 0xff;
        if (sub_n) {memmove(sub_out, sub_out + 1, sizeof(sub_out) - 1); sub_n--;}
        if (sub_busy && !sub_n) {sub_busy = 0; if (sub_req) {sub_req = 0; cpu.int_pending = 0;}}
        return v;
    }
    return 0xff;
}
static void pout(z80 *z, unsigned char port, unsigned char value) {pout_at(io_high(z) << 8 | port, value);}
static void pout_at(unsigned address, unsigned char value) {
    if (address >= 0x1f80 && address <= 0x1f8f) {dma_outs++; if (dma_mode) dma_write(value); return;}
    if (address == 0x1fa0) {ctc0_outs++; if (ctc_at) ctc0_write(value); return;}
    if (address >= 0x3000 && address < 0x3800) {
        tvram[address - 0x3000] = value;
        if (address - 0x3000 < 2000) row_writes[(address - 0x3000) / 80]++;
        return;
    }
    if (address >= 0x2000 && address < 0x2800) {
        avram[address - 0x2000] = value;
        if (address - 0x2000 < 2000) row_writes[(address - 0x2000) / 80]++;
        return;
    }
    if (address >= 0x0d00 && address <= 0x0d02) {
        unsigned shift = (address - 0x0d00) * 8;
        emm_addr = (emm_addr & ~(0xffu << shift)) | (unsigned)value << shift;
        return;
    }
    if (address == 0x0d03) {
        if (emm_size) {emm[emm_addr % emm_size] = value; emm_writes++;}
        if (emm_addr >= emm_top) emm_top = emm_addr + 1;
        emm_addr = (emm_addr + 1) & 0xffffff;
        return;
    }
    if (address == 0x1800) {crtc_sel = value; return;}
    if (address == 0x1801) {
        if (crtc_n < 64) {crtc_log[crtc_n][0] = crtc_sel; crtc_log[crtc_n][1] = value; crtc_n++;}
        if (crtc_sel < 18) crtc_reg[crtc_sel] = value;
        return;
    }
    if (address == 0x1300) {prio = value; prio_writes++; return;}
    if (address == 0x1fb0) {zmode = value; zmode_writes++; return;}
    if (address == 0x1fe0) {tmask = value; return;}
    if (address >= 0x3800 && address < 0x4000) {kanji[address - 0x3800] = value; return;}
    if (address >= 0x4000) {gram[crt_mode == 0xff ? 0 : (crt_mode >> 4) & 1][address - 0x4000] = value; return;}
    if (address == 0x1a03) {ppi_c = value; return;}
    if (address == 0x1fa1) {ctc1 = value; return;}
    if (address == 0x1c00) {psg_sel = value & 15; return;}
    if (address == 0x1b00) {psg[psg_sel] = value; return;}
    if (address >= 0x1000 && address < 0x1300) {
        if (ctc_at && zmode != 0xff && (zmode & 0x80)) return;       /* (a turbo's analog palette) */
        palette[(address >> 8) & 3] = value; palette_writes++; return;}   /* (the
                                         high byte decoded: GRDISP's OUT (C),C has 10AAH) */
    if (address == 0x1fd0) {crt_mode = value; return;}
    if (address == 0x1900) {
        if (!sub_latched) {sub_latch = value; sub_latched = 1;}
        sub_take();
        return;
    }
}
/* The byte in the latch, when the sub CPU is free to take it. */
static void sub_take(void) {
    if (!sub_latched || sub_busy || sub_stuck) return;
    unsigned char value = sub_latch;
    if (sub_e4 && sub_hold_e4) {sub_stuck = 1; return;}   /* (written, never read: it stays) */
    sub_latched = 0;
    if (sub_e4) {sub_e4 = 0; sub_vec = value; sub_event = 0; return;}   /* (the changes not sent dropped) */
    if (value == 0xe4) {sub_e4 = 1; if (sub_stuck_e4) sub_stuck = 1; return;}
    if (value == 0xe6) {
        sub_commands++;
        if (sub_n + 2 <= sizeof(sub_out)) {sub_out[sub_n++] = key_flags; sub_out[sub_n++] = key_ascii;}
    }
}

static unsigned short de(void) {return cpu.d << 8 | cpu.e;}
static void put(char c) {if (console_len < sizeof(console) - 1) {console[console_len++] = c; console[console_len] = 0;}}

/* LSX's text cursor (_TXADR at +8EH, an offset in the text VRAM) as its
 * console output moves it: CR to the row's start, LF a row down, scrolling
 * at the bottom. The x1 runtime prints its own characters there and leaves
 * the new line to BDOS 06H (CTRL0D); other characters are not drawn here.
 * The row's width is R1 of LSX's CRTC table (+B1H), 25 rows. */
static void lsx_cursor(unsigned char c) {
    unsigned width = ram[LW(0xb1)], at = ram[LW(0x8e)] | ram[LW(0x8f)] << 8;
    if (c == 12 && width && width <= 80) {     /* 0CH: its rows blank, colour 07H,
                                                  the cursor at 000H (CSCP) */
        unsigned rows = ram[LW(0x97)] == 25 ? 25 : 24;
        memset(tvram, ' ', width * rows); memset(avram, 7, width * rows);
        ram[LW(0x8e)] = ram[LW(0x8f)] = 0;
        return;
    }
    if (width == 0 || width > 80 || (c != 13 && c != 10)) return;
    at &= 0x7ff;
    if (c == 13) at -= at % width;
    else if ((at += width) >= width * 25) {
        memmove(tvram, tvram + width, width * 24); memset(tvram + width * 24, ' ', width);
        memmove(avram, avram + width, width * 24); memset(avram + width * 24, 7, width);
        at -= width;
    }
    ram[LW(0x8e)] = at & 0xff; ram[LW(0x8f)] = at >> 8;
}

/* ---- disks: drives A:-D: are folders under disk_root (A, B, C, D) ------ */
static char disk_root[1024];
static char cwd[8][512];                   /* each drive's folder, "" = its root, parts with / */
static unsigned cur_drive, dta = 0x80;
static unsigned search_n, search_i, search_drive;   /* 11H / 12H */
/* LSX keeps the entry 11H / 12H found (SFILE); 13H of the same name then
 * marks only that copy (the file stays) until 5FH drops it (slang). */
static char search_copy[16];
/* LSX's 5AH to the root looks at a flag (EE21H bit 4) that a named folder's
 * lookup sets and loading a COM clears: right after a COM starts, "\" does
 * not move (A = 0FFH); ".." and named paths do (CSCP). */
static int root_ok;
static unsigned search_copy_drive = 99;
static char search_names[256][13];
static unsigned char search_attr[256];
static unsigned search_size[256];
static unsigned search_cluster[256];

/* A folder's (or file's) start cluster: from its drive and path (parts with
 * "/", "" = the root, which has none: 0), the same for the same path. */
static unsigned path_cluster(unsigned drive, const char *parts) {
    if (!*parts) return 0;
    unsigned h = 2166136261u ^ drive;
    for (; *parts; parts++) h = (h ^ (unsigned char)toupper(*parts)) * 16777619u;
    return 2 + h % 0xff0;
}

static unsigned short hl(void) {return cpu.h << 8 | cpu.l;}
static void set_hl(unsigned v) {cpu.h = v >> 8; cpu.l = v;}
static void set_bc(unsigned v) {cpu.b = v >> 8; cpu.c = v;}
static void set_de(unsigned v) {cpu.d = v >> 8; cpu.e = v;}

/* The folder of a drive (0 = A) as a host path. */
static void drive_dir(unsigned drive, char *out, size_t size) {
    snprintf(out, size, "%s/%c%s%s", disk_root, 'A' + drive, cwd[drive][0] ? "/" : "", cwd[drive]);
}
/* An existing entry of `dir` whose name is `name` in any case -> its host
 * name in `out` (1), else 0. */
static int find_entry(const char *dir, const char *name, char *out, size_t size) {
    DIR *d = opendir(dir);
    struct dirent *e;
    int found = 0;
    while (d && (e = readdir(d))) {
        if (!strcasecmp(e->d_name, name)) {snprintf(out, size, "%s", e->d_name); found = 1; break;}
    }
    if (d) closedir(d);
    return found;
}
/* FCB at f -> drive (0 = A) and "NAME.EXT" (spaces trimmed, upper case). */
static unsigned fcb_name(unsigned f, char *name) {
    unsigned drive = ram[f & 0xffff] ? ram[f & 0xffff] - 1 : cur_drive, n = 0;
    drive &= 7;
    for (unsigned i = 1; i <= 8 && ram[(f + i) & 0xffff] != ' '; i++) name[n++] = toupper(ram[(f + i) & 0xffff]);
    if (ram[(f + 9) & 0xffff] != ' ') {
        name[n++] = '.';
        for (unsigned i = 9; i <= 11 && ram[(f + i) & 0xffff] != ' '; i++) name[n++] = toupper(ram[(f + i) & 0xffff]);
    }
    name[n] = 0;
    return drive == 4 ? 4 : drive & 3;
}
/* The host path of the FCB's file (it may not exist yet: then its name in
 * upper case). */
static void fcb_path(unsigned f, char *path, size_t size) {
    char name[16], dir[1024], host[256];
    unsigned drive = fcb_name(f, name);
    drive_dir(drive, dir, sizeof(dir));
    if (!find_entry(dir, name, host, sizeof(host))) snprintf(host, sizeof(host), "%s", name);
    snprintf(path, size, "%s/%s", dir, host);
}
static unsigned long fcb_long(unsigned f, unsigned at, unsigned n) {
    unsigned long v = 0;
    for (unsigned i = 0; i < n; i++) v |= (unsigned long)ram[(f + at + i) & 0xffff] << (8 * i);
    return v;
}
static void fcb_put(unsigned f, unsigned at, unsigned long v, unsigned n) {
    for (unsigned i = 0; i < n; i++) ram[(f + at + i) & 0xffff] = v >> (8 * i);
}
static int is_dir(const char *path) {struct stat st; return !stat(path, &st) && S_ISDIR(st.st_mode);}

/* The folder (parts) of `drive` whose start cluster is `cl`, under the host
 * folder `dir` that is `parts`. 1: found, in `out`. */
static int cluster_dir(unsigned drive, const char *dir, const char *parts, unsigned cl, char *out, size_t size, int depth) {
    DIR *d = opendir(dir);
    struct dirent *e;
    int found = 0;
    while (!found && d && (e = readdir(d))) {
        if (e->d_name[0] == '.') continue;
        char sub[1600], subparts[600];
        snprintf(sub, sizeof(sub), "%s/%s", dir, e->d_name);
        if (!is_dir(sub)) continue;
        snprintf(subparts, sizeof(subparts), "%s%s%s", parts, *parts ? "/" : "", e->d_name);
        if (path_cluster(drive, subparts) == cl) {snprintf(out, size, "%s", subparts); found = 1;}
        else if (depth < 8) found = cluster_dir(drive, sub, subparts, cl, out, size, depth + 1);
    }
    if (d) closedir(d);
    return found;
}
static long file_size(const char *path) {struct stat st; return stat(path, &st) || S_ISDIR(st.st_mode) ? -1 : st.st_size;}

/* 11H: FCB name with ? -> the matching entries of the drive's folder,
 * in name order; files and folders (attribute 10H). */
static int matches(const char *pattern, const char *name) {
    char p[13], n[13];
    /* compare as 8 + 3 */
    const char *pd = strchr(pattern, '.'), *nd = strchr(name, '.');
    snprintf(p, 9, "%.*s", pd ? (int)(pd - pattern) : 8, pattern);
    snprintf(n, 9, "%.*s", nd ? (int)(nd - name) : 8, name);
    for (int i = 0; i < 8; i++) {
        char a = i < (int)strlen(p) ? p[i] : ' ', b = i < (int)strlen(n) ? toupper(n[i]) : ' ';
        if (a != '?' && a != b) return 0;
    }
    const char *pe = pd ? pd + 1 : "", *ne = nd ? nd + 1 : "";
    for (int i = 0; i < 3; i++) {
        char a = i < (int)strlen(pe) ? pe[i] : ' ', b = i < (int)strlen(ne) ? toupper(ne[i]) : ' ';
        if (a != '?' && a != b) return 0;
    }
    return 1;
}
static int cmp13(const void *a, const void *b) {return strcmp(a, b);}
/* LSX-Dodgers 1.62c's 11H shows an entry only when its attributes are within
 * FCB+0DH OR E1H (CSCP: LD A,(IY+13) / OR E1H / CPL / AND attr). */
static int attr_shown(unsigned f, unsigned attr) {return !((~(ram[(f + 13) & 0xffff] | 0xe1)) & attr);}
static char zero_cluster[16];          /* a folder entry of this name says cluster 0 (damaged) */
static void search_put(void) {
    unsigned i = search_i++;
    snprintf(search_copy, sizeof(search_copy), "%s", search_names[i]);
    search_copy_drive = search_drive;
    memset(ram + dta, 0, 33);
    ram[dta] = search_drive + 1;                              /* (LSX: 01 for A:) */
    memset(ram + dta + 1, ' ', 11);
    const char *name = search_names[i], *dot = strchr(name, '.');
    if (!strcmp(name, ".") || !strcmp(name, "..")) {ram[dta + 1] = '.'; if (name[1]) ram[dta + 2] = '.'; dot = NULL; name = "";}
    for (int k = 0; k < 8 && name[k] && name + k != dot; k++) ram[dta + 1 + k] = toupper(name[k]);
    if (dot) for (int k = 0; k < 3 && dot[1 + k]; k++) ram[dta + 9 + k] = toupper(dot[1 + k]);
    ram[dta + 12] = search_attr[i];
    fcb_put(dta, 27, zero_cluster[0] && !strcasecmp(search_names[i], zero_cluster) ? 0 : search_cluster[i], 2);
    fcb_put(dta, 29, search_size[i], 4);
}

/* 5AH: DE = path (NUL-terminated): "X:", "\" from the root, parts with \,
 * "..". LSX-Dodgers 1.62c (slang's measurements): it answers A = 0 whether
 * the folder is there or not and does not move when it is not; the root
 * may answer 0FFH. Not the current drive: the drive's own folder. */
static void chdir_bdos(void) {
    char path[256], parts[512];
    unsigned n = 0, a = de(), drive = cur_drive;
    while (n < sizeof(path) - 1 && ram[a & 0xffff]) path[n++] = ram[a++ & 0xffff];
    path[n] = 0;
    char *p = path;
    if (p[0] && p[1] == ':') {drive = (toupper(p[0]) - 'A') & 7; p += 2;}
    if (drive == 4) {cpu.a = 0; return;}       /* E: (the RAM disk): its root only */
    if (*p == '\\') {parts[0] = 0; p++;} else snprintf(parts, sizeof(parts), "%s", cwd[drive]);
    int root_only = !*p || !strcmp(p, ".");
    if (root_only && !root_ok && !lsx164()) {cpu.a = 0xff; return;}
    char *tok = strtok(p, "\\");
    while (tok) {
        if (!strcmp(tok, "..")) {char *slash = strrchr(parts, '/'); if (slash) *slash = 0; else parts[0] = 0;}
        else if (strcmp(tok, ".")) {
            char dir[1024], host[256];
            snprintf(dir, sizeof(dir), "%s/%c%s%s", disk_root, 'A' + drive, parts[0] ? "/" : "", parts);
            if (!find_entry(dir, tok, host, sizeof(host))) {cpu.a = lsx164() ? 0xff : 0; return;}
            snprintf(dir + strlen(dir), sizeof(dir) - strlen(dir), "/%s", host);
            if (!is_dir(dir)) {cpu.a = lsx164() ? 0xff : 0; return;}
            size_t len = strlen(parts);
            snprintf(parts + len, sizeof(parts) - len, "%s%s", len ? "/" : "", host);
            root_ok = 1;
        }
        tok = strtok(NULL, "\\");
    }
    snprintf(cwd[drive], sizeof(cwd[drive]), "%s", parts);
    cpu.a = root_only && !parts[0] && !lsx164() ? 0xff : 0;
}

/* ---- E: LSX's RAM disk in the EMM (CSCP, LSX-Dodgers 1.62c):
 * its boot sector at e_base (0200H), the data from e_base + 4800H, cluster
 * n (1K) at data + (n - 2) * 400H, free clusters taken from the lowest. The
 * FAT and the folder are kept here, not in the EMM (the IDE never reads
 * them); the files' contents are in the EMM, as LSX's are. */
#define E_FILES 64
#define E_CLUSTERS 4096
static int e_formatted;
static unsigned e_base = 0x200, e_nclusters;
static unsigned short e_fat[E_CLUSTERS];   /* next cluster; 0 free, 0xffff the last */
static struct {char name[13]; unsigned size; unsigned first; int used;} e_dir[E_FILES];

static unsigned e_addr(unsigned cluster) {return e_base + 0x4800 + (cluster - 2) * 0x400;}
static int e_find(const char *name) {
    for (int i = 0; i < E_FILES; i++) if (e_dir[i].used && !strcasecmp(e_dir[i].name, name)) return i;
    return -1;
}
static unsigned e_free(void) {
    unsigned n = 0;
    for (unsigned c = 2; c < e_nclusters + 2; c++) if (!e_fat[c]) n++;
    return n;
}
static void e_release(int i) {
    for (unsigned c = e_dir[i].first; c >= 2 && c != 0xffff; ) {unsigned next = e_fat[c]; e_fat[c] = 0; c = next;}
    e_dir[i].used = 0;
}
/* The file's cluster for byte `pos`, taking free ones (lowest first) when
 * `grow`; 0 when none. */
static unsigned e_cluster(int i, unsigned pos, int grow) {
    unsigned want = pos / 0x400, c = e_dir[i].first, prev = 0;
    for (unsigned k = 0; ; k++) {
        if (c < 2 || c == 0xffff) {
            if (!grow) return 0;
            unsigned f = 2;
            while (f < e_nclusters + 2 && e_fat[f]) f++;
            if (f >= e_nclusters + 2) return 0;
            e_fat[f] = 0xffff;
            if (prev) e_fat[prev] = f; else e_dir[i].first = f;
            c = f;
        }
        if (k == want) return c;
        prev = c; c = e_fat[c];
    }
}
static unsigned e_rw(int i, unsigned long pos, unsigned char *buf, unsigned long n, int writing) {
    unsigned long done = 0;
    if (!writing && pos + n > e_dir[i].size) n = pos < e_dir[i].size ? e_dir[i].size - pos : 0;
    while (done < n) {
        unsigned c = e_cluster(i, pos + done, writing);
        if (!c) break;
        unsigned at = (pos + done) % 0x400, k = 0x400 - at;
        if (k > n - done) k = n - done;
        for (unsigned j = 0; j < k; j++) {
            unsigned address = e_addr(c) + at + j;
            if (writing) emm[address % emm_size] = buf[done + j]; else buf[done + j] = emm[address % emm_size];
        }
        done += k;
    }
    if (writing && pos + done > e_dir[i].size) e_dir[i].size = pos + done;
    return done;
}
/* E: on the EMM: formatted or not, where it starts (0200H; EMM n moves it). */
void x1_edisk(int formatted, unsigned base) {
    e_formatted = formatted && emm_size; e_base = base;
    memset(e_fat, 0, sizeof(e_fat)); memset(e_dir, 0, sizeof(e_dir));
    e_nclusters = emm_size > base + 0x4800 ? (emm_size - base - 0x4800) / 0x400 : 0;
    if (e_nclusters > E_CLUSTERS - 2) e_nclusters = E_CLUSTERS - 2;
    if (e_formatted) emm[base % emm_size] = 0xeb;          /* its boot sector's first byte */
}
/* A file put on E: as LSX would; 0 when there is no room. */
int x1_efile_put(const char *name, const unsigned char *data, unsigned length) {
    int i = e_find(name);
    if (i >= 0) e_release(i);
    for (i = 0; i < E_FILES && e_dir[i].used; i++);
    if (i == E_FILES) return 0;
    e_dir[i].used = 1; e_dir[i].size = 0; e_dir[i].first = 0;
    snprintf(e_dir[i].name, 13, "%s", name);
    return e_rw(i, 0, (unsigned char *)data, length, 1) == length;
}
/* Its size (-1: not there), its contents into buf (up to max). */
int x1_efile_get(const char *name, unsigned char *buf, unsigned max) {
    int i = e_find(name);
    if (i < 0) return -1;
    e_rw(i, 0, buf, e_dir[i].size < max ? e_dir[i].size : max, 0);
    return e_dir[i].size;
}
void x1_edelete(const char *name) {int i = e_find(name); if (i >= 0) e_release(i);}
unsigned x1_efree(void) {return e_free();}
unsigned x1_efirst_cluster_addr(const char *name) {int i = e_find(name); return i < 0 ? 0 : e_addr(e_dir[i].first);}

/* Random block read (27H) / write (26H): HL bytes from the random record
 * FCB+33. LSX-Dodgers does not use FCB+0EH here: records are always 1 byte
 * (CSCP). */
/* An open file stays the file of the folder it was opened in: 26H, 27H and
 * 10H go to it whatever the current folder is, or FCB+0EH holds after (LSX-
 * Dodgers 1.62c: CSCP). Kept by the FCB's address. */
static struct {unsigned fcb; char path[1600];} bound[8];
static void bind_fcb(unsigned f, const char *path) {
    int free = -1;
    for (int i = 0; i < 8; i++) {
        if (bound[i].fcb == f + 1) {free = i; break;}
        if (!bound[i].fcb && free < 0) free = i;
    }
    if (free >= 0) {bound[free].fcb = f + 1; snprintf(bound[free].path, sizeof(bound[free].path), "%s", path);}
}
static const char *bound_path(unsigned f) {
    for (int i = 0; i < 8; i++) if (bound[i].fcb == f + 1) return bound[i].path;
    return NULL;
}
/* A host file's first cluster as 0FH and 16H give it (FCB+26-27): the
 * model's own number for each path, so that 26H and 27H with an FCB that was
 * not opened at its address find the file by it, as LSX does (the
 * IDE's storage makes one FCB from a table of them). */
static char clus_path[128][1600];
static int clus_n;
static unsigned clus_of(const char *path) {
    for (int i = 0; i < clus_n; i++) if (!strcmp(clus_path[i], path)) return 0x100 + i;
    if (clus_n == 128) return 0;
    snprintf(clus_path[clus_n], sizeof(clus_path[0]), "%s", path);
    return 0x100 + clus_n++;
}
static const char *clus_file(unsigned cl) {
    return cl >= 0x100 && cl - 0x100 < (unsigned)clus_n ? clus_path[cl - 0x100] : NULL;
}
/* LSX's one sector buffer (512 bytes), as its 26H and 27H use it: the part of
 * a sector at either end of a transfer goes through it (read into it first;
 * written there, marked, and out only when another sector needs it, or 5FH),
 * the whole sectors between go straight to or from the disk, past it
 * (LDFILE2.ASM RBRB / DRDC: an old copy in the buffer is not looked at). Kept
 * for the transfers of an FCB not opened at its address (the IDE's storage on
 * a hard disk, found by its first cluster); any other disk call writes it out
 * and drops it, as its sector buffer is then another sector's. */
static unsigned char lbuf[512];
static char lbuf_path[1600];
static long lbuf_sec = -1;
static int lbuf_dirty;
static void lbuf_drop(void) {
    if (lbuf_sec >= 0 && lbuf_dirty) {
        FILE *fp = fopen(lbuf_path, "r+b");
        if (fp) {fseek(fp, lbuf_sec * 512, SEEK_SET); fwrite(lbuf, 1, 512, fp); fclose(fp);}
    }
    lbuf_dirty = 0; lbuf_sec = -1;
}
static void lbuf_get(const char *path, long sec) {
    if (lbuf_sec == sec && !strcmp(lbuf_path, path)) return;
    lbuf_drop();
    memset(lbuf, 0, sizeof(lbuf));
    FILE *fp = fopen(path, "rb");
    if (fp) {fseek(fp, sec * 512, SEEK_SET); if (fread(lbuf, 1, 512, fp)) {} fclose(fp);}
    snprintf(lbuf_path, sizeof(lbuf_path), "%s", path); lbuf_sec = sec;
}
/* -> the bytes moved between the file and RAM at dta (bytes within the file). */
static unsigned long lbuf_block(const char *path, unsigned long pos, unsigned long bytes, int writing) {
    FILE *fp = fopen(path, writing ? "r+b" : "rb");
    if (!fp) return 0;
    unsigned long done = 0;
    while (done < bytes) {
        long sec = (pos + done) / 512;
        unsigned off = (pos + done) % 512, n = 512 - off;
        if (n > bytes - done) n = bytes - done;
        if (n == 512) {
            fseek(fp, sec * 512, SEEK_SET);
            if (writing) fwrite(ram + dta + done, 1, 512, fp);
            else if (fread(ram + dta + done, 1, 512, fp)) {}
        } else {
            fflush(fp);
            lbuf_get(path, sec);
            if (writing) {memcpy(lbuf + off, ram + dta + done, n); lbuf_dirty = 1;}
            else memcpy(ram + dta + done, lbuf + off, n);
        }
        done += n;
    }
    fclose(fp);
    return done;
}
static void unbind_fcb(unsigned f) {for (int i = 0; i < 8; i++) if (bound[i].fcb == f + 1) bound[i].fcb = 0;}

static void block(int writing) {
    unsigned f = de(), size = 1, want = hl();
    unsigned long record = fcb_long(f, 33, 4);
    char path[1600], ename[16];
    if (fcb_name(f, ename) == 4) {                    /* E: */
        int i = e_formatted ? e_find(ename) : -1;
        if (i < 0) {cpu.a = 0xff; set_hl(0); return;}
        unsigned long bytes = (unsigned long)want * size;
        if (bytes > 65536 - dta) bytes = 65536 - dta;
        unsigned long done = e_rw(i, record * size, ram + dta, bytes, writing);
        unsigned got = done / size;
        fcb_put(f, 33, record + got, 4);
        if (writing) fcb_put(f, 16, e_dir[i].size, 4);
        set_hl(got);
        cpu.a = got == want ? 0 : 1;
        return;
    }
    if (bound_path(f)) snprintf(path, sizeof(path), "%s", bound_path(f));
    else if (clus_file(fcb_long(f, 26, 2))) {       /* (through LSX's sector buffer) */
        unsigned long bytes = want, size = file_size(clus_file(fcb_long(f, 26, 2)));
        if (bytes > 65536 - dta) bytes = 65536 - dta;
        if (record + bytes > size) {cpu.a = 1; set_hl(0); return;}     /* (the storage's: within the file) */
        unsigned long done = lbuf_block(clus_file(fcb_long(f, 26, 2)), record, bytes, writing);
        fcb_put(f, 33, record + done, 4);
        set_hl(done);
        cpu.a = done == want ? 0 : 1;
        return;
    }
    else {cpu.a = 0xff; set_hl(0); return;}         /* (LSX: by the first cluster only) */
    FILE *fp = fopen(path, writing ? "r+b" : "rb");
    if (!fp) {cpu.a = 0xff; set_hl(0); return;}
    fseek(fp, (long)(record * size), SEEK_SET);
    unsigned long bytes = (unsigned long)want * size, done;
    if (bytes > 65536 - dta) bytes = 65536 - dta;
    if (writing) done = fwrite(ram + dta, 1, bytes, fp);
    else {done = fread(ram + dta, 1, bytes, fp);}
    fclose(fp);
    unsigned got = done / size;
    if (!writing && done % size) {memset(ram + dta + done, 0, size - done % size); got++;}  /* a last part record */
    fcb_put(f, 33, record + got, 4);
    if (writing) fcb_put(f, 16, file_size(path), 4);
    set_hl(got);
    cpu.a = got == want ? 0 : 1;
}

/* The BDOS body: C = function. Answers in A (and HL), then RET. */
static unsigned char di_mask[256];        /* calls that come back with interrupts off (CSCP) */
static void return_bdos(void) {
    if (ei_mask[cpu_function]) cpu.iff1 = cpu.iff2 = 1;     /* as LSX does inside some calls */
    if (di_mask[cpu_function]) cpu.iff1 = cpu.iff2 = 0;
    unsigned ret = ram[cpu.sp] | ram[(cpu.sp + 1) & 0xffff] << 8;
    cpu.sp += 2; cpu.pc = ret;
}

/* LSX's _DBDRV (+A5H: EEA5H in 1.62c; slang, from its source): 0FFH after 5FH and
 * after a read error, the drive (0 = A:) once a sector of it was read. */
#define LSX_DBDRV LW(0xa5)
static int dbdrv_on = 1;              /* 0: an LSX that keeps it elsewhere (+A5H is not touched) */
static int reads_disk(unsigned function) {
    return function == 0x0f || function == 0x11 || function == 0x12 || function == 0x13
        || function == 0x16 || function == 0x26 || function == 0x27;
}

static void bdos(void) {
    unsigned function = cpu.c;
    unsigned drive_used = function == 0x12 ? search_drive
        : ram[de()] ? ram[de()] - 1u : cur_drive;
    cpu_function = function;
    bdos_calls[function]++;
    /* a ^C waiting in the type-ahead when LSX writes to the console: its warm
     * boot (JP 0000H), as LSX-Dodgers does */
    if ((function == 0x02 || function == 0x09 || (function == 0x06 && cpu.e != 0xff))
            && typeahead_n && typeahead[0] == 3) {
        memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;
        cpu.pc = 0x0000; return;
    }
    if (function == wboot_fn && ++wboot_count >= wboot_nth && wboot_count < wboot_nth + wboot_times) {
        cpu.pc = 0x0000; return;
    }
    /* LSX may use the EMM (its E:) inside any call: the port's address moves */
    emm_addr = 0x0abcde;
    if (fail_times[function] && ++fail_count[function] >= fail_nth[function]
            && fail_count[function] < fail_nth[function] + fail_times[function]) {
        if (reads_disk(function)) if (dbdrv_on) ram[LSX_DBDRV] = 0xff;    /* a read error */
        cpu.a = fail_a; if (!fail_keep_hl) set_hl(0); return_bdos(); return;
    }
    /* any other disk call that goes on (not one made to fail: its buffer stays
     * as it was): LSX's sector buffer is another sector's then */
    if (reads_disk(function) || function == 0x10 || function == 0x17 || function == 0x5a || function == 0x5f) {
        int storage = (function == 0x26 || function == 0x27) && !bound_path(de()) && clus_file(fcb_long(de(), 26, 2));
        if (!storage) lbuf_drop();
    }
    /* The folder a name call works in (LSX-Dodgers' LDFCB.TXT, +14; slang
     * and CSCP): FCB+0EH-0FH = N, the folder of cluster N-1 (0: the
     * root; a cluster that is not a folder's: the root, as SDIRX0); N = 0, or
     * N-1 not below the clusters, the current folder. And the injected "the
     * current folder's first sector could not be read": the root. */
    char kept_cwd[512] = "";
    int swapped = 0;
    int names = function == 0x0f || function == 0x11 || function == 0x13 || function == 0x16 || function == 0x17;
    if (names && drive_used < 4) {
        unsigned n = ram[(de() + 14) & 0xffff] | ram[(de() + 15) & 0xffff] << 8;
        char target[512] = "";
        int use = 0;
        if (n && n - 1 < 0xff2) {
            use = 1;
            if (n - 1) {
                char top[1100];
                snprintf(top, sizeof(top), "%s/%c", disk_root, 'A' + drive_used);
                if (!cluster_dir(drive_used, top, "", n - 1, target, sizeof(target), 0)) {
                    if (lsx164()) {         /* read, not a folder's: RDDERR (the sector was read) */
                        if (dbdrv_on) ram[LSX_DBDRV] = drive_used & 0xff;
                        cpu.a = 0xff; set_hl(0x00ff); return_bdos(); return;
                    }
                    target[0] = 0;
                }
            }
        }
        if (fb_times[function] && ++fb_count[function] >= fb_nth[function]
                && fb_count[function] < fb_nth[function] + fb_times[function]) {
            if (lsx164()) {                /* the folder not read: a read error, not the root */
                if (dbdrv_on) ram[LSX_DBDRV] = 0xff;
                cpu.a = 0xff; set_hl(0x00ff); return_bdos(); return;
            }
            use = 1; target[0] = 0;
        }
        if (use) {
            snprintf(kept_cwd, sizeof(kept_cwd), "%s", cwd[drive_used]);
            snprintf(cwd[drive_used], sizeof(cwd[0]), "%s", target);
            swapped = 1;
        }
    }
    if (function == 0x0f && search_copy_drive != 99) opens_with_copy++;
    switch (function) {
    case 0x02: put(cpu.e); lsx_cursor(cpu.e); cpu.a = 0; break;
    case 0x09: {
        unsigned a = de();
        for (unsigned n = 0; n < 4096 && ram[a & 0xffff] != '$'; n++, a++) put(ram[a & 0xffff]);
        cpu.a = 0; break;
    }
    case 0x06:                             /* E = 0FFH: a key from LSX's type-ahead, 0 = none */
        if (cpu.e == 0xff) {cpu.a = typeahead_n ? typeahead[0] : 0;
            if (typeahead_n) {memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;}}
        else {put(cpu.e); lsx_cursor(cpu.e); cpu.a = 0;}
        break;
    case 0x07:                             /* a key from the type-ahead (the model does not wait) */
        cpu.a = typeahead_n ? typeahead[0] : 0;
        if (typeahead_n) {memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;}
        break;
    case 0x6f:                             /* _DOSVER: LSX-Dodgers 1.62c for the X1 (BC 011DH, DE the
                                              version, HL the machine; 1.63: DE 0163H), or another
                                              (x1_lsx_version) */
        set_bc(lsx_bc); set_de(lsx_de); set_hl(lsx_hl); cpu.a = 0; return_bdos(); return;
    case 0x0a: {                           /* line input from the type-ahead: DE = max, count, text */
        unsigned a = de(), max = ram[a], n = 0;
        while (typeahead_n && typeahead[0] != 13 && n < max) {
            if (typeahead[0] == 3) {                         /* ^C: LSX's warm boot */
                memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;
                cpu.pc = 0x0000; return;
            }
            ram[(a + 2 + n++) & 0xffff] = typeahead[0];
            memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;
        }
        if (typeahead_n && typeahead[0] == 13) {memmove(typeahead, typeahead + 1, sizeof(typeahead) - 1); typeahead_n--;}
        ram[(a + 1) & 0xffff] = n; cpu.a = 0; break;
    }
    case 0x0e: cur_drive = cpu.e < 5 ? cpu.e : cur_drive; cpu.a = 5; break;
    case 0x0f: case 0x10: case 0x16: case 0x13: {
        char ename[16];
        if (fcb_name(de(), ename) != 4) goto host_files;
        if (!e_formatted) {cpu.a = 0xff; break;}
        int i = e_find(ename);
        if (function == 0x13 && search_copy_drive == 4 && !strcasecmp(search_copy, ename)) {
            cpu.a = i >= 0 ? 0 : 0xff; break;                  /* only the copy is marked */
        }
        if (function == 0x13) {if (i >= 0) {e_release(i); cpu.a = 0;} else cpu.a = 0xff; break;}
        if (function == 0x16) {x1_efile_put(ename, (const unsigned char *)"", 0); i = e_find(ename);}
        if (i < 0) {cpu.a = 0xff; break;}
        if (function != 0x10) {fcb_put(de(), 12, 0, 1); fcb_put(de(), 16, e_dir[i].size, 4);}
        cpu.a = 0;
        break;
    }
    host_files:
        if (function == 0x13) goto host_delete;
        {
        char path[1600];
        if (function == 0x10 && bound_path(de())) snprintf(path, sizeof(path), "%s", bound_path(de()));
        else fcb_path(de(), path, sizeof(path));
        if (function == 0x16) {FILE *fp = fopen(path, "wb"); if (fp) fclose(fp); else {cpu.a = 0xff; break;}}
        long size = file_size(path);
        if (size < 0) {cpu.a = 0xff; break;}
        if (function == 0x10) unbind_fcb(de());
        else bind_fcb(de(), path);
        if (function != 0x10) {
            fcb_put(de(), 12, 0, 1); fcb_put(de(), 16, size, 4); fcb_put(de(), 26, clus_of(path), 2);
        }
        cpu.a = 0;
        break;
    }
    host_delete: {                         /* delete (no wildcards here) */
        char path[1600], name[16];
        unsigned drive = fcb_name(de(), name);
        if (drive == search_copy_drive && !strcasecmp(search_copy, name)) {
            fcb_path(de(), path, sizeof(path));
            cpu.a = file_size(path) >= 0 ? 0 : 0xff;          /* only the copy is marked */
            break;
        }
        fcb_path(de(), path, sizeof(path));
        cpu.a = !strchr(name, '?') && file_size(path) >= 0 && !remove(path) ? 0 : 0xff;
        break;
    }
    case 0x17: {                           /* rename: FCB+1 the name, FCB+17 the new one */
        char oldname[16], newname[16], path[1600], newpath[1600], dir[1024], host[256];
        unsigned drive = fcb_name(de(), oldname);
        fcb_name(de() + 16, newname);
        if (drive == 4) {
            int i = e_formatted ? e_find(oldname) : -1;
            if (i < 0 || e_find(newname) >= 0) {cpu.a = 0xff; break;}
            snprintf(e_dir[i].name, sizeof(e_dir[i].name), "%s", newname);
            cpu.a = 0; break;
        }
        fcb_path(de(), path, sizeof(path));
        if (drive == search_copy_drive && !strcasecmp(search_copy, oldname)) {
            cpu.a = file_size(path) >= 0 ? 0 : 0xff;          /* only the copy is changed */
            break;
        }
        drive_dir(drive, dir, sizeof(dir));
        /* LSX's NAME (LDFILE.ASM) looks for the new name with FCB+16 as an FCB
         * of its own: in the folder its +14-15 (FCB+30-31) names, as FCB+0EH
         * does (0: LSX's current folder), not in the old name's folder. The
         * entry is renamed where it is. */
        char newdir[1100];
        unsigned n2 = ram[(de() + 30) & 0xffff] | ram[(de() + 31) & 0xffff] << 8;
        const char *current = swapped ? kept_cwd : cwd[drive];
        if (n2 && n2 - 1 < 0xff2) {
            char sub[512] = "", top[1100];
            snprintf(top, sizeof(top), "%s/%c", disk_root, 'A' + drive);
            if (n2 - 1 && !cluster_dir(drive, top, "", n2 - 1, sub, sizeof(sub), 0)) {
                if (lsx164()) {cpu.a = 0xff; break;}        /* (RDDERR; before 1.64 the root) */
                sub[0] = 0;
            }
            snprintf(newdir, sizeof(newdir), "%s%s%s", top, sub[0] ? "/" : "", sub);
        } else
            snprintf(newdir, sizeof(newdir), "%s/%c%s%s", disk_root, 'A' + drive, current[0] ? "/" : "", current);
        if (strchr(oldname, '?') || strchr(newname, '?') || (file_size(path) < 0 && !is_dir(path))
                || find_entry(newdir, newname, host, sizeof(host))) {cpu.a = 0xff; break;}
        if (find_entry(dir, newname, host, sizeof(host))) {     /* LSX would make a second entry of that name */
            fprintf(stderr, "x1machine: 17H to %s, which its folder has (FCB+30 names another)\n", newname);
            violation = 17; cpu.a = 0xff; break;
        }
        snprintf(newpath, sizeof(newpath), "%s/%s", dir, newname);
        cpu.a = rename(path, newpath) ? 0xff : 0;
        break;
    }
    case 0x11: {
        char pattern[16], dir[1024];
        unsigned drive = fcb_name(de(), pattern);
        search_n = search_i = 0;
        search_drive = drive;
        if (drive == 4) {                      /* E: (the RAM disk's folder) */
            for (int i = 0; i < E_FILES && search_n < 256; i++)
                if (e_formatted && e_dir[i].used && matches(pattern, e_dir[i].name) && attr_shown(de(), 0x20)) {
                    snprintf(search_names[search_n], 13, "%s", e_dir[i].name);
                    search_attr[search_n] = 0; search_size[search_n] = e_dir[i].size;
                    search_cluster[search_n] = e_dir[i].first; search_n++;
                }
            goto search_next;
        }
        drive_dir(drive, dir, sizeof(dir));
        if (ram[(de() + 1) & 0xffff] == '.') {             /* "." / "..": folders that are not the root */
            int two = ram[(de() + 2) & 0xffff] == '.';
            if (cwd[drive & 7][0] && attr_shown(de(), 0x10)) {
                char parent[512];                      /* ".": this folder's cluster, "..": its parent's */
                snprintf(parent, sizeof(parent), "%s", cwd[drive & 7]);
                char *slash = strrchr(parent, '/');
                if (two) {if (slash) *slash = 0; else parent[0] = 0;}
                snprintf(search_names[0], 13, "%s", two ? ".." : ".");
                search_attr[0] = 0x10; search_size[0] = 0;
                search_cluster[0] = two ? path_cluster(drive, parent) : 0xffdf;   /* ".": as LSX's MKDIR.COM leaves it */
                search_n = 1;
            }
            goto search_next;
        }
        unsigned dots = 0;
        if (cwd[drive & 7][0] && matches(pattern, ".")) {   /* "." and "..", listed first (CSCP) */
            char parent[512];
            snprintf(parent, sizeof(parent), "%s", cwd[drive & 7]);
            char *slash = strrchr(parent, '/');
            if (slash) *slash = 0; else parent[0] = 0;
            snprintf(search_names[0], 13, "."); snprintf(search_names[1], 13, "..");
            search_cluster[0] = 0xffdf; search_cluster[1] = path_cluster(drive, parent);
            dots = 2;
        }
        DIR *d = opendir(dir);
        struct dirent *e;
        search_n = dots;
        while (d && (e = readdir(d)) && search_n < 256) {
            if (e->d_name[0] == '.' || strlen(e->d_name) > 12 || !matches(pattern, e->d_name)) continue;
            snprintf(search_names[search_n], 13, "%s", e->d_name);
            search_n++;
        }
        if (d) closedir(d);
        qsort(search_names + dots, search_n - dots, 13, cmp13);
        unsigned kept = 0;
        for (unsigned i = 0; i < dots; i++)
            if (attr_shown(de(), 0x10)) {
                memmove(search_names[kept], search_names[i], 13);
                search_cluster[kept] = search_cluster[i]; search_attr[kept] = 0x10; search_size[kept] = 0; kept++;
            }
        for (unsigned i = dots; i < search_n; i++) {
            char path[1600];
            snprintf(path, sizeof(path), "%s/%s", dir, search_names[i]);
            unsigned attr = is_dir(path) ? 0x10 : 0x20;          /* files: archive */
            if (!attr_shown(de(), attr)) continue;
            memmove(search_names[kept], search_names[i], 13);
            search_attr[kept] = attr;
            search_size[kept] = is_dir(path) ? 0 : file_size(path);
            char parts[600];
            snprintf(parts, sizeof(parts), "%s%s%s", cwd[drive & 7], cwd[drive & 7][0] ? "/" : "", search_names[kept]);
            search_cluster[kept] = path_cluster(drive, parts);
            kept++;
        }
        search_n = kept;
    }
    /* fall through */
    case 0x12:
    search_next:
        if (search_i < search_n) {search_put(); cpu.a = 0;} else cpu.a = 0xff;
        break;
    case 0x19: cpu.a = cur_drive; break;
    case 0x2c: {         /* the time (LSX's _SYS2C, the sub CPU's clock): H hours, L minutes, D seconds,
                            E 0 (the model's from its T-states at 4MHz) */
        unsigned long long s = cpu.cyc / 4000000;
        cpu.h = (s / 3600) % 24; cpu.l = (s / 60) % 60; cpu.d = s % 60; cpu.e = 0; cpu.a = 0;
        return_bdos(); return;}                       /* (HL as set: not the common L = A) */
    case 0x1a: dta = de(); break;
    case 0x1b: {                           /* E = drive (0 = current): A = sectors a cluster */
        unsigned drive = cpu.e ? cpu.e - 1 : cur_drive;
        if (drive < 4) {cpu.a = 2; set_bc(512); set_de(disk_clusters); set_hl(disk_free); return_bdos(); return;}
        if (drive == 4 && e_formatted) {cpu.a = 2; set_bc(512); set_de(e_nclusters); set_hl(e_free()); return_bdos(); return;}
        if (drive == 6 && g_disk) {cpu.a = 1; set_bc(512); set_de(90); set_hl(90); return_bdos(); return;}
        cpu.a = 0xff; return_bdos(); return;
    }
    case 0x1f: {   /* HL = _DEVICE (F600H on 1.62c for the X1): 32 bytes a drive, A: to H: (LDDEF.ASM's
                      DPB_*: +0 FATLN, +6 FATID, +7 SECPCL, +8-9 MAXCL, +0FH BPS); the drives as 1BH has them.
                      Nothing read (LSX's _SYS1F: no FAT) */
        memset(ram + 0xf600, 0, 256);
        for (unsigned d = 0; d < 8; d++) {
            unsigned at = 0xf600 + 32 * d, per = 0, n = 0;
            if (d < 4) per = 2, n = disk_clusters;
            else if (d == 4 && e_formatted) per = 2, n = e_nclusters;
            else if (d == 6 && g_disk) per = 1, n = 90;
            if (!per) continue;
            ram[at] = 2; ram[at + 6] = n >= 2000 ? 0xf8 : 0xf9; ram[at + 7] = per;
            ram[at + 8] = (n + 2) & 255; ram[at + 9] = (n + 2) >> 8; ram[at + 15] = 2;
        }
        cpu.a = cpu.e < 8 ? ram[0xf600 + 32 * cpu.e] : 0; set_hl(0xf600); return_bdos(); return;
    }
    case 0x26: case 0x27:
        block(function == 0x26);
        if (function == 0x26 && cpu.a != 0xff) ram[(de() + 28) & 0xffff] = 0xfe;   /* written (below) */
        if (dbdrv_on) ram[LSX_DBDRV] = drive_used == 4 && !e_formatted ? 0xff : drive_used & 0xff;
        return_bdos(); return;
    case 0x5a: chdir_bdos(); break;
    case 0x5f: search_copy_drive = 99; if (dbdrv_on) ram[LSX_DBDRV] = 0xff; cpu.a = 0; break;  /* flush: 11H's copy dropped */
    default:
        fprintf(stderr, "x1machine: BDOS %02X not in the model (PC %04X)\n", cpu.c, cpu.pc);
        violation = 99;
    }
    /* the folder it searched, found or not (13H, 16H, 17H: done; CSCP:
     * "0000H を渡すと、今のフォルダのクラスタ + 1") */
    if (names && (cpu.a == 0 || function == 0x0f || function == 0x11))
        fcb_put(de(), 14, (drive_used < 4 ? path_cluster(drive_used, cwd[drive_used]) : 0) + 1, 2);
    /* FCB+1CH, the open mode (LDFCB.TXT): FFH opened, FEH once written (26H,
     * above). 10H of
     * a written one (LDOS.ASM _SYS10) puts FCB+0EH-0FH to 0 (the current
     * folder for the next open) and FFH back. (Not in the model: LSX's 0FH
     * opens the name it found last again in that one's folder, whatever
     * FCB+0EH holds (SOPENX: SFILE, SCDIR; any write forgets it).) */
    if ((function == 0x0f || function == 0x16) && cpu.a == 0) ram[(de() + 28) & 0xffff] = 0xff;
    if (function == 0x10 && ram[(de() + 28) & 0xffff] == 0xfe) {fcb_put(de(), 14, 0, 2); ram[(de() + 28) & 0xffff] = 0xff;}
    if (swapped) snprintf(cwd[drive_used], sizeof(cwd[0]), "%s", kept_cwd);
    if (reads_disk(function)) if (dbdrv_on) ram[LSX_DBDRV] = drive_used == 4 && !e_formatted ? 0xff : drive_used & 0xff;
    cpu.l = cpu.a; cpu.h = 0;
    return_bdos();
}

/* tpa_top: the BDOS body's address (the value at 0006H). The warm boot body
 * is just above it. iff: interrupts as LSX starts a COM. */
int x1_init(unsigned tpa_top, int iff) {
    memset(ram, 0, sizeof(ram));
    z80_init(&cpu);
    cpu.read_byte = rd; cpu.write_byte = wr; cpu.port_in = pin; cpu.port_out = pout;
    bdos_body = tpa_top & 0xffff; wboot_body = (tpa_top + 3) & 0xffff; lsx_page = 0xee;
    ram[0] = 0xc3; ram[1] = 0x03; ram[2] = 0xee;     /* CPM_WBOOT, a JP to the body */
    ram[0xee03] = 0xc3; ram[0xee04] = wboot_body & 255; ram[0xee05] = wboot_body >> 8;
    ram[5] = 0xc3; ram[6] = bdos_body & 255; ram[7] = bdos_body >> 8;
    ram[bdos_body] = 0xc9; ram[wboot_body] = 0x76;   /* never run: the model takes them */
    ram[LSX_DBDRV] = 0xff; dbdrv_on = 1;
    cpu.i = 0xee; cpu.interrupt_mode = 2; cpu.iff1 = cpu.iff2 = iff ? 1 : 0;
    cpu.sp = bdos_body; cpu.sp -= 2; ram[cpu.sp] = 0; ram[cpu.sp + 1] = 0;   /* LSX pushes 0000H */
    cpu.pc = 0x0100;
    wboot_seen = 0; wboot_iff = -1; violation = 0; console_len = 0; console[0] = 0;
    typeahead_n = 0; memset(bdos_calls, 0, sizeof(bdos_calls)); opens_with_copy = 0;
    cur_drive = 0; dta = 0x80; search_n = search_i = 0; search_copy_drive = 99; root_ok = 0;
    zero_cluster[0] = 0;
    memset(fail_times, 0, sizeof(fail_times)); memset(fail_count, 0, sizeof(fail_count));
    memset(bound, 0, sizeof(bound)); clus_n = 0; lbuf_sec = -1; lbuf_dirty = 0;
    memset(fb_times, 0, sizeof(fb_times)); memset(fb_count, 0, sizeof(fb_count)); fail_keep_hl = 0; fail_a = 0xff;
    wboot_fn = 256; disk_clusters = 1000; disk_free = 800; lsx_bc = 0x011d; lsx_de = 0x0162; lsx_hl = 0;
    memset(ei_mask, 0, sizeof(ei_mask)); memset(di_mask, 0, sizeof(di_mask));
    ctc_at = 0; dma_mode = dma_loadboth = dma_exact = 0;  /* (x1_turbo after this, before running) */
    ctc0_word = ctc0_on = ctc0_wanttc = ctc0_ius = ctc0_ints = ctc0_req = 0; ctc0_tc = 256; ctc0_vec = 0xc0;
    dma_wn = dma_wi = 0; dma_ready = 0; dma_status = 0x38; dma_readstatus = 0; dma_transfers = 0;
    dma_outs = ctc0_outs = 0; tick_at = 0x10000; tick_bdos = 0x100; tick_release = 0;
    ei_mask[0x11] = ei_mask[0x15] = ei_mask[0x10] = ei_mask[0x5f] = 1;   /* measured on 1.62c */
    stop_pc = 65536;
    memset(row_writes, 0, sizeof(row_writes));
    key_flags = 0xff; key_ascii = 0; sub_n = 0; sub_mute = 0; breaking = 0; sub_commands = 0; vsync_on = 0;
    break_from = 0; watch_at = watch_if_at = watch_also = 0x10000; watch_n = 0;
    sub_vec = 0xc8; sub_e4 = sub_busy = sub_req = sub_event = sub_ints = sub_stuck = sub_stuck_e4 = sub_hold_e4 = sub_latched = 0;   /* (LSX's) */
    ram[0xeec8] = SUB_ISR & 0xff; ram[0xeec9] = SUB_ISR >> 8;
    crtc_n = 0; ppi_c = crt_mode = 0xff; crt_switch = 0xff;
    memset(crtc_reg, 0, sizeof(crtc_reg)); prio = zmode = 0xff; prio_writes = zmode_writes = 0; g_disk = 0; memset(kanji, 0, sizeof(kanji)); tmask = 0xff;
    memset(gram, 0, sizeof(gram));
    ctc1 = 0xffff; psg_sel = 0; memset(psg, 0xff, sizeof(psg)); psg7_at_read = -1; memset(palette, 0, sizeof(palette)); palette_writes = 0;
    /* LSX's CRTC table at EEB0H: 80 x 25, 15kHz (as at its prompt) */
    static const unsigned char c8025l[16] = {0x6f, 0x50, 0x59, 0x38, 0x1f, 0x02, 0x19, 0x1c, 0x00, 0x07,
                                             0x30, 0xf8, 0xb0, 0xff, 0x0c, 0x20};
    memcpy(ram + 0xeeb0, c8025l, 16);
    /* LSX's _PATH (EFF2H): where the PATH command's string is (1.63/1.64's
     * address; NUL: no PATH) */
    ram[0xeff2] = LSX_PATH & 0xff; ram[0xeff3] = LSX_PATH >> 8;
    return 1;
}
/* LSX's PATH, as the PATH command keeps it (64 characters at most, as 1.64). */
void x1_lsx_path(const char *text) {
    size_t n = strlen(text);
    if (n > 64) n = 64;
    memcpy(ram + LSX_PATH, text, n); ram[LSX_PATH + n] = 0;
}
/* The EMM: size in bytes (0: none), filled with `fill`. Its contents stay
 * across x1_init (an IPL reset keeps them) until x1_emm is called again. */
void x1_emm(unsigned size, unsigned fill) {
    free(emm); emm = NULL; emm_size = size; emm_top = 0;
    if (size) {emm = malloc(size); memset(emm, fill, size);}
    emm_addr = 0;
}
unsigned x1_emm_peek(unsigned address) {return emm_size ? emm[address % emm_size] : 0xff;}
void x1_emm_poke(unsigned address, unsigned value) {if (emm_size) emm[address % emm_size] = value;}
unsigned long long x1_emm_writes(void) {return emm_writes;}
/* Past the highest EMM address read or written through its port (0D03H)
 * since x1_emm or x1_emm_top_reset: what a program reached. */
unsigned x1_emm_top(void) {return emm_top;}
void x1_emm_top_reset(void) {emm_top = 0;}
/* 1FF0H bit0 (1 = 15kHz X1, 0 = turbo 24kHz). */
void x1_crt_switch(unsigned value) {crt_switch = value;}
unsigned x1_crtc_count(void) {return crtc_n;}
unsigned x1_crtc_reg(unsigned r) {return r < 18 ? crtc_reg[r] : 0xffff;}
void x1_gdisk(unsigned on) {g_disk = on;}
unsigned x1_kanji(unsigned i) {return kanji[i & 0x7ff];}
unsigned x1_tmask(void) {return tmask;}
unsigned x1_prio(unsigned part) {return part ? prio_writes : prio;}
unsigned x1_zmode(unsigned part) {return part ? zmode_writes : zmode;}
unsigned x1_gram(unsigned bank, unsigned at) {return gram[bank & 1][(at - 0x4000) % 0xc000];}
void x1_gram_poke(unsigned bank, unsigned at, unsigned v) {gram[bank & 1][(at - 0x4000) % 0xc000] = v;}
unsigned x1_crtc(unsigned i, unsigned part) {return i < crtc_n ? crtc_log[i][part & 1] : 0xffff;}
unsigned x1_ppi_c(void) {return ppi_c;}
unsigned x1_crt_mode(void) {return crt_mode;}

/* The screen as LSX left it (both planes, every cell). */
void x1_vram_fill(unsigned character, unsigned attribute) {
    memset(tvram, character, sizeof(tvram)); memset(avram, attribute, sizeof(avram));
}
unsigned x1_tvram(unsigned offset) {return tvram[offset & 0x7ff];}
unsigned x1_avram(unsigned offset) {return avram[offset & 0x7ff];}
unsigned x1_row_writes(unsigned row) {return row < 25 ? row_writes[row] : 0;}
void x1_row_writes_reset(void) {memset(row_writes, 0, sizeof(row_writes));}
/* The key held down: flags (0 = down; 0FFH = none) and ASCII. */
void x1_key(unsigned flags, unsigned ascii) {
    if ((flags != key_flags || ascii != key_ascii) && sub_event < 8) {
        sub_events[sub_event][0] = flags; sub_events[sub_event][1] = ascii; sub_event++;
    }
    key_flags = flags; key_ascii = ascii;
}
unsigned x1_sub_vec(void) {return sub_vec;}
unsigned x1_sub_ints(void) {return sub_ints;}
/* busy, latched, req, e4, its bytes waiting (bits 0, 1, 2, 3, 4-7). */
unsigned x1_sub_state(void) {return sub_busy | sub_latched << 1 | sub_req << 2 | sub_e4 << 3 | sub_n << 4;}
void x1_sub_stuck(int on) {sub_stuck = on;}
/* From the next E4H taken on, it takes nothing (its value not either). */
void x1_sub_stuck_after_e4(int on) {sub_stuck_e4 = on;}
/* After an E4H, its vector written is never read (and nothing after it). */
void x1_sub_hold_after_e4(int on) {sub_hold_e4 = on;}
/* CTC channel 0's next tick due at once (a test that wants it there). */
void x1_ctc0_due_now(void) {ctc0_next = cpu.cyc;}
void x1_sub_mute(int on) {sub_mute = on;}
void x1_vsync(int on) {vsync_on = on;}
/* SHIFT+BREAK or CTRL+C held: 1A01H bit0 low (slang's (e)). */
void x1_break_key(int on) {breaking = on ? 1 : 0;}
/* SHIFT+BREAK held from clock count `at` on (0: not): a press at a moment of
 * a run, not before it. */
void x1_break_from(unsigned long long at) {break_from = at;}
/* The clock counts at which the PC reaches `address` (a fresh list). */
void x1_watch(unsigned address) {watch_at = address & 0xffff; watch_n = 0; watch_if_at = watch_also = 0x10000;}
/* ... and the clock counts at a second address too, in the same list. */
void x1_watch_also(unsigned address) {watch_also = address & 0xffff;}
/* ... and only while the byte at if_address is value (an overlay's label:
 * the compiler's CV_OVL says which overlay is in place). */
void x1_watch_if(unsigned if_address, unsigned value) {watch_if_at = if_address & 0xffff; watch_if_value = value & 0xff;}
unsigned x1_watch_n(void) {return watch_n;}
void x1_watch_cycles(unsigned long long *out) {memcpy(out, watch_cycles, watch_n * sizeof(watch_cycles[0]));}
unsigned x1_ctc1(void) {return ctc1;}
unsigned x1_psg(unsigned reg) {return psg[reg & 15];}
int x1_psg7_at_read(void) {return psg7_at_read;}
unsigned x1_palette(unsigned plane) {return palette[plane % 3];}
unsigned x1_palette_writes(void) {return palette_writes;}
/* (after x1_init) The palette as something left it before the COM. */
void x1_palette_set(unsigned plane, unsigned value) {palette[plane % 3] = value;}
unsigned x1_sub_commands(void) {return sub_commands;}

/* The disks: drives A:-D: are the folders A-D under `root`, each at its
 * root folder. */
void x1_disk(const char *root) {
    snprintf(disk_root, sizeof(disk_root), "%s", root);
    for (int i = 0; i < 8; i++) cwd[i][0] = 0;
}
const char *x1_cwd(unsigned drive) {return cwd[drive & 7];}
/* A folder LSX was left in (after an earlier run), parts with "/". */
void x1_set_cwd(unsigned drive, const char *parts) {snprintf(cwd[drive & 7], sizeof(cwd[0]), "%s", parts);}

void x1_load(unsigned address, const unsigned char *data, unsigned length) {
    for (unsigned i = 0; i < length; i++) ram[(address + i) & 0xffff] = data[i];
}
/* The command line at 0080H (length, characters, CR). */
void x1_cmdline(const char *text) {
    unsigned n = strlen(text);
    if (n > 126) n = 126;
    ram[0x80] = n; memcpy(ram + 0x81, text, n); ram[0x81 + n] = 13;
}

/* 0 = steps used up, 1 = at the warm boot (back in LSX), 3 = at the stop
 * address, 4 = something the model does not have. */
int x1_run(unsigned steps) {
    for (unsigned n = 0; n < steps; n++, total_steps++) {
        if (violation) return 4;
        if (watch_n < WATCH_MAX && ((cpu.pc == watch_at && (watch_if_at > 0xffff || ram[watch_if_at] == watch_if_value))
                                    || cpu.pc == watch_also))
            watch_cycles[watch_n++] = cpu.cyc;
        if (cpu.pc == stop_pc) return 3;
        if (cpu.pc == wboot_body) {wboot_seen++; wboot_iff = cpu.iff1; return 1;}
        if (cpu.pc == bdos_body) {
            unsigned fn = cpu.c;
            bdos();
            if (fn == tick_bdos && ctc_at && !ctc0_ius && !cpu.int_pending) {
                breaking = 1; tick_release = 1; tick_bdos = 0x100;
                z80_gen_int(&cpu, ctc0_vec); ctc0_req = 1;
            }
            continue;
        }
        if (sub_req && !cpu.int_pending) {                    /* taken: the vector read by it (before a */
            sub_req = 0; sub_ints++;
            if (sub_n == 3) {memmove(sub_out, sub_out + 1, sizeof(sub_out) - 1); sub_n--;}
        }
        if (ctc0_req && !cpu.int_pending) {ctc0_req = 0; ctc0_ius = 1; ctc0_ints++;}     /* taken (both
                                                  before any new request) */
        ctc0_tick();                                           /*  CTC tick) */
        if (cpu.pc == SUB_ISR) {                              /* LSX's key handler: the */
            unsigned char flags = pin_at(0x1900), ascii = pin_at(0x1900);   /* flags, the ASCII; */
            int down = !(flags & 0x40) && ascii;                             /* a key down to the */
            if (down && typeahead_n < sizeof(typeahead)) typeahead[typeahead_n++] = ascii;   /* type- */
            ram[LW(0x92)] = down ? ascii : 0;                                /* ahead and +92H; */
            cpu.pc = ram[cpu.sp] | ram[(cpu.sp + 1) & 0xffff] << 8; cpu.sp += 2;   /* EI, RETI */
            cpu.iff1 = cpu.iff2 = 1;
            continue;
        }
        sub_take();
        if (sub_event && !sub_vec) sub_event = 0;
        if (sub_event && !sub_busy && !sub_e4 && !sub_n && !sub_stuck && !cpu.int_pending) {
            sub_out[0] = sub_vec; sub_out[1] = sub_events[0][0]; sub_out[2] = sub_events[0][1]; sub_n = 3;
            memmove(sub_events, sub_events + 1, sizeof(sub_events) - sizeof(sub_events[0])); sub_event--;
            sub_busy = 1; sub_req = 1; z80_gen_int(&cpu, sub_vec);
        }
        if (ram[cpu.pc] == 0xed && ram[(cpu.pc + 1) & 0xffff] == 0x4d) {   /* RETI */
            ctc0_ius = 0;
            if (tick_release) {breaking = 0; tick_release = 0;}
        }
        unsigned at = cpu.pc;
        if (prof_on) {unsigned pc = cpu.pc; unsigned long before = cpu.cyc; z80_step(&cpu); prof[pc] += cpu.cyc - before;}
        else z80_step(&cpu);
        if (at == tick_at && ram[at] == 0xed && ram[(at + 1) & 0xffff] == 0x57 && cpu.iff1 && !ctc0_ius && !cpu.int_pending) {
            z80_gen_int(&cpu, ctc0_vec); ctc0_req = 1; cpu.pf = 0;     /* taken as LD A,I ends: it reads IFF2 0 */
            tick_at = 0x10000;
        }
    }
    return 0;
}

void x1_break_at(unsigned address) {stop_pc = address;}
/* Call a routine: registers in, a return address that stops the run (3).
 * The machine then goes on as it was (the kernel waiting for a key, say):
 * its registers are put back; the call's are kept for x1_called_reg. */
static z80 called;
int x1_call_raw(unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned);
unsigned x1_reg(unsigned n);
int x1_call(unsigned address, unsigned af, unsigned bc_, unsigned de_, unsigned hl_,
            unsigned sp, unsigned ret_stop, unsigned steps) {
    z80 before = cpu;
    unsigned char kept[2] = {ram[(sp - 2) & 0xffff], ram[(sp - 1) & 0xffff]};
    int result = x1_call_raw(address, af, bc_, de_, hl_, sp, ret_stop, steps);
    called = cpu;
    if (result == 3) {cpu = before; ram[(sp - 2) & 0xffff] = kept[0]; ram[(sp - 1) & 0xffff] = kept[1];}
    return result;
}
unsigned long long x1_called_cycles(void) {return called.cyc;}   /* T-states as the last call left them */
unsigned x1_called_reg(unsigned n) {z80 now = cpu; cpu = called; unsigned v = x1_reg(n); cpu = now; return v;}
int x1_call_raw(unsigned address, unsigned af, unsigned bc_, unsigned de_, unsigned hl_,
                unsigned sp, unsigned ret_stop, unsigned steps) {
    cpu.sp = (sp - 2) & 0xffff; ram[cpu.sp] = ret_stop & 255; ram[(cpu.sp + 1) & 0xffff] = ret_stop >> 8;
    cpu.pc = address; cpu.a = af >> 8; cpu.cf = af & 1; cpu.zf = (af >> 6) & 1;
    cpu.b = bc_ >> 8; cpu.c = bc_; cpu.d = de_ >> 8; cpu.e = de_; cpu.h = hl_ >> 8; cpu.l = hl_;
    unsigned saved = stop_pc; stop_pc = ret_stop;
    int result = x1_run(steps);
    stop_pc = saved;
    return result;
}
unsigned x1_peek(unsigned address) {return ram[address & 0xffff];}
void x1_poke(unsigned address, unsigned value) {ram[address & 0xffff] = value;}
unsigned x1_reg(unsigned n) {
    switch (n) {
    case 0: return cpu.pc; case 1: return cpu.sp;
    case 2: return cpu.a << 8 | (cpu.cf | cpu.nf << 1 | cpu.pf << 2 | cpu.xf << 3 | cpu.hf << 4 |
                                  cpu.yf << 5 | cpu.zf << 6 | cpu.sf << 7);
    case 3: return cpu.b << 8 | cpu.c; case 4: return de(); case 5: return cpu.h << 8 | cpu.l;
    case 8: return cpu.iff1; case 9: return cpu.interrupt_mode; case 10: return cpu.i;
    default: return 0;
    }
}
int x1_wboot_seen(void) {return wboot_seen;}
void x1_typeahead(const char *keys) {
    for (; *keys && typeahead_n < sizeof(typeahead); keys++) typeahead[typeahead_n++] = *keys;
}
unsigned x1_typeahead_left(void) {return typeahead_n;}
unsigned x1_bdos_count(unsigned function) {return bdos_calls[function & 255];}
unsigned x1_opens_with_copy(void) {return opens_with_copy;}
void x1_bdos_ei(unsigned function, int on) {ei_mask[function & 255] = on;}
void x1_bdos_di(unsigned function, int on) {di_mask[function & 255] = on;}
void x1_tick_at(unsigned pc) {tick_at = pc;}
void x1_tick_on_bdos(unsigned function) {tick_bdos = function;}
void x1_set_iff(int on) {cpu.iff1 = cpu.iff2 = on ? 1 : 0; cpu.iff_delay = 0;}
/* (After x1_init, which makes a plain X1): LSX's _CTC (1FA2H: the
 * turbo's CTC; 0 none; 0706H an FM board's), the DMA (see dma_mode), and
 * what they did. */
void x1_turbo(unsigned ctc, unsigned dma, unsigned loadboth, unsigned exact) {
    ctc_at = ctc; dma_mode = dma; dma_loadboth = loadboth; dma_exact = exact;
    ram[LW(0x8c)] = ctc & 255; ram[LW(0x8d)] = ctc >> 8;
    if (ctc) {ram[LW(0xc0)] = 0x79; ram[LW(0xc1)] = 0xdf;}      /* LSX's handler of its CTC's entries */
}
unsigned x1_ctc0(unsigned what) {
    switch (what) {case 0: return ctc0_on; case 1: return ctc0_ius; case 2: return ctc0_ints;
                   case 3: return ctc0_word; case 4: return ctc0_tc; case 5: return ctc0_outs;
                   case 6: return dma_outs; default: return 0;}
}
unsigned x1_dma_transfers(void) {return dma_transfers;}
/* Adds to the failures already set (x1_init clears them). */
void x1_bdos_wboot(unsigned function, unsigned nth, unsigned times) {
    wboot_fn = function & 255; wboot_nth = nth; wboot_times = times; wboot_count = 0;
}
unsigned x1_dta(void) {return dta;}
unsigned x1_cur_drive(void) {return cur_drive;}
void x1_bdos_fail(unsigned function, unsigned nth, unsigned times) {
    function &= 255; fail_nth[function] = nth; fail_times[function] = times; fail_count[function] = 0;
}
void x1_lsx_dbdrv(int on) {dbdrv_on = on;}
void x1_zero_cluster(const char *name) {snprintf(zero_cluster, sizeof(zero_cluster), "%s", name);}
void x1_bdos_root_fallback(unsigned function, unsigned nth, unsigned times) {
    function &= 255; fb_nth[function] = nth; fb_times[function] = times; fb_count[function] = 0;
}
void x1_lsx_version(unsigned bc, unsigned de, unsigned hl) {lsx_bc = bc; lsx_de = de; lsx_hl = hl;}
/* (0001H)'s page: LSX's work area elsewhere (another LSX): the JP to the body
 * at page * 256 + 3 then */
/* (After x1_init and x1_turbo) LSX's whole work area on another page: its
 * contents moved there (the old page 0), (0001H) and I with it */
void x1_lsx_page(unsigned page) {
    page &= 255;
    if (page == lsx_page) return;
    memmove(ram + (page << 8), ram + (lsx_page << 8), 256);
    memset(ram + (lsx_page << 8), 0, 256);
    lsx_page = page; ram[1] = 3; ram[2] = page; cpu.i = page;
}
unsigned x1_lsx_work(void) {return lsx_page << 8;}
void x1_wboot_page(unsigned page) {
    unsigned at = (page & 255) << 8 | 3;
    ram[1] = 3; ram[2] = page & 255;
    ram[at] = 0xc3; ram[at + 1] = wboot_body & 255; ram[at + 2] = wboot_body >> 8;
}
void x1_disk_size(unsigned clusters, unsigned free_) {disk_clusters = clusters; disk_free = free_;}
void x1_bdos_fail_keep_hl(int on) {fail_keep_hl = on;}
void x1_bdos_fail_a(unsigned a) {fail_a = a & 255;}
int x1_wboot_iff(void) {return wboot_iff;}
int x1_violation(void) {return violation;}
const char *x1_console(void) {return console;}
unsigned long long x1_total_steps(void) {return total_steps;}
unsigned long long x1_cycles(void) {return cpu.cyc;}          /* T-states so far */
void x1_prof(int on) {prof_on = on; if (on) memset(prof, 0, sizeof(prof));}
unsigned long long x1_prof_at(unsigned address) {return prof[address & 0xffff];}
