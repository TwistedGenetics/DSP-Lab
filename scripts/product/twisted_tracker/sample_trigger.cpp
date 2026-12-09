// DSP-Lab driver (outside the product repository): sample playback events through the production Player, one event
// per render, so that initial triggers, natural termination, loops, retriggers, key releases and voice stealing can
// be examined separately. Synthetic 16-bit samples with known shapes (see the names below).
#include "engine/Player.h"
#include "engine/BuiltinSynths.h"
#include "engine/Song.h"
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>
using namespace prv;
static const double kTwoPi = 6.283185307179586;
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
// the test samples (16-bit): a sine of period 64 samples
//   SMOOTH  raised-cosine fade in and out over 2000 samples: no discontinuity of its own anywhere
//   ABRUPT  starts and ends at full level (cosine phase): a step of its own at both ends
//   TAIL    full level decaying into a long near-silent tail of +-20 (16-bit units) noise, as a recorded tail has
//   QUIET   a smooth sine at -40 dBFS (shows what the bit depth does to low levels)
static std::vector<int16_t> sample (int kind)
{
    const int n = kind == 2 ? 30000 : 12800;
    std::vector<int16_t> d ((size_t) n);
    uint32_t rng = 12345u;
    for (int i = 0; i < n; ++i)
    {
        double a = 0.8, x = 0;
        if (kind == 0 || kind == 3)
        {
            const double w = i < 2000 ? 0.5 - 0.5 * std::cos (kTwoPi * 0.5 * i / 2000.0) : i >= n - 2000 ? 0.5 - 0.5 * std::cos (kTwoPi * 0.5 * (n - 1 - i) / 2000.0) : 1.0;
            a = (kind == 3 ? 0.01 : 0.8) * w; x = a * std::sin (kTwoPi * i / 64.0);
        }
        else if (kind == 1) x = a * std::cos (kTwoPi * i / 64.0);
        else
        {
            rng = rng * 1664525u + 1013904223u;
            const double noise = ((int) ((rng >> 16) % 41) - 20) / 32768.0;
            x = a * std::sin (kTwoPi * i / 64.0) * std::exp (-i / 1500.0) + noise;
        }
        d[(size_t) i] = (int16_t) std::lround (32767.0 * std::max (-1.0, std::min (1.0, x)));
    }
    return d;
}
struct Setup { PaulaOptions::Model m; const char* n; int zoh; int eight; };   // zoh / eight: -1 keeps the default
int main (int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    const int sr = argc > 2 ? std::atoi (argv[2]) : 48000;
    const Setup setups[] = {
        { PaulaOptions::Model::A500, "A500", -1, -1 }, { PaulaOptions::Model::A1200, "A1200", -1, -1 }, { PaulaOptions::Model::A4000, "A4000", -1, -1 },
        { PaulaOptions::Model::A500, "A500-16bit", -1, 0 }, { PaulaOptions::Model::A500, "A500-linear", 0, -1 }, { PaulaOptions::Model::A500, "A500-linear-16bit", 0, 0 },
        { PaulaOptions::Model::Clean, "CLEAN", -1, -1 }, { PaulaOptions::Model::Clean, "CLEAN-16bit", -1, 0 }, { PaulaOptions::Model::Clean, "CLEAN-linear-16bit", 0, 0 },
        { PaulaOptions::Model::S950, "S950", -1, -1 }, { PaulaOptions::Model::S1000, "S1000", -1, -1 } };
    const char* kinds[] = { "SMOOTH", "ABRUPT", "TAIL", "QUIET" };
    // events: 0 one pattern note (initial trigger and natural end); 1 a looped note (SMOOTH only: loop over whole periods);
    //         2 a note on every line (retrigger); 3 one key press, released after 0.2 s; 4 six key presses 60 ms apart
    //         (four key voices: the fifth and sixth steal); 5 a key press, then all keys off after 0.2 s
    const char* events[] = { "pattern", "loop", "retrigger", "key", "steal", "alloff" };
    FILE* idx = std::fopen ((dir + "/trigger_index.tsv").c_str(), "w");
    for (auto& st : setups)
        for (int kind = 0; kind < 4; ++kind)
            for (int ev = 0; ev < 6; ++ev)
            {
                if (ev == 1 && kind != 0) continue;
                if (kind == 3 && ev != 0) continue;
                Song s; s.tempo = 125; s.speed = 6; s.sequence = { 0 };
                auto& in = s.instruments[0]; in.data = sample (kind); in.volume = 64;
                if (ev == 1) { in.loopStart = 4096; in.loopLength = 64 * 40; }
                s.blocks[0].lines = 64;
                std::string marks;
                const double line = 6 * 2.5 / 125.0;
                if (ev <= 1) { s.blocks[0].at (4, 0) = Cell { 37, 1, 0, 0 }; marks = std::to_string ((int) (4 * line * sr)); }
                if (ev == 2) for (int k = 0; k < 6; ++k) { s.blocks[0].at (4 + k, 0) = Cell { 37, 1, 0, 0 }; marks += std::to_string ((int) ((4 + k) * line * sr)) + ","; }
                auto held = std::make_unique<Player>(); Player& p = *held;
                p.options = PaulaOptions {}; p.options.model = st.m; p.options.stereoSep = 0.0f;
                if (st.zoh >= 0) p.options.zeroOrderHold = st.zoh != 0;
                if (st.eight >= 0) p.options.eightBit = st.eight != 0;
                p.setSampleRate (sr);
                p.synths().factory = [] (int, const Instrument& i2, double r) { return createBuiltinSynth (i2, r); };
                p.synths().syncNow (s, sr); p.synths().prepare (sr, MixerEngine::kMaxBlock);
                p.setSong (&s); p.mixer().syncEffectsNow (s.mixer);
                const int n = (int) (2.2 * sr), B = 256; std::vector<float> L ((size_t) n), R ((size_t) n);
                if (ev <= 2) p.playSong();
                const int t0 = (int) (0.1 * sr) / B * B;
                for (int pos = 0; pos + B <= n; pos += B)
                {
                    if (ev == 3 || ev == 5) { if (pos == t0) { p.jamNoteOn (37, 0); marks = std::to_string (pos) + ","; }
                                              if (pos == t0 + (int) (0.2 * sr) / B * B) { if (ev == 3) p.jamNoteOff (37); else p.jamAllOff(); marks += std::to_string (pos); } }
                    if (ev == 4) for (int k = 0; k < 6; ++k) if (pos == t0 + k * ((int) (0.06 * sr) / B * B)) { p.jamNoteOn (37 + k, 0); marks += std::to_string (pos) + ","; }
                    p.render (L.data() + pos, R.data() + pos, B);
                }
                const std::string nm = std::string (st.n) + "_" + kinds[kind] + "_" + events[ev];
                wav (dir + "/" + nm + ".wav", L, R, sr);
                std::fprintf (idx, "%s\t%d\t%s\n", nm.c_str(), sr, marks.c_str());
            }
    std::fclose (idx);
    return 0;
}
