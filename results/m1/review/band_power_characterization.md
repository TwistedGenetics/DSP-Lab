# Band-power characterisation (LAB-M1-006)

Generated 2026-11-30T14:51:22Z by `scripts/review/characterize_band_power.py --seeds 2000` at lab commit `614ab9054a2ce95536d663688dadac5842984917`.

## A. White noise: mean band power / ideal sigma^2 (f_hi - f_lo) / (Fs/2)

Exact = estimator mean from the closed form; measured = mean over seeds (± standard error); z = (measured - exact) / standard error.

| N | Fs | window | band | inclusive exact | inclusive measured | fractional exact | fractional measured | z (incl / frac) | single-estimate rel. std (exact) |
|---|---|---|---|---|---|---|---|---|---|
| 1024 | 44100 | rectangular | edges on bin centres, 10 bins | 1.1000 | 1.0911 ± 0.0074 | 1.0000 | 0.9916 ± 0.0069 | -1.20 / -1.21 | 0.308 |
| 1024 | 44100 | rectangular | arbitrary edges, 13.44 bins | 0.9673 | 0.9617 ± 0.0061 | 1.0000 | 0.9938 ± 0.0061 | -0.92 / -1.02 | 0.269 |
| 1024 | 44100 | rectangular | narrow, 1 bin | 1.0000 | 1.0107 ± 0.0226 | 1.0000 | 1.0107 ± 0.0226 | +0.47 / +0.47 | 1.000 |
| 1024 | 44100 | hann | edges on bin centres, 10 bins | 1.1000 | 1.0932 ± 0.0101 | 1.0000 | 0.9940 ± 0.0094 | -0.67 / -0.64 | 0.424 |
| 1024 | 44100 | hann | arbitrary edges, 13.44 bins | 0.9673 | 0.9614 ± 0.0083 | 1.0000 | 0.9938 ± 0.0084 | -0.70 / -0.74 | 0.371 |
| 1024 | 44100 | hann | narrow, 1 bin | 1.0000 | 1.0061 ± 0.0224 | 1.0000 | 1.0061 ± 0.0224 | +0.27 / +0.27 | 1.000 |
| 1024 | 44100 | blackman-harris-4 | edges on bin centres, 10 bins | 1.1000 | 1.0943 ± 0.0118 | 1.0000 | 0.9951 ± 0.0111 | -0.49 / -0.44 | 0.499 |
| 1024 | 44100 | blackman-harris-4 | arbitrary edges, 13.44 bins | 0.9673 | 0.9596 ± 0.0097 | 1.0000 | 0.9920 ± 0.0098 | -0.79 / -0.82 | 0.437 |
| 1024 | 44100 | blackman-harris-4 | narrow, 1 bin | 1.0000 | 1.0088 ± 0.0227 | 1.0000 | 1.0088 ± 0.0227 | +0.39 / +0.39 | 1.000 |
| 4096 | 48000 | rectangular | edges on bin centres, 10 bins | 1.1000 | 1.0922 ± 0.0073 | 1.0000 | 0.9924 ± 0.0068 | -1.07 / -1.12 | 0.308 |
| 4096 | 48000 | rectangular | arbitrary edges, 13.44 bins | 0.9673 | 0.9662 ± 0.0060 | 1.0000 | 0.9990 ± 0.0060 | -0.17 / -0.16 | 0.269 |
| 4096 | 48000 | rectangular | narrow, 1 bin | 1.0000 | 1.0124 ± 0.0227 | 1.0000 | 1.0124 ± 0.0227 | +0.55 / +0.55 | 1.000 |
| 4096 | 48000 | hann | edges on bin centres, 10 bins | 1.1000 | 1.0953 ± 0.0099 | 1.0000 | 0.9942 ± 0.0093 | -0.47 / -0.63 | 0.424 |
| 4096 | 48000 | hann | arbitrary edges, 13.44 bins | 0.9673 | 0.9682 ± 0.0081 | 1.0000 | 1.0008 ± 0.0082 | +0.11 / +0.09 | 0.371 |
| 4096 | 48000 | hann | narrow, 1 bin | 1.0000 | 0.9917 ± 0.0221 | 1.0000 | 0.9917 ± 0.0221 | -0.38 / -0.38 | 1.000 |
| 4096 | 48000 | blackman-harris-4 | edges on bin centres, 10 bins | 1.1000 | 1.0994 ± 0.0116 | 1.0000 | 0.9977 ± 0.0109 | -0.05 / -0.21 | 0.499 |
| 4096 | 48000 | blackman-harris-4 | arbitrary edges, 13.44 bins | 0.9673 | 0.9690 ± 0.0095 | 1.0000 | 1.0013 ± 0.0096 | +0.19 / +0.13 | 0.437 |
| 4096 | 48000 | blackman-harris-4 | narrow, 1 bin | 1.0000 | 0.9887 ± 0.0221 | 1.0000 | 0.9887 ± 0.0221 | -0.51 / -0.51 | 1.000 |
| 16384 | 96000 | rectangular | edges on bin centres, 10 bins | 1.1000 | 1.0963 ± 0.0074 | 1.0000 | 0.9969 ± 0.0069 | -0.50 / -0.46 | 0.308 |
| 16384 | 96000 | rectangular | arbitrary edges, 13.44 bins | 0.9673 | 0.9644 ± 0.0060 | 1.0000 | 0.9971 ± 0.0060 | -0.48 / -0.48 | 0.269 |
| 16384 | 96000 | rectangular | narrow, 1 bin | 1.0000 | 1.0308 ± 0.0224 | 1.0000 | 1.0308 ± 0.0224 | +1.38 / +1.38 | 1.000 |
| 16384 | 96000 | hann | edges on bin centres, 10 bins | 1.1000 | 1.0985 ± 0.0099 | 1.0000 | 0.9986 ± 0.0093 | -0.15 / -0.15 | 0.424 |
| 16384 | 96000 | hann | arbitrary edges, 13.44 bins | 0.9673 | 0.9673 ± 0.0082 | 1.0000 | 1.0002 ± 0.0083 | +0.01 / +0.02 | 0.371 |
| 16384 | 96000 | hann | narrow, 1 bin | 1.0000 | 1.0521 ± 0.0224 | 1.0000 | 1.0521 ± 0.0224 | +2.33 / +2.33 | 1.000 |
| 16384 | 96000 | blackman-harris-4 | edges on bin centres, 10 bins | 1.1000 | 1.0990 ± 0.0118 | 1.0000 | 0.9995 ± 0.0111 | -0.08 / -0.04 | 0.499 |
| 16384 | 96000 | blackman-harris-4 | arbitrary edges, 13.44 bins | 0.9673 | 0.9694 ± 0.0098 | 1.0000 | 1.0024 ± 0.0099 | +0.22 / +0.25 | 0.437 |
| 16384 | 96000 | blackman-harris-4 | narrow, 1 bin | 1.0000 | 1.0514 ± 0.0226 | 1.0000 | 1.0514 ± 0.0226 | +2.27 / +2.27 | 1.000 |

