// e2_call.cpp: one endpoint of a REAL two-laptop call for E2. It is duplex_call.cpp (crosschip/m1_mohammed/06_m1_e2_call)
// with the controller's settings added; with the old options it behaves exactly as duplex_call.
// New in e2_call:
//   * A1 / A2 options of algorithm_enhancements/A1_keyframe_qp/scripts/duplex_bench.cpp: --qp-i-offset, --qp-ltr-offset,
//     --ltr-period, --ltr-recovery-period (same QP planner, so the I-frame QP is set exactly as in E1);
//   * several settings in one call (--setting, repeatable) and a switching plan (--plan "0:s540,40:s720g,..."): the
//     plan is keyed on the frame of the input clip, so it repeats every time the clip loops, as the controller's
//     decisions do. At a switch the sender moves to that setting's encoder and forces an I-frame; every packet carries
//     the setting's number, so the receiver decodes it with its own decoder for that setting (same list on both sides);
//   * every encoder and decoder is loaded and warmed before the call starts, so a switch never waits for a model load;
//   * frames.csv gains the columns setting and qp; run.txt lists the settings, the plan and the number of switches.
//   --setting "name|bundles dir|WxH|input nv12|enc cu|dec cu|qp I offset|ltr period|ltr recovery period"  (-1 = model default)
// Original description of duplex_call.cpp follows.
// duplex_call.cpp: one endpoint of a REAL two-laptop call for E2 (DuplexNVC plan, section 8).
// Built from baseline/common/code/duplex_bench.cpp: the codec calls, the pacing, the dropped-frame rule and the
// frames.csv format are the same, so analyze_run.py reads a call run exactly like a bench run. What is new:
//   * the encoder's access units go to the other laptop over UDP (fragments of <= --mtu bytes) instead of staying
//     in memory, and the decoder decodes what arrives from the other laptop instead of a stored incoming stream;
//   * every packet carries a send time and echoes the last time stamp it received, so each side measures the
//     round trip and the clock offset to the peer (NTP-style) and can correct one-way delays (clock.csv);
//   * lost and incomplete frames are counted; a frame that arrives after a gap is still given to the decoder, so
//     the decoder's own recovery (fail until the next I-frame) is what the log shows;
//   * one thread receives and time-stamps packets on arrival, a second decodes, so a busy decoder never delays a
//     time stamp (the round trip and network time are not inflated by decoding).
// Usage (the same on both laptops, each with the other's address):
//   duplex_call --peer 192.168.1.20 --port 5600 --input cam.nv12 --size 640x360 --qp 26 --iframe-period 64
//               --bundles <dir> --enc-cu npu --dec-cu npu --fps 30 --seconds 60 --out-dir <dir> [--mtu 1200]
//               [--listen-port 5600] [--start-at <epoch seconds>]
// Loopback test on one Mac: two processes with --peer 127.0.0.1, --port 5601 --listen-port 5600 and the reverse.
// Output: frames.csv (E rows: sent frames; D rows: received+decoded frames), clock.csv (rtt, offset), received.aus
// and received.mlvc (what arrived, in decode order, for an offline decode with `mlvc decode`), run.txt.
// NOT compiled in the cloud session that wrote it: build it with ./m1_call_build and run the loopback test first.
#include <libmlvc/libmlvc.hpp>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <condition_variable>
#include <cstring>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <optional>
#include <string>
#include <thread>
#include <vector>

using namespace libmlvc;
using Clock = std::chrono::steady_clock;
namespace fs = std::filesystem;

struct Args {
    std::string peer = "127.0.0.1";
    int port = 5600, listenPort = -1;
    std::string input;
    int width = 640, height = 360;
    std::string outDir = "call";
    std::string bundles;
    std::string encCu = "npu", decCu = "npu";
    int qp = 26;
    int iframePeriod = 64;
    double fps = 30.0;
    double deadlineMs = 0.0;
    int seconds = 60;
    int warmupFrames = 64;
    int mtu = 1200;
    double startAt = 0.0;  // epoch seconds; 0 = start 2 s after launch
    int qpIOffset = 0, qpLtrOffset = 0, ltrPeriod = -1, ltrRecoveryPeriod = -1;  // single-setting form
    std::vector<std::string> settingSpecs;  // --setting, repeatable
    std::string plan;                       // --plan "srcframe:name,..."
};

struct Setting {
    std::string name, bundles, input, encCu = "npu", decCu = "npu";
    int width = 640, height = 360;
    int qpIOffset = 0, qpLtrOffset = 0, ltrPeriod = -1, ltrRecoveryPeriod = -1;
};

static std::vector<std::string> Split(const std::string& s, char c)
{
    std::vector<std::string> out; std::string cur;
    for (char ch : s) { if (ch == c) { out.push_back(cur); cur.clear(); } else cur += ch; }
    out.push_back(cur);
    return out;
}

