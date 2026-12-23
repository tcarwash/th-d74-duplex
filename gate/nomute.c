/* keep.c: as fix.c, but K holds back the WHOLE band A suspend (C00C54D8, audio reset, state 7). */
/* Band A lock-pin logger for one TX pulse (TH-D74 ARM V1.11 + OpenD74 9f7a35fd). Diagnostic only.
 *
 * Default OFF: every hook then only calls the stock function it replaced. Never keys the radio and never touches
 * the PLL commands, PA switch or APC of the transmitting band.
 *
 * ZV              status:  "ZV s,n,timer,gpio01,txsub"  (s 0 off, 1 log, 2 log+keep, 3 done; numbers hex)
 * ZV L            arm: log the next TX, stock behaviour
 * ZV K            arm: log the next TX and leave Band A alone (skips the stock Band A shutdown, see below)
 * ZV D            arm: as K, and tell the DSP gate to keep band A audio (bench: any TX audio source)
 * ZV B            arm: as D, but the DSP gate acts only with the Bluetooth route selected
 * ZV 0            disarm and clear
 * ZV Rnn          log entries nn..nn+3 (hex): "ZV R,nn,t,w,t,w,t,w,t,w"
 * ZV Paaaaaaaa    read 32 bytes of DSP L2 (0x118xxxxx), 32-byte aligned: "ZV P,aaaaaaaa,8 words"
 *
 * L and K need RX state and both bands at EL (PC 3), else "?". One TX only: the end-of-TX hook sets s = 3. The arm
 * also lapses after 2^30 Timer3 ticks.
 *
 * Entry: t = Timer3 count; w = tag<<24 | TXSUB<<16 | GPIO IN_DATA01 bits 15..0
 *   bit 15 LDA (Band A PLL lock), bit 13 LDB (Band B PLL lock), bit 7 PTT (0 = pressed)
 *   tag bit 0: 0 before / 1 after the call; tag bit 7: the stock call was skipped
 * K skips, for band index 0 only: C00C54D8 at C00C3D92 (sends J=0 and F to the RF board: Band A off), C009216C at
 * C00C3D98 and C00C33F6 (Band A audio reset), C00C599E at C00C5686 (DAC channels 0 and 5 to zero). */
#include <stdint.h>
#define R8(a)  (*(volatile const uint8_t *)(uintptr_t)(a))
#define R32(a) (*(volatile const uint32_t *)(uintptr_t)(a))
#define stock_port ((unsigned (*)(void))0xc0063515u)
#define stock_raw  ((void (*)(unsigned, const void *, unsigned))0xc002bf1fu)
#define stock_bad  ((void (*)(void))0xc002bf69u)
#define TIMER 0x01f0d010u
#define GPIO01 0x01e26020u
#define TXSUB 0xc235d955u
#define RXTX  0xc235d580u               /* 1 RX, 2 TX */
#define NLOG 40u
#define LIFE 0x40000000u

enum { T_DOWN = 0x02, T_AF1 = 0x04, T_AF2 = 0x06, T_PREP = 0x08, T_STEP = 0x0a, T_DAC = 0x0c, T_END = 0x0e };

__attribute__((section(".state"), used)) struct {
    volatile uint32_t mode, n, t0, dropped;
    volatile uint32_t e[NLOG][2];
} g = { 0, 0, 0, 0, { { 0, 0 } } };

#define DSP_FLAG (*(volatile uint32_t *)0xc01a2bf0u)   /* read by the DSP gate; "DPL2"/"DPL1" */
static int el(uint32_t pp)              /* per-band power pointer used by the stock PC getter */
{
    uint32_t p = R32(pp);
    return (p >> 16) == 0xc235u && R8(p) == 3u;
}
static int el_both(void) { return el(0xc235dbdcu) && el(0xc235dbe0u); }