## B. Tone swept across the upper band edge (N = 4096, Fs = 48 kHz)

Largest |offset| (bins) at which the captured fraction is still more than 1e-3 away from fully in (1) or fully out (0); offsets sampled every 0.25 bin within ±6 bins (6.0 = never settles in range).

| window | fractional | inclusive |
|---|---|---|
| rectangular | 5.75 | 5.75 |
| hann | 1.75 | 1.75 |
| blackman-harris-4 | 2.50 | 2.50 |

Captured fraction at selected offsets:

| window | offset (bins) | fractional | inclusive |
|---|---|---|---|
| rectangular | -3.00 | 1.000000 | 1.000000 |
| rectangular | -2.00 | 1.000000 | 1.000000 |
| rectangular | -1.00 | 1.000000 | 1.000000 |
| rectangular | -0.50 | 0.702037 | 0.904612 |
| rectangular | +0.00 | 0.500000 | 1.000000 |
| rectangular | +0.50 | 0.296762 | 0.499482 |
| rectangular | +1.00 | 0.000000 | 0.000000 |
| rectangular | +2.00 | 0.000000 | 0.000000 |
| rectangular | +3.00 | 0.000000 | 0.000000 |
| hann | -3.00 | 1.000000 | 1.000000 |
| hann | -2.00 | 1.000000 | 1.000000 |
| hann | -1.00 | 0.916667 | 1.000000 |
| hann | -0.50 | 0.740169 | 0.980337 |
| hann | +0.00 | 0.500000 | 0.833333 |
| hann | +0.50 | 0.259831 | 0.500000 |
| hann | +1.00 | 0.083333 | 0.166667 |
| hann | +2.00 | 0.000000 | 0.000000 |
| hann | +3.00 | 0.000000 | 0.000000 |
| blackman-harris-4 | -3.00 | 0.999934 | 1.000000 |
| blackman-harris-4 | -2.00 | 0.990196 | 0.999868 |
| blackman-harris-4 | -1.00 | 0.864990 | 0.980524 |
| blackman-harris-4 | -0.50 | 0.706271 | 0.912542 |
| blackman-harris-4 | +0.00 | 0.500000 | 0.749457 |
| blackman-harris-4 | +0.50 | 0.293729 | 0.500000 |
| blackman-harris-4 | +1.00 | 0.135010 | 0.250543 |
| blackman-harris-4 | +2.00 | 0.009804 | 0.019476 |
| blackman-harris-4 | +3.00 | 0.000066 | 0.000132 |
