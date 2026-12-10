// DSP-Lab model (round 16, TASK.md s3; not product code; the product repository is read only): ownership of ORIGINAL
// sample data by every voice and tail that reads it, inside PR-AUD-001's published-version scheme (product
// docs/engineering/PR_AUD_001_ARCHITECTURE.md, open question 2). Design: docs/product/PR_AUD_001_SAMPLE_OWNERSHIP_R16.md.
//
//   * SampleData is immutable once built and is created and destroyed ONLY on the message thread.
//   * A voice captures the SampleData pointer (and its length) when it starts; its tail inherits the capture. A sample
//     replaced while it sounds is therefore never read by that voice or tail; parameters are read through the version.
//   * The audio thread writes, at the END of every block (a quiescent point: no capture or transfer is in flight), a
//     snapshot of the SampleData pointers its voices and tails hold, with the sequence number of the version it plays,
//     under a single-writer sequence counter. It never waits: the reader retries.
//   * The message thread retires a replaced SampleData with the sequence number of the last version that contains it,
//     and frees it only when a snapshot shows that the audio plays a later version AND holds no pointer to it.
//   * The retire list is bounded (kRetire). If it is full, the message thread asks the audio (through a fixed FIFO) to
//     end the voices and tails holding its oldest entry over the anti-click release; never a free under a read.
//   * No reference count, no allocation and no destruction on the audio thread (counted by an operator new / delete hook).
//
// Modes: deterministic (the C14 regression, one thread, exact values) and stress (two threads; build plain, with
// -fsanitize=address,undefined and with -fsanitize=thread). Prints one JSON line.
// usage: pr_aud_001_ownership_model <deterministic|stress> [seconds = 3] [retire capacity = 128]
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <random>
#include <thread>
#include <vector>

static thread_local bool tAudio = false;
static std::atomic<long> gAudioNew { 0 }, gAudioDelete { 0 };
void* operator new (std::size_t n) { if (tAudio) gAudioNew.fetch_add (1, std::memory_order_relaxed); if (void* p = std::malloc (n ? n : 1)) return p; throw std::bad_alloc(); }
void operator delete (void* p) noexcept { if (p && tAudio) gAudioDelete.fetch_add (1, std::memory_order_relaxed); std::free (p); }
void operator delete (void* p, std::size_t) noexcept { operator delete (p); }

constexpr int kInst = 8, kVoices = 20, kTails = 64, kSlots = kVoices + kTails, kRing = 64, kFifo = 64;
constexpr int kBlock = 128;

struct SampleData { uint64_t id; std::vector<float> data; };          // data[i] == (float) (id % 4096) + 1 for every i

struct Version
{
    uint64_t seq = 0;
    std::array<const SampleData*, kInst> sample {};
    std::array<float, kInst> gain {};
};

struct Reader { const SampleData* sd = nullptr; int pos = 0, len = 0, inst = 0, left = -1; float from = 1.0f; };

template <typename T, int N> struct Spsc                                 // fixed single-producer single-consumer ring
{
    std::array<T, N> buf {};
    std::atomic<int> head { 0 }, tail { 0 };
    bool push (T v) { int h = head.load (std::memory_order_relaxed), n = (h + 1) % N; if (n == tail.load (std::memory_order_acquire)) return false; buf[(size_t) h] = v; head.store (n, std::memory_order_release); return true; }
    bool pop (T& v) { int t = tail.load (std::memory_order_relaxed); if (t == head.load (std::memory_order_acquire)) return false; v = buf[(size_t) t]; tail.store ((t + 1) % N, std::memory_order_release); return true; }
};

struct Snapshot                                                          // written by the audio thread only
{
    std::atomic<uint64_t> seq { 0 };                                      // odd while being written
    std::atomic<uint64_t> playing { 0 };                                  // the version the audio plays
    std::array<std::atomic<const SampleData*>, kSlots> held {};
};

struct Shared
{
    std::atomic<Version*> slot { nullptr };
    Spsc<Version*, kRing> handBack;
    Spsc<const SampleData*, kFifo> endReaders;                           // message -> audio: end readers of this data
    Snapshot snap;
    std::atomic<bool> stop { false };
};

