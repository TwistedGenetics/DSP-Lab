# OctaMED / PF-023: UADE dependency acquisition manifest (round 16 CP3 direction s9; `CP3_DECISIONS_R16.md` R3-UADE)

Supplements `OCTAMED_UADE_BUILD_PLAN_R16.md` s1–s3; the plan's methodology is unchanged. Compiled 2026-12-11.
Nothing was downloaded, built or installed. No hardware-equivalence claim; Amiga and 8CH GRIT behaviour unchanged.

## 1. Infrastructure limitation (recorded, not retried)

| Host | Result | When |
|---|---|---|
| `gitlab.com` (UADE, bencode-tools, libzakalwe sources) | HTTP 403 from the workspace proxy (checked once) | 2026-12-10 |
| `zakalwe.fi` (UADE release tarballs) | not reachable from the workspace (round 14); not retried | round 14 |
| `distcache.FreeBSD.org` (FreeBSD's copy of the UADE tarball; checked once as a possible verifiable route) | HTTP 403, "this session's network settings don't allow this host" | 2026-12-11 |

The proxy's own guidance is not to look for the same files on other hosts, so no further mirror is tried. GitHub
pages for the author's accounts are also refused (403). **No legitimate, verifiable source route exists inside the
approved workspace.** The owner can either attach the archives (s3) or allow `zakalwe.fi` and `gitlab.com` for this
workspace in claude.ai's capability settings; either is the owner's choice (P6).

## 2. What is needed: three archives, not two (finding F-R16-9, verified)

The plan named UADE 3.05 and bencode-tools. **UADE 3.x also needs `libzakalwe`**, the author's support library: both
independent packagers below build it before UADE (Homebrew passes `--libzakalwe-prefix`; FreeBSD lists
`libzakalwe.so` as a library dependency). Without it the build cannot be reproduced.

| # | Component | Release | Archive (exact filename) | Canonical source | SHA-256 | Size (bytes) | Checksum provenance |
|---|---|---|---|---|---|---|---|
| A | UADE | 3.05 (2024-10-06) | `uade-3.05.tar.bz2` | `https://zakalwe.fi/uade/uade3/uade-3.05.tar.bz2` (upstream download page) | `1a2dd9fdf8cf47c4587dcc09df16f1bb49374a9e7f8f53cdb4816d50c87e4f4c` | 3 257 643 | **two independent packagers agree**: FreeBSD ports `audio/uade` distinfo (SHA-256 and size) and Homebrew `Formula/u/uade.rb` (SHA-256); Fossies lists the same size. No upstream checksum was found (the download page text seen through search lists none; inferred, not fetched) |
| B | bencode-tools | v1.0.1 | `bencodetools-v1.0.1.tar.bz2` | `https://gitlab.com/heikkiorsila/bencodetools/-/archive/v1.0.1/bencodetools-v1.0.1.tar.bz2` | `e41ae682525cf335b5f5ec0ba9b954abfe7b448e8ed13e2aa2a44e49fce2ca12` | — | Homebrew only (the release its UADE 3.05 build pins). FreeBSD packages 1.0.2 from a commit archive, so it cannot cross-check this file |
| C | libzakalwe | v1.0.0 | `libzakalwe-v1.0.0.tar.bz2` | `https://gitlab.com/hors/libzakalwe/-/archive/v1.0.0/libzakalwe-v1.0.0.tar.bz2` | `cb503c557b04f34069654083963a056deb85a6dea25ba4b69aaaa2bbf7290a98` | — | Homebrew only. FreeBSD packages version 1.0.0 as commit `b53b65812353e472588e1b24ead12891f174760a` (`.tar.gz`, SHA-256 `a1d5824345a713c2f4eb93e21ef906187407e0ec903eecc399622b9e7749fefc`, 333 556 bytes): a different file of the same release |

- **Exact bencode-tools release:** upstream states only that "libbencodetools is also needed" (download page), with
  no version. v1.0.1 is pinned because it is the release a maintained UADE 3.05 build uses (Homebrew). 1.0.2 exists
  (FreeBSD). Choosing v1.0.1 is an engineering pin, labelled inferred; any later change is a recorded deviation.
- **GitLab archives (B, C) are generated on request.** Their bytes are not guaranteed stable over time. If a
  download's SHA-256 differs, the file is **not** used on trust: the fallback is a `git clone` of the tag, with the
  tag's commit SHA recorded and the extracted tree compared file by file with the archive. A mismatch is recorded,
  not hidden.
- Checksum references: Homebrew `Formula/u/uade.rb` fetched 2026-12-11 from `raw.githubusercontent.com` (file
  SHA-256 `5f8615672375a48d6367fe8010e760d727e67339b6f14f950417f61aea73dad0`); FreeBSD ports `audio/uade`,
  `devel/bencodetools`, `devel/libzakalwe` distinfo as shown by FreshPorts on 2026-12-11.

## 3. Owner download instructions (if attaching)

Download in a web browser (no install, no build, nothing run on the Mac or PC):

1. `https://zakalwe.fi/uade/uade3/uade-3.05.tar.bz2`
2. `https://gitlab.com/heikkiorsila/bencodetools/-/archive/v1.0.1/bencodetools-v1.0.1.tar.bz2`
3. `https://gitlab.com/hors/libzakalwe/-/archive/v1.0.0/libzakalwe-v1.0.0.tar.bz2`

Attach the three files to the DSP-Lab chat unchanged (do not unpack or rename). Checking them on the Mac is optional
(`shasum -a 256 <file>` in Terminal prints the SHA-256); DSP-Lab checks all three against s2 before anything else.

## 4. Licences (to confirm from the archives' own files before any build)

| Component | As published by packagers | To confirm |
|---|---|---|
| UADE 3.05 | GPL-2.0-only (Homebrew), GPLv2 (FreeBSD), "GPL" (upstream page); earlier distribution metadata said GPLv2+ and "Distributable" for players | `COPYING` (556 bytes, per Fossies; its content is unknown here) and each player file used, esp. `MED` / `Octa-MED`; the metadata disagree on "only" versus "or later", so the archive decides |
| bencode-tools | BSD-2-Clause (FreeBSD) | its `LICENSE` |
| libzakalwe | BSD-2-Clause (FreeBSD) | its licence file |

Use stays as in plan s2: a local tool in the cloud workspace; no UADE code, player or binary enters DSP-Lab or Twisted
Tracker, and nothing is redistributed.

## 5. Build dependencies

| Need | Source of the requirement | In the workspace |
|---|---|---|
| C compiler, GNU make, `pkg-config` | Homebrew (pkgconf), FreeBSD (gmake ≥ 4.4.1, pkgconf) | gcc 13.3.0, GNU Make 4.3, pkgconf 1.8.1 (FreeBSD's 4.4.1 minimum is its port policy; whether 3.05 needs it is unknown) |
| `bash`, Python 3 | FreeBSD build dependencies | bash 5.2.21, CPython 3.13.18 |
| `libao` | Homebrew and FreeBSD (audio output) | not installed; **not needed** if `--without-write-audio` and file output suffice (plan s4; inferred, confirm from `configure --help`) |
| `vasmm68k_mot` (m68k assembler) | FreeBSD only | absent. Homebrew builds 3.05 without it, so the default build is inferred not to need it (prebuilt m68k parts in the tarball); confirm before build. If needed, it is a fourth source with its own provenance check |
| `fuse2` (`uadefs`) | older distribution metadata | not needed |

Build steps when sources are available (as Homebrew's, into a scratch prefix): libzakalwe `./configure
--prefix=$P && make install PREFIX=$P`; bencode-tools `./configure --prefix=$P --without-python && make && make
install`; UADE `./configure --prefix=$P --libzakalwe-prefix=$P --without-write-audio && make install`. Logs, compiler
version and the SHA-256 of every binary and player used are kept (plan s3).

## 6. Continuing without the archives

Source-level research continues (plan s4–s6 from published documentation only), with no hardware-equivalence claim
and no change to the A500, A1200, A4000 or 8CH GRIT models.

## 7. Round 17 check (direction s10, R4-UADE)

- Requirements unchanged and confirmed: UADE 3.05, bencode-tools v1.0.1, libzakalwe v1.0.0 (s2: links, archive names,
  SHA-256 with provenance; s4 licences; s5 build dependencies; s3 owner instructions).
- **Alternative route (searched once, by web search; no blocked host retried):** upstream's download page points to
  its GitLab repositories (`gitlab.com/uade-music-player/uade`, `gitlab.com/heikkiorsila/bencodetools`), which this
  workspace refuses. No official GitHub mirror was found; a third-party GitHub fork of UADE exists but is not a
  verified official source, so it is **not** used. No legitimate route exists inside the workspace allowlist today.
- Owner D4 stands: attach the three archives (s3), or allow `zakalwe.fi` and `gitlab.com` for this workspace.
  Source-level research continues without them; no hardware-equivalence claim; Amiga models, 8CH GRIT, PAL and NTSC
  research configurations, both volume models and the separate OctaMED engine identity are preserved.
