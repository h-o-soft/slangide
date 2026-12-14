/* A small model of an MSX running MSX-DOS 2, for the msx host's tests
 * (tests/msx/test_msx_cli.py, docs/msx.md). Not an emulator: it has what
 * SLANG.COM and the COMs it makes touch, and the tests choose how it answers.
 * No ROM: the real DOS is tried on openMSX (tests/msx/test_msx_emu.py).
 *
 * - The memory mapper: msx_init's count of 16K segments; ports FCH-FFH put a
 *   segment in each page. Segments 3, 2, 1, 0 are the TPA's (pages 0-3, as
 *   DOS 2 sets them); the others are free for ALL_SEG.
 * - DOS 2: (0006H) is the TPA's top; the model answers the BDOS when the PC
 *   reaches that address (the calls in bdos() below; any other stops the run:
 *   violation), and the warm boot at 0000H (a JP to (0006H) + 3) ends the run.
 *   _TERM calls the abort routine (_DEFAB) first, as DOS 2 does.
 * - The extended BIOS at FFCAH (HOKVLD bit 0): D = 4, E = 2 gives the mapper
 *   support's table (A total, C free segments, HL the table); its routines
 *   (ALL_SEG, FRE_SEG, PUT_Pn, GET_Pn) are answered at their entries. The
 *   stack rules are checked: EXTBIO with SP in page 3, ALL_SEG and FRE_SEG
 *   not with SP in page 0 or 2 (MSX-DOS 2 Program Interface Specification).
 * - Files: drive A: is a folder of the host; names as DOS takes them
 *   (A:\DIR\NAME.EXT, \..., or the current folder: the root).
 * - Failures on demand: the n-th _WRITE (a short count or an error), _ENSURE,
 *   _CLOSE of a written handle; fewer free segments.
 * - The keyboard matrix (the PPI: port AAH's low 4 bits choose a row, A9H
 *   reads it, 0 = pressed): msx_key_from sets a row's keys and the clock
 *   count from which all the rows' keys are seen pressed.
 *   msx_aa() gives the last value written to port AAH (a test sees its high
 *   bits, CAPS lamp, cassette, click, left as they were), msx_aa_writes()
 *   the number of writes.
 * - DOS's own abort on demand: in the n-th _WRITE to a file, half written
 *   (msx_abort_write), or in the n-th _CLOSE of a file written, closed
 *   (msx_abort_close); the run then ends as CTRL+C in a DOS call ends it: the
 *   abort routine (A = .CTRLC, 9EH), then the end.
 * - msx_watch: the clock counts at which the PC reaches an address (the
 *   compiler's polls), for the longest gap between them; msx_watch_if: only
 *   while a byte has a value (the overlay in place, CV_OVL).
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

#define SEG_MAX 256
static unsigned char mapper[SEG_MAX * 16384];
static unsigned nsegs;                  /* segments the mapper has */
static unsigned char page_seg[4];
static unsigned char seg_used[SEG_MAX]; /* 1: the TPA's or given by ALL_SEG */
static unsigned seg_limit;              /* ALL_SEG gives at most this many (the free count) */
static unsigned seg_given;
static z80 cpu;
static unsigned tpa_top, bdos_at, wboot_at;
static int violation;                   /* the reason a run stopped: see msx_violation */
static int ended, exit_code;
static unsigned abort_routine, in_abort;
static char console[65536];
static unsigned console_len;
static char root[512];
static char program[128];
static unsigned long long counts[65536];
static unsigned long long cycles_at[65536];   /* T-states spent at each address (a profile) */
static unsigned long long steps_total;
static unsigned write_fail_n, write_fail_short, ensure_fail, close_fail;
static unsigned write_calls;
static unsigned abort_write_n, aborting, abort_close_n, written_closes;
static unsigned bdos_calls[256];
static char typeahead[256];
static unsigned type_n, type_i;
static unsigned dos_bc = 0x0231, extbio_on = 1;
static unsigned char ppi_c = 0x50;      /* port AAH: the row (low 4 bits), CAPS lamp off, click */
static unsigned aa_writes;
static unsigned char key_rows[16];      /* the keys pressed from key_from on (1 = pressed) */
static unsigned long long key_from;
#define WATCH_MAX 65536
static unsigned watch_at = 0x10000, watch_if_at = 0x10000, watch_if_value;
static unsigned watch_n;
static unsigned long long watch_cycles[WATCH_MAX];

