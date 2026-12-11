// DSP-Lab driver (outside the product repository; the product is read only): renders scenarios through the
// production Player. A scenario file gives instruments (raw 16-bit mono files) and renders, each a list of events:
//   inst <k> <file.s16> <rate> [start=<n>] [end=<n>] [loop=<start>:<length>] [ping=1]   (round 13: START/END, loop, ping-pong)
//        [slices=<a>,<b>,...] [keys=1] [thru=1] [right=<file.s16>]   (round 14: slice points, SLICE TO KEYS, PLAY THRU, a stereo right channel)
//   render <name> <model> <eight> <grit> <env> <tempo> <speed> <tracks> <seconds> <event>...
//     model: A500 A1200 A4000 CLEAN S950 S1000;  eight / grit: -1 default, 0 off, 1 on;  env: 0/1 (volume envelope of
//     every instrument: attack 0.001 s is NOT set - the product's defaults are used: 5 ms attack, 0.2 s release)
//     events:  p:<line>:<track>:<instr>:<vol>   pattern note C-3 (vol 0..64 by command C; -1 none)
//              P:<line>:<track>:<instr>:<pan>   pattern note; the instrument's own pan is used (0..255, Amiga layout off)
//              p:...:<vol>:<note>               the same with a note number (37 = C-3, as recorded)
//              q:<line>:<track>:<instr>:<cmd>:<param hex>:<note>  pattern note with one command (cmd: 0-9, A-Z; round 13)
//              x:<line>:<track>                 note off
//              j:<sample>:<note>:<instr>[:<velocity 1..127>]  key down      o:<sample>:<note>   key up
//              a:<sample>                       all keys off  s:<sample>          stop
// Key and stop events are applied at their exact sample (the render is chunked there). Output: 32-bit float stereo WAV, and an index line.
// Round 13: TT_ZOH=0 turns STEPPED off (linear interpolation) for the Paula models.
// Round 14: TT_TIMING=<file> appends each render chunk's length (samples, int32) and wall time (ns, int64), for per-block cost.
// Round 14: TT_GUARD="<ms>,<region ends 0/1>,<short rule 0/1>" sets the end-of-sample guard study (end_guard_candidate.diff).
// Round 15 (any product version; each hook is used only where the product has it):
//   TT_GUARD6="<ms>,<heritage 0/1>"           checkpoint 6's Player::setEndGuardStudy (ms, heritageToo)
//   TT_GUARDOPT="<region ends 0/1>,<short 0/1>" round 15 candidate's setEndGuardStudyOptions (short 0: quarter cap, 1: none under 4 G)
//   TT_TAILOPT="<skipUnsounded 0/1>,<stopAtOnset 0/1>"  checkpoint 6's setTailStudyOptions
//   TT_STOPREL="<ms>,<heritage 0/1>"           round 15 candidate's setStopReleaseStudy (STOP and restart release)
//   events: y:<sample> play the song (playSong) at that sample;  n:<sample>:<k> replace the project at that sample, as the
//           app loads one (stop, all keys off, swap in a song whose every instrument plays instrument k's data, setSong)
// Round 16 (PB-008 song replacement, TASK.md s4): n:<sample>:<k>:<mode>, mode 0 as above (the default); 1 an empty project
//   (a fresh Song, same tempo and pattern length, no data); 2 the instruments used are missing (only the last slot has k's
//   data); 3 every instrument with data has only k's first 64 frames (shorter than a tail's position); 4 slots 1-16 all
//   have k's data (more instruments).  i:<sample>:<slot 0-based>:<k> replaces one instrument's data in place (no stop).
//   a "<name>.stats" file: stolen cut shortened guards stops quickPeak tailPeak (-1 where the product lacks the counter)
// Round 16 (TASK.md s5, live against offline and audio-thread checks):
//   TT_BLOCKRND=<seed>  each render chunk is 1..TT_BLOCK samples long, from a fixed pseudo-random sequence (a host whose
//                       buffer size varies), still ending exactly at each key / stop event
//   TT_ALLOC=1          (Linux, glibc) counts heap allocations and frees, mutex locks and write() calls made INSIDE
//                       Player::render, and writes "<name>.alloc": allocs frees locks writes renderCalls. Calls outside
//                       render (setup, events, setSong) are not counted. Spin locks and other syscalls are not seen.
//   TT_STATS=1          the "<name>.stats" file with a stereo WAV too (it was written only with TT_RAW)
//   i:<sample>:<slot>:<k>:<mode>  (C14) mode 0 as before; 1 empty data; 2 only k's first 64 frames; 3 k's data in stereo.
//   TT_DROPOF=1         after an i event, Player::dropTailsOf (slot) (c14_droptailsof_candidate.diff) where the product has it
// Round 16 CP3 (R3-TB3, STOP with effects): TT_SENDS="<track>:<send A>:<send B>[,...]" sets track strips' post-fader
//   sends (0..1) to the product's ready-made returns (A = reverb, B = delay, MixerSettings::initReturns) before the song
//   is handed to the player; tracks are 0-based. Nothing else in the mixer is changed.
#include "engine/Player.h"
#include "engine/BuiltinSynths.h"
#include "engine/Song.h"
#include <cstdio>
#include <cstdint>
#include <algorithm>
#include <cstring>
#include <cstdlib>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#include <chrono>
#include <atomic>
#if defined(__GLIBC__) && ! defined(__SANITIZE_ADDRESS__)   // (not with AddressSanitizer: it owns malloc)
#include <dlfcn.h>
#include <pthread.h>
#include <unistd.h>
#include <cerrno>
// (round 16, TT_ALLOC) interposed in the executable: they count only while gIn is set (inside Player::render), then forward to glibc
static std::atomic<bool> gIn { false };
static std::atomic<long> gAllocs { 0 }, gFrees { 0 }, gLocks { 0 }, gWrites { 0 };
extern "C"
{
    void* __libc_malloc (size_t); void* __libc_calloc (size_t, size_t); void* __libc_realloc (void*, size_t);
    void  __libc_free (void*);    void* __libc_memalign (size_t, size_t); ssize_t __write (int, const void*, size_t);
    static inline void countIf (std::atomic<long>& c) { if (gIn.load (std::memory_order_relaxed)) c.fetch_add (1, std::memory_order_relaxed); }
    void* malloc (size_t n) { countIf (gAllocs); return __libc_malloc (n); }
    void* calloc (size_t a, size_t b) { countIf (gAllocs); return __libc_calloc (a, b); }
    void* realloc (void* p, size_t n) { countIf (gAllocs); return __libc_realloc (p, n); }
    void  free (void* p) { if (p != nullptr) countIf (gFrees); __libc_free (p); }
    void* aligned_alloc (size_t al, size_t n) { countIf (gAllocs); return __libc_memalign (al, n); }
    void* memalign (size_t al, size_t n) { countIf (gAllocs); return __libc_memalign (al, n); }
    int posix_memalign (void** r, size_t al, size_t n) { countIf (gAllocs); *r = __libc_memalign (al, n); return *r != nullptr ? 0 : ENOMEM; }
    ssize_t write (int fd, const void* b, size_t n) { countIf (gWrites); return __write (fd, b, n); }
    int pthread_mutex_lock (pthread_mutex_t* m)
    {
        using F = int (*) (pthread_mutex_t*);
        static F real = (F) dlsym (RTLD_NEXT, "pthread_mutex_lock");
        countIf (gLocks); return real (m);
    }
}
#define ALLOC_HOOK 1
#endif
using namespace prv;
static void wav (const std::string& path, const std::vector<float>& l, const std::vector<float>& r, int sr)
{
    FILE* f = std::fopen (path.c_str(), "wb"); if (! f) return;
    uint32_t n = (uint32_t) l.size(), data = n * 8, u; uint16_t s;
    std::fwrite ("RIFF", 1, 4, f); u = 36 + data; std::fwrite (&u, 4, 1, f); std::fwrite ("WAVEfmt ", 1, 8, f);
    u = 16; std::fwrite (&u, 4, 1, f); s = 3; std::fwrite (&s, 2, 1, f); s = 2; std::fwrite (&s, 2, 1, f);
    u = (uint32_t) sr; std::fwrite (&u, 4, 1, f); u = (uint32_t) sr * 8; std::fwrite (&u, 4, 1, f); s = 8; std::fwrite (&s, 2, 1, f); s = 32; std::fwrite (&s, 2, 1, f);
    std::fwrite ("data", 1, 4, f); std::fwrite (&data, 4, 1, f);
    for (uint32_t i = 0; i < n; ++i) { std::fwrite (&l[i], 4, 1, f); std::fwrite (&r[i], 4, 1, f); }
    std::fclose (f);
}
struct Ev { char k; long a, b, c, d, e; };
template <class P> int tailsCutOf (const P& p) { if constexpr (requires { p.tailsCut; }) return p.tailsCut; else return -1; }   // (round 13: the candidate's count)
// TT_GUARD on any version: round 14's diff (ms, region ends, short rule), or checkpoint 6 + the round 15 candidate with every
// model allowed (round 14's diff had no heritage switch) and the same region / short options
template <class P> void setGuard14 (P& p, double ms, bool rg, int sh)
{
    if constexpr (requires { p.setEndGuardStudy (1.0, true, 1); }) p.setEndGuardStudy (ms, rg, sh);
    else if constexpr (requires { p.setEndGuardStudyOptions (true, 1); }) { p.setEndGuardStudy (ms, true); p.setEndGuardStudyOptions (rg, sh); }
    else std::fprintf (stderr, "TT_GUARD: this product has no guard study with region / short options\n");
}
template <class P> int guardsOf (const P& p) { if constexpr (requires { p.guardsApplied; }) return p.guardsApplied; else if constexpr (requires { p.endGuardsArmed; }) return p.endGuardsArmed; else return -1; }
template <class P> void setGuard6 (P& p, double ms, bool h) { if constexpr (requires { p.setEndGuardStudy (1.0, true); }) p.setEndGuardStudy (ms, h); }
template <class P> void setGuardOpt (P& p, bool rg, int sh) { if constexpr (requires { p.setEndGuardStudyOptions (true, 1); }) p.setEndGuardStudyOptions (rg, sh); }
template <class P> void setTailOpt (P& p, bool a, bool b) { if constexpr (requires { p.setTailStudyOptions (true, true); }) p.setTailStudyOptions (a, b); }
template <class P> bool setStopRel (P& p, double ms, bool h) { if constexpr (requires { p.setStopReleaseStudy (1.0, true); }) { p.setStopReleaseStudy (ms, h); return true; } else return false; }
template <class P> void dropOf (P& p, int k)
{
    if constexpr (requires { p.dropTailsOf (0); }) p.dropTailsOf (k);
    else { static bool said = false; if (! said) std::fprintf (stderr, "TT_DROPOF: this product has no dropTailsOf\n"); said = true; }
}
template <class P> void stats (const P& p, FILE* f)
{
    auto g = [&] (auto fn) -> int { if constexpr (requires { fn (p); }) return fn (p); else return -1; };
    int v[7] = { -1, -1, -1, -1, -1, -1, -1 };
    if constexpr (requires { p.tailsStolen; }) v[0] = p.tailsStolen;
    if constexpr (requires { p.tailsCut; }) v[1] = p.tailsCut;
    if constexpr (requires { p.tailsShortened; }) v[2] = p.tailsShortened;
    if constexpr (requires { p.endGuardsArmed; }) v[3] = p.endGuardsArmed;
    if constexpr (requires { p.stopReleases; }) v[4] = p.stopReleases;
    if constexpr (requires { p.tailStats(); }) { const auto t = p.tailStats(); v[5] = t.quickPeak; v[6] = t.tailPeak; }
    (void) g;
    std::fprintf (f, "%d %d %d %d %d %d %d\n", v[0], v[1], v[2], v[3], v[4], v[5], v[6]);
}
int main (int argc, char** argv)
{
#ifdef ALLOC_HOOK
    if (std::getenv ("TT_ALLOC_SELFTEST"))   // (round 16: the hook's known-defect control: one of each, made on purpose)
    {
        gIn = true;
        void* volatile x = std::malloc (16); std::free (x);
        pthread_mutex_t m = PTHREAD_MUTEX_INITIALIZER; pthread_mutex_lock (&m); pthread_mutex_unlock (&m);
        (void) ! ::write (2, "", 0);
        auto v = std::make_unique<std::vector<float>> (64);
        v.reset();
        gIn = false;
        std::printf ("%ld %ld %ld %ld\n", gAllocs.load(), gFrees.load(), gLocks.load(), gWrites.load());   // expected: 3 3 1 1
        return 0;
    }
#endif
    if (argc < 3) { std::fprintf (stderr, "usage: scenario_render <scenario file> <out dir> [sample rate]\n"); return 2; }
    const std::string dir = argv[2];
    const int sr = argc > 3 ? std::atoi (argv[3]) : 48000;
    std::ifstream in (argv[1]); std::string line;
    std::map<int, std::pair<std::vector<int16_t>, double>> insts;
    struct InstOpt { int start = 0, end = 0, loopStart = 0, loopLength = 0; bool ping = false, keys = false, thru = false; std::vector<int> slices; std::vector<int16_t> right; };
    std::map<int, InstOpt> instOpts;
    FILE* idx = std::fopen ((dir + "/index.tsv").c_str(), "w");
    const std::map<std::string, PaulaOptions::Model> models = { { "A500", PaulaOptions::Model::A500 }, { "A1200", PaulaOptions::Model::A1200 },
        { "A4000", PaulaOptions::Model::A4000 }, { "CLEAN", PaulaOptions::Model::Clean }, { "S950", PaulaOptions::Model::S950 }, { "S1000", PaulaOptions::Model::S1000 } };
    while (std::getline (in, line))
    {
        std::istringstream ss (line); std::string w; ss >> w;
        if (w == "inst")
        {
            int k; std::string path; double rate; ss >> k >> path >> rate;
            std::ifstream f (path, std::ios::binary); std::vector<char> raw ((std::istreambuf_iterator<char> (f)), std::istreambuf_iterator<char>());
            std::vector<int16_t> d (raw.size() / 2); std::memcpy (d.data(), raw.data(), d.size() * 2);
            insts[k] = { d, rate };
            InstOpt o; std::string kv;
            while (ss >> kv)
            {
                if (kv.rfind ("start=", 0) == 0) o.start = std::atoi (kv.c_str() + 6);
                else if (kv.rfind ("end=", 0) == 0) o.end = std::atoi (kv.c_str() + 4);
                else if (kv.rfind ("loop=", 0) == 0) std::sscanf (kv.c_str() + 5, "%d:%d", &o.loopStart, &o.loopLength);
                else if (kv == "ping=1") o.ping = true;
                else if (kv == "keys=1") o.keys = true;
                else if (kv == "thru=1") o.thru = true;
                else if (kv.rfind ("right=", 0) == 0) { std::ifstream fr (kv.substr (6), std::ios::binary); std::vector<char> rr ((std::istreambuf_iterator<char> (fr)), std::istreambuf_iterator<char>()); o.right.resize (rr.size() / 2); std::memcpy (o.right.data(), rr.data(), o.right.size() * 2); }
                else if (kv.rfind ("slices=", 0) == 0) { std::istringstream sl (kv.substr (7)); std::string t; while (std::getline (sl, t, ',')) o.slices.push_back (std::atoi (t.c_str())); }
            }
            instOpts[k] = o;
        }
        if (w != "render") continue;
        std::string name, model; int eight, grit, env, tempo, speed, tracks; double seconds;
        ss >> name >> model >> eight >> grit >> env >> tempo >> speed >> tracks >> seconds;
        std::vector<Ev> evs; std::string e;
        struct Q { long line, track, instr; char cmd; unsigned long param; long note; };
        std::vector<Q> qs;
        while (ss >> e)
        {
            if (e[0] == 'q') { Q q { 0, 0, 0, '0', 0, 37 }; std::sscanf (e.c_str() + 2, "%ld:%ld:%ld:%c:%lx:%ld", &q.line, &q.track, &q.instr, &q.cmd, &q.param, &q.note); qs.push_back (q); continue; }
            Ev v { e[0], 0, 0, 0, -1, 37 }; std::sscanf (e.c_str() + 2, "%ld:%ld:%ld:%ld:%ld", &v.a, &v.b, &v.c, &v.d, &v.e); evs.push_back (v);
        }
        Song s; s.tempo = tempo; s.speed = speed; s.sequence = { 0 }; s.numTracks = tracks; s.blocks[0].lines = std::getenv ("TT_LINES") ? std::atoi (std::getenv ("TT_LINES")) : 64;   // (the block loops after its lines)
        for (auto& [k, d] : insts)
        {
            auto& I = s.instruments[(size_t) (k - 1)]; I.data = d.first; I.volume = 64; I.rate = d.second; I.volEnv.on = env != 0;
            if (auto it = instOpts.find (k); it != instOpts.end())
            {
                I.playStart = it->second.start; I.playEnd = it->second.end;
                I.loopStart = it->second.loopStart; I.loopLength = it->second.loopLength; I.pingPong = it->second.ping;
                I.slices = it->second.slices; I.sliceKeys = it->second.keys; I.sliceThru = it->second.thru;
                if (it->second.right.size() == I.data.size()) I.dataR = it->second.right;
            }
        }
        bool plays = false;
        for (auto& v : evs) if (v.k == 'x') { Cell c {}; c.note = kNoteOff; s.blocks[0].at ((int) v.a, (int) v.b) = c; }
        for (auto& v : evs)
            if (v.k == 'p' || v.k == 'P')
            {
                Cell c {}; c.note = (uint8_t) v.e; c.instr = (uint8_t) v.c;
                if (v.k == 'p' && v.d >= 0) { c.cmd = 0x0C; c.param = (uint8_t) v.d; }
                s.blocks[0].at ((int) v.a, (int) v.b) = c; plays = true;
                if (v.k == 'P') { auto& I = s.instruments[(size_t) (v.c - 1)]; I.amigaPan = false; I.pan = (int) v.d; }
            }
        for (auto& q : qs)
        {
            Cell c {}; c.note = (uint8_t) q.note; c.instr = (uint8_t) q.instr;
            c.cmd = (uint8_t) (q.cmd >= 'A' ? cmdLetter (q.cmd) : q.cmd - '0'); c.param = (uint8_t) q.param;
            s.blocks[0].at ((int) q.line, (int) q.track) = c; plays = true;
        }
        auto held = std::make_unique<Player>(); Player& p = *held;
        p.options = PaulaOptions {}; p.options.model = models.at (model); p.options.stereoSep = std::getenv ("TT_SEP") ? (float) std::atof (std::getenv ("TT_SEP")) : 0.0f;   // (0: both sides the same)
        if (eight >= 0) p.options.eightBit = eight != 0;
        if (grit >= 0) p.options.crunch8ch = grit != 0;
        if (const char* z = std::getenv ("TT_ZOH")) p.options.zeroOrderHold = std::atoi (z) != 0;
        p.setSampleRate (sr);
#ifdef HAVE_TAILSTUDY
        // (the product's own test-only release tail, b3.1/checkpoint-3 onward: TT_TAIL="<ms>,<0 linear | 1 raised cosine>")
        if (const char* tt = std::getenv ("TT_TAIL")) { double ms = 0; int c = 0; std::sscanf (tt, "%lf,%d", &ms, &c); p.setTailStudy (ms, c != 0); }
#endif
        if (const char* tg = std::getenv ("TT_GUARD")) { double ms = 0; int rg = 0, sh = 1; std::sscanf (tg, "%lf,%d,%d", &ms, &rg, &sh); setGuard14 (p, ms, rg != 0, sh); }
        if (const char* g6 = std::getenv ("TT_GUARD6")) { double ms = 0; int h = 0; std::sscanf (g6, "%lf,%d", &ms, &h); setGuard6 (p, ms, h != 0); }
        if (const char* go = std::getenv ("TT_GUARDOPT")) { int rg = 0, sh = 0; std::sscanf (go, "%d,%d", &rg, &sh); setGuardOpt (p, rg != 0, sh); }
        if (const char* to = std::getenv ("TT_TAILOPT")) { int a = 0, b = 0; std::sscanf (to, "%d,%d", &a, &b); setTailOpt (p, a != 0, b != 0); }
        if (const char* sr2 = std::getenv ("TT_STOPREL")) { double ms = 0; int h = 0; std::sscanf (sr2, "%lf,%d", &ms, &h); if (! setStopRel (p, ms, h != 0)) std::fprintf (stderr, "TT_STOPREL: this product has no STOP study\n"); }
        std::unique_ptr<Song> nextSong;   // (event n: the song that replaces this one)
        p.synths().factory = [] (int, const Instrument& i2, double r) { return createBuiltinSynth (i2, r); };
        p.synths().syncNow (s, sr); p.synths().prepare (sr, MixerEngine::kMaxBlock);
        if (const char* se = std::getenv ("TT_SENDS"))
            for (const char* q = se; *q != 0;)
            {
                int t = -1, used = 0; float a = 0, b = 0;
                if (std::sscanf (q, "%d:%f:%f%n", &t, &a, &b, &used) < 3 || used <= 0) { std::fprintf (stderr, "TT_SENDS: bad entry\n"); return 2; }
                if (t >= 0 && t < kMixTracks) { s.mixer.ch[t].send[0] = a; s.mixer.ch[t].send[1] = b; }
                q += used; if (*q == ',') ++q;
            }
        p.setSong (&s); p.mixer().syncEffectsNow (s.mixer);
        const int n = (int) (seconds * sr); std::vector<float> L ((size_t) n), R ((size_t) n);
        if (plays) p.playSong();
        uint32_t rnd = std::getenv ("TT_BLOCKRND") ? (uint32_t) std::strtoul (std::getenv ("TT_BLOCKRND"), nullptr, 10) : 0;   // (round 16: varying chunks)
        const bool varying = std::getenv ("TT_BLOCKRND") != nullptr;
        long renderCalls = 0;
#ifdef ALLOC_HOOK
        gAllocs = 0; gFrees = 0; gLocks = 0; gWrites = 0;
#endif
        for (int pos = 0; pos < n;)
        {
            static const int maxBlock = std::getenv ("TT_BLOCK") ? std::atoi (std::getenv ("TT_BLOCK")) : 256;   // (largest block: live-like sizes)
            int len = maxBlock;
            if (varying) { rnd = rnd * 1664525u + 1013904223u; len = 1 + (int) ((rnd >> 8) % (uint32_t) maxBlock); }
            int next = std::min (n, pos + len);   // (chunks end exactly at the next key / stop event, so events are sample-exact)
            for (auto& v : evs)
            {
                if (v.k == 'p' || v.k == 'P') continue;
                if (v.a == pos)
                {
                    if (v.k == 'j') p.jamNoteOn ((int) v.b, (int) v.c - 1, v.d >= 0 ? (int) v.d : 127);
                    if (v.k == 'o') p.jamNoteOff ((int) v.b);
                    if (v.k == 'a') p.jamAllOff();
                    if (v.k == 's') p.stop();
                    if (v.k == 'y') p.playSong();
                    if (v.k == 'n')
                    {
                        // as PaulaProcessor::loadSong does under its lock: stop, all keys off, swap, setSong
                        nextSong = std::make_unique<Song> (s);
                        const auto& kd = insts.at ((int) v.b).first;
                        auto fill = [&] (Instrument& I, size_t frames)
                        { I.data.assign (kd.begin(), kd.begin() + (long) std::min (frames, kd.size())); I.dataR.clear(); I.slices.clear(); I.playStart = I.playEnd = 0; I.loopStart = I.loopLength = 0; };
                        if (v.c == 1) { nextSong = std::make_unique<Song>(); nextSong->tempo = s.tempo; nextSong->speed = s.speed; nextSong->sequence = s.sequence; nextSong->numTracks = s.numTracks; nextSong->blocks[0].lines = s.blocks[0].lines; }
                        for (size_t i = 0; i < nextSong->instruments.size(); ++i)
                        {
                            auto& I = nextSong->instruments[i]; const bool had = ! I.data.empty();
                            if (v.c == 0 && had) fill (I, kd.size());
                            if (v.c == 2) { I.data.clear(); I.dataR.clear(); if (i + 1 == nextSong->instruments.size()) fill (I, kd.size()); }
                            if (v.c == 3 && had) fill (I, 64);
                            if (v.c == 4 && i < 16) fill (I, kd.size());
                        }
                        p.stop(); p.jamAllOff(); std::swap (s, *nextSong); p.setSong (&s);
                    }
                    if (v.k == 'i')
                    {
                        // (round 16) an instrument's data replaced in place under the lock, as an undo of an instrument step,
                        // SynthPage, Akai receive or STRETCH do: no stop, no setSong
                        auto& I = s.instruments[(size_t) v.b];
                        I.data = insts.at ((int) v.c).first; I.dataR.clear(); I.slices.clear(); I.playStart = I.playEnd = 0; I.loopStart = I.loopLength = 0;
                        // (round 16, C14) i:<sample>:<slot>:<k>:<mode>: 1 empty data, 2 only k's first 64 frames, 3 k's data in stereo
                        if (v.d == 1) I.data.clear();
                        if (v.d == 2) I.data.resize (std::min<size_t> (64, I.data.size()));
                        if (v.d == 3) I.dataR = I.data;
                        if (std::getenv ("TT_DROPOF")) dropOf (p, (int) v.b);   // (the C14 candidate, where the product has it)
                    }
                }
                else if (v.a > pos && v.a < next) next = (int) v.a;
            }
            static FILE* tf = std::getenv ("TT_TIMING") ? std::fopen (std::getenv ("TT_TIMING"), "ab") : nullptr;
            const auto t0 = std::chrono::steady_clock::now();
#ifdef ALLOC_HOOK
            gIn.store (true, std::memory_order_relaxed);
#endif
            p.render (L.data() + pos, R.data() + pos, next - pos);
#ifdef ALLOC_HOOK
            gIn.store (false, std::memory_order_relaxed);
#endif
            ++renderCalls;
            if (tf != nullptr)
            {
                const int32_t ns_n = next - pos; const int64_t ns = std::chrono::duration_cast<std::chrono::nanoseconds> (std::chrono::steady_clock::now() - t0).count();
                std::fwrite (&ns_n, 4, 1, tf); std::fwrite (&ns, 8, 1, tf);
            }
            pos = next;
        }
#ifdef ALLOC_HOOK
        if (std::getenv ("TT_ALLOC"))
            if (FILE* af = std::fopen ((dir + "/" + name + ".alloc").c_str(), "w"))
            { std::fprintf (af, "%ld %ld %ld %ld %ld\n", gAllocs.load(), gFrees.load(), gLocks.load(), gWrites.load(), renderCalls); std::fclose (af); }
#else
        (void) renderCalls;
#endif
        if (std::getenv ("TT_RAW"))   // (many short renders: one raw float file of the left channel, no WAV header)
        {
            FILE* f = std::fopen ((dir + "/" + name + ".f32").c_str(), "wb"); std::fwrite (L.data(), 4, L.size(), f); std::fclose (f);
            std::fprintf (idx, "%s\t%d\n", name.c_str(), sr);
#ifdef HAVE_TAILSTUDY
            if (FILE* tf = std::fopen ((dir + "/" + name + ".tails").c_str(), "w")) { std::fprintf (tf, "%d\n", p.tailsStolen); std::fclose (tf); }
            if (FILE* gf = std::fopen ((dir + "/" + name + ".guards").c_str(), "w")) { std::fprintf (gf, "%d\n", guardsOf (p)); std::fclose (gf); }
            if (tailsCutOf (p) >= 0)
                if (FILE* tf = std::fopen ((dir + "/" + name + ".tailscut").c_str(), "w")) { std::fprintf (tf, "%d\n", tailsCutOf (p)); std::fclose (tf); }
            if (FILE* sf = std::fopen ((dir + "/" + name + ".stats").c_str(), "w")) { stats (p, sf); std::fclose (sf); }
#endif
            continue;
        }
        wav (dir + "/" + name + ".wav", L, R, sr);
#ifdef HAVE_TAILSTUDY
        if (std::getenv ("TT_STATS"))   // (round 16: the counters with a stereo WAV too)
            if (FILE* sf = std::fopen ((dir + "/" + name + ".stats").c_str(), "w")) { stats (p, sf); std::fclose (sf); }
#endif
        std::fprintf (idx, "%s\t%d\t%s\n", name.c_str(), sr, line.c_str());
    }
    std::fclose (idx);
    return 0;
}
