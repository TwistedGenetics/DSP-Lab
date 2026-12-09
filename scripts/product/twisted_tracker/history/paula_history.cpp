// DSP-Lab driver (outside the product repository): the same small sample songs through the production Player of any
// version of the product, using only the parts of its interface that have not changed since v0.14 (October 2026).
// Used to compare Amiga and 8-bit playback across versions.
#include "engine/Player.h"
#include "engine/Song.h"
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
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
// 0 SINE full level, smooth ends; 1 QUIET the same at -40 dBFS; 2 DRUM a decaying tone with a noise burst and a quiet tail
static std::vector<int16_t> sample (int kind)
{
    const int n = kind == 2 ? 20000 : 12800;
    std::vector<int16_t> d ((size_t) n);
    uint32_t rng = 777u;
    for (int i = 0; i < n; ++i)
    {
        double x;
        if (kind < 2)
        {
            const double w = i < 2000 ? 0.5 - 0.5 * std::cos (kTwoPi * 0.5 * i / 2000.0) : i >= n - 2000 ? 0.5 - 0.5 * std::cos (kTwoPi * 0.5 * (n - 1 - i) / 2000.0) : 1.0;
            x = (kind == 1 ? 0.01 : 0.8) * w * std::sin (kTwoPi * i / 64.0);
        }
        else
        {
            rng = rng * 1664525u + 1013904223u;
            const double nz = ((int) ((rng >> 16) % 2001) - 1000) / 1000.0;
            x = 0.7 * std::sin (kTwoPi * i / 90.0) * std::exp (-i / 2500.0) + 0.25 * nz * std::exp (-i / 400.0) + 0.0006 * nz;
        }
        d[(size_t) i] = (int16_t) std::lround (32767.0 * std::max (-1.0, std::min (1.0, x)));
    }
    return d;
}
int main (int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    const int sr = 48000;
    struct M { PaulaOptions::Model m; const char* n; } models[] = { { PaulaOptions::Model::A500, "A500" }, { PaulaOptions::Model::A1200, "A1200" }, { PaulaOptions::Model::Clean, "CLEAN" } };
    const char* kinds[] = { "SINE", "QUIET", "DRUM" };
    for (auto& md : models)
        for (int kind = 0; kind < 3; ++kind)
            for (int lay = 0; lay < 3; ++lay)       // 0 one note on track 1; 1 the same note on tracks 1 and 5 (one Paula pair); 2 track 1 at volume 16 (C10)
            {
                Song s; s.tempo = 125; s.speed = 6; s.sequence = { 0 };
                s.instruments[0].data = sample (kind); s.instruments[0].volume = 64;
                s.blocks[0].lines = 64;
                auto& c = s.blocks[0].at (4, 0); c.note = 37; c.instr = 1;
                if (lay == 1) { auto& c5 = s.blocks[0].at (4, 4); c5.note = 44; c5.instr = 1; }
                if (lay == 2) { c.cmd = 0xC; c.param = 0x10; }
                auto held = std::make_unique<Player>(); Player& p = *held;
                p.options = PaulaOptions {}; p.options.model = md.m;       // every other option at that version's default
                if (const char* e = std::getenv ("TT_CRUNCH")) p.options.crunch8ch = std::atoi (e) != 0;      // (optional: 8CH GRIT on or off)
                if (const char* e = std::getenv ("TT_EIGHT")) p.options.eightBit = std::atoi (e) != 0;        // (optional: 8-bit on or off)
                if (const char* e = std::getenv ("TT_SEP")) p.options.stereoSep = (float) std::atof (e);       // (optional: stereo separation)
                p.setSampleRate (sr);
                p.setSong (&s);
                const int n = (int) (2.0 * sr), B = 256; std::vector<float> L ((size_t) n), R ((size_t) n);
                p.playSong();
                for (int pos = 0; pos + B <= n; pos += B) p.render (L.data() + pos, R.data() + pos, B);
                wav (dir + "/" + md.n + "_" + kinds[kind] + (lay == 0 ? "_one" : lay == 1 ? "_pair" : "_vol16") + ".wav", L, R, sr);
            }
    std::fprintf (stderr, "defaults: zeroOrderHold %d eightBit %d crunch8ch %d stereoSep %.3f master %.3f\n", (int) PaulaOptions {}.zeroOrderHold, (int) PaulaOptions {}.eightBit, (int) PaulaOptions {}.crunch8ch, (double) PaulaOptions {}.stereoSep, (double) PaulaOptions {}.master);
    return 0;
}