#define TABLE 0xF200u                   /* the mapper support's jump table (page 3, above the TPA) */
#define TERM_TRAP 0xF180u               /* the abort routine returns here (then _TERM ends the run) */
#define CALSLT 0x001Cu

static unsigned char *at(unsigned a) {return &mapper[page_seg[(a >> 14) & 3] * 16384u + (a & 0x3fff)];}
static unsigned char rd(void *u, unsigned short a) {(void)u; return *at(a);}
static void wr(void *u, unsigned short a, unsigned char v) {(void)u; *at(a) = v;}
static unsigned char pin(z80 *z, unsigned char port) {
    (void)z;
    if (port >= 0xfc) return page_seg[port - 0xfc];
    if (port == 0xaa) return ppi_c;
    if (port == 0xa9) return cpu.cyc >= key_from ? (unsigned char)~key_rows[ppi_c & 15] : 0xff;
    return 0xff;
}
static void pout(z80 *z, unsigned char port, unsigned char v) {
    (void)z;
    if (port >= 0xfc) page_seg[port - 0xfc] = v % nsegs;
    if (port == 0xaa) {ppi_c = v; aa_writes++;}
}

static unsigned short hl(void) {return cpu.h << 8 | cpu.l;}
static unsigned short de(void) {return cpu.d << 8 | cpu.e;}
static void set_hl(unsigned v) {cpu.h = v >> 8; cpu.l = v;}
static void set_de(unsigned v) {cpu.d = v >> 8; cpu.e = v;}
static void set_bc(unsigned v) {cpu.b = v >> 8; cpu.c = v;}
static void put(char c) {if (console_len < sizeof(console) - 1) {console[console_len++] = c; console[console_len] = 0;}}
static void ret(void) {cpu.pc = rd(0, cpu.sp) | rd(0, cpu.sp + 1) << 8; cpu.sp += 2;}
static void carry(int on) {cpu.cf = on ? 1 : 0;}

/* ---- files ---- */
struct handle {FILE *f; int writing; int written; char path[600];};
static struct handle handles[64];

static void path_of(unsigned a, char *out, size_t size) {
    char name[256]; unsigned n = 0;
    while (n < sizeof(name) - 1) {unsigned char c = rd(0, a + n); if (!c) break; name[n++] = c;}
    name[n] = 0;
    char *p = name;
    if (p[0] && p[1] == ':') p += 2;                    /* A: (the only drive) */
    while (*p == '\\') p++;
    snprintf(out, size, "%s", root);
    char part[256]; unsigned k = 0;
    for (;; p++) {
        if (*p == '\\' || !*p) {
            part[k] = 0;
            if (k) {
                size_t len = strlen(out);
                /* the host's name of that part, matched without case */
                char found[256] = "";
                DIR *d = opendir(out);
                if (d) {
                    struct dirent *e;
                    while ((e = readdir(d))) if (!strcasecmp(e->d_name, part)) {snprintf(found, sizeof(found), "%s", e->d_name); break;}
                    closedir(d);
                }
                snprintf(out + len, size - len, "/%s", found[0] ? found : part);
            }
            k = 0;
            if (!*p) break;
        } else if (k < sizeof(part) - 1) part[k++] = toupper((unsigned char)*p);
    }
}
static int new_handle(void) {for (int i = 5; i < 64; i++) if (!handles[i].f) return i; return -1;}

