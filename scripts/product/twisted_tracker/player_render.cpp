// DSP-Lab driver (outside the product repository): sample and drum retriggers through the production Player.
#include "engine/Player.h"
#include "engine/BuiltinSynths.h"
#include "engine/DrumSynth.h"
#include "engine/Song.h"
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <memory>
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
static void render (Song& s, PaulaOptions::Model model, const std::string& path, int sr, double secs)
{
    auto held = std::make_unique<Player>(); Player& p = *held;
    p.options = PaulaOptions {}; p.options.model = model; p.options.stereoSep = 0.0f;
    p.setSampleRate (sr);
    p.synths().factory = [] (int, const Instrument& in, double r) { return createBuiltinSynth (in, r); };
    p.synths().syncNow (s, sr); p.synths().prepare (sr, MixerEngine::kMaxBlock);
    p.setSong (&s); p.mixer().syncEffectsNow (s.mixer);
    const int n = (int) (secs * sr), B = 512; std::vector<float> L ((size_t) n), R ((size_t) n);
    p.playSong();
    for (int pos = 0; pos + B <= n; pos += B) p.render (L.data() + pos, R.data() + pos, B);
    wav (path, L, R, sr);
}
int main (int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    const int sr = 48000;
    struct M { PaulaOptions::Model m; const char* n; } models[] = { { PaulaOptions::Model::A500, "A500" }, { PaulaOptions::Model::A1200, "A1200" },
        { PaulaOptions::Model::Clean, "CLEAN" }, { PaulaOptions::Model::S950, "S950" }, { PaulaOptions::Model::S1000, "S1000" } };
    for (auto& md : models)
        for (int kind = 0; kind < 3; ++kind)       // 0: a decaying sine sample, 1: 808 kick, 2: 909 kick
            for (int pat = 0; pat < 2; ++pat)      // 0: one hit, 1: a hit on each of 8 lines (16ths at 170 BPM)
            {
                Song s; s.tempo = 170; s.speed = 6; s.sequence = { 0 };
                if (kind == 0)
                {
                    auto& in = s.instruments[0]; in.data.resize (24000); in.volume = 64;
                    for (int i = 0; i < 24000; ++i) in.data[(size_t) i] = (int16_t) std::lround (24000.0 * std::sin (6.283185307179586 * i / 64.0) * std::exp (-i / 9000.0));
                }
                else makeBuiltin (s.instruments[0], kind == 2 ? kDrum909Key : kDrum808Key);
                s.blocks[0].lines = 64;
                for (int k = 0; k < (pat ? 8 : 1); ++k) s.blocks[0].at (4 + k, 0) = Cell { 25, 1, 0, 0 };
                const char* kn = kind == 0 ? "SAMPLE" : kind == 1 ? "808KICK" : "909KICK";
                render (s, md.m, dir + "/" + md.n + "_" + kn + (pat ? "_retrig16" : "_single") + ".wav", sr, 3.0);
            }
    return 0;
}
