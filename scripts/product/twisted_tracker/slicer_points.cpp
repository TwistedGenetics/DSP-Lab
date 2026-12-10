// DSP-Lab driver (outside the product repository; the product is read only): prints the product's own slice points
// (prv::detectSlices, Source/engine/Slicer.cpp) for a raw 16-bit mono file. Round 14 (PB-008 slice-point flam).
// usage: slicer_points <file.s16> <rate> [sensitivity 0..1 = 0.5] [max slices = 64] [refine 0/1 (round 15 candidate builds)]
#include "engine/Slicer.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <vector>
int main (int argc, char** argv)
{
    if (argc < 3) { std::fprintf (stderr, "usage: slicer_points <file.s16> <rate> [sensitivity] [max]\n"); return 2; }
    std::ifstream f (argv[1], std::ios::binary); std::vector<char> raw ((std::istreambuf_iterator<char> (f)), std::istreambuf_iterator<char>());
    std::vector<int16_t> d (raw.size() / 2); std::memcpy (d.data(), raw.data(), d.size() * 2);
    const float sens = argc > 3 ? (float) std::atof (argv[3]) : 0.5f;
    const int mx = argc > 4 ? std::atoi (argv[4]) : 64;
    auto pts = prv::detectSlices (d, {}, std::atof (argv[2]), sens, mx);
#ifdef HAVE_REFINE
    // (round 15) a fifth argument 1: the candidate's refineSliceOnsets (round15_candidate.diff) after detection
    if (argc > 5 && std::atoi (argv[5]) == 1) prv::refineSliceOnsets (d, {}, std::atof (argv[2]), pts);
#endif
    for (int p : pts) std::printf ("%d\n", p);
    return 0;
}