static void dos_open(int create) {
    char path[600]; path_of(de(), path, sizeof(path));
    int h = new_handle();
    if (h < 0) {cpu.a = 0xbb; return;}                  /* .NHAND */
    struct stat st;
    int exists = !stat(path, &st);
    if (exists && S_ISDIR(st.st_mode)) {cpu.a = 0xd0; return;}
    if (!create) {
        if (!exists) {cpu.a = 0xd7; return;}            /* .NOFIL */
        handles[h].f = fopen(path, (cpu.a & 1) ? "rb" : "r+b");
        handles[h].writing = !(cpu.a & 1);
    } else {
        if (exists && (cpu.b & 0x80)) {cpu.a = 0xcb; return;}   /* .FILEX */
        handles[h].f = fopen(path, "w+b");
        handles[h].writing = 1;
    }
    if (!handles[h].f) {cpu.a = 0xd7; return;}
    handles[h].written = 0;
    snprintf(handles[h].path, sizeof(handles[h].path), "%s", path);
    cpu.b = h; cpu.a = 0;
}
static void close_all(void);
static void dos_abort(unsigned code);
static void dos_close(void) {
    unsigned h = cpu.b;
    if (h >= 64 || !handles[h].f) {cpu.a = 0xc2; return;}   /* .IHAND */
    int written = handles[h].written;
    fclose(handles[h].f); handles[h].f = 0;
    if (written && abort_close_n && ++written_closes == abort_close_n) {dos_abort(0x9e); return;}
    cpu.a = (close_fail && written) ? 0xf9 : 0;
}
/* DOS ends the program (an abort: CTRL+C, CTRL+STOP): its abort routine
 * first, as _TERM. */
static void dos_abort(unsigned code) {
    aborting = 1;
    if (abort_routine && !in_abort) {
        in_abort = 1; exit_code = code;
        cpu.sp -= 2; wr(0, cpu.sp, TERM_TRAP & 255); wr(0, cpu.sp + 1, TERM_TRAP >> 8);
        cpu.a = code; cpu.b = 0; cpu.pc = abort_routine;
        return;
    }
    exit_code = code; ended = 1; close_all();
}
static void dos_rw(int writing) {
    unsigned h = cpu.b, a = de(), n = hl();
    if (writing && h == 1) {for (unsigned i = 0; i < n; i++) put(rd(0, a + i)); cpu.a = 0; return;}
    if (h >= 64 || !handles[h].f) {cpu.a = 0xc2; return;}
    if (!writing) {
        unsigned got = 0; int c;
        while (got < n && (c = fgetc(handles[h].f)) != EOF) wr(0, a + got++, c);
        set_hl(got); cpu.a = (!got && n) ? 0xc7 : 0;    /* .EOF only when none */
        return;
    }
    write_calls++;
    if (abort_write_n && write_calls == abort_write_n) {
        for (unsigned i = 0; i < n / 2; i++) fputc(rd(0, a + i), handles[h].f);
        handles[h].written = 1;
        dos_abort(0x9e);                                /* .CTRLC */
        return;
    }
    if (write_fail_n && write_calls == write_fail_n) {
        if (write_fail_short) {unsigned half = n / 2;
            for (unsigned i = 0; i < half; i++) fputc(rd(0, a + i), handles[h].f);
            set_hl(half); cpu.a = 0;}
        else {set_hl(0); cpu.a = 0xf9;}                  /* .DKFUL */
        handles[h].written = 1;
        return;
    }
    for (unsigned i = 0; i < n; i++) fputc(rd(0, a + i), handles[h].f);
    handles[h].written = 1;
    set_hl(n); cpu.a = 0;
}

