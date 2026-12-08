// DSP-Lab driver (outside the product repository): rolls of each drum at several intervals, and real-time checks
// (heap allocations during render, block-size invariance, render time). With HAVE_REHIT the product's test hook
// DrumSynth::setRehitStudy selects how a repeated hit is handled (hard / tail / ramp), so one build gives all three.
#include "engine/BuiltinSynths.h"
#include "engine/DrumSynth.h"
#include "engine/Song.h"
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
#include <vector>
using namespace prv;
static std::atomic<long> g_allocs { 0 };
static std::atomic<bool> g_count { false };
void* operator new (std::size_t n) { if (g_count.load (std::memory_order_relaxed)) g_allocs.fetch_add (1, std::memory_order_relaxed); void* p = std::malloc (n ? n : 1); if (! p) throw std::bad_alloc(); return p; }
void operator delete (void* p) noexcept { std::free (p); }
void operator delete (void* p, std::size_t) noexcept { std::free (p); }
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
struct Hit { int at; int note; int vel; };
struct Result { std::vector<float> L, R; long allocs = 0; double seconds = 0; int latency = 0; };
// mode: 0 the build's own behaviour, 1 hard, 2 tail 3 ms, 3 ramp 1 ms (1..3 need HAVE_REHIT), 4 per-drum fades (HAVE_TAILFIT)
static Result run (bool is909, int sr, const std::vector<Hit>& hits, double secs, int mode, int decaySlot, float decay, int block, bool vary = false)
{
    Instrument in; makeBuiltin (in, is909 ? kDrum909Key : kDrum808Key);
    auto vals = builtinDefaults (is909 ? kDrum909Key : kDrum808Key);
    if (decaySlot >= 0) vals[(size_t) drumParam (is909, decaySlot, drums::Decay)] = decay;
    else if (decaySlot == -2) for (int s = 0; s < drumSlots (is909); ++s) vals[(size_t) drumParam (is909, s, drums::Decay)] = decay;
    // (sensitivity runs) TT_TUNE (semitones) and TT_TONE (0..100) set every drum's TUNE and TONE
    if (const char* e = std::getenv ("TT_TUNE")) for (int q = 0; q < drumSlots (is909); ++q) vals[(size_t) drumParam (is909, q, drums::Tune)] = (float) std::atof (e);
    if (const char* e = std::getenv ("TT_TONE")) for (int q = 0; q < drumSlots (is909); ++q) vals[(size_t) drumParam (is909, q, drums::Tone)] = (float) std::atof (e);
    writeBuiltinState (in, vals);
    auto s = createBuiltinSynth (in, sr); s->prepare (sr, 4096); s->update (in);
#ifdef HAVE_REHIT
    if (mode > 0) if (auto* d = dynamic_cast<DrumSynth*> (s.get()))
    {
        auto how = mode == 1 ? DrumSynth::Rehit::Hard : mode == 3 ? DrumSynth::Rehit::Ramp : DrumSynth::Rehit::Tail;   // (2 and 5..7: tail)
#ifdef HAVE_TAILFIT
        if (mode == 4) how = DrumSynth::Rehit::TailFit;
#endif
        d->setRehitStudy (how, mode == 3 ? 1.0 : mode == 5 ? 1.5 : mode == 6 ? 1.0 : mode == 7 ? 2.0 : 3.0);   // (5..7: one fade for every drum, 1.5 / 1 / 2 ms)
    }
#else
    (void) mode;
#endif
    const int n = (int) (secs * sr);
    Result res; res.L.assign ((size_t) n, 0.0f); res.R.assign ((size_t) n, 0.0f); res.latency = s->latency();
    static const int odd[] = { 1, 7, 64, 480, 33, 512, 3, 129 };
    int k = 0;
    g_allocs = 0; g_count = true;
    const auto t0 = std::chrono::steady_clock::now();
    for (int pos = 0; pos < n; )
    {
        const int m = std::min (vary ? odd[k++ % 8] : block, n - pos);
        for (auto& h : hits) if (h.at >= pos && h.at < pos + m) s->noteOn (h.note, h.vel, h.at - pos);
        s->render (res.L.data() + pos, res.R.data() + pos, m);
        pos += m;
    }
    res.seconds = std::chrono::duration<double> (std::chrono::steady_clock::now() - t0).count();
    g_count = false; res.allocs = g_allocs.load();
    return res;
}
int main (int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    const int sr = 48000;
#if defined(HAVE_TAILFIT)
    const bool uniform = std::getenv ("TT_QUICK") != nullptr;   // (sensitivity runs also try one shorter fade for every drum)
    const std::vector<int> modes = uniform ? std::vector<int> { 1, 2, 4, 5, 6, 7 } : std::vector<int> { 0, 1, 2, 3, 4 };
    const char* mname[] = { "build", "hard", "tail3", "ramp1", "tailfit", "tail15", "tail1", "tail2" };
#elif defined(HAVE_REHIT)
    const int modes[] = { 0, 1, 2, 3 }; const char* mname[] = { "build", "hard", "tail3", "ramp1" };
#else
    const int modes[] = { 0 }; const char* mname[] = { "build" };
#endif
    const double gaps_ms[] = { 88.235, 44.118, 22.0, 11.0, 5.5, 2.0, 1.0 };
    const bool quick = std::getenv ("TT_QUICK") != nullptr;   // (sensitivity runs: ringing drums, two intervals, flat velocity, no real-time part)
    FILE* idx = std::fopen ((dir + "/rolls_index.tsv").c_str(), "w");
    FILE* rt = std::fopen ((dir + "/realtime.tsv").c_str(), "w");
    std::fprintf (rt, "case\tmode\tallocations\trender_seconds\taudio_seconds\tblock_variants_identical\n");
    for (int m = 0; m < 2; ++m)
    {
        const bool is909 = m == 1; const std::string mk = is909 ? "909" : "808";
        for (int mode : modes)
        {
            for (int slot = 0; slot < drumSlots (is909); ++slot)
            {
                const drums::Kind kd = drumKind (is909, slot);
                const bool rings = kd == drums::Kick || kd == drums::LowTom || kd == drums::MidTom || kd == drums::HiTom || kd == drums::Rim;
                std::string d; for (char c : std::string (drumName (is909, slot))) d += c == ' ' ? '_' : c;
                // the single hit (reference for every measure)
                { auto r = run (is909, sr, { { sr / 10, 60 + slot, 127 } }, 2.5, mode, -1, -1, 256);
                  const std::string nm = mk + "_" + d + "_" + mname[mode] + "_single"; wav (dir + "/" + nm + ".wav", r.L, r.R, sr);
                  std::fprintf (idx, "%s\t%d\t%d\t%d:127,\n", nm.c_str(), sr, r.latency, sr / 10); }
                if ((! rings && mode > 1) || (quick && ! rings)) continue;            // (the correction does not touch the other drums: build and hard only)
                for (double g : gaps_ms)
                    for (int pat = 0; pat < 4; ++pat)         // 0 all 127; 1 accents 127/50; 2 crescendo 20..127; 3 ghosts 127/12
                        for (int longDecay = 0; longDecay < 2; ++longDecay)
                        {
                            if (! rings && (pat > 0 || g < 5.0)) continue;
                            if (quick && (pat > 0 || g < 5.0)) continue;
                            std::vector<Hit> hits; std::string hs;
                            for (int i = 0; i < 16; ++i)
                            {
                                const int at = sr / 10 + (int) (i * g * 0.001 * sr);
                                const int vel = pat == 0 ? 127 : pat == 1 ? (i % 2 ? 50 : 127) : pat == 2 ? 20 + (107 * i) / 15 : (i % 2 ? 12 : 127);
                                hits.push_back ({ at, 60 + slot, vel }); hs += std::to_string (at) + ":" + std::to_string (vel) + ",";
                            }
                            auto r = run (is909, sr, hits, 16 * g * 0.001 + 2.2, mode, longDecay ? slot : -1, 100.0f, 256);
                            char nm[160]; std::snprintf (nm, sizeof nm, "%s_%s_%s_roll%.0fus_%s_%s", mk.c_str(), d.c_str(), mname[mode], g * 1000.0,
                                                         pat == 0 ? "flat" : pat == 1 ? "accent" : pat == 2 ? "cresc" : "ghost", longDecay ? "long" : "default");
                            wav (dir + "/" + nm + ".wav", r.L, r.R, sr);
                            std::fprintf (idx, "%s\t%d\t%d\t%s\n", nm, sr, r.latency, hs.c_str());
                        }
            }
            if (! quick)
            {   // a two-bar pattern at 170 BPM for listening: kick with doubles, snare, hats, and a tom fill that speeds up
                const double s16 = 60.0 / 170.0 / 4.0; std::vector<Hit> hits;
                auto at = [&] (double sixteenths) { return sr / 10 + (int) (sixteenths * s16 * sr); };
                for (int bar = 0; bar < 2; ++bar)
                {
                    const double b = bar * 16.0;
                    for (double k : { 0.0, 0.5, 6.0, 10.0, 10.5, 11.0 }) hits.push_back ({ at (b + k), 60, k == 0.5 || k == 10.5 ? 90 : 127 });   // kick, with 32nd doubles
                    for (double sn : { 4.0, 12.0 }) hits.push_back ({ at (b + sn), 62, 127 });
                    for (int h = 0; h < 16; h += 2) hits.push_back ({ at (b + h), 65, h % 4 ? 80 : 110 });
                }
                // the fill over the last beat and a half: low, mid, high tom at 16ths, then 32nds, then 64ths; and a 64th kick run
                double p = 26.0;
                for (int i = 0; i < 2; ++i, p += 1.0) hits.push_back ({ at (p), 64, 127 });
                for (int i = 0; i < 4; ++i, p += 0.5) hits.push_back ({ at (p), 66, 110 + 5 * i });
                for (int i = 0; i < 8; ++i, p += 0.25) hits.push_back ({ at (p), 68, 95 + 4 * i });
                for (int i = 0; i < 8; ++i) hits.push_back ({ at (22.0 + i * 0.25), 60, 100 + 3 * i });
                auto r = run (is909, sr, hits, 4.2, mode, -1, -1, 256);
                const std::string nm = mk + "_PATTERN_" + mname[mode]; wav (dir + "/" + nm + ".wav", r.L, r.R, sr);
            }
            // real time: every drum rolled together at 5.3 ms for 8 s, longest decays (a ring always fading), and a 16th pattern
            for (int kind = 0; kind < 2 && ! quick; ++kind)
            {
                std::vector<Hit> hits; const double gap = kind == 0 ? 0.0053 : 0.088235;
                for (int i = 0; i * gap < 7.5; ++i) for (int slot = 0; slot < drumSlots (is909); ++slot) hits.push_back ({ sr / 10 + (int) (i * gap * sr) + slot, 60 + slot, 127 });
                // (allocations are counted in this first run; the hit list above is built before it)
                auto a = run (is909, sr, hits, 8.0, mode, -2, 100.0f, 128);
                bool same = true;
                for (int b : { 32, 1024 }) { auto o = run (is909, sr, hits, 8.0, mode, -2, 100.0f, b); same = same && o.L == a.L && o.R == a.R; }
                { auto o = run (is909, sr, hits, 8.0, mode, -2, 100.0f, 128, true); same = same && o.L == a.L && o.R == a.R; }
                double best = a.seconds; for (int rep = 0; rep < 4; ++rep) best = std::min (best, run (is909, sr, hits, 8.0, mode, -2, 100.0f, 128).seconds);
                std::fprintf (rt, "%s_all_drums_%s\t%s\t%ld\t%.4f\t8.0\t%d\n", mk.c_str(), kind == 0 ? "5300us" : "16ths", mname[mode], a.allocs, best, same ? 1 : 0);
                char nm[96]; std::snprintf (nm, sizeof nm, "%s_ALL_%s_%s", mk.c_str(), mname[mode], kind == 0 ? "5300us" : "16ths");
                wav (dir + "/" + nm + ".wav", a.L, a.R, sr);
            }
        }
    }
    std::fclose (idx); std::fclose (rt);
    return 0;
}