static Args ParseArgs(int argc, char** argv)
{
    Args a;
    for (int i = 1; i + 1 < argc; i += 2) {
        std::string k = argv[i], v = argv[i + 1];
        if (k == "--peer") a.peer = v;
        else if (k == "--port") a.port = std::stoi(v);
        else if (k == "--listen-port") a.listenPort = std::stoi(v);
        else if (k == "--input") a.input = v;
        else if (k == "--size") std::sscanf(v.c_str(), "%dx%d", &a.width, &a.height);
        else if (k == "--out-dir") a.outDir = v;
        else if (k == "--bundles") a.bundles = v;
        else if (k == "--enc-cu") a.encCu = v;
        else if (k == "--dec-cu") a.decCu = v;
        else if (k == "--qp") a.qp = std::stoi(v);
        else if (k == "--iframe-period") a.iframePeriod = std::stoi(v);
        else if (k == "--fps") a.fps = std::stod(v);
        else if (k == "--deadline-ms") a.deadlineMs = std::stod(v);
        else if (k == "--seconds") a.seconds = std::stoi(v);
        else if (k == "--warmup-frames") a.warmupFrames = std::stoi(v);
        else if (k == "--mtu") a.mtu = std::stoi(v);
        else if (k == "--start-at") a.startAt = std::stod(v);
        else if (k == "--qp-i-offset") a.qpIOffset = std::stoi(v);
        else if (k == "--qp-ltr-offset") a.qpLtrOffset = std::stoi(v);
        else if (k == "--ltr-period") a.ltrPeriod = std::stoi(v);
        else if (k == "--ltr-recovery-period") a.ltrRecoveryPeriod = std::stoi(v);
        else if (k == "--setting") a.settingSpecs.push_back(v);
        else if (k == "--plan") a.plan = v;
        else { std::cerr << "unknown option " << k << "\n"; std::exit(2); }
    }
    if (a.settingSpecs.empty() && (a.input.empty() || a.bundles.empty())) {
        std::cerr << "usage: duplex_call --peer <ip> --port <p> --input cam.nv12 --size WxH --bundles <dir> [options]\n";
        std::exit(2);
    }
    if (a.listenPort < 0) a.listenPort = a.port;
    if (a.deadlineMs <= 0.0) a.deadlineMs = a.fps > 0 ? 1000.0 / a.fps : 33.333;
    if (a.fps <= 0) { std::cerr << "a call must be paced: --fps > 0\n"; std::exit(2); }
    return a;
}

// ---------- packet format (little-endian, 44 bytes) ----------
#pragma pack(push, 1)
struct PktHdr {
    uint32_t magic;      // 'DNVC'
    uint32_t frame;      // sequence number of the access unit: 0 = the warm-up IDR, 1, 2, ... for every frame actually
                         // encoded (frames the sender drops are never numbered, so a gap means a frame lost in the
                         // network); 0xFFFFFFFF = bye
    uint16_t frag, nfrag;
    uint32_t len;        // whole access unit in bytes
    uint64_t sendUs;     // sender's system clock at send, epoch microseconds (t1 / t3)
    uint64_t echoT1Us;   // sendUs of the last packet this side received from the peer (0 = none yet)
    uint64_t echoT2Us;   // this side's clock when that packet arrived
    uint8_t frameType;   // 0 I, 1 P, 2 LTR recovery
    uint8_t setting;     // e2_call: index of the sender's setting (0 in duplex_call, where this byte was padding)
    uint8_t pad[2];
};
#pragma pack(pop)
static_assert(sizeof(PktHdr) == 44, "packet header size");
static const uint32_t MAGIC = 0x43564E44;  // "DNVC"
static const uint32_t BYE = 0xFFFFFFFFu;

static uint64_t NowUs()
{
    return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count());
}

// ---------- I/O helpers (as in duplex_bench) ----------
static std::vector<std::vector<std::byte>> LoadNv12(const std::string& path, int w, int h)
{
    const size_t frameBytes = static_cast<size_t>(w) * h * 3 / 2;
    std::ifstream f(path, std::ios::binary);
    if (!f) { std::cerr << "cannot open " << path << "\n"; std::exit(1); }
    std::vector<std::vector<std::byte>> frames;
    while (true) {
        std::vector<std::byte> buf(frameBytes);
        if (!f.read(reinterpret_cast<char*>(buf.data()), static_cast<std::streamsize>(frameBytes))) break;
        frames.push_back(std::move(buf));
    }
    if (frames.empty()) { std::cerr << "no complete frames in " << path << "\n"; std::exit(1); }
    return frames;
}

static void WriteAusAndMlvc(const std::string& stem, const std::vector<std::vector<std::byte>>& aus)
{
    std::ofstream a(stem + ".aus", std::ios::binary), m(stem + ".mlvc", std::ios::binary);
    for (const auto& au : aus) {
        uint32_t n = static_cast<uint32_t>(au.size());
        a.write(reinterpret_cast<const char*>(&n), 4);
        a.write(reinterpret_cast<const char*>(au.data()), n);
        m.write(reinterpret_cast<const char*>(au.data()), n);
    }
}