static unsigned left_open;
static void close_all(void) {
    left_open = 0;
    for (int i = 0; i < 64; i++) if (handles[i].f) {fclose(handles[i].f); handles[i].f = 0; left_open++;}
}
static void bdos(void) {
    unsigned fn = cpu.c;
    bdos_calls[fn]++;
    switch (fn) {
    case 0x02: put(cpu.e); break;
    case 0x06:                                        /* direct: E = FFH asks for a key (0: none) */
        if (cpu.e != 0xff) {put(cpu.e); break;}
        cpu.a = type_i < type_n ? (unsigned char)typeahead[type_i++] : 0; cpu.l = cpu.a; break;
    case 0x01: case 0x07: case 0x08:                  /* a key, waiting: from the typeahead */
        if (type_i >= type_n) {violation = 0x500 | fn; return;}
        cpu.a = typeahead[type_i++]; cpu.l = cpu.a;
        if (fn == 0x01) put(cpu.a);
        break;
    case 0x0b: cpu.a = type_i < type_n ? 0xff : 0; cpu.l = cpu.a; break;
    case 0x09: for (unsigned a = de(); rd(0, a) != '$' && a < de() + 4096; a++) put(rd(0, a)); break;
    case 0x43: dos_open(0); break;
    case 0x44: dos_open(1); break;
    case 0x45: dos_close(); if (aborting) {aborting = 0; return;} break;
    case 0x46: {unsigned h = cpu.b;
        if (h >= 64 || !handles[h].f) {cpu.a = 0xc2; break;}
        fflush(handles[h].f); cpu.a = ensure_fail ? 0xf9 : 0; break;}
    case 0x48: dos_rw(0); break;
    case 0x49: dos_rw(1); if (aborting) {aborting = 0; return;} break;
    case 0x4a: {unsigned h = cpu.b;
        if (h >= 64 || !handles[h].f) {cpu.a = 0xc2; break;}
        long off = (long)de() << 16 | hl();
        int whence = cpu.a == 0 ? SEEK_SET : cpu.a == 1 ? SEEK_CUR : SEEK_END;
        if (fseek(handles[h].f, off, whence)) {cpu.a = 0xc7; break;}
        long pos = ftell(handles[h].f); set_de(pos >> 16); set_hl(pos & 0xffff); cpu.a = 0; break;}
    case 0x4d: {char path[600]; path_of(de(), path, sizeof(path)); cpu.a = remove(path) ? 0xd7 : 0; break;}
    case 0x62:                                        /* _TERM: the abort routine first */
        if (abort_routine && !in_abort) {
            in_abort = 1; exit_code = cpu.b;
            cpu.sp -= 2; wr(0, cpu.sp, TERM_TRAP & 255); wr(0, cpu.sp + 1, TERM_TRAP >> 8);
            cpu.a = cpu.b; cpu.pc = abort_routine;
            return;                                   /* (no RET) */
        }
        exit_code = cpu.b; ended = 1; close_all(); return;
    case 0x63: abort_routine = de(); cpu.a = 0; break;
    case 0x6b: {                                      /* _GENV: PROGRAM only */
        char name[64]; unsigned n = 0;
        while (n < 63 && rd(0, hl() + n)) {name[n] = rd(0, hl() + n); n++;}
        name[n] = 0;
        const char *value = !strcasecmp(name, "PROGRAM") ? program : "";
        unsigned len = strlen(value);
        if (len + 1 > cpu.b) {cpu.a = 0xbd; break;}   /* .ELONG */
        for (unsigned i = 0; i <= len; i++) wr(0, de() + i, value[i]);
        cpu.a = 0; break;}
    case 0x6f: set_bc(dos_bc); set_de(0x0213); cpu.a = 0; break;
    default: violation = 0x100 | fn; return;
    }
    ret();
}

static int sp_page(void) {return cpu.sp >> 14;}
static void support(unsigned entry) {
    switch (entry) {
    case 0x00:                                        /* ALL_SEG: A = 0 user, B = 0 primary */
        if (sp_page() == 0 || sp_page() == 2) {violation = 0x201; return;}
        carry(1);
        if (seg_given < seg_limit)
            for (unsigned s = 4; s < nsegs; s++) if (!seg_used[s]) {
                seg_used[s] = 1; seg_given++; cpu.a = s; cpu.b = 0; carry(0); break;}
        break;
    case 0x03:                                        /* FRE_SEG */
        if (sp_page() == 0 || sp_page() == 2) {violation = 0x203; return;}
        carry(1);
        if (cpu.a >= 4 && cpu.a < nsegs && seg_used[cpu.a]) {seg_used[cpu.a] = 0; seg_given--; carry(0);}
        break;
    case 0x18: case 0x1e: case 0x24: case 0x2a: page_seg[(entry - 0x18) / 6] = cpu.a % nsegs; break;
    case 0x1b: case 0x21: case 0x27: case 0x2d: cpu.a = page_seg[(entry - 0x1b) / 6]; break;
    default: violation = 0x200 | entry; return;
    }
    ret();
}