struct Audio
{
    Shared& S;
    Version* cur;
    std::array<Reader, kVoices> voices {};
    std::array<Reader, kTails> tails {};
    std::mt19937 rng;
    long mismatches = 0, samplesRead = 0, tailsCut = 0, ringFull = 0, endRequests = 0, blocks = 0, paramFollow = 0;
    int relLen = 96;                                                       // 2 ms at 48 kHz
    Audio (Shared& s, Version* v, unsigned seed) : S (s), cur (v), rng (seed) {}

    float read (Reader& r)
    {
        const float x = r.sd->data[(size_t) r.pos];
        if (x != (float) (r.sd->id % 4096) + 1.0f) ++mismatches;          // never another buffer's data
        ++samplesRead;
        return x;
    }
    void startNote (int v, int inst)
    {
        auto& vo = voices[(size_t) v];
        if (vo.sd != nullptr) toTail (vo);
        const SampleData* sd = cur->sample[(size_t) inst];
        vo = Reader { sd, 0, (int) sd->data.size(), inst, -1, 1.0f };
    }
    void toTail (Reader& vo)
    {
        int t = -1;
        for (int k = 0; k < kTails && t < 0; ++k) if (tails[(size_t) k].sd == nullptr) t = k;
        if (t < 0) { ++tailsCut; vo.sd = nullptr; return; }               // saturation: counted, as the product counts
        tails[(size_t) t] = vo;
        tails[(size_t) t].left = std::min (relLen, vo.len - vo.pos);
        vo.sd = nullptr;
    }
    void endReadersOf (const SampleData* sd)                              // the fallback: over the release, never a cut
    {
        ++endRequests;
        for (auto& v : voices) if (v.sd == sd) toTail (v);
        for (auto& t : tails) if (t.sd == sd && t.left > relLen) t.left = relLen;
    }
    void block()
    {
        if (Version* v = S.slot.exchange (nullptr, std::memory_order_acq_rel))
        {
            if (! S.handBack.push (cur)) ++ringFull;                      // cannot happen: the message thread keeps room
            cur = v;
        }
        const SampleData* req;
        while (S.endReaders.pop (req)) endReadersOf (req);
        std::uniform_int_distribution<int> ev (0, 15), vv (0, kVoices - 1), ii (0, kInst - 1);
        for (int i = 0; i < kBlock; ++i)
        {
            if (i % 32 == 0 && ev (rng) < 6) startNote (vv (rng), ii (rng));
            if (i % 32 == 16 && ev (rng) < 2) { auto& v = voices[(size_t) vv (rng)]; if (v.sd) toTail (v); }
            for (auto& v : voices)
                if (v.sd)
                {
                    (void) (read (v) * cur->gain[(size_t) v.inst]);         // parameters through the version
                    ++paramFollow;
                    if (++v.pos >= v.len) v.sd = nullptr;
                }
            for (auto& t : tails)
                if (t.sd)
                {
                    (void) read (t);
                    if (++t.pos >= t.len || --t.left <= 0) t.sd = nullptr;
                }
        }
        // quiescent point: publish what is held, and which version is played
        auto& sn = S.snap;
        const uint64_t s0 = sn.seq.load (std::memory_order_relaxed);
        sn.seq.store (s0 + 1, std::memory_order_relaxed);                // (sequence lock without fences: every data
        for (int k = 0; k < kVoices; ++k)                                 //  store is a release, every load an acquire)
            sn.held[(size_t) k].store (voices[(size_t) k].sd, std::memory_order_release);
        for (int k = 0; k < kTails; ++k)
            sn.held[(size_t) (kVoices + k)].store (tails[(size_t) k].sd, std::memory_order_release);
        sn.playing.store (cur->seq, std::memory_order_release);
        sn.seq.store (s0 + 2, std::memory_order_release);
        ++blocks;
    }
};

struct Message
{
    Shared& S;
    Version edit;                                                         // the editable model's current state
    uint64_t nextSeq = 1, nextId = 1;
    struct Retired { const SampleData* sd; uint64_t lastSeq; };
    std::vector<Retired> retire;                                          // bounded: capacity reserved once
    int capacity;
    long freed = 0, fallbacks = 0, published = 0, retirePeak = 0, replaced = 0, paramEdits = 0, snapshotRetries = 0;
    std::vector<const SampleData*> all;                                   // every live SampleData (for shutdown)
    Message (Shared& s, int cap) : S (s), capacity (cap) { retire.reserve ((size_t) cap); }