// ---------- A1: QP per frame role (copied from A1's duplex_bench.cpp) ----------
// libmlvc tells the type of the next frame (GetNextFrameInfo) but not whether internal LTR marking will store it, so
// the marking rule of libmlvc (reference_manager.cpp, LtrBranch::UpdateFrameMarking, internal mode, one temporal
// layer) is mirrored here. With both offsets 0 every frame gets --qp: bitstreams are identical to duplex_call's.
struct QpPlanner {
    int base = 26, dI = 0, dL = 0;
    EncoderConfig cfg{};
    bool rootSet = false;
    int counter = 0, depth = 0;
    struct Out { int qp; int type; bool ltr; int idx; };
    Out Next(const MlvcEncoder& enc, bool force = false)
    {
        auto info = enc.GetNextFrameInfo(EncodeParams{ .qp = QpParams(base), .forceIdr = force });
        const FrameType t = info ? info->frameType : FrameType::I_FRAME;
        const int idx = info ? info->frameIdx : 0;
        const bool isI = t == FrameType::I_FRAME, isRec = t == FrameType::LTR_RECOVERY;
        if (isI) { rootSet = false; counter = 0; depth = 0; }  // libmlvc resets its LTR state on an I-frame
        bool marked = false;
        if (cfg.ltrMode == LtrMode::INTERNAL && cfg.ltrPeriod > 0) {
            const int thr = cfg.ltrPeriod * cfg.ltrRecoveryPeriod;
            if (isRec && thr > 0 && rootSet && depth >= thr) { rootSet = false; depth = 0; counter = 0; }  // new branch
            const bool root = thr > 0 && !rootSet && idx >= cfg.ltrStartIdx;
            const bool inBranch = !root && (isRec || idx == 0 || counter >= cfg.ltrPeriod);
            if (root || inBranch) { marked = true; counter = 0; if (root) rootSet = true; }
            ++depth; ++counter;
        }
        int q = base + (isI ? dI : (marked ? dL : 0));
        q = std::clamp(q, 0, 51);
        return { q, static_cast<int>(t), marked, idx };
    }
};

static std::vector<Setting> ParseSettings(const Args& a)
{
    std::vector<Setting> out;
    if (a.settingSpecs.empty()) {  // the old single-setting form
        Setting s; s.name = "main"; s.bundles = a.bundles; s.input = a.input; s.encCu = a.encCu; s.decCu = a.decCu;
        s.width = a.width; s.height = a.height; s.qpIOffset = a.qpIOffset; s.qpLtrOffset = a.qpLtrOffset;
        s.ltrPeriod = a.ltrPeriod; s.ltrRecoveryPeriod = a.ltrRecoveryPeriod;
        out.push_back(s);
        return out;
    }
    for (const auto& spec : a.settingSpecs) {
        const auto f = Split(spec, '|');
        if (f.size() != 9) { std::cerr << "--setting needs 9 fields separated by |: " << spec << "\n"; std::exit(2); }
        Setting s; s.name = f[0]; s.bundles = f[1]; s.input = f[3]; s.encCu = f[4]; s.decCu = f[5];
        if (std::sscanf(f[2].c_str(), "%dx%d", &s.width, &s.height) != 2) { std::cerr << "bad size in " << spec << "\n"; std::exit(2); }
        s.qpIOffset = std::stoi(f[6]); s.ltrPeriod = std::stoi(f[7]); s.ltrRecoveryPeriod = std::stoi(f[8]);
        s.qpLtrOffset = a.qpLtrOffset;
        out.push_back(s);
    }
    if (out.size() > 200) { std::cerr << "too many settings\n"; std::exit(2); }
    return out;
}

// plan: (first frame of the input clip, setting index), sorted; empty plan = setting 0 throughout
static std::vector<std::pair<long, int>> ParsePlan(const std::string& plan, const std::vector<Setting>& S)
{
    std::vector<std::pair<long, int>> p;
    if (plan.empty()) { p.push_back({ 0, 0 }); return p; }
    for (const auto& item : Split(plan, ',')) {
        const auto kv = Split(item, ':');
        if (kv.size() != 2) { std::cerr << "bad plan item " << item << "\n"; std::exit(2); }
        int idx = -1;
        for (size_t i = 0; i < S.size(); ++i) if (S[i].name == kv[1]) idx = static_cast<int>(i);
        if (idx < 0) { std::cerr << "plan names an unknown setting " << kv[1] << "\n"; std::exit(2); }
        p.push_back({ std::stol(kv[0]), idx });
    }
    std::sort(p.begin(), p.end());
    if (p.front().first != 0) { std::cerr << "the plan must start at frame 0\n"; std::exit(2); }
    return p;
}

static MlvcManager MakeManager(const std::string& bundles, const std::string& cuName)
{
    ComputeUnit cu = cuName == "npu" ? ComputeUnit::NPU : cuName == "gpu" ? ComputeUnit::GPU
                   : cuName == "cpu" ? ComputeUnit::CPU : ComputeUnit::AUTO;
    ManagerParams p{};
    p.computeUnit = cu;
    auto m = MlvcManager::CreateFromDirectory(p, bundles);
    if (!m) { std::cerr << "manager init failed: " << m.error().message() << "\n"; std::exit(1); }
    std::cerr << "manager: " << bundles << " requested=" << ComputeUnitToString(cu)
              << " resolved=" << ComputeUnitToString(m->GetInfo().computeUnit) << "\n";
    return m.value();
}

