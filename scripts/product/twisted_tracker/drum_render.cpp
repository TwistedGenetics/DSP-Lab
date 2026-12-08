// DSP-Lab driver (lives outside the product repository): renders the production DrumSynth headless to float WAV.
#include "engine/BuiltinSynths.h"
#include "engine/DrumSynth.h"
#include "engine/Song.h"
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>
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
struct Hit { int at; int note; int vel; };   // vel -1: all notes off
static void run (const std::string& dir, const std::string& name, bool is909, int sr, const std::vector<Hit>& hits, double secs,
                 int decaySlot = -1, float decay = -1, int block = 256, FILE* idx = nullptr)
{
    Instrument in; makeBuiltin (in, is909 ? kDrum909Key : kDrum808Key);
    auto vals = builtinDefaults (is909 ? kDrum909Key : kDrum808Key);
    if (decaySlot >= 0) vals[(size_t) drumParam (is909, decaySlot, drums::Decay)] = decay;
    writeBuiltinState (in, vals);
    auto s = createBuiltinSynth (in, sr); s->prepare (sr, block); s->update (in);
    const int n = (int) (secs * sr);
    std::vector<float> L ((size_t) n), R ((size_t) n);
    for (int pos = 0; pos < n; pos += block)
    {
        const int m = std::min (block, n - pos);
        s->update (in);
        for (auto& h : hits) if (h.at >= pos && h.at < pos + m) { if (h.vel < 0) s->allNotesOff (h.at - pos); else s->noteOn (h.note, h.vel, h.at - pos); }
        s->render (L.data() + pos, R.data() + pos, m);
    }
    wav (dir + "/" + name + ".wav", L, R, sr);
    if (idx) { std::fprintf (idx, "%s\t%d\t%d\t", name.c_str(), sr, s->latency()); for (auto& h : hits) std::fprintf (idx, "%d:%d:%d,", h.at, h.note, h.vel); std::fprintf (idx, "\n"); }
}
int main (int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    FILE* idx = std::fopen ((dir + "/index.tsv").c_str(), "w");
    for (int sr : { 44100, 48000 })
        for (int m = 0; m < 2; ++m)
        {
            const bool is909 = m == 1; const std::string mk = is909 ? "909" : "808"; const std::string tag = mk + "_" + std::to_string (sr);
            for (int slot = 0; slot < drumSlots (is909); ++slot)
            {
                const std::string dn = std::string (drumName (is909, slot)); std::string d; for (char c : dn) d += c == ' ' ? '_' : c;
                const int n0 = 60 + slot, t0 = sr / 10;
                run (dir, tag + "_" + d + "_single", is909, sr, { { t0, n0, 127 } }, 2.5, -1, -1, 256, idx);
                // 16ths at 170 BPM (88.235 ms), eight hits, default decay and longest decay
                std::vector<Hit> p16, p32, acc;
                const double s16 = 60.0 / 170.0 / 4.0;
                for (int i = 0; i < 8; ++i) { p16.push_back ({ t0 + (int) (i * s16 * sr), n0, 127 }); acc.push_back ({ t0 + (int) (i * s16 * sr), n0, i % 2 ? 50 : 127 }); }
                for (int i = 0; i < 16; ++i) p32.push_back ({ t0 + (int) (i * s16 * 0.5 * sr), n0, 127 });
                run (dir, tag + "_" + d + "_retrig16", is909, sr, p16, 2.5, -1, -1, 256, idx);
                run (dir, tag + "_" + d + "_retrig16_long", is909, sr, p16, 3.5, slot, 100.0f, 256, idx);
                run (dir, tag + "_" + d + "_retrig32_long", is909, sr, p32, 3.5, slot, 100.0f, 256, idx);
                run (dir, tag + "_" + d + "_retrig16_accent_long", is909, sr, acc, 3.5, slot, 100.0f, 256, idx);
                run (dir, tag + "_" + d + "_panic_long", is909, sr, { { t0, n0, 127 }, { t0 + sr / 20, 0, -1 } }, 1.0, slot, 100.0f, 256, idx);
            }
            // closed hat chokes the open hat
            run (dir, tag + "_choke", is909, sr, { { sr / 10, 67, 127 }, { sr / 10 + sr / 8, 65, 127 } }, 1.5, 7, 100.0f, 256, idx);
        }
    std::fclose (idx);
    return 0;
}