    const SampleData* make (int frames)
    {
        auto* sd = new SampleData { nextId, std::vector<float> ((size_t) frames, (float) (nextId % 4096) + 1.0f) };
        ++nextId;
        all.push_back (sd);
        return sd;
    }
    void destroy (const SampleData* sd)
    {
        for (auto& p : all) if (p == sd) { p = all.back(); all.pop_back(); break; }
        delete sd;
        ++freed;
    }
    void drain()
    {
        Version* v;
        while (S.handBack.pop (v)) delete v;
    }
    void publish()
    {
        drain();
        auto* v = new Version (edit);
        v->seq = nextSeq++;
        if (Version* old = S.slot.exchange (v, std::memory_order_acq_rel)) delete old;   // never adopted: retire it here
        ++published;
    }
    bool readSnapshot (uint64_t& playing, std::array<const SampleData*, kSlots>& held)
    {
        auto& sn = S.snap;
        for (int tries = 0; tries < 1000; ++tries)
        {
            const uint64_t a = sn.seq.load (std::memory_order_acquire);
            if (a & 1u) { ++snapshotRetries; continue; }
            for (int k = 0; k < kSlots; ++k) held[(size_t) k] = sn.held[(size_t) k].load (std::memory_order_acquire);
            playing = sn.playing.load (std::memory_order_acquire);
            if (sn.seq.load (std::memory_order_relaxed) == a) return true;
            ++snapshotRetries;
        }
        return false;
    }
    void reclaim()
    {
        uint64_t playing;
        std::array<const SampleData*, kSlots> held;
        if (! readSnapshot (playing, held)) return;
        for (size_t i = 0; i < retire.size();)
        {
            bool inUse = playing <= retire[i].lastSeq;
            for (auto* h : held) inUse = inUse || h == retire[i].sd;
            if (! inUse) { destroy (retire[i].sd); retire[i] = retire.back(); retire.pop_back(); }
            else ++i;
        }
    }
    void replaceSample (int inst, int frames)
    {
        reclaim();
        if ((int) retire.size() >= capacity)                             // bounded: ask the audio to end its oldest reader
        {
            ++fallbacks;
            (void) S.endReaders.push (retire.front().sd);
            return;                                                       // the user's action waits; the audio never does
        }
        const SampleData* old = edit.sample[(size_t) inst];
        edit.sample[(size_t) inst] = make (frames);
        publish();
        retire.push_back ({ old, nextSeq - 2 });                          // the last version that contains 'old'
        retirePeak = std::max (retirePeak, (long) retire.size());
        ++replaced;
    }
    void paramEdit (int inst, float g) { edit.gain[(size_t) inst] = g; publish(); ++paramEdits; }
};

static void printJson (const char* mode, Audio& A, Message& M, double secs, long aliveAfter, long c14 = -1)
{
    std::printf ("{\"c14_old_data_freed_while_its_fade_sounded\":%ld,\"mode\":\"%s\",\"seconds\":%.2f,\"blocks\":%ld,\"samples_read\":%ld,\"reads_of_other_data\":%ld,"
                 "\"published\":%ld,\"replaced\":%ld,\"param_edits\":%ld,\"freed\":%ld,\"retire_peak\":%ld,\"retire_capacity\":%d,"
                 "\"fallbacks\":%ld,\"end_requests\":%ld,\"tails_cut_saturation\":%ld,\"ring_full\":%ld,\"snapshot_retries\":%ld,"
                 "\"audio_allocations\":%ld,\"audio_deallocations\":%ld,\"sample_data_alive_after_shutdown\":%ld}\n",
                 c14, mode, secs, A.blocks, A.samplesRead, A.mismatches, M.published, M.replaced, M.paramEdits, M.freed, M.retirePeak,
                 M.capacity, M.fallbacks, A.endRequests, A.tailsCut, A.ringFull, M.snapshotRetries, gAudioNew.load(),
                 gAudioDelete.load(), aliveAfter);
}