static MlvcEncoder MakeEncoder(const MlvcManager& m, const Args& a, const Setting& s, QpPlanner& plan)
{
    const auto version = m.GetAvailableVersions().front();
    auto cfg = m.GetDefaultEncoderConfig(version);
    if (!cfg) { std::cerr << "config failed\n"; std::exit(1); }
    std::cerr << "[" << s.name << "] model " << version.ToString() << " default iframe_period=" << cfg->iframePeriod
              << " -> using " << a.iframePeriod << "\n";
    cfg->SetSize(s.width, s.height);
    cfg->iframePeriod = a.iframePeriod;
    if (s.ltrPeriod >= 0) cfg->ltrPeriod = s.ltrPeriod;
    if (s.ltrRecoveryPeriod >= 0) cfg->ltrRecoveryPeriod = s.ltrRecoveryPeriod;
    plan = QpPlanner{};
    plan.base = a.qp; plan.dI = s.qpIOffset; plan.dL = s.qpLtrOffset; plan.cfg = cfg.value();
    std::cerr << "[" << s.name << "] ltr: start=" << cfg->ltrStartIdx << " period=" << cfg->ltrPeriod << " slots="
              << cfg->ltrNumSlots << " recovery=" << cfg->ltrRecoveryPeriod << "  qp offsets: I " << s.qpIOffset
              << ", LTR " << s.qpLtrOffset << "\n";
    auto e = m.CreateEncoder(cfg.value());
    if (!e) { std::cerr << "encoder failed: " << e.error().message() << "\n"; std::exit(1); }
    return std::move(e.value());
}

// ---------- per-frame record: duplex_bench's columns plus the network columns ----------
struct Rec {
    char dir;
    long k, src;
    double schedMs, startMs, endMs, inferMs, totalMs;
    int frameType;
    size_t bytes;
    int ok;
    int pkts = 0;          // fragments sent (E) or received (D)
    uint64_t sendUs = 0;   // E: last fragment sent; D: peer's send time of this frame (its clock)
    uint64_t firstUs = 0;  // D: first fragment arrived (this clock)
    uint64_t lastUs = 0;   // D: last fragment arrived = frame complete
    long lostBefore = 0;   // D: frames of the peer that never completed before this one
    int setting = 0;       // E: setting used; D: setting the peer used (packet header)
    int qp = -1;           // E: QP of the frame (A1 planner); D: -1
};

static void WriteCsv(const std::string& path, const std::vector<Rec>& recs, const Args& a)
{
    std::ofstream f(path);
    f << "dir,slot,src,sched_ms,start_ms,end_ms,service_ms,latency_ms,late,infer_ms,call_ms,frame_type,bytes,ok,warmup,"
         "pkts,send_us,first_recv_us,complete_recv_us,lost_before,setting,qp\n";
    for (const auto& r : recs) {
        const double latency = r.endMs - r.schedMs;
        const bool late = latency > a.deadlineMs;
        f << r.dir << ',' << r.k << ',' << r.src << ',' << r.schedMs << ',' << r.startMs << ',' << r.endMs << ','
          << (r.endMs - r.startMs) << ',' << latency << ',' << late << ',' << r.inferMs << ',' << r.totalMs << ','
          << r.frameType << ',' << r.bytes << ',' << r.ok << ',' << (r.k < a.warmupFrames) << ','
          << r.pkts << ',' << r.sendUs << ',' << r.firstUs << ',' << r.lastUs << ',' << r.lostBefore << ','
          << r.setting << ',' << r.qp << '\n';
    }
}

static double Ms(Clock::time_point t, Clock::time_point t0)
{
    return std::chrono::duration<double, std::milli>(t - t0).count();
}

