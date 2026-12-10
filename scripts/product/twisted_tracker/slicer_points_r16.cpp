// DSP-Lab driver (outside the product repository; the product is read only), round 16 s7 / TASK.md s2: the product's
// own prv::detectSlices and the round 15 candidate prv::refineSliceOnsets (Source/engine/Slicer.cpp, built from a
// read-only checkout) on a raw 16-bit file, mono or interleaved stereo.
// usage: slicer_points_r16 <file.s16> <rate> <channels 1|2> <sensitivity 0..1> [max slices = 64]
// prints one line per point: "<detect point> <refined point>" (refine applied to the whole detected set)
#include "engine/Slicer.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>
int main (int argc, char** argv)
{
    if (argc < 5) { std::fprintf (stderr, "usage: slicer_points_r16 <file.s16> <rate> <channels> <sens> [max]\n"); return 2; }
    std::ifstream f (argv[1], std::ios::binary);
    std::vector<char> raw ((std::istreambuf_iterator<char> (f)), std::istreambuf_iterator<char>());
    std::vector<int16_t> d (raw.size() / 2);
    std::memcpy (d.data(), raw.data(), d.size() * 2);
    const double rate = std::atof (argv[2]);
    const int ch = std::atoi (argv[3]);
    const float sens = (float) std::atof (argv[4]);
    const int mx = argc > 5 ? std::atoi (argv[5]) : 64;
    std::vector<int16_t> L, R;
    if (ch == 2) { for (size_t i = 0; i + 1 < d.size(); i += 2) { L.push_back (d[i]); R.push_back (d[i + 1]); } }
    else L = d;
    auto pts = prv::detectSlices (L, R, rate, sens, mx);
    auto ref = pts;
    prv::refineSliceOnsets (L, R, rate, ref);
    for (size_t k = 0; k < pts.size(); ++k) std::printf ("%d %d\n", pts[k], ref[k]);
    return 0;
}