/* tpa_top: (0006H); segments: the mapper's (4 to 256); free: how many ALL_SEG gives. */
int msx_init(unsigned top, unsigned segments, unsigned free_segments) {
    dos_bc = 0x0231; extbio_on = 1;
    memset(mapper, 0, sizeof(mapper));
    nsegs = segments < 4 ? 4 : segments > SEG_MAX ? SEG_MAX : segments;
    memset(seg_used, 0, sizeof(seg_used));
    for (int i = 0; i < 4; i++) {page_seg[i] = 3 - i; seg_used[i] = 1;}
    seg_limit = free_segments; seg_given = 0;
    z80_init(&cpu);
    cpu.read_byte = rd; cpu.write_byte = wr; cpu.port_in = pin; cpu.port_out = pout;
    tpa_top = top; bdos_at = top; wboot_at = top + 3;
    wr(0, 0, 0xc3); wr(0, 1, wboot_at & 255); wr(0, 2, wboot_at >> 8);
    wr(0, 5, 0xc3); wr(0, 6, bdos_at & 255); wr(0, 7, bdos_at >> 8);
    wr(0, 0xfb20, extbio_on);                         /* HOKVLD: the extended BIOS */
    wr(0, 0xffca, 0xc9);
    for (unsigned i = 0; i < 16; i++) wr(0, TABLE + 3 * i, 0xc9);
    cpu.sp = top - 2; wr(0, cpu.sp, 0); wr(0, cpu.sp + 1, 0);
    cpu.pc = 0x0100;
    violation = 0; ended = 0; exit_code = -1; abort_routine = 0; in_abort = 0;
    console_len = 0; console[0] = 0; type_n = type_i = 0;
    memset(counts, 0, sizeof(counts)); memset(cycles_at, 0, sizeof(cycles_at)); steps_total = 0;
    write_fail_n = write_fail_short = ensure_fail = close_fail = 0; write_calls = 0;
    abort_write_n = aborting = abort_close_n = written_closes = 0;
    memset(bdos_calls, 0, sizeof(bdos_calls));
    ppi_c = 0x50; aa_writes = 0; memset(key_rows, 0, sizeof(key_rows)); key_from = 0;
    watch_at = watch_if_at = 0x10000; watch_n = 0;
    for (int i = 0; i < 64; i++) {if (handles[i].f) fclose(handles[i].f); handles[i].f = 0;}
    snprintf(program, sizeof(program), "A:\\SLANG.COM");
    return 1;
}
void msx_root(const char *path) {snprintf(root, sizeof(root), "%s", path);}
void msx_program(const char *value) {snprintf(program, sizeof(program), "%s", value);}
void msx_load(unsigned address, const unsigned char *data, unsigned length) {
    for (unsigned i = 0; i < length; i++) wr(0, address + i, data[i]);
}
/* The command line as COMMAND2 gives it: 0080H the length, then " ARGS". */
void msx_cmdline(const char *args) {
    unsigned n = strlen(args);
    if (n > 126) n = 126;
    wr(0, 0x80, n + (n ? 1 : 0));
    if (n) wr(0, 0x81, ' ');
    for (unsigned i = 0; i < n; i++) wr(0, 0x82 + i, args[i]);
    wr(0, 0x81 + n + (n ? 1 : 0), 0);
}
void msx_type(const char *keys) {
    for (; *keys && type_n < sizeof(typeahead); keys++) typeahead[type_n++] = *keys;
}
/* After msx_init: what _DOSVER gives (B: the kernel's major version), and
 * whether the extended BIOS is there (HOKVLD bit 0). */
void msx_dos(unsigned bc, unsigned extbio) {dos_bc = bc; extbio_on = extbio ? 1 : 0; wr(0, 0xfb20, extbio_on);}
void msx_fail_write(unsigned nth, unsigned short_count) {write_fail_n = nth; write_fail_short = short_count;}
void msx_fail_ensure(unsigned on) {ensure_fail = on;}
void msx_fail_close(unsigned on) {close_fail = on;}
void msx_abort_write(unsigned nth) {abort_write_n = nth;}
void msx_abort_close(unsigned nth) {abort_close_n = nth;}   /* the n-th _CLOSE of a handle written: closed, then the abort */
unsigned msx_file_writes(void) {return write_calls;}