int main(int argc, char** argv)
{
    const Args a = ParseArgs(argc, argv);
    fs::create_directories(a.outDir);
    const auto period = std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double, std::milli>(1000.0 / a.fps));

    // ---- socket ----
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) { perror("socket"); return 1; }
    int one = 1;
    setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    int buf = 4 << 20;
    setsockopt(sock, SOL_SOCKET, SO_RCVBUF, &buf, sizeof(buf));
    setsockopt(sock, SOL_SOCKET, SO_SNDBUF, &buf, sizeof(buf));
    timeval tv{ 0, 100000 };  // 100 ms receive timeout so the receiver can notice the end of the run
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    sockaddr_in me{};
    me.sin_family = AF_INET; me.sin_addr.s_addr = htonl(INADDR_ANY); me.sin_port = htons(static_cast<uint16_t>(a.listenPort));
    if (bind(sock, reinterpret_cast<sockaddr*>(&me), sizeof(me)) < 0) { perror("bind"); return 1; }
    sockaddr_in peer{};
    peer.sin_family = AF_INET; peer.sin_port = htons(static_cast<uint16_t>(a.port));
    if (inet_pton(AF_INET, a.peer.c_str(), &peer.sin_addr) != 1) { std::cerr << "bad peer address " << a.peer << "\n"; return 1; }

    // ---- codec: one encoder and one decoder per setting, all loaded before the call ----
    const std::vector<Setting> S = ParseSettings(a);
    const auto plan = ParsePlan(a.plan, S);
    std::vector<std::vector<std::vector<std::byte>>> frames;
    for (const auto& st : S) frames.push_back(LoadNv12(st.input, st.width, st.height));
    const long clipLen = static_cast<long>(frames[0].size());
    for (size_t i = 1; i < S.size(); ++i)
        if (static_cast<long>(frames[i].size()) != clipLen) {
            std::cerr << "setting " << S[i].name << " has " << frames[i].size() << " input frames, setting " << S[0].name
                      << " has " << clipLen << ": the inputs must be the same clip at different sizes\n";
            return 1;
        }
    auto settingAt = [&](long src) {
        int s = plan.front().second;
        for (const auto& [f, idx] : plan) if (f <= src) s = idx; else break;
        return s;
    };
    std::map<std::string, MlvcManager> managers;
    auto getManager = [&](const std::string& bundles, const std::string& cu) -> MlvcManager& {
        const std::string key = bundles + "|" + cu;
        auto it = managers.find(key);
        if (it == managers.end()) it = managers.emplace(key, MakeManager(bundles, cu)).first;
        return it->second;
    };
    std::vector<QpPlanner> planners(S.size());
    std::vector<MlvcEncoder> encs;
    std::vector<MlvcDecoder> decs;
    for (size_t i = 0; i < S.size(); ++i) {
        encs.push_back(MakeEncoder(getManager(S[i].bundles, S[i].encCu), a, S[i], planners[i]));
        auto d = getManager(S[i].bundles, S[i].decCu).CreateDecoder();
        if (!d) { std::cerr << "decoder failed for " << S[i].name << "\n"; return 1; }
        decs.push_back(std::move(d.value()));
    }

    // Pre-warm the encoder (the first call initialises the model); the first IDR is sent at slot -1 so the peer's
    // decoder can start from it. The decoder is warmed by the peer's first frame.
    std::vector<Rec> sendRecs, recvRecs;
    std::vector<std::vector<std::byte>> received;
    std::vector<std::vector<std::byte>> outAus;
    std::atomic<uint64_t> lastRxSendUs{ 0 }, lastRxArriveUs{ 0 };  // for the NTP-style echo
    std::mutex clockMu;
    std::vector<std::array<double, 3>> clockRows;                 // t4 epoch s, rtt ms, offset ms (peer - me)
    long dropped = 0, lostFrames = 0, incomplete = 0, failures = 0;

    const size_t payloadMax = static_cast<size_t>(a.mtu) - sizeof(PktHdr);
    auto sendAu = [&](uint32_t frame, const std::vector<std::byte>& au, uint8_t ft, uint8_t set) -> std::pair<int, uint64_t> {
        const uint32_t nfrag = static_cast<uint32_t>((au.size() + payloadMax - 1) / payloadMax);
        std::vector<char> pkt(sizeof(PktHdr) + payloadMax);
        uint64_t last = 0;
        for (uint32_t i = 0; i < std::max<uint32_t>(nfrag, 1); ++i) {
            PktHdr h{};
            h.magic = MAGIC; h.frame = frame; h.frag = static_cast<uint16_t>(i); h.nfrag = static_cast<uint16_t>(std::max<uint32_t>(nfrag, 1));
            h.len = static_cast<uint32_t>(au.size()); h.frameType = ft; h.setting = set;
            h.echoT1Us = lastRxSendUs.load(); h.echoT2Us = lastRxArriveUs.load();
            const size_t off = i * payloadMax, n = std::min(payloadMax, au.size() - off);
            h.sendUs = last = NowUs();
            std::memcpy(pkt.data(), &h, sizeof(h));
            if (n) std::memcpy(pkt.data() + sizeof(h), au.data() + off, n);
            sendto(sock, pkt.data(), sizeof(h) + n, 0, reinterpret_cast<sockaddr*>(&peer), sizeof(peer));
        }
        return { static_cast<int>(std::max<uint32_t>(nfrag, 1)), last };
    };

    // Warm every setting: each encoder encodes the clip's first frame (an I-frame) and this side's decoder for the
    // same setting decodes it, so every model is loaded before the call. The warm-up I-frame of the setting the plan
    // starts with is sent as sequence number 0 (as in duplex_call); the others are only for loading.
    const int first = settingAt(0);
    std::vector<double> encInitMs(S.size()), decInitMs(S.size());
    for (size_t i = 0; i < S.size(); ++i) {
        const auto s = Clock::now();
        const auto pl = planners[i].Next(encs[i]);
        auto r = encs[i].Encode(Nv12FrameView(S[i].width, S[i].height, frames[i][0]), EncodeParams{ .qp = QpParams(pl.qp) });
        encInitMs[i] = Ms(Clock::now(), s);
        std::cerr << "[" << S[i].name << "] encoder first-frame (init) ms: " << encInitMs[i] << (r ? "" : " FAILED") << "\n";
        if (!r) { std::cerr << "the encoder could not encode the first frame\n"; return 1; }
        std::vector<std::byte> au(r->bitStream.begin(), r->bitStream.end());
        const auto s2 = Clock::now();
        auto dr = decs[i].Decode(au);
        decInitMs[i] = Ms(Clock::now(), s2);
        std::cerr << "[" << S[i].name << "] decoder first-frame (init) ms: " << decInitMs[i] << (dr ? "" : " FAILED") << "\n";
        if (!dr) { std::cerr << "the decoder could not decode this side's own first frame\n"; return 1; }
        if (static_cast<int>(i) == first) {
            outAus.push_back(au);
            Rec rec{ 'E', -1, 0, 0, 0, 0, 0, 0, static_cast<int>(r->info.frameType), au.size(), 1 };
            rec.setting = first; rec.qp = pl.qp;
            sendRecs.push_back(rec);  // sent at t0, below, so that the peer is listening
        }
    }
    long switches = 0;

    // ---- start time: shared (--start-at) or 2 s from now ----
    Clock::time_point t0;
    double t0EpochMs;
    if (a.startAt > 0) {
        const double waitS = a.startAt - NowUs() / 1e6;
        if (waitS < 0) { std::cerr << "--start-at is in the past\n"; return 1; }
        t0 = Clock::now() + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(waitS));
        t0EpochMs = a.startAt * 1000.0;
    } else {
        t0 = Clock::now() + std::chrono::seconds(2);
        t0EpochMs = NowUs() / 1000.0 + 2000.0;
    }
    const auto tEnd = t0 + std::chrono::seconds(a.seconds);
    std::atomic<bool> peerDone{ false };
    std::cerr << "call: peer " << a.peer << ":" << a.port << ", listening on " << a.listenPort << ", start in "
              << Ms(t0, Clock::now()) / 1000.0 << " s\n";

    // ---- sender: the camera delivers frame k at t0 + k*period; missed frames are dropped (as in duplex_bench) ----
    auto sendLoop = [&] {
        std::this_thread::sleep_until(t0 - std::chrono::milliseconds(50));
        {   // the warm-up IDR is sequence number 0
            auto [n, t] = sendAu(0u, outAus[0], static_cast<uint8_t>(sendRecs[0].frameType), static_cast<uint8_t>(first));
            sendRecs[0].pkts = n; sendRecs[0].sendUs = t;
        }
        uint32_t seq = 1;
        long k = 0;
        int cur = first;
        while (true) {
            auto now = Clock::now();
            if (now > t0 + period) {
                const long newest = static_cast<long>((now - t0) / period);
                if (newest > k) { dropped += newest - k; k = newest; }
            }
            const auto sched = t0 + k * period;
            if (sched >= tEnd) break;
            std::this_thread::sleep_until(sched);
            const long src = k % clipLen;
            const int si = settingAt(src);
            const bool force = si != cur;  // a switch: the new setting starts with an I-frame
            if (force) { cur = si; ++switches; }
            Rec r{ 'E', k, src, Ms(sched, t0), 0, 0, 0, 0, 0, 0, 0 };
            r.setting = si;
            const auto s = Clock::now();
            MlvcEncoder& enc = encs[si];
            const auto pl = planners[si].Next(enc, force);
            r.qp = pl.qp;
            auto res = enc.Encode(Nv12FrameView(S[si].width, S[si].height, frames[si][src]),
                                  EncodeParams{ .qp = QpParams(pl.qp), .forceIdr = force });
            r.startMs = Ms(s, t0);
            r.ok = static_cast<bool>(res);
            if (res) {
                r.frameType = static_cast<int>(res->info.frameType);
                r.bytes = res->bitStream.size();
                outAus.emplace_back(res->bitStream.begin(), res->bitStream.end());
                auto [n, t] = sendAu(seq++, outAus.back(), static_cast<uint8_t>(r.frameType), static_cast<uint8_t>(si));
                r.pkts = n; r.sendUs = t;
            }
            r.endMs = Ms(Clock::now(), t0);  // end = encoded AND handed to the network
            r.inferMs = enc.GetStats().inference.LatestMs();
            r.totalMs = enc.GetStats().total.LatestMs();
            sendRecs.push_back(r);
            ++k;
        }
        std::vector<std::byte> empty;
        for (int i = 0; i < 5; ++i) { sendAu(BYE, empty, 0, 0); std::this_thread::sleep_for(std::chrono::milliseconds(20)); }
    };

    // ---- receiver: reassemble, decode in arrival order, count gaps ----
    // ---- receiver, part 1: the network thread reads every packet the moment it arrives, stamps it, reassembles the
    //      frames and hands complete ones to the decoder thread. A busy decoder therefore never delays a time stamp, so
    //      the round trip, the clock offset and the network time are measured on arrival, not after a decode. ----
    struct Ready { int64_t id = 0; std::vector<std::byte> data; uint32_t nfrag = 0; uint64_t firstUs = 0, lastUs = 0, sendUs = 0; uint8_t ft = 0; long lostBefore = 0; uint8_t set = 0; };
    std::deque<Ready> readyQ;
    std::mutex qMu;
    std::condition_variable qCv;
    bool netDone = false;
    auto netLoop = [&] {
        struct Pending { std::vector<std::byte> data; std::vector<bool> got; uint32_t have = 0, nfrag = 0; uint64_t firstUs = 0, sendUs = 0; uint8_t ft = 0, set = 0; };
        std::map<int64_t, Pending> pending;  // sequence number -> fragments
        int64_t lastComplete = -1;           // the first frame expected is sequence number 0
        std::vector<char> pkt(65536);
        const auto hardEnd = tEnd + std::chrono::seconds(3);
        while (!peerDone.load() && Clock::now() < hardEnd) {
            sockaddr_in from{}; socklen_t fl = sizeof(from);
            const ssize_t n = recvfrom(sock, pkt.data(), pkt.size(), 0, reinterpret_cast<sockaddr*>(&from), &fl);
            if (n < static_cast<ssize_t>(sizeof(PktHdr))) continue;
            const uint64_t arrive = NowUs();
            PktHdr h; std::memcpy(&h, pkt.data(), sizeof(h));
            if (h.magic != MAGIC) continue;
            lastRxSendUs.store(h.sendUs); lastRxArriveUs.store(arrive);
            if (h.echoT1Us) {  // NTP: t1 = echoT1 (my send), t2 = echoT2 (peer arrive), t3 = h.sendUs (peer send), t4 = arrive
                const double rtt = (static_cast<double>(arrive) - static_cast<double>(h.echoT1Us)) - (static_cast<double>(h.sendUs) - static_cast<double>(h.echoT2Us));
                const double off = ((static_cast<double>(h.echoT2Us) - static_cast<double>(h.echoT1Us)) + (static_cast<double>(h.sendUs) - static_cast<double>(arrive))) / 2.0;
                std::lock_guard<std::mutex> g(clockMu);
                if (clockRows.empty() || arrive - static_cast<uint64_t>(clockRows.back()[0] * 1e6) > 100000)  // at most 10 rows per second
                    clockRows.push_back({ arrive / 1e6, rtt / 1000.0, off / 1000.0 });
            }
            if (h.frame == BYE) { peerDone.store(true); break; }
            const int64_t id = static_cast<int64_t>(h.frame);
            if (id <= lastComplete) continue;  // a late fragment of a frame already complete or given up
            auto& p = pending[id];
            if (p.nfrag == 0) { p.nfrag = h.nfrag; p.data.resize(h.len); p.got.assign(h.nfrag, false); p.firstUs = arrive; p.sendUs = h.sendUs; p.ft = h.frameType; p.set = h.setting; }
            if (h.frag < p.nfrag && !p.got[h.frag]) {
                const size_t off = static_cast<size_t>(h.frag) * payloadMax, len = static_cast<size_t>(n) - sizeof(PktHdr);
                if (off + len <= p.data.size()) std::memcpy(p.data.data() + off, pkt.data() + sizeof(PktHdr), len);
                p.got[h.frag] = true; ++p.have;
            }
            if (p.have < p.nfrag) continue;
            // complete: give up on older incomplete frames, hand this one to the decoder
            long gaveUp = 0;
            for (auto it = pending.begin(); it != pending.end();) {
                if (it->first < id) { ++gaveUp; it = pending.erase(it); } else break;
            }
            incomplete += gaveUp;
            // frames of the peer between the last complete one and this one that never arrived at all
            const long lost = static_cast<long>(std::max<int64_t>(0, id - lastComplete - 1 - gaveUp));
            lostFrames += lost + gaveUp;
            Pending fr = std::move(pending[id]); pending.erase(id);
            {
                std::lock_guard<std::mutex> g(qMu);
                readyQ.push_back(Ready{ id, std::move(fr.data), fr.nfrag, fr.firstUs, arrive, fr.sendUs, fr.ft, lost + gaveUp, fr.set });
            }
            qCv.notify_one();
            lastComplete = id;
        }
        { std::lock_guard<std::mutex> g(qMu); netDone = true; }
        qCv.notify_one();
    };

    // ---- receiver, part 2: the decoder thread decodes complete frames in order. "Due" is the moment the frame was
    //      complete (its last fragment arrived), so latency = waiting behind earlier frames + decoding. ----
    auto decLoop = [&] {
        long slot = 0;
        while (true) {
            Ready fr;
            {
                std::unique_lock<std::mutex> lk(qMu);
                qCv.wait(lk, [&] { return !readyQ.empty() || netDone; });
                if (readyQ.empty()) break;
                fr = std::move(readyQ.front());
                readyQ.pop_front();
            }
            const double dueMs = static_cast<double>(fr.lastUs) / 1000.0 - t0EpochMs;
            Rec r{ 'D', slot++, static_cast<long>(fr.id), dueMs, 0, 0, 0, 0, 0, 0, 0 };
            r.setting = fr.set;
            if (fr.set >= decs.size()) {  // the peer uses a setting this side does not have: not decodable
                r.startMs = r.endMs = Ms(Clock::now(), t0); r.ok = 0; r.frameType = fr.ft; ++failures;
                r.bytes = fr.data.size(); r.pkts = static_cast<int>(fr.nfrag);
                r.sendUs = fr.sendUs; r.firstUs = fr.firstUs; r.lastUs = fr.lastUs; r.lostBefore = fr.lostBefore;
                recvRecs.push_back(r); received.push_back(std::move(fr.data));
                continue;
            }
            MlvcDecoder& dec = decs[fr.set];
            const auto s = Clock::now();
            auto res = dec.Decode(fr.data);
            const auto e = Clock::now();
            r.startMs = Ms(s, t0); r.endMs = Ms(e, t0);
            r.ok = static_cast<bool>(res);
            if (res) r.frameType = static_cast<int>(res->info.frameType); else { r.frameType = fr.ft; ++failures; }
            r.bytes = fr.data.size(); r.pkts = static_cast<int>(fr.nfrag);
            r.sendUs = fr.sendUs; r.firstUs = fr.firstUs; r.lastUs = fr.lastUs; r.lostBefore = fr.lostBefore;
            r.inferMs = dec.GetStats().inference.LatestMs();
            r.totalMs = dec.GetStats().total.LatestMs();
            recvRecs.push_back(r);
            received.push_back(std::move(fr.data));
        }
    };

    std::thread ts(sendLoop), tn(netLoop), td(decLoop);
    ts.join(); tn.join(); td.join();

    std::vector<Rec> all(sendRecs);
    all.insert(all.end(), recvRecs.begin(), recvRecs.end());
    WriteCsv(a.outDir + "/frames.csv", all, a);
    WriteAusAndMlvc(a.outDir + "/outgoing", outAus);
    WriteAusAndMlvc(a.outDir + "/received", received);
    {
        std::ofstream c(a.outDir + "/clock.csv");
        c << "t4_epoch_s,rtt_ms,offset_ms\n";
        c.precision(6);
        for (const auto& r : clockRows) c << std::fixed << r[0] << ',' << r[1] << ',' << r[2] << '\n';
    }
    double rttMed = NAN, offMed = NAN;
    if (!clockRows.empty()) {
        std::vector<double> v, o;
        for (const auto& r : clockRows) { v.push_back(r[1]); o.push_back(r[2]); }
        std::sort(v.begin(), v.end()); std::sort(o.begin(), o.end());
        rttMed = v[v.size() / 2]; offMed = o[o.size() / 2];
    }
    std::ofstream meta(a.outDir + "/run.txt");
    meta.precision(15);
    meta << "t0_epoch_ms=" << t0EpochMs << "\n";
    meta << "mode=call\nsize=" << S[first].width << "x" << S[first].height << "\nqp=" << a.qp << "\niframe_period=" << a.iframePeriod
         << "\nfps=" << a.fps << "\ndeadline_ms=" << a.deadlineMs << "\nseconds=" << a.seconds << "\nenc_cu=" << S[first].encCu
         << "\ndec_cu=" << S[first].decCu << "\nwarmup_frames=" << a.warmupFrames << "\nbundles=" << S[first].bundles << "\ninput=" << S[first].input
         << "\nincoming=udp://" << a.peer << ":" << a.port << "\nlisten_port=" << a.listenPort << "\nmtu=" << a.mtu
         << "\nencoder_dropped=" << dropped << "\ndecoder_failures=" << failures << "\nframes_sent=" << outAus.size()
         << "\nframes_received=" << received.size() << "\nframes_lost=" << lostFrames << "\nframes_incomplete=" << incomplete
         << "\nrtt_ms_median=" << rttMed << "\nclock_offset_ms_median=" << offMed << "\npeer_bye_seen=" << peerDone.load()
         << "\nqp_i_offset=" << S[first].qpIOffset << "\nqp_ltr_offset=" << S[first].qpLtrOffset
         << "\nclip_frames=" << clipLen << "\nplan=" << (a.plan.empty() ? S[0].name : a.plan) << "\nswitches=" << switches
         << "\nsettings=" << S.size() << "\n";
    for (size_t i = 0; i < S.size(); ++i)
        meta << "setting" << i << "=" << S[i].name << "|" << S[i].bundles << "|" << S[i].width << "x" << S[i].height << "|"
             << S[i].input << "|" << S[i].encCu << "|" << S[i].decCu << "|" << S[i].qpIOffset << "|" << S[i].ltrPeriod << "|"
             << S[i].ltrRecoveryPeriod << "\nsetting" << i << "_enc_init_ms=" << encInitMs[i] << "\nsetting" << i
             << "_dec_init_ms=" << decInitMs[i] << "\n";
    std::cerr << "done: sent " << outAus.size() << " frames, received " << received.size() << " (lost " << lostFrames
              << ", of which " << incomplete << " arrived incomplete; decode failures " << failures << "), rtt median " << rttMed
              << " ms, clock offset " << offMed << " ms, switches " << switches << " -> " << a.outDir << "\n";
    return 0;
}