static uint32_t live(void)
{
    uint32_t m = g.mode;
    if (m < 1u || m > 4u) return 0;
    if (R32(TIMER) - g.t0 > LIFE) { g.mode = 0; DSP_FLAG = 0; return 0; }
    return m;
}
static void put(uint32_t tag)
{
    uint32_t n = g.n, w;
    if (n >= NLOG) { g.dropped++; return; }
    w = R32(GPIO01) & 0xffffu;
    g.e[n][0] = R32(TIMER);
    g.e[n][1] = tag << 24 | (uint32_t)R8(TXSUB) << 16 | w;
    g.n = n + 1u;
}
typedef uint32_t (*fn2)(uint32_t, uint32_t);
static uint32_t wrap(uint32_t tag, uint32_t orig, uint32_t a, uint32_t b, int may_skip)
{
    uint32_t m = live(), r = a;
    int skip = may_skip && m >= 2u && a == 0u && el_both();
    if (m) put(tag | (skip ? 0x80u : 0u));
    if (!skip) r = ((fn2)(uintptr_t)orig)(a, b);
    if (m) put(tag | 1u | (skip ? 0x80u : 0u));
    return r;
}
/* Set before TX start, so the DSP sees it before it would stop band A. Cleared on any other shutdown. */
uint32_t h_down(uint32_t a, uint32_t b)
{
    uint32_t m = live(), r;
    int keep = m >= 2u && a == 0u && el_both();
    DSP_FLAG = (m >= 3u && keep) ? (m == 3u ? 0x44504c32u : 0x44504c31u) : 0u;
    if (m) put(T_DOWN | (keep ? 0x80u : 0u));
    r = keep ? a : ((fn2)0xc00c54d9u)(a, b);
    if (m) put(T_DOWN | 1u | (keep ? 0x80u : 0u));
    return r;
}
/* C00C3DA0: the suspend handler marks the band suspended (state 7). Hold that back too. */
uint32_t h_state(uint32_t a, uint32_t b)
{
    if (live() >= 2u && a == 0u && b == 7u && el_both()) return a;
    return ((fn2)0xc00c2a1bu)(a, b);
}
/* C00C55E4: TX prepare mutes band B (index 1); C00AB664 mutes ALL audio if any band is muted. */
uint32_t h_mute(uint32_t a, uint32_t b)
{
    if (live() >= 2u && a == 1u && b == 1u && el_both()) return a;
    return ((fn2)0xc0063399u)(a, b);
}
uint32_t h_af1(uint32_t a, uint32_t b)  { return wrap(T_AF1,  0xc009216du, a, b, 1); }
uint32_t h_af2(uint32_t a, uint32_t b)  { return wrap(T_AF2,  0xc009216du, a, b, 1); }
uint32_t h_prep(uint32_t a, uint32_t b) { return wrap(T_PREP, 0xc00c55dfu, a, b, 0); }
uint32_t h_step(uint32_t a, uint32_t b) { return wrap(T_STEP, 0xc00c56c9u, a, b, 0); }
uint32_t h_dac(uint32_t a, uint32_t b)  { return wrap(T_DAC,  0xc00c599fu, a, b, 1); }
uint32_t h_end(uint32_t a, uint32_t b)
{
    uint32_t r = wrap(T_END, 0xc00c5837u, a, b, 0);
    if (g.mode >= 1u && g.mode <= 4u) g.mode = 9u;
    DSP_FLAG = 0;
    return r;
}

static char *hexn(char *p, uint32_t v, unsigned n)
{
    while (n--) { unsigned d = v >> (4u * n) & 15u; *p++ = (char)(d < 10u ? '0' + d : 'A' + d - 10u); }
    return p;
}
static int unhex(const char *s, unsigned n, uint32_t *v)
{
    uint32_t x = 0;
    while (n--) {
        unsigned c = (unsigned char)*s++;
        if (c - '0' < 10u) c -= '0'; else if (c - 'A' < 6u) c -= 'A' - 10u; else return 0;
        x = x << 4 | c;
    }
    *v = x;
    return 1;
}
void zv_cat(char *line, uint16_t len, uint8_t *status)
{
    char out[96], *p = out;
    uint32_t v, i;
    if (!status) return;
    *status = 2;
    if (stock_port() != 0 || !line || len < 3u || line[0] != 'Z' || line[1] != 'V' || line[len - 1u] != '\r') goto bad;
    *p++ = 'Z'; *p++ = 'V'; *p++ = ' ';
    if (len > 3u && line[2] != ' ') goto bad;
    if (len == 5u) {
        uint32_t m;
        if (line[3] == '0') m = 0; else if (line[3] == 'L') m = 1; else if (line[3] == 'K') m = 2; else if (line[3] == 'D') m = 3;
        else if (line[3] == 'B') m = 4; else goto bad;
        if (m && (R8(RXTX) != 1u || !el_both())) goto bad;
        DSP_FLAG = 0; g.mode = 0; g.n = 0; g.dropped = 0; g.t0 = R32(TIMER); g.mode = m;
    } else if (len == 7u && line[3] == 'R' && unhex(line + 4, 2, &v) && v < NLOG) {
        *p++ = 'R'; *p++ = ','; p = hexn(p, v, 2);
        for (i = v; i < v + 4u && i < NLOG; i++) {
            *p++ = ','; p = hexn(p, g.e[i][0], 8); *p++ = ','; p = hexn(p, i < g.n ? g.e[i][1] : 0u, 8);
        }
        goto send;
    } else if (len == 13u && line[3] == 'P' && unhex(line + 4, 8, &v) && !(v & 31u) && v >= 0x11800000u && v < 0x11840000u) {
        *p++ = 'P'; *p++ = ','; p = hexn(p, v, 8);
        for (i = 0; i < 32u; i += 4u) { *p++ = ','; p = hexn(p, R32(v + i), 8); }
        goto send;
    } else if (len != 3u) goto bad;
    (void)live();
    p = hexn(p, g.mode, 1); *p++ = ','; p = hexn(p, g.n, 2); *p++ = ','; p = hexn(p, R32(TIMER), 8); *p++ = ',';
    p = hexn(p, R32(GPIO01), 8); *p++ = ','; p = hexn(p, R8(TXSUB), 2);
send:
    *p++ = '\r';
    stock_raw(0x110u, out, (unsigned)(p - out));
    return;
bad:
    stock_bad();
}