/* -> 0 steps used up, 1 ended (_TERM: msx_exit_code; the warm boot: -2),
 * 4 violation (msx_violation). */
int msx_run(unsigned long long steps) {
    for (unsigned long long n = 0; n < steps; n++, steps_total++) {
        if (violation) return 4;
        if (ended) return 1;
        unsigned pc = cpu.pc;
        counts[pc]++;
        if (pc == watch_at && watch_n < WATCH_MAX && (watch_if_at > 0xffff || rd(0, watch_if_at) == watch_if_value))
            watch_cycles[watch_n++] = cpu.cyc;
        if (pc == bdos_at) {bdos(); continue;}
        if (pc == wboot_at) {ended = 1; if (exit_code < 0) exit_code = -2; close_all(); return 1;}
        if (pc == TERM_TRAP) {ended = 1; close_all(); return 1;}
        if (pc == 0xffca) {
            if (sp_page() != 3) {violation = 0x300; return 4;}
            if (cpu.d == 4 && cpu.e == 2) {
                cpu.a = nsegs; cpu.b = 0; cpu.c = seg_limit - seg_given; set_hl(TABLE);
            }
            ret(); continue;
        }
        if (pc >= TABLE && pc < TABLE + 48 && !((pc - TABLE) % 3)) {support(pc - TABLE); continue;}
        if (pc == CALSLT) {violation = 0x400; return 4;}   /* the BIOS: not in this model */
        unsigned long before = cpu.cyc;
        z80_step(&cpu);
        cycles_at[pc] += cpu.cyc - before;
    }
    return 0;
}
int msx_violation(void) {return violation;}
int msx_exit_code(void) {return exit_code;}
const char *msx_console(void) {return console;}
unsigned long long msx_cycles(void) {return cpu.cyc;}
unsigned long long msx_count_at(unsigned address) {return counts[address & 0xffff];}
unsigned msx_pc(void) {return cpu.pc;}
unsigned msx_sp(void) {return cpu.sp;}
unsigned msx_page_seg(unsigned page) {return page_seg[page & 3];}
unsigned msx_segs_given(void) {return seg_given;}
unsigned msx_bdos_calls(unsigned fn) {return bdos_calls[fn & 255];}
unsigned msx_left_open(void) {return left_open;}  /* (closed by the end, as DOS 2 does) */
unsigned msx_open_handles(void) {unsigned n = 0; for (int i = 0; i < 64; i++) if (handles[i].f) n++; return n;}
/* Every address's count of steps (for a profile): into out (65536 longs). */
void msx_counts(unsigned long long *out) {memcpy(out, counts, sizeof(counts));}
void msx_cycles_at(unsigned long long *out) {memcpy(out, cycles_at, sizeof(cycles_at));}
unsigned msx_peek(unsigned address) {return rd(0, address);}
/* The keys of `bits` in `row` pressed (0: none in that row): each call sets
 * that row's mask, replacing its last one, and sets the one clock count from
 * which every row's keys are seen pressed (before it, none are). */
void msx_key_from(unsigned long long from, unsigned row, unsigned bits) {
    key_from = from; key_rows[row & 15] = bits;
}
unsigned msx_aa(void) {return ppi_c;}
unsigned msx_aa_writes(void) {return aa_writes;}
/* The clock counts at which the PC reached address (after msx_init); with
 * msx_watch_if, only while the byte at if_address is value (an overlay's
 * code: which one is at OVL_BASE). */
void msx_watch(unsigned address) {watch_at = address & 0xffff; watch_n = 0; watch_if_at = 0x10000;}
void msx_watch_if(unsigned if_address, unsigned value) {watch_if_at = if_address & 0xffff; watch_if_value = value & 0xff;}
unsigned msx_watch_n(void) {return watch_n;}
void msx_watch_cycles(unsigned long long *out) {memcpy(out, watch_cycles, watch_n * sizeof(watch_cycles[0]));}
unsigned msx_seg_peek(unsigned seg, unsigned offset) {return mapper[(seg % SEG_MAX) * 16384u + (offset & 0x3fff)];}
