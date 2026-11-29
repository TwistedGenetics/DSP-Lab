# Measurement mathematics — proposed specification
Use float64 analysis, explicit sample rate and finite checks. All dB quantities specify reference and bandwidth.
- RMS = sqrt(mean(x²)); sample peak = max(abs(x)); dBFS amplitude = 20 log10(A/1), power = 10 log10(P/1). Zero is minus infinity represented explicitly.
- FFT: X[k]=sum(x[n]w[n]exp(-j2πkn/N)); coherent gain=sum(w)/N; one-sided peak amplitude=2|X|/sum(w) except DC/Nyquist. ENBW=Fs sum(w²)/sum(w)². For PSD use Fs sum(w²) normalization and double interior bins; integrate PSD times bin width. Do not confuse amplitude and PSD.
- THD=sqrt(sum harmonic RMS²)/fundamental RMS. THD+N=RMS residual after calibrated fundamental removal / fundamental RMS, with stated bandwidth. Use coherent bins or fitted sine and validated window integration. IMD: document tone ratios, frequencies, product bins and reference; distinguish folded products.
- Alias: for a harmonic f, folded frequency=abs(((f+Fs/2) mod Fs)-Fs/2). This predicts frequency, not amplitude. Use analytic bandlimited references where possible; otherwise render increasing rates, apply independently designed anti-alias FIR, align known delay, check convergence. Report residual separately from proven alias components; legitimate FM sidebands and stochastic variation are not automatically aliasing. No assumption that 192 kHz is alias-free.
- Transfer H(f)=Y(f)/X(f) in valid excited bins for LTI conditions; report magnitude 20log10|H|, unwrapped phase, group delay in seconds=-dφ/dω (ω rad/s). Use impulse or sweep, exclude ill-conditioned bins.
- Latency: known impulse or cross-correlation with fractional refinement if justified; distinguish musical delay from processing latency. Null compare only after documented time/gain alignment; report raw and aligned residual, no hidden gain fitting.
- Pitch cents=1200 log2(f_meas/f_ref); tuning estimator tested on off-bin tones.
- Reverb: backward integrate h², normalize to initial energy; fit specified decay interval (e.g. T20 -5 to -25 dB, extrapolate to 60 dB); account for noise floor and non-exponential decay. Stereo per channel and band.
- Dynamics: static curve above threshold T: y=T+(x-T)/R in dB for hard knee; attack/release crossing definition explicit, compare stepped levels and stereo detector.
- Correlation=cov(L,R)/(σLσR), undefined for zero variance; mono=(L+R)/2. Report channel RMS separately.
- Real time deadline=N/Fs seconds; report elapsed/deadline, p50/p95/p99/p99.9/max and overrun count; instrumented driver tests distinct from offline throughput.
- True peak and loudness: implement or use verified BS.1770-compatible method and official conformance fixtures, not ordinary sample peak.
## Self-test fixtures
Known sine amplitude/frequency, DC, two-tone, analytic biquad, integer/fractional delay, known harmonic mix, seeded noise, known aliased oscillator, synthetic exponential decay, known stereo cancellation. Include negative tests for incorrect scaling, missing files, NaN, wrong rate, wrong length and bad threshold. Use independent expected values, tolerances justified by numerical uncertainty.