int main (int argc, char** argv)
{
    const char* mode = argc > 1 ? argv[1] : "stress";
    const double secs = argc > 2 ? std::atof (argv[2]) : 3.0;
    const int cap = argc > 3 ? std::atoi (argv[3]) : 128;
    Shared S;
    Message M (S, cap);
    const bool det = std::strcmp (mode, "deterministic") == 0;
    for (int i = 0; i < kInst; ++i)                                       // (deterministic: instrument 0 is 2 s long)
    { M.edit.sample[(size_t) i] = M.make (det && i == 0 ? 96000 : 4800 + 480 * i); M.edit.gain[(size_t) i] = 1.0f; }
    M.edit.seq = 0;
    auto* first = new Version (M.edit);
    Audio A (S, first, 20261210u);

    if (det)
    {
        // C14 at model level: a 400 ms fade of instrument 0 sounds while instrument 0 is replaced in place.
        // Old data reads 1+id(old); the replacement reads 1+id(new). Every sample the tail reads must be old data.
        A.startNote (0, 0);
        for (int b = 0; b < 4; ++b) { tAudio = true; A.block(); tAudio = false; }
        A.relLen = 19200;                                                  // 400 ms at 48 kHz (this fade only)
        A.toTail (A.voices[0]);                                            // note off: a long fade, reading old data
        A.relLen = 96;
        const SampleData* oldSd = A.tails[0].sd;
        M.replaceSample (0, 9600);                                         // replaced in place while the fade sounds
        M.paramEdit (0, 0.5f);                                             // a parameter-only edit: must not end the fade
        long freedWhileFading = 0, fadeBlocks = 0;
        for (int b = 0; b < 200; ++b)
        {
            const SampleData* before = A.tails[0].sd;
            tAudio = true; A.block(); tAudio = false;                      // (random notes also run, as in the stress)
            M.reclaim();
            if (before == oldSd && A.tails[0].sd == oldSd) { freedWhileFading += M.retire.empty() ? 1 : 0; ++fadeBlocks; }
        }
        M.reclaim();
        M.drain();
        for (auto& v : A.voices) v.sd = nullptr;
        for (auto& t : A.tails) t.sd = nullptr;
        delete A.cur;
        while (! M.all.empty()) M.destroy (M.all.back());
        std::printf ("{\"c14_fade_blocks_reading_old_data_after_the_replacement\":%ld,\"expected\":%d}\n", fadeBlocks,
                     19200 / kBlock - 1);
        printJson (mode, A, M, 0.0, (long) M.all.size(), freedWhileFading);
        return (A.mismatches == 0 && freedWhileFading == 0 && fadeBlocks == 19200 / kBlock - 1) ? 0 : 1;
    }

    std::thread audio ([&]
    {
        tAudio = true;
        while (! S.stop.load (std::memory_order_acquire)) A.block();
        tAudio = false;
    });
    std::mt19937 rng (7u);
    std::uniform_int_distribution<int> op (0, 9), ii (0, kInst - 1), fr (480, 96000);
    const auto t0 = std::chrono::steady_clock::now();
    double el = 0;
    while ((el = std::chrono::duration<double> (std::chrono::steady_clock::now() - t0).count()) < secs)
    {
        if (op (rng) < 7) M.replaceSample (ii (rng), fr (rng));
        else M.paramEdit (ii (rng), 0.25f + 0.05f * (float) op (rng));
        std::this_thread::sleep_for (std::chrono::microseconds (200));
    }
    S.stop.store (true, std::memory_order_release);
    audio.join();
    // shutdown: the audio has stopped; the message thread frees every version and every sample
    M.drain();
    if (Version* v = S.slot.exchange (nullptr)) delete v;
    for (auto& v : A.voices) v.sd = nullptr;
    for (auto& t : A.tails) t.sd = nullptr;
    delete A.cur;
    while (! M.all.empty()) M.destroy (M.all.back());
    M.retire.clear();
    printJson (mode, A, M, el, (long) M.all.size());
    return (A.mismatches == 0 && gAudioNew.load() == 0 && gAudioDelete.load() == 0 && A.ringFull == 0) ? 0 : 1;
}
