// r0.cpp: R0, DuplexNVC's live runtime. One process that runs one end of a full-duplex MLVC call (encoder and decoder
// at the same time) with the controller inside it. Built on libmlvc, from the baseline's duplex_bench.cpp (pacing,
// dropped-frame rule, warm-up, run.txt) and the E2 call program e2_call.cpp (UDP transport, settings carried in the
// packets, switching); Apple Vision, power state and scaling are in platform_mac.mm.
//
// Pipelines (one row per frame and task in frames.csv):
//   send     S1 read the next camera frame of a recorded clip (in memory), paced at --fps · S2 downscale to the current
//            setting's size (vImage Lanczos), or take the prescaled frame · S3 pre-process · S4 encoder network ·
//            S5 entropy coding (and the latent scale decoder) · S6 send (UDP, or the local receive pipeline)
//   receive  R1 receive and reassemble · R2 entropy decoding (and the scale decoder) · R3 decoder network ·
//            R4 post-process · R5 "display": hash of the decoded frame (FNV-1a 64 of Y), optionally the frame itself
//   control  C1 face detection (Vision) on every --det-every'th frame, reading S2's frame · C2 seat rule ·
//            C3 energy state · C4 deadline monitor (late frames) · C5 decision · C6 peer agreement · C7 switch
// S3-S5 and R2-R4 are the stage timers of libmlvc's Encode()/Decode() (preprocess, inference, scale decoder, entropy),
// laid end to end from the call's start; the call's own start and end are exact.
//
// Modes: --mode loopback (receive pipeline in the same process: --loop-source file = a stored incoming stream decoded
// on its own 30 fps schedule, exactly as duplex_bench's duplex mode; self = this process's own outgoing stream),
// network (UDP to another R0, --peer), offline (no pacing: encodes a clip once, decodes it, writes bitstreams and
// decoded frames for quality runs).
// Usage: r0 --help
#include <libmlvc/libmlvc.hpp>

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "platform.h"
#include "seat_rule.h"

using namespace libmlvc;
using Clock = std::chrono::steady_clock;
namespace fs = std::filesystem;
using r0::Box;

static const char* USAGE = R"(R0, DuplexNVC's live runtime. Defaults (the first value listed) are the settings chosen from the 1 Dec runtime experiments.
  r0 --mode loopback|network|offline --setting SPEC [--setting SPEC ...] (--fixed NAME | --controller on) [options]

Settings
  --setting "name|bundles dir|WxH|enc cu|dec cu[|input.nv12]"   cu = npu | gpu | cpu. With an input file, S2 takes
            that prescaled clip (bit-identical inputs, as duplex_bench); without, S2 scales --source to WxH.
  --source clip.nv12 --source-size WxH        the camera clip at its own size (needed if a setting has no input)
  --fixed NAME                                one setting for the whole run (controller off)
  --plan "frame:NAME,frame:NAME,..."          fixed switches at call frames (slots; controller off; Task 11)
  --controller on                             the controller chooses (C1-C7)
  --qp 26  --iframe-period 64  --qp-i-offset -8 (A1, on by default; 0 = off)  --qp-ltr-offset 0
  --a2 auto|on|off                            A2 (LTR recovery every 32: --ltr-period 16 --ltr-recovery-period 2):
                                              auto = peer agreement (on when the peer decodes on another kind of
                                              processor than this side encodes), on/off = forced
Controller
  --ctl-settings "s540,s720"                  the settings it may use, lowest resolution first (resolution = height)
  --ctl-default NAME                          with nobody in view (default: the first of --ctl-settings)
  --rule a|b                                  a: furthest face >= 64 px at the coded resolution; b: one step per group
  --battery-max 540  --lpm-max 540            highest resolution allowed on battery / in Low Power Mode
  --energy-state auto|ac|battery|lpm          auto = read the Mac's state at every decision
  --faces vision|FILE.json  --faces-h H       Vision (live) or Step 8 face labels (master frames, height H)
  --faces-min-h360 0                          ignore faces smaller than this at 360p (poster rule, exclude.csv)
  --det-every 10  --det-unit ne|auto|gpu|cpu  detection interval (frames) and Vision's compute unit
  --ctl-qos user-interactive|user-initiated|default|utility|background
  --hello-tag TEXT                            a label exchanged with the peer (e.g. the package version); a mismatch is warned
                                              and logged as peer_tag in run.txt
  --guard on|off                              timing guard: when the median time of this side's send pipeline (S1-S6) or
                                              receive pipeline (R1-R5) over the last 30 frames exceeds the frame
                                              deadline, the chip cannot sustain the current setting: it is dropped for
                                              the rest of the call and the controller steps down one setting
  --input-mmap auto|on|off                    inputs read from disk as the call runs (mmap) instead of loaded into memory;
                                              auto = for an input file over 2 GB (long clips)
  --slow-ms 0  --slow-setting NAME           test only: add this many ms to every frame this side sends at setting NAME
                                              (after the encode), to check that the timing guard fires and steps down
  --preload all|neighbors|ondemand            which models are loaded: all; the current setting and the next one up
                                              and down; only the current one (others loaded when needed)
Schedule
  --ne-sched offset2|offset4|shared|turns|keepwarm   shared: both directions at once; turns: encode then decode on
                                              one thread; offsetN: the receiver starts T/N after the sender;
                                              keepwarm: shared plus a background memory load (--keepwarm "2,25,64":
                                              threads, duty %, MB per buffer)
  --fps 30  --seconds 60  --warmup-frames 64  --deadline-ms 33.333
                                              --fps 0 = unpaced (loopback with a stored stream only): every frame
                                              starts as soon as the previous one ends, none is dropped (duplex_bench's
                                              unpaced mode); with --ne-sched turns, one thread: encode, then decode
  --det-inline off|on                         with --ne-sched turns and the controller: C1-C7 run in that same thread,
                                              after the encode of every --det-every'th frame and before its decode (serial)
Transport
  --mode loopback --loop-source file --incoming stream.aus   (the baseline's incoming stream; --peer-dec-cu sets the
                                              decoder unit the simulated peer would use, for A2 auto)
  --mode loopback --loop-source self          decode this side's own stream
  --mode network --peer IP --port 5600 [--listen-port P] [--start-at EPOCH] [--mtu 1200]
  --mode offline [--frames N]                 one pass over the clip, unpaced; decodes and saves the frames
  --mode idle --seconds N                     load the models of --preload (as a call would) and hold them N s, no
                                              call (idle energy and memory with models loaded; Task 11)
Output
  --out-dir DIR  --save-frames auto|none|all|switches (switches: frames within 15 of a plan switch)      frames.csv (per frame and task), bench_frames.csv (duplex_bench's
                                              columns), decisions.csv, memory.csv, run.txt, outgoing.aus/.mlvc,
                                              received.aus/.mlvc, decoded/ (offline or --save-frames all)
)";

// ============================================================================================ options
static std::string Join(const std::vector<std::string>& v, const std::string& sep)
{
    std::string o; for (size_t i = 0; i < v.size(); ++i) { if (i) o += sep; o += v[i]; } return o;
}

struct Args {
    std::string mode = "loopback", loopSource = "file", incoming, peer = "127.0.0.1", outDir = "r0_run";
    int port = 5600, listenPort = -1, mtu = 1200;
    double startAt = 0;
    std::vector<std::string> settingSpecs;
    std::string source, inputMmap = "auto"; int sourceW = 0, sourceH = 0;
    std::string fixed, plan; bool controller = false;
    int qp = 26, iframePeriod = 64, qpIOffset = -8, qpLtrOffset = 0;
    std::string a2 = "auto", peerDecCu;
    std::string ctlSettings, ctlDefault; char rule = 'a'; int batteryMax = 540, lpmMax = 540;
    std::string energyState = "auto", faces = "vision"; double facesH = 0, facesMinH360 = 0;
    int detEvery = 10; std::string detUnit = "ne", ctlQos = "user-interactive", preload = "all";
    std::string neSched = "offset2", keepwarm = "2,25,64", guard = "on", helloTag, slowSetting;
    double slowMs = 0;
    bool detInline = false;
    double fps = 30, deadlineMs = 0; int seconds = 60, warmupFrames = 64, frames = 0;
    std::string saveFrames = "auto";
    std::string cmdline;
};

static std::vector<std::string> Split(const std::string& s, char c)
{
    std::vector<std::string> out; std::string cur;
    for (char ch : s) { if (ch == c) { out.push_back(cur); cur.clear(); } else cur += ch; }
    out.push_back(cur);
    return out;
}

[[noreturn]] static void Die(const std::string& m) { std::cerr << "r0: " << m << "\n"; std::exit(2); }

static Args ParseArgs(int argc, char** argv)
{
    Args a;
    for (int i = 0; i < argc; ++i) { a.cmdline += (i ? " " : ""); a.cmdline += argv[i]; }
    if (argc < 2 || std::string(argv[1]) == "--help") { std::cout << USAGE; std::exit(argc < 2 ? 2 : 0); }
    for (int i = 1; i < argc; i += 2) {
        const std::string k = argv[i];
        if (i + 1 >= argc) Die("option " + k + " needs a value");
        const std::string v = argv[i + 1];
        if (k == "--mode") a.mode = v;
        else if (k == "--loop-source") a.loopSource = v;
        else if (k == "--incoming") a.incoming = v;
        else if (k == "--peer") a.peer = v;
        else if (k == "--port") a.port = std::stoi(v);
        else if (k == "--listen-port") a.listenPort = std::stoi(v);
        else if (k == "--mtu") a.mtu = std::stoi(v);
        else if (k == "--start-at") a.startAt = std::stod(v);
        else if (k == "--setting") a.settingSpecs.push_back(v);
        else if (k == "--source") a.source = v;
        else if (k == "--input-mmap") a.inputMmap = v;
        else if (k == "--source-size") { if (std::sscanf(v.c_str(), "%dx%d", &a.sourceW, &a.sourceH) != 2) Die("bad --source-size"); }
        else if (k == "--fixed") a.fixed = v;
        else if (k == "--plan") a.plan = v;
        else if (k == "--controller") a.controller = v == "on";
        else if (k == "--qp") a.qp = std::stoi(v);
        else if (k == "--iframe-period") a.iframePeriod = std::stoi(v);
        else if (k == "--qp-i-offset") a.qpIOffset = std::stoi(v);
        else if (k == "--qp-ltr-offset") a.qpLtrOffset = std::stoi(v);
        else if (k == "--a2") a.a2 = v;
        else if (k == "--peer-dec-cu") a.peerDecCu = v;
        else if (k == "--ctl-settings") a.ctlSettings = v;
        else if (k == "--ctl-default") a.ctlDefault = v;
        else if (k == "--rule") a.rule = v.empty() ? 'a' : v[0];
        else if (k == "--battery-max") a.batteryMax = std::stoi(v);
        else if (k == "--lpm-max") a.lpmMax = std::stoi(v);
        else if (k == "--energy-state") a.energyState = v;
        else if (k == "--faces") a.faces = v;
        else if (k == "--faces-h") a.facesH = std::stod(v);
        else if (k == "--faces-min-h360") a.facesMinH360 = std::stod(v);
        else if (k == "--det-every") a.detEvery = std::stoi(v);
        else if (k == "--det-unit") a.detUnit = v;
        else if (k == "--ctl-qos") a.ctlQos = v;
        else if (k == "--preload") a.preload = v;
        else if (k == "--guard") a.guard = v;
        else if (k == "--det-inline") a.detInline = v == "on";
        else if (k == "--hello-tag") a.helloTag = v;
        else if (k == "--slow-ms") a.slowMs = std::stod(v);
        else if (k == "--slow-setting") a.slowSetting = v;
        else if (k == "--ne-sched") a.neSched = v;
        else if (k == "--keepwarm") a.keepwarm = v;
        else if (k == "--fps") a.fps = std::stod(v);
        else if (k == "--deadline-ms") a.deadlineMs = std::stod(v);
        else if (k == "--seconds") a.seconds = std::stoi(v);
        else if (k == "--warmup-frames") a.warmupFrames = std::stoi(v);
        else if (k == "--frames") a.frames = std::stoi(v);
        else if (k == "--out-dir") a.outDir = v;
        else if (k == "--save-frames") a.saveFrames = v;
        else Die("unknown option " + k + " (r0 --help)");
    }
    if (a.listenPort < 0) a.listenPort = a.port;
    if (a.deadlineMs <= 0) a.deadlineMs = a.fps > 0 ? 1000.0 / a.fps : 1000.0 / 30;
    if (a.fps < 0) Die("--fps must be 0 (unpaced) or more");
    if (a.fps == 0 && !(a.mode == "loopback" && a.loopSource == "file")) Die("--fps 0 (unpaced) needs --mode loopback --loop-source file");
    if (a.fps == 0 && a.neSched != "turns" && a.neSched != "shared") Die("--fps 0 (unpaced) runs --ne-sched shared or turns");
    if (a.detInline && !(a.neSched == "turns" && a.controller)) Die("--det-inline on needs --ne-sched turns and --controller on");
    if (a.settingSpecs.empty()) Die("at least one --setting is needed");
    if (!a.controller && a.fixed.empty() && a.plan.empty()) Die("choose --fixed NAME, --plan ... or --controller on");
    if (a.mode != "loopback" && a.mode != "network" && a.mode != "offline" && a.mode != "idle") Die("--mode loopback|network|offline|idle");
    if (a.mode == "loopback" && a.loopSource == "file" && a.incoming.empty()) Die("--loop-source file needs --incoming");
    if (a.mode == "loopback" && a.loopSource == "file" && (!a.plan.empty() || (a.controller && a.ctlSettings.find(',') != std::string::npos)))
        Die("a stored incoming stream has one setting: use --loop-source self with switches (a plan, or a controller with several settings)");
    if (a.neSched == "turns" && a.mode == "network") Die("--ne-sched turns needs loopback");
    static const std::set<std::string> scheds{ "shared", "turns", "offset4", "offset2", "keepwarm" };
    if (!scheds.count(a.neSched)) Die("--ne-sched shared|turns|offset4|offset2|keepwarm");
    if (a.preload != "all" && a.preload != "neighbors" && a.preload != "ondemand") Die("--preload all|neighbors|ondemand");
    if (a.guard != "on" && a.guard != "off") Die("--guard on|off");
    if (a.a2 != "auto" && a.a2 != "on" && a.a2 != "off") Die("--a2 auto|on|off");
    if (a.rule != 'a' && a.rule != 'b') Die("--rule a|b");
    if (a.faces != "vision" && a.facesH <= 0) Die("--faces FILE needs --faces-h (the master's height)");
    return a;
}

// ============================================================================================ settings and codecs
struct Setting {
    std::string name, bundles, encCu, decCu, input;
    int w = 0, h = 0;
    bool a2 = false;               // decided by peer agreement (C6) before the call
    std::string peerDecCu;
};

static std::vector<Setting> ParseSettings(const Args& a)
{
    std::vector<Setting> S;
    for (const auto& spec : a.settingSpecs) {
        const auto f = Split(spec, '|');
        if (f.size() != 5 && f.size() != 6) Die("--setting needs 5 or 6 fields separated by |: " + spec);
        Setting s; s.name = f[0]; s.bundles = f[1]; s.encCu = f[3]; s.decCu = f[4]; if (f.size() == 6) s.input = f[5];
        if (std::sscanf(f[2].c_str(), "%dx%d", &s.w, &s.h) != 2) Die("bad size in " + spec);
        for (const auto& o : S) if (o.name == s.name) Die("two settings named " + s.name);
        if (s.input.empty() && a.source.empty()) Die("setting " + s.name + " has no input and there is no --source");
        S.push_back(s);
    }
    if (S.size() > 250) Die("too many settings");
    return S;
}

static int FindSetting(const std::vector<Setting>& S, const std::string& n)
{
    for (size_t i = 0; i < S.size(); ++i) if (S[i].name == n) return static_cast<int>(i);
    Die("no setting named " + n);
}

static ComputeUnit Cu(const std::string& n)
{
    return n == "npu" ? ComputeUnit::NPU : n == "gpu" ? ComputeUnit::GPU : n == "cpu" ? ComputeUnit::CPU : ComputeUnit::AUTO;
}

// A1 QP planner, copied from A1's duplex_bench.cpp (libmlvc's internal LTR marking mirrored)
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
        if (isI) { rootSet = false; counter = 0; depth = 0; }
        bool marked = false;
        if (cfg.ltrMode == LtrMode::INTERNAL && cfg.ltrPeriod > 0) {
            const int thr = cfg.ltrPeriod * cfg.ltrRecoveryPeriod;
            if (isRec && thr > 0 && rootSet && depth >= thr) { rootSet = false; depth = 0; counter = 0; }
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

class Codecs {
public:
    struct Slot {
        std::optional<MlvcEncoder> enc;
        std::optional<MlvcDecoder> dec;
        QpPlanner plan;
        double encLoadMs = 0, decLoadMs = 0;
        std::atomic<int> state{ 0 };  // 0 not loaded, 1 loading, 2 ready
        std::mutex use;               // held while the decoder decodes, and by Unload
    };
    Codecs(const Args& a, std::vector<Setting>& S) : a_(a), S_(S), slots_(S.size()) {}

    // Loads (creates and warms) the encoder and the decoder of setting i; first = the warm-up AU of the encoder
    // (an I-frame of clip frame 0), returned so the caller can keep it as the stream's first access unit.
    bool Load(int i, const std::vector<uint8_t>& frame0, std::vector<std::byte>* firstAu, int* firstQp, int* firstType,
              bool needEnc = true, bool needDec = true)
    {
        Slot& s = slots_[i];
        int expect = 0;
        if (!s.state.compare_exchange_strong(expect, 1)) return s.state.load() == 2;
        const Setting& st = S_[i];
        try {
            if (needEnc && !s.enc) {
                auto& m = Manager(st.bundles, st.encCu);
                const auto version = m.GetAvailableVersions().front();
                auto cfg = m.GetDefaultEncoderConfig(version);
                if (!cfg) throw std::runtime_error("encoder config");
                cfg->SetSize(st.w, st.h);
                cfg->iframePeriod = a_.iframePeriod;
                if (st.a2) { cfg->ltrPeriod = 16; cfg->ltrRecoveryPeriod = 2; }
                s.plan = QpPlanner{}; s.plan.base = a_.qp; s.plan.dI = a_.qpIOffset; s.plan.dL = a_.qpLtrOffset; s.plan.cfg = cfg.value();
                auto e = m.CreateEncoder(cfg.value());
                if (!e) throw std::runtime_error("encoder: " + e.error().message());
                s.enc.emplace(std::move(e.value()));
                const auto t = Clock::now();
                const auto pl = s.plan.Next(*s.enc);
                auto r = s.enc->Encode(Nv12FrameView(st.w, st.h, std::span<const std::byte>(reinterpret_cast<const std::byte*>(frame0.data()), frame0.size())),
                                       EncodeParams{ .qp = QpParams(pl.qp) });
                s.encLoadMs = std::chrono::duration<double, std::milli>(Clock::now() - t).count();
                if (!r) throw std::runtime_error("encoder warm-up failed");
                std::vector<std::byte> au(r->bitStream.begin(), r->bitStream.end());
                if (firstAu) { *firstAu = au; }
                if (firstQp) *firstQp = pl.qp;
                if (firstType) *firstType = static_cast<int>(r->info.frameType);
                if (needDec && !s.dec) MakeDecoder(i, &au);
            } else if (needDec && !s.dec) {
                MakeDecoder(i, nullptr);
            }
        } catch (const std::exception& ex) {
            std::cerr << "r0: loading " << st.name << " failed: " << ex.what() << "\n";
            s.state.store(0);
            return false;
        }
        s.state.store(2);
        return true;
    }
    void Unload(int i)
    {
        Slot& s = slots_[i];
        if (s.state.load() != 2) return;
        s.state.store(1);
        std::lock_guard<std::mutex> g(s.use);
        s.enc.reset(); s.dec.reset();
        s.state.store(0);
    }
    // a fresh encoder (no warm-up frame), for offline passes that must match duplex_bench's prepare bit for bit
    void ResetEncoder(int i)
    {
        Slot& s = slots_[i]; const Setting& st = S_[i];
        auto& m = Manager(st.bundles, st.encCu);
        const auto version = m.GetAvailableVersions().front();
        auto cfg = m.GetDefaultEncoderConfig(version);
        cfg->SetSize(st.w, st.h);
        cfg->iframePeriod = a_.iframePeriod;
        if (st.a2) { cfg->ltrPeriod = 16; cfg->ltrRecoveryPeriod = 2; }
        s.plan = QpPlanner{}; s.plan.base = a_.qp; s.plan.dI = a_.qpIOffset; s.plan.dL = a_.qpLtrOffset; s.plan.cfg = cfg.value();
        s.enc.reset();
        auto e = m.CreateEncoder(cfg.value());
        if (!e) Die("encoder");
        s.enc.emplace(std::move(e.value()));
    }
    Slot& operator[](int i) { return slots_[i]; }
    std::string ResolvedCus()
    {
        std::lock_guard<std::mutex> g(mu_);
        std::string o;
        for (auto& [k, m] : managers_) o += k + "->" + ComputeUnitToString(m.GetInfo().computeUnit) + " ";
        return o;
    }

private:
    void MakeDecoder(int i, const std::vector<std::byte>* warmAu)
    {
        Slot& s = slots_[i]; const Setting& st = S_[i];
        auto& m = Manager(st.bundles, st.decCu);
        auto d = m.CreateDecoder();
        if (!d) throw std::runtime_error("decoder");
        s.dec.emplace(std::move(d.value()));
        if (warmAu) {  // the decoder initialises its model on the first frame
            const auto t = Clock::now();
            auto r = s.dec->Decode(*warmAu);
            s.decLoadMs = std::chrono::duration<double, std::milli>(Clock::now() - t).count();
            if (!r) throw std::runtime_error("decoder warm-up failed");
        }
    }
    MlvcManager& Manager(const std::string& bundles, const std::string& cu)
    {
        std::lock_guard<std::mutex> g(mu_);
        const std::string key = bundles + "|" + cu;
        auto it = managers_.find(key);
        if (it == managers_.end()) {
            ManagerParams p{}; p.computeUnit = Cu(cu);
            auto m = MlvcManager::CreateFromDirectory(p, bundles);
            if (!m) throw std::runtime_error("manager " + key + ": " + m.error().message());
            it = managers_.emplace(key, m.value()).first;
        }
        return it->second;
    }
    const Args& a_;
    std::vector<Setting>& S_;
    std::vector<Slot> slots_;
    std::map<std::string, MlvcManager> managers_;
    std::mutex mu_;
};

// ============================================================================================ inputs and outputs
static std::vector<std::vector<uint8_t>> LoadNv12(const std::string& path, int w, int h)
{
    const size_t fb = static_cast<size_t>(w) * h * 3 / 2;
    std::ifstream f(path, std::ios::binary);
    if (!f) Die("cannot open " + path);
    std::vector<std::vector<uint8_t>> out;
    while (true) {
        std::vector<uint8_t> b(fb);
        if (!f.read(reinterpret_cast<char*>(b.data()), static_cast<std::streamsize>(fb))) break;
        out.push_back(std::move(b));
    }
    if (out.empty()) Die("no complete " + std::to_string(w) + "x" + std::to_string(h) + " frames in " + path);
    return out;
}

// one setting's prescaled input: in memory (default) or mapped from the file (--input-mmap, long clips)
struct Clip {
    std::vector<std::vector<uint8_t>> mem;
    const uint8_t* map = nullptr; size_t fb = 0, mapLen = 0; long n = 0;
    bool empty() const { return n == 0; }
    long size() const { return n; }
    bool mapped() const { return map != nullptr; }
    const uint8_t* at(long i) const { return map ? map + fb * static_cast<size_t>(i) : mem[static_cast<size_t>(i)].data(); }
};

static Clip LoadClip(const std::string& path, int w, int h, const std::string& mode)
{
    Clip c; c.fb = static_cast<size_t>(w) * h * 3 / 2;
    struct stat st{};
    if (::stat(path.c_str(), &st) != 0) Die("cannot open " + path);
    const bool doMap = mode == "on" || (mode == "auto" && static_cast<uint64_t>(st.st_size) > (2ull << 30));
    if (!doMap) { c.mem = LoadNv12(path, w, h); c.n = static_cast<long>(c.mem.size()); return c; }
    c.n = static_cast<long>(static_cast<size_t>(st.st_size) / c.fb);
    if (c.n == 0) Die("no complete " + std::to_string(w) + "x" + std::to_string(h) + " frames in " + path);
    const int fd = ::open(path.c_str(), O_RDONLY);
    if (fd < 0) Die("cannot open " + path);
    c.mapLen = c.fb * static_cast<size_t>(c.n);
    void* m = ::mmap(nullptr, c.mapLen, PROT_READ, MAP_PRIVATE, fd, 0);
    ::close(fd);
    if (m == MAP_FAILED) Die("cannot map " + path);
    ::madvise(m, c.mapLen, MADV_SEQUENTIAL);
    c.map = static_cast<const uint8_t*>(m);
    return c;
}

static std::vector<std::vector<std::byte>> LoadAus(const std::string& path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f) Die("cannot open " + path);
    std::vector<std::vector<std::byte>> aus;
    uint32_t n;
    while (f.read(reinterpret_cast<char*>(&n), 4)) {
        std::vector<std::byte> au(n);
        if (!f.read(reinterpret_cast<char*>(au.data()), n)) break;
        aus.push_back(std::move(au));
    }
    if (aus.empty()) Die("no access units in " + path);
    return aus;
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

static uint64_t Fnv1a(std::span<const std::byte> y)
{
    uint64_t h = 1469598103934665603ULL;
    for (std::byte b : y) { h ^= static_cast<uint8_t>(b); h *= 1099511628211ULL; }
    return h;
}

static uint64_t NowUs()
{
    return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::system_clock::now().time_since_epoch()).count());
}

// one row of frames.csv
struct TRow {
    long slot; long src; char dir; const char* task; int64_t startUs, endUs; std::string proc; int setting; int qp; long bytes;
    std::string note;
};
// one row of bench_frames.csv (duplex_bench's columns, plus setting and qp)
struct BRec {
    char dir; long k, src; double schedMs, startMs, endMs, inferMs, totalMs; int frameType; size_t bytes; int ok; int setting; int qp;
};

// faces from Step 8 labels: master frame -> boxes (master pixels)
static std::map<long, std::vector<Box>> LoadFaces(const std::string& path, double H, double minH360)
{
    std::ifstream f(path);
    if (!f) Die("cannot open " + path);
    std::stringstream ss; ss << f.rdbuf();
    const std::string s = ss.str();
    // minimal JSON reader for {"frames":[{"i":n,("frame":m,)"faces":[[x,y,w,h],...]},...]}
    std::map<long, std::vector<Box>> out;
    size_t p = s.find("\"frames\"");
    if (p == std::string::npos) Die("no \"frames\" in " + path);
    while ((p = s.find('{', p + 1)) != std::string::npos) {
        const size_t e = s.find('}', p);
        if (e == std::string::npos) break;
        const std::string obj = s.substr(p, e - p);
        auto num = [&](const char* key, long& v) {
            const size_t k = obj.find(std::string("\"") + key + "\"");
            if (k == std::string::npos) return false;
            v = std::stol(obj.substr(obj.find(':', k) + 1));
            return true;
        };
        long i = 0, fr = -1;
        if (!num("i", i)) { p = e; continue; }
        if (!num("frame", fr)) fr = i * 10;
        std::vector<Box> boxes;
        const size_t fk = obj.find("\"faces\"");
        if (fk != std::string::npos) {
            size_t q = obj.find('[', fk) + 1;  // outer list
            while (true) {
                const size_t b = obj.find('[', q);
                if (b == std::string::npos) break;
                const size_t c = obj.find(']', b);
                double x, y, w, h;
                if (std::sscanf(obj.substr(b + 1, c - b - 1).c_str(), "%lf , %lf , %lf , %lf", &x, &y, &w, &h) == 4
                    || std::sscanf(obj.substr(b + 1, c - b - 1).c_str(), "%lf,%lf,%lf,%lf", &x, &y, &w, &h) == 4)
                    if (h * 360.0 / H >= minH360) boxes.push_back({ x, y, w, h });
                q = c + 1;
            }
        }
        out[fr] = boxes;
        p = e;
    }
    return out;
}

// ============================================================================================ network (from e2_call)
#pragma pack(push, 1)
struct PktHdr {
    uint32_t magic;      // 'R0VC' frames, 'R0HI' hello
    uint32_t frame;      // sequence number (0 = the warm-up I-frame); 0xFFFFFFFF = bye
    uint16_t frag, nfrag;
    uint32_t len;
    uint64_t sendUs, echoT1Us, echoT2Us;
    uint8_t frameType, setting;
    uint16_t pad;
    uint32_t slot;       // the sender's 30 fps slot of this frame
};
#pragma pack(pop)
static_assert(sizeof(PktHdr) == 48, "packet header");
static const uint32_t MAGIC = 0x43563052, HELLO = 0x49483052, BYE = 0xFFFFFFFFu;

// ============================================================================================ the run
struct Shared {
    // pipelines -> controller
    struct Job { long slot, src; std::shared_ptr<std::vector<uint8_t>> frame; int w, h, setting; int64_t readyUs; };
    std::mutex jobMu; std::condition_variable jobCv; std::deque<Job> jobs; bool stop = false;
    std::atomic<int> want{ -1 };            // C7 -> sender: requested setting
    std::atomic<long> lateSend{ 0 }, sentCount{ 0 }, lateRecv{ 0 }, recvCount{ 0 };
    // timing guard: (setting, service ms) of the latest steady frames, per direction
    std::mutex svcMu; std::deque<std::pair<int, double>> sendSvc, recvSvc;
    void PushSvc(std::deque<std::pair<int, double>>& q, int set, double v) {
        std::lock_guard<std::mutex> g(svcMu); q.push_back({ set, v }); if (q.size() > 60) q.pop_front();
    }
};

struct Decision {
    long slot, src; int64_t timeUs; int faces; int participants; double h360; std::string group;
    r0::PowerState ps; std::string state; double lateSendPct, lateRecvPct; int confirmed; int needRes; std::string decision;
    int miss; std::string current; int requested; long effectiveSlot = -1; double detMs; std::string unit, note, boxes;
    double sendMedMs = -1, recvMedMs = -1; std::string guard;
};

int main(int argc, char** argv)
{
    const Args a = ParseArgs(argc, argv);
    fs::create_directories(a.outDir);
    std::vector<Setting> S = ParseSettings(a);
    const int nS = static_cast<int>(S.size());
    const bool idleMode = a.mode == "idle";
    const bool offline = a.mode == "offline" || idleMode, network = a.mode == "network";
    const bool selfLoop = a.mode == "loopback" && a.loopSource == "self";
    const bool fileLoop = a.mode == "loopback" && a.loopSource == "file";
    const bool unpaced = a.fps <= 0;  // --fps 0: duplex_bench's unpaced mode
    const auto period = std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double, std::milli>(unpaced ? 0.0 : 1000.0 / a.fps));
    const int64_t periodUs = unpaced ? 0 : static_cast<int64_t>(1e6 / a.fps);

    // ---- inputs: prescaled clips per setting, or the source clip ----
    std::vector<Clip> pre(nS);
    std::vector<std::vector<uint8_t>> source;
    long clipLen = 0;
    if (!a.source.empty()) {
        if (a.sourceW <= 0) Die("--source needs --source-size");
        source = LoadNv12(a.source, a.sourceW, a.sourceH);
        clipLen = static_cast<long>(source.size());
    }
    for (int i = 0; i < nS; ++i) if (!S[i].input.empty()) {
        pre[i] = LoadClip(S[i].input, S[i].w, S[i].h, a.inputMmap);
        if (clipLen == 0) clipLen = static_cast<long>(pre[i].size());
        else if (static_cast<long>(pre[i].size()) != clipLen) Die("setting " + S[i].name + "'s input has " + std::to_string(pre[i].size())
                                                                    + " frames, the clip has " + std::to_string(clipLen));
    }
    if (a.frames > 0) clipLen = std::min<long>(clipLen, a.frames);
    auto frameOf = [&](int si, long src, std::vector<uint8_t>& buf) -> const std::vector<uint8_t>& {
        if (!pre[si].empty()) {
            if (!pre[si].mapped()) return pre[si].mem[static_cast<size_t>(src)];
            buf.assign(pre[si].at(src), pre[si].at(src) + pre[si].fb);
            return buf;
        }
        buf.resize(static_cast<size_t>(S[si].w) * S[si].h * 3 / 2);
        r0::ScaleNv12(source[src].data(), a.sourceW, a.sourceH, buf.data(), S[si].w, S[si].h);
        return buf;
    };

    // ---- which settings, plan, controller ----
    std::vector<int> ctl;  // controller's settings, lowest resolution first
    if (a.controller) {
        const std::string list = a.ctlSettings.empty() ? [&] { std::string l; for (auto& s : S) l += (l.empty() ? "" : ",") + s.name; return l; }() : a.ctlSettings;
        for (const auto& n : Split(list, ',')) ctl.push_back(FindSetting(S, n));
        std::stable_sort(ctl.begin(), ctl.end(), [&](int x, int y) { return S[x].h < S[y].h; });
    }
    std::vector<std::pair<long, int>> plan;
    if (!a.plan.empty()) {
        for (const auto& item : Split(a.plan, ',')) {
            const auto kv = Split(item, ':');
            if (kv.size() != 2) Die("bad plan item " + item);
            plan.push_back({ std::stol(kv[0]), FindSetting(S, kv[1]) });
        }
        std::sort(plan.begin(), plan.end());
        if (plan.front().first != 0) Die("the plan must start at frame 0");
    }
    const int first = a.controller ? FindSetting(S, a.ctlDefault.empty() ? S[ctl.front()].name : a.ctlDefault)
                    : !plan.empty() ? plan.front().second : FindSetting(S, a.fixed);
    auto planAt = [&](long src) { int s = plan.front().second; for (auto& [f, i] : plan) if (f <= src) s = i; else break; return s; };

    // ---- network socket ----
    int sock = -1; sockaddr_in peerAddr{};
    if (network) {
        sock = socket(AF_INET, SOCK_DGRAM, 0);
        if (sock < 0) { perror("socket"); return 1; }
        int one = 1, buf = 4 << 20;
        setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
        setsockopt(sock, SOL_SOCKET, SO_RCVBUF, &buf, sizeof buf);
        setsockopt(sock, SOL_SOCKET, SO_SNDBUF, &buf, sizeof buf);
        timeval tv{ 0, 100000 };
        setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
        sockaddr_in me{}; me.sin_family = AF_INET; me.sin_addr.s_addr = htonl(INADDR_ANY); me.sin_port = htons(static_cast<uint16_t>(a.listenPort));
        if (bind(sock, reinterpret_cast<sockaddr*>(&me), sizeof me) < 0) { perror("bind"); return 1; }
        peerAddr.sin_family = AF_INET; peerAddr.sin_port = htons(static_cast<uint16_t>(a.port));
        if (inet_pton(AF_INET, a.peer.c_str(), &peerAddr.sin_addr) != 1) Die("bad --peer address");
    }

    // ---- C6 peer agreement (before any encoder exists: A2 is part of the encoder's configuration) ----
    std::string peerChip = "-", agreeNote;
    std::map<std::string, std::string> peerDec;  // setting name -> the peer's decoder unit
    std::vector<std::string> peerOrder;          // the peer's settings, in its order (packets carry the sender's index)
    std::vector<int> peerMap;                    // the peer's setting index -> this side's index (-1: not in this side's list)
    std::string mapNote = "same as this side", peerTag = "-";
    if (network) {
        std::string mine = "chip=" + r0::ChipName() + ";tag=" + a.helloTag + ";dec=";
        for (auto& s : S) mine += s.name + ":" + s.decCu + ",";
        auto hello = [&] {
            PktHdr h{}; h.magic = HELLO; h.len = static_cast<uint32_t>(mine.size()); h.sendUs = NowUs();
            std::vector<char> out(sizeof h + mine.size());
            std::memcpy(out.data(), &h, sizeof h); std::memcpy(out.data() + sizeof h, mine.data(), mine.size());
            sendto(sock, out.data(), out.size(), 0, reinterpret_cast<sockaddr*>(&peerAddr), sizeof peerAddr);
        };
        bool gotPeer = false;
        const auto until = Clock::now() + std::chrono::seconds(120);
        std::vector<char> pkt(65536);
        while (!gotPeer && Clock::now() < until) {
            hello();
            const auto t = Clock::now() + std::chrono::milliseconds(200);
            while (Clock::now() < t) {
                const ssize_t n = recvfrom(sock, pkt.data(), pkt.size(), 0, nullptr, nullptr);
                if (n < static_cast<ssize_t>(sizeof(PktHdr))) continue;
                PktHdr r; std::memcpy(&r, pkt.data(), sizeof r);
                if (r.magic != HELLO) continue;
                const std::string b(pkt.data() + sizeof r, static_cast<size_t>(n) - sizeof r);
                gotPeer = true; peerOrder.clear();
                for (const auto& part : Split(b, ';')) {
                    if (part.rfind("chip=", 0) == 0) peerChip = part.substr(5);
                    else if (part.rfind("tag=", 0) == 0) peerTag = part.substr(4);
                    else if (part.rfind("dec=", 0) == 0)
                        for (const auto& kv : Split(part.substr(4), ',')) { const auto x = Split(kv, ':'); if (x.size() == 2) { peerDec[x[0]] = x[1]; peerOrder.push_back(x[0]); } }
                }
            }
        }
        if (!gotPeer) Die("no hello from the peer in 120 s");
        for (int i = 0; i < 10; ++i) { hello(); std::this_thread::sleep_for(std::chrono::milliseconds(100)); }  // so the peer hears us too
        agreeNote = "hello exchanged with " + peerChip;
        if (!a.helloTag.empty() && peerTag != a.helloTag)
            std::fprintf(stderr, "WARNING: the peer runs '%s', this side runs '%s' (different package versions)\n", peerTag.c_str(), a.helloTag.c_str());
        // map the peer's setting indices to ours by NAME, so the two sides' lists need not have the same order or length
        bool same = peerOrder.size() == S.size();
        std::vector<std::string> missing;
        for (size_t j = 0; j < peerOrder.size(); ++j) {
            int mi = -1; for (int i = 0; i < nS; ++i) if (S[i].name == peerOrder[j]) mi = i;
            peerMap.push_back(mi); if (mi != static_cast<int>(j)) same = false; if (mi < 0) missing.push_back(peerOrder[j]);
        }
        if (!same) {
            mapNote.clear();
            for (size_t j = 0; j < peerOrder.size(); ++j) mapNote += (j ? " " : "") + peerOrder[j] + ":" + std::to_string(j) + "->" + (peerMap[j] < 0 ? std::string("none") : std::to_string(peerMap[j]));
            std::fprintf(stderr, "note: the peer lists its settings differently (%s); received frames are matched by setting name\n", mapNote.c_str());
            if (!missing.empty()) std::fprintf(stderr, "WARNING: the peer can send %s, which this side does not list: such frames cannot be decoded\n", Join(missing, ",").c_str());
        }
    } else {
        for (auto& s : S) peerDec[s.name] = fileLoop && !a.peerDecCu.empty() ? a.peerDecCu : s.decCu;
        agreeNote = fileLoop ? "loopback (stored stream): peer decoder from --peer-dec-cu or this setting's"
                             : "loopback/offline: the peer is this process";
    }
    auto kind = [](const std::string& cu) { return cu == "npu" || cu == "ne" ? std::string("ne") : cu; };
    for (auto& s : S) {
        s.peerDecCu = peerDec.count(s.name) ? peerDec[s.name] : s.decCu;
        s.a2 = a.a2 == "on" ? true : a.a2 == "off" ? false : kind(s.encCu) != kind(s.peerDecCu);
    }

    // ---- load models ----
    Codecs codecs(a, S);
    std::vector<uint8_t> scratch;
    std::vector<std::byte> firstAu; int firstQp = 0, firstType = 0;
    auto neighbors = [&](int cur) {
        std::set<int> n{ cur };
        if (!ctl.empty()) {
            const auto it = std::find(ctl.begin(), ctl.end(), cur);
            if (it != ctl.end()) { if (it != ctl.begin()) n.insert(*(it - 1)); if (it + 1 != ctl.end()) n.insert(*(it + 1)); }
        }
        return n;
    };
    std::set<int> toLoad;
    if (a.preload == "all") for (int i = 0; i < nS; ++i) toLoad.insert(i);
    else if (a.preload == "neighbors") toLoad = neighbors(first);
    else toLoad = { first };
    if (!plan.empty() && a.preload == "all") for (auto& p : plan) toLoad.insert(p.second);
    const bool needDecHere = !fileLoop;  // a stored stream is decoded by the first setting's decoder (below)
    const auto tLoad0 = Clock::now();
    for (int i : toLoad) {
        const bool isFirst = i == first;
        if (!codecs.Load(i, frameOf(i, 0, scratch), isFirst ? &firstAu : nullptr, isFirst ? &firstQp : nullptr,
                         isFirst ? &firstType : nullptr, !offline || true, needDecHere))
            Die("could not load " + S[i].name);
        std::cerr << "[" << S[i].name << "] loaded: encoder " << codecs[i].encLoadMs << " ms, decoder " << codecs[i].decLoadMs
                  << " ms, A2 " << (S[i].a2 ? "on" : "off") << " (peer decodes on " << S[i].peerDecCu << ")\n";
    }
    const double loadMs = std::chrono::duration<double, std::milli>(Clock::now() - tLoad0).count();
    // a stored incoming stream (duplex_bench's duplex mode): one decoder of the first setting, warmed with its AU 0
    std::vector<std::vector<std::byte>> incoming;
    std::optional<MlvcDecoder> fileDec;
    if (fileLoop) {
        incoming = LoadAus(a.incoming);
        ManagerParams p{}; p.computeUnit = Cu(S[first].decCu);
        auto m = MlvcManager::CreateFromDirectory(p, S[first].bundles);
        if (!m) Die("decoder manager: " + m.error().message());
        auto d = m->CreateDecoder();
        if (!d) Die("decoder");
        fileDec.emplace(std::move(d.value()));
        const auto t = Clock::now();
        auto r = fileDec->Decode(incoming[0]);
        codecs[first].decLoadMs = std::chrono::duration<double, std::milli>(Clock::now() - t).count();
        std::cerr << "decoder first-frame (init) ms: " << codecs[first].decLoadMs << (r ? "" : " FAILED") << "\n";
    }

    Shared sh;
    std::vector<TRow> sRows, rRows, cRows, lRows;
    std::vector<BRec> sB, rB;
    std::vector<std::vector<std::byte>> outAus, recvAus;
    std::vector<Decision> decisions;
    std::mutex decMu;
    struct SwitchEv { long slot, src; int from, to; int64_t atUs; };
    std::vector<SwitchEv> switches;
    long dropped = 0, failures = 0, lostFrames = 0, incomplete = 0;
    std::mutex memMu; std::vector<std::array<double, 2>> memRows;
    std::atomic<bool> running{ true };
    double t0EpochMsIdle = 0;

    if (idleMode) {  // hold the loaded models, sample memory, no call
        const auto tI = Clock::now();
        t0EpochMsIdle = NowUs() / 1000.0;
        while (Clock::now() < tI + std::chrono::seconds(a.seconds)) {
            memRows.push_back({ std::chrono::duration<double, std::milli>(Clock::now() - tI).count(), static_cast<double>(r0::ResidentBytes()) / 1e6 });
            std::this_thread::sleep_for(std::chrono::milliseconds(500));
        }
    }
    // offline: one pass, unpaced, controller inline, decode and save every frame
    if (offline && !idleMode) {
        fs::create_directories(a.outDir + "/decoded");
        std::map<int, std::ofstream> dec;
        std::ofstream idx(a.outDir + "/decoded/index.csv");
        idx << "frame,setting,width,height,file,offset_frames,hash,frame_type,qp,bytes,ok\n";
        std::map<int, long> nDec;
        r0::SeatRule seat; r0::Hold hold;
        const auto facesLab = a.faces == "vision" ? std::map<long, std::vector<Box>>{} : LoadFaces(a.faces, a.facesH, a.facesMinH360);
        int cur = first; bool forceNext = false;
        for (int i = 0; i < nS; ++i) if (codecs[i].state.load() == 2) codecs.ResetEncoder(i);  // fresh streams, as prepare
        for (long src = 0; src < clipLen; ++src) {
            int want = cur;
            if (!plan.empty()) want = planAt(src);
            const auto& fr = frameOf(cur, src, scratch);
            if (a.controller && src % a.detEvery == 0) {
                std::vector<Box> boxes; double fh;
                if (a.faces == "vision") {
                    auto d = r0::DetectFaces(fr.data(), S[cur].w, S[cur].h, a.detUnit);
                    for (auto& b : d.boxes) if (b.h * 360.0 / S[cur].h >= a.facesMinH360) boxes.push_back(b);
                    fh = S[cur].h;
                } else { auto it = facesLab.find(src); if (it != facesLab.end()) boxes = it->second; fh = a.facesH; }
                const auto res = seat.Update(boxes, fh);
                const std::string g = r0::SizeGroup(res.furthestH360);
                Decision d{}; d.slot = src; d.src = src; d.faces = static_cast<int>(boxes.size()); d.participants = res.participants;
                d.h360 = res.furthestH360; d.group = g; d.ps = r0::ReadPowerState();
                d.state = a.energyState != "auto" ? a.energyState : d.ps.lowPower ? "lpm" : d.ps.ac ? "ac" : "battery";
                d.current = S[cur].name;
                d.confirmed = hold.Push(res.participants, g);
                if (d.confirmed) {
                    const int maxRes = d.state == "lpm" ? a.lpmMax : d.state == "battery" ? a.batteryMax : 100000;
                    int pick = -1;
                    if (res.participants == 0) { pick = first; d.needRes = 0; }
                    else {
                        d.needRes = r0::NeedRes(res.furthestH360, a.rule);
                        std::vector<int> allowed; for (int i : ctl) if (S[i].h <= maxRes) allowed.push_back(i);
                        if (allowed.empty()) allowed.push_back(ctl.front());
                        for (int i : allowed) if (S[i].h >= d.needRes) { pick = i; break; }
                        if (pick < 0) { pick = allowed.back(); d.miss = 1; }
                    }
                    d.decision = S[pick].name; want = pick; d.requested = pick != cur;
                }
                d.effectiveSlot = d.requested ? src : -1;
                decisions.push_back(d);
            }
            if (want != cur) {
                if (codecs[want].state.load() != 2) {
                    if (!codecs.Load(want, frameOf(want, 0, scratch), nullptr, nullptr, nullptr)) Die("load " + S[want].name);
                    codecs.ResetEncoder(want);
                }
                switches.push_back({ src, src, cur, want, 0 }); cur = want; forceNext = true;
            }
            auto& slot = codecs[cur];
            const auto& in = frameOf(cur, src, scratch);
            const bool force = forceNext;
            forceNext = false;
            const auto pl = slot.plan.Next(*slot.enc, force);
            auto r = slot.enc->Encode(Nv12FrameView(S[cur].w, S[cur].h, std::span<const std::byte>(reinterpret_cast<const std::byte*>(in.data()), in.size())),
                                      EncodeParams{ .qp = QpParams(pl.qp), .forceIdr = force });
            if (!r) Die("encode failed at frame " + std::to_string(src));
            outAus.emplace_back(r->bitStream.begin(), r->bitStream.end());
            const int ft = static_cast<int>(r->info.frameType);
            auto dr = slot.dec->Decode(outAus.back());
            uint64_t hash = 0; int ok = static_cast<bool>(dr);
            if (dr) {
                hash = Fnv1a(dr->frame.YPlane());
            }
            if (dr && a.saveFrames != "none") {
                auto& f = dec[cur];
                if (!f.is_open()) f.open(a.outDir + "/decoded/" + S[cur].name + ".nv12", std::ios::binary);
                const auto& v = dr->frame;
                for (int y = 0; y < v.Height(); ++y) f.write(reinterpret_cast<const char*>(v.YPlane().data()) + static_cast<size_t>(y) * v.Stride(), v.Width());
                for (int y = 0; y < v.Height() / 2; ++y) f.write(reinterpret_cast<const char*>(v.UvPlane().data()) + static_cast<size_t>(y) * v.Stride(), v.Width());
            }
            if (!dr) ++failures;
            idx << src << ',' << S[cur].name << ',' << S[cur].w << ',' << S[cur].h << ',' << S[cur].name << ".nv12," << (ok ? nDec[cur]++ : -1)
                << ',' << std::hex << hash << std::dec << ',' << ft << ',' << pl.qp << ',' << outAus.back().size() << ',' << ok << '\n';
            sB.push_back({ 'E', src, src, 0, 0, 0, slot.enc->GetStats().inference.LatestMs(), slot.enc->GetStats().total.LatestMs(), ft,
                           outAus.back().size(), 1, cur, pl.qp });
        }
    }

    // ---- live modes ----
    Clock::time_point t0;
    double t0EpochMs = 0;
    if (!offline) {
        if (network && a.startAt > 0) {
            const double waitS = a.startAt - NowUs() / 1e6;
            if (waitS < 0) Die("--start-at is in the past (the models took too long to load)");
            t0 = Clock::now() + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(waitS));
            t0EpochMs = a.startAt * 1000.0;
        } else {
            t0 = Clock::now() + std::chrono::milliseconds(network ? 2000 : 200);
            t0EpochMs = NowUs() / 1000.0 + (network ? 2000.0 : 200.0);
        }
    }
    const auto tEnd = t0 + std::chrono::seconds(a.seconds);
    auto us = [&](Clock::time_point t) { return static_cast<int64_t>(std::chrono::duration_cast<std::chrono::microseconds>(t - t0).count()); };
    auto ms = [&](Clock::time_point t) { return std::chrono::duration<double, std::milli>(t - t0).count(); };
    const int64_t offsetUs = a.neSched == "offset4" ? periodUs / 4 : a.neSched == "offset2" ? periodUs / 2 : 0;

    // self loopback queue (S6 -> R1)
    struct Q { std::vector<std::byte> au; int setting; long slot; int64_t pushUs; int ft; };
    std::deque<Q> selfQ; std::mutex selfMu; std::condition_variable selfCv; bool selfDone = false;
    // network receive queue
    struct Ready { int64_t id; std::vector<std::byte> data; uint32_t nfrag; uint64_t firstUs, lastUs, sendUs; uint8_t ft, set; long lostBefore; long slot; };
    std::deque<Ready> readyQ; std::mutex qMu; std::condition_variable qCv; bool netDone = false;
    std::atomic<uint64_t> lastRxSendUs{ 0 }, lastRxArriveUs{ 0 };
    std::vector<std::array<double, 3>> clockRows; std::mutex clockMu;
    std::atomic<bool> peerDone{ false };
    const size_t payloadMax = static_cast<size_t>(a.mtu) - sizeof(PktHdr);
    auto sendAu = [&](uint32_t frame, const std::vector<std::byte>& au, uint8_t ft, uint8_t set, uint32_t slot) {
        const uint32_t nfrag = std::max<uint32_t>(1, static_cast<uint32_t>((au.size() + payloadMax - 1) / payloadMax));
        std::vector<char> pkt(sizeof(PktHdr) + payloadMax);
        for (uint32_t i = 0; i < nfrag; ++i) {
            PktHdr h{}; h.magic = MAGIC; h.frame = frame; h.frag = static_cast<uint16_t>(i); h.nfrag = static_cast<uint16_t>(nfrag);
            h.len = static_cast<uint32_t>(au.size()); h.frameType = ft; h.setting = set; h.slot = slot;
            h.echoT1Us = lastRxSendUs.load(); h.echoT2Us = lastRxArriveUs.load();
            const size_t off = i * payloadMax, n = au.empty() ? 0 : std::min(payloadMax, au.size() - off);
            h.sendUs = NowUs();
            std::memcpy(pkt.data(), &h, sizeof h);
            if (n) std::memcpy(pkt.data() + sizeof h, au.data() + off, n);
            sendto(sock, pkt.data(), sizeof h + n, 0, reinterpret_cast<sockaddr*>(&peerAddr), sizeof peerAddr);
        }
        return static_cast<int>(nfrag);
    };

    // ---------------------------------------------------------------- R2-R5 for one access unit
    std::map<int, std::ofstream> saveFiles;
    struct SavedRow { long slot, src; int set; long index; };
    std::vector<SavedRow> savedIdx; std::map<int, long> savedCount;
    auto decodeOne = [&](MlvcDecoder& dec, const std::vector<std::byte>& au, long slot, long src, int set, int64_t r1s, int64_t r1e,
                         double schedMs, int ftHint, std::vector<TRow>& rows, std::vector<BRec>& bench) {
        const auto s = Clock::now();
        auto res = dec.Decode(au);
        const auto e = Clock::now();
        const auto& st = dec.GetStats();
        const std::string dcu = set >= 0 && set < nS ? S[set].decCu : "-";
        const int64_t s0 = us(s), e0 = us(e);
        const int64_t r2 = s0 + static_cast<int64_t>((st.entropyCoding.LatestMs() + st.scaleDecoder.LatestMs()) * 1000);
        const int64_t r4s = e0 - static_cast<int64_t>(st.postprocess.LatestMs() * 1000);
        rows.push_back({ slot, src, 'R', "R1", r1s, r1e, "cpu", set, -1, static_cast<long>(au.size()), "" });
        rows.push_back({ slot, src, 'R', "R2", s0, std::min(r2, e0), "cpu", set, -1, 0, "" });
        rows.push_back({ slot, src, 'R', "R3", std::min(r2, e0), std::max(std::min(r2, e0), r4s), dcu, set, -1, 0, "" });
        rows.push_back({ slot, src, 'R', "R4", std::max(std::min(r2, e0), r4s), e0, "cpu", set, -1, 0, "" });
        int ft = ftHint, ok = static_cast<bool>(res);
        if (res) {
            ft = static_cast<int>(res->info.frameType);
            const auto t5 = Clock::now();
            const uint64_t h = Fnv1a(res->frame.YPlane());
            bool save = a.saveFrames == "all";
            if (a.saveFrames == "switches") for (auto& p : plan) if (std::labs(slot - p.first) <= 15 && p.first > 0) { save = true; break; }
            if (save) {
                auto& f = saveFiles[set];
                if (!f.is_open()) { fs::create_directories(a.outDir + "/decoded"); f.open(a.outDir + "/decoded/received_" + (set >= 0 && set < nS ? S[set].name : "x") + ".nv12", std::ios::binary); }
                const auto& v = res->frame;
                for (int y = 0; y < v.Height(); ++y) f.write(reinterpret_cast<const char*>(v.YPlane().data()) + static_cast<size_t>(y) * v.Stride(), v.Width());
                for (int y = 0; y < v.Height() / 2; ++y) f.write(reinterpret_cast<const char*>(v.UvPlane().data()) + static_cast<size_t>(y) * v.Stride(), v.Width());
                savedIdx.push_back({ slot, src, set, savedCount[set]++ });
            }
            std::ostringstream hs; hs << std::hex << h;
            rows.push_back({ slot, src, 'R', "R5", us(t5), us(Clock::now()), "cpu", set, res->qp, 0, hs.str() });
        } else {
            ++failures;
            rows.push_back({ slot, src, 'R', "R5", e0, e0, "cpu", set, -1, 0, "decode failed" });
        }
        bench.push_back({ 'D', slot, src, schedMs, ms(s), ms(e), st.inference.LatestMs(), st.total.LatestMs(), ft, au.size(), ok, set, res ? res->qp : -1 });
        if (slot >= a.warmupFrames) { sh.recvCount++; if (ms(e) - schedMs > a.deadlineMs) sh.lateRecv++; sh.PushSvc(sh.recvSvc, set, ms(e) - ms(s)); }
    };

    // ---------------------------------------------------------------- S1-S6 for one frame
    std::atomic<int> curA{ first };
    int cur = first;
    uint32_t seq = 1;
    auto encodeOne = [&](long k, long src, Clock::time_point sched, bool& sentOk) {
        // switch? (C7 request or plan)
        int want = cur;
        if (!plan.empty()) want = planAt(k);
        else if (a.controller) { const int w = sh.want.load(); if (w >= 0) want = w; }
        if (want != cur) {
            if (codecs[want].state.load() == 2 && codecs[want].enc) {
                switches.push_back({ k, src, cur, want, us(Clock::now()) });
                cur = want; curA.store(cur);
            } else if (codecs[want].state.load() == 0 && a.preload != "all" && !a.controller) {
                // a plan with on-demand loading: load now, in the call (that is what the policy costs)
                const auto t = Clock::now(); std::vector<uint8_t> tmp;
                codecs.Load(want, frameOf(want, 0, tmp), nullptr, nullptr, nullptr, true, !fileLoop);
                sRows.push_back({ k, src, 'S', "LOAD", us(t), us(Clock::now()), S[want].encCu, want, -1, 0, "on-demand load in the send thread" });
                if (codecs[want].state.load() == 2) { switches.push_back({ k, src, cur, want, us(Clock::now()) }); cur = want; curA.store(cur); }
            }
        }
        const bool force = !switches.empty() && switches.back().slot == k;
        auto& slot = codecs[cur];
        const auto s1 = Clock::now();
        const std::vector<uint8_t>* srcFrame = !source.empty() ? &source[src] : nullptr;
        if (!pre[cur].empty() && pre[cur].mapped()) {  // S1 reads the frame from disk: touch every page of it
            const uint8_t* p = pre[cur].at(src); volatile uint8_t sink = 0;
            for (size_t o = 0; o < pre[cur].fb; o += 4096) sink = sink + p[o];
        }
        const auto s1e = Clock::now();
        sRows.push_back({ k, src, 'S', "S1", us(s1), us(s1e), "cpu", cur, -1, 0, "" });
        // S2: downscale (or the prescaled frame)
        std::shared_ptr<std::vector<uint8_t>> s2buf;
        const uint8_t* in;
        if (!pre[cur].empty()) { in = pre[cur].at(src); }
        else {
            s2buf = std::make_shared<std::vector<uint8_t>>(static_cast<size_t>(S[cur].w) * S[cur].h * 3 / 2);
            r0::ScaleNv12(srcFrame->data(), a.sourceW, a.sourceH, s2buf->data(), S[cur].w, S[cur].h);
            in = s2buf->data();
        }
        const auto s2e = Clock::now();
        sRows.push_back({ k, src, 'S', "S2", us(s1e), us(s2e), "cpu", cur, -1, 0, pre[cur].empty() ? "scaled" : "prescaled" });
        if (a.controller && src % a.detEvery == 0) {  // hand S2's frame to the controller (read only)
            std::lock_guard<std::mutex> g(sh.jobMu);
            if (!s2buf) {
                if (pre[cur].mapped()) s2buf = std::make_shared<std::vector<uint8_t>>(in, in + pre[cur].fb);  // a copy for the controller
                else s2buf = std::shared_ptr<std::vector<uint8_t>>(&pre[cur].mem[static_cast<size_t>(src)], [](std::vector<uint8_t>*) {});
            }
            sh.jobs.push_back({ k, src, s2buf, S[cur].w, S[cur].h, cur, us(s2e) });
            sh.jobCv.notify_one();
        }
        // S3-S5: Encode()
        const auto pl = slot.plan.Next(*slot.enc, force);
        const auto e0 = Clock::now();
        auto res = slot.enc->Encode(Nv12FrameView(S[cur].w, S[cur].h, std::span<const std::byte>(reinterpret_cast<const std::byte*>(in), static_cast<size_t>(S[cur].w) * S[cur].h * 3 / 2)),
                                    EncodeParams{ .qp = QpParams(pl.qp), .forceIdr = force });
        const auto e1 = Clock::now();
        const auto& st = slot.enc->GetStats();
        const int64_t a0 = us(e0), a3 = us(e1);
        const int64_t a1 = std::min(a3, a0 + static_cast<int64_t>(st.preprocess.LatestMs() * 1000));
        const int64_t a2t = std::min(a3, a1 + static_cast<int64_t>(st.inference.LatestMs() * 1000));
        sRows.push_back({ k, src, 'S', "S3", a0, a1, "cpu", cur, pl.qp, 0, force ? "forced I-frame (switch)" : "" });
        sRows.push_back({ k, src, 'S', "S4", a1, a2t, S[cur].encCu, cur, pl.qp, 0, "" });
        BRec b{ 'E', k, src, ms(sched), ms(s1), ms(e1), st.inference.LatestMs(), st.total.LatestMs(), 0, 0, static_cast<bool>(res), cur, pl.qp };
        if (res) {
            b.frameType = static_cast<int>(res->info.frameType); b.bytes = res->bitStream.size();
            outAus.emplace_back(res->bitStream.begin(), res->bitStream.end());
            sRows.push_back({ k, src, 'S', "S5", a2t, a3, "cpu", cur, pl.qp, static_cast<long>(b.bytes), "type " + std::to_string(b.frameType) });
            if (a.slowMs > 0 && S[cur].name == a.slowSetting) {  // test only (--slow-ms): this setting made too slow
                const auto z0 = Clock::now();
                std::this_thread::sleep_for(std::chrono::microseconds(static_cast<int64_t>(a.slowMs * 1000)));
                sRows.push_back({ k, src, 'S', "SX", us(z0), us(Clock::now()), "cpu", cur, pl.qp, 0, "artificial delay (--slow-ms)" });
            }
            // S6
            const auto s6 = Clock::now();
            int nfrag = 0;
            if (network) nfrag = sendAu(seq++, outAus.back(), static_cast<uint8_t>(b.frameType), static_cast<uint8_t>(cur), static_cast<uint32_t>(k));
            else if (selfLoop && a.neSched != "turns") {
                std::lock_guard<std::mutex> g(selfMu);
                selfQ.push_back({ outAus.back(), cur, k, us(Clock::now()), b.frameType });
                selfCv.notify_one();
            }
            const auto s6e = Clock::now();
            sRows.push_back({ k, src, 'S', "S6", us(s6), us(s6e), "cpu", cur, pl.qp, static_cast<long>(b.bytes), network ? std::to_string(nfrag) + " packets" : "" });
            b.endMs = ms(s6e);  // end = encoded AND handed on (as e2_call; duplex_bench ends at Encode's return)
            if (fileLoop) b.endMs = ms(e1);
        } else {
            sRows.push_back({ k, src, 'S', "S5", a2t, a3, "cpu", cur, pl.qp, 0, "encode failed" });
        }
        b.startMs = ms(e0);
        sB.push_back(b);
        if (k >= a.warmupFrames) { sh.sentCount++; if (b.endMs - b.schedMs > a.deadlineMs) sh.lateSend++; sh.PushSvc(sh.sendSvc, cur, b.endMs - b.startMs); }
        sentOk = static_cast<bool>(res);
    };

    // the warm-up I-frame of the first setting is the stream's first access unit (slot -1), as duplex_bench
    if (!offline && !firstAu.empty()) {
        outAus.push_back(firstAu);
        sB.push_back({ 'E', -1, 0, 0, 0, 0, 0, 0, firstType, firstAu.size(), 1, first, firstQp });
        if (selfLoop) { selfQ.push_back({ firstAu, first, -1, 0, firstType }); }
    }

    // ---------------------------------------------------------------- threads
    auto senderLoop = [&] {
        if (network) {  // the warm-up I-frame is sequence number 0, sent at t0 - 50 ms so the peer is listening
            std::this_thread::sleep_until(t0 - std::chrono::milliseconds(50));
            sendAu(0u, firstAu, static_cast<uint8_t>(firstType), static_cast<uint8_t>(first), 0xFFFFFFFEu);
        }
        std::this_thread::sleep_until(t0);
        long k = 0;
        if (unpaced) {  // every frame starts as soon as the previous one is encoded; none is dropped
            for (;; ++k) {
                const auto sched = Clock::now();
                if (sched >= tEnd) break;
                bool ok;
                encodeOne(k, k % clipLen, sched, ok);
            }
        }
        while (!unpaced) {
            const auto now = Clock::now();
            if (now > t0 + period) {
                const long newest = static_cast<long>((now - t0) / period);
                if (newest > k) { dropped += newest - k; k = newest; }
            }
            const auto sched = t0 + k * period;
            if (sched >= tEnd) break;
            std::this_thread::sleep_until(sched);
            bool ok;
            encodeOne(k, k % clipLen, sched, ok);
            ++k;
        }
        if (network) { std::vector<std::byte> empty; for (int i = 0; i < 5; ++i) { sendAu(BYE, empty, 0, 0, 0); std::this_thread::sleep_for(std::chrono::milliseconds(20)); } }
        if (selfLoop) { std::lock_guard<std::mutex> g(selfMu); selfDone = true; selfCv.notify_all(); }
    };

    // loopback, stored stream: duplex_bench's receiver (no frame can be skipped)
    auto fileRecvLoop = [&] {
        std::this_thread::sleep_until(t0);
        for (long k = 0;; ++k) {
            const auto sched = unpaced ? Clock::now() : t0 + k * period + std::chrono::microseconds(offsetUs);
            if (unpaced ? sched >= tEnd : t0 + k * period >= tEnd) break;
            if (!unpaced) std::this_thread::sleep_until(sched);
            const long src = k % static_cast<long>(incoming.size());
            const int64_t r1 = us(Clock::now());
            decodeOne(*fileDec, incoming[src], k, src, first, r1, r1, ms(sched), -1, rRows, rB);
        }
    };

    // loopback, own stream: decode each frame when it is handed over (not before its slot + offset)
    auto selfRecvLoop = [&] {
        int lastSet = -1;
        while (true) {
            Q q;
            {
                std::unique_lock<std::mutex> lk(selfMu);
                selfCv.wait(lk, [&] { return !selfQ.empty() || selfDone; });
                if (selfQ.empty()) break;
                q = std::move(selfQ.front()); selfQ.pop_front();
            }
            const long k = q.slot;
            const auto earliest = t0 + std::max<long>(0, k) * period + std::chrono::microseconds(offsetUs);
            if (k >= 0) std::this_thread::sleep_until(earliest);
            if (codecs[q.setting].state.load() != 2 || !codecs[q.setting].dec) {
                const auto t = Clock::now(); std::vector<uint8_t> tmp;
                codecs.Load(q.setting, frameOf(q.setting, 0, tmp), nullptr, nullptr, nullptr, false, true);
                rRows.push_back({ k, -1, 'R', "LOAD", us(t), us(Clock::now()), S[q.setting].decCu, q.setting, -1, 0, "decoder loaded on demand" });
            }
            {
            std::lock_guard<std::mutex> g(codecs[q.setting].use);
            decodeOne(*codecs[q.setting].dec, q.au, k, k >= 0 ? k % clipLen : 0, q.setting, q.pushUs, us(Clock::now()),
                      k >= 0 ? ms(t0 + k * period) : 0, q.ft, rRows, rB);
            }
            // load on demand: once the new setting's first frame is decoded, the previous setting is released (both ends)
            if (a.preload == "ondemand" && lastSet >= 0 && lastSet != q.setting && codecs[lastSet].state.load() == 2) {
                const auto t = Clock::now();
                codecs.Unload(lastSet);
                rRows.push_back({ k, -1, 'R', "UNLOAD", us(t), us(Clock::now()), "cpu", lastSet, -1, 0, "released (ondemand)" });
            }
            lastSet = q.setting;
            recvAus.push_back(std::move(q.au));
        }
    };

    // network: one thread receives and time-stamps packets, one decodes (from e2_call)
    auto netLoop = [&] {
        struct Pending { std::vector<std::byte> data; std::vector<bool> got; uint32_t have = 0, nfrag = 0; uint64_t firstUs = 0, sendUs = 0; uint8_t ft = 0, set = 0; uint32_t slot = 0; };
        std::map<int64_t, Pending> pending;
        int64_t lastComplete = -1;
        std::vector<char> pkt(65536);
        const auto hardEnd = tEnd + std::chrono::seconds(3);
        while (!peerDone.load() && Clock::now() < hardEnd) {
            const ssize_t n = recvfrom(sock, pkt.data(), pkt.size(), 0, nullptr, nullptr);
            if (n < static_cast<ssize_t>(sizeof(PktHdr))) continue;
            const uint64_t arrive = NowUs();
            PktHdr h; std::memcpy(&h, pkt.data(), sizeof h);
            if (h.magic != MAGIC) continue;
            lastRxSendUs.store(h.sendUs); lastRxArriveUs.store(arrive);
            if (h.echoT1Us) {
                const double rtt = (double(arrive) - double(h.echoT1Us)) - (double(h.sendUs) - double(h.echoT2Us));
                const double off = ((double(h.echoT2Us) - double(h.echoT1Us)) + (double(h.sendUs) - double(arrive))) / 2.0;
                std::lock_guard<std::mutex> g(clockMu);
                if (clockRows.empty() || arrive - static_cast<uint64_t>(clockRows.back()[0] * 1e6) > 100000)
                    clockRows.push_back({ arrive / 1e6, rtt / 1000.0, off / 1000.0 });
            }
            if (h.frame == BYE) { peerDone.store(true); break; }
            const int64_t id = h.frame;
            if (id <= lastComplete) continue;
            auto& p = pending[id];
            if (p.nfrag == 0) { p.nfrag = h.nfrag; p.data.resize(h.len); p.got.assign(h.nfrag, false); p.firstUs = arrive; p.sendUs = h.sendUs; p.ft = h.frameType; p.set = h.setting; p.slot = h.slot; }
            if (h.frag < p.nfrag && !p.got[h.frag]) {
                const size_t off = static_cast<size_t>(h.frag) * payloadMax, len = static_cast<size_t>(n) - sizeof(PktHdr);
                if (off + len <= p.data.size()) std::memcpy(p.data.data() + off, pkt.data() + sizeof(PktHdr), len);
                p.got[h.frag] = true; ++p.have;
            }
            if (p.have < p.nfrag) continue;
            long gaveUp = 0;
            for (auto it = pending.begin(); it != pending.end();) { if (it->first < id) { ++gaveUp; it = pending.erase(it); } else break; }
            incomplete += gaveUp;
            const long lost = static_cast<long>(std::max<int64_t>(0, id - lastComplete - 1 - gaveUp));
            lostFrames += lost + gaveUp;
            Pending fr = std::move(pending[id]); pending.erase(id);
            {
                std::lock_guard<std::mutex> g(qMu);
                readyQ.push_back({ id, std::move(fr.data), fr.nfrag, fr.firstUs, arrive, fr.sendUs, fr.ft, fr.set, lost + gaveUp,
                                   fr.slot == 0xFFFFFFFEu ? -1L : static_cast<long>(fr.slot) });
            }
            qCv.notify_one();
            lastComplete = id;
        }
        { std::lock_guard<std::mutex> g(qMu); netDone = true; }
        qCv.notify_one();
    };
    auto netDecLoop = [&] {
        long n = 0;
        while (true) {
            Ready fr;
            {
                std::unique_lock<std::mutex> lk(qMu);
                qCv.wait(lk, [&] { return !readyQ.empty() || netDone; });
                if (readyQ.empty()) break;
                fr = std::move(readyQ.front()); readyQ.pop_front();
            }
            if (offsetUs > 0 && fr.slot >= 0) std::this_thread::sleep_until(t0 + fr.slot * period + std::chrono::microseconds(offsetUs));
            const int set = peerMap.empty() ? fr.set : (fr.set >= 0 && fr.set < static_cast<int>(peerMap.size()) ? peerMap[fr.set] : -1);
            const int64_t r1s = static_cast<int64_t>(fr.firstUs) - static_cast<int64_t>(t0EpochMs * 1000);
            const int64_t r1e = static_cast<int64_t>(fr.lastUs) - static_cast<int64_t>(t0EpochMs * 1000);
            const double dueMs = static_cast<double>(fr.lastUs) / 1000.0 - t0EpochMs;  // due = complete (as e2_call)
            if (set < 0 || set >= nS) { ++failures; rRows.push_back({ fr.slot, -1, 'R', "R1", r1s, r1e, "cpu", fr.set, -1, 0, "the peer's setting is not in this side's list" }); continue; }
            if (codecs[set].state.load() != 2 || !codecs[set].dec) {
                const auto t = Clock::now(); std::vector<uint8_t> tmp;
                codecs.Load(set, frameOf(set, 0, tmp), nullptr, nullptr, nullptr, false, true);
                rRows.push_back({ fr.slot, -1, 'R', "LOAD", us(t), us(Clock::now()), S[set].decCu, set, -1, 0, "decoder loaded on demand" });
            }
            std::lock_guard<std::mutex> g(codecs[set].use);
            decodeOne(*codecs[set].dec, fr.data, fr.slot, n++, set, r1s, r1e, dueMs, fr.ft, rRows, rB);
            if (fr.lostBefore) rRows.back().note += " lost_before=" + std::to_string(fr.lostBefore);
            recvAus.push_back(std::move(fr.data));
        }
    };

    // controller thread: C1-C7 on every labelled frame
    std::map<long, std::vector<Box>> facesLab;
    if (a.controller && a.faces != "vision") facesLab = LoadFaces(a.faces, a.facesH, a.facesMinH360);
    long lastSent = 0, lastLateS = 0, lastRecv = 0, lastLateR = 0;
    std::set<int> blocked; std::vector<std::string> guardLog;
    // one labelled frame: C1-C7 (in the controller thread, or inline in the serial thread with --det-inline on)
    auto processJob = [&](Shared::Job& job, r0::SeatRule& seat, r0::Hold& hold) {
        Decision d{}; d.slot = job.slot; d.src = job.src; const int curNow = curA.load(); d.current = S[curNow].name;
        // C1
        const auto c1 = Clock::now();
        std::vector<Box> boxes; double fh = job.h;
        if (a.faces == "vision") {
            auto det = r0::DetectFaces(job.frame->data(), job.w, job.h, a.detUnit);
            for (auto& b : det.boxes) if (b.h * 360.0 / job.h >= a.facesMinH360) boxes.push_back(b);
            d.unit = det.unitUsed; d.note = det.note;
        } else { auto it = facesLab.find(job.src); if (it != facesLab.end()) boxes = it->second; fh = a.facesH; d.unit = "file"; }
        job.frame.reset();
        const auto c1e = Clock::now();
        { std::ostringstream bs; bs.precision(1); bs << std::fixed;
          for (auto& b : boxes) bs << b.x * 360.0 / fh << ':' << b.y * 360.0 / fh << ':' << b.w * 360.0 / fh << ':' << b.h * 360.0 / fh << ';';
          d.boxes = bs.str(); }
        d.detMs = std::chrono::duration<double, std::milli>(c1e - c1).count();
        d.faces = static_cast<int>(boxes.size());
        cRows.push_back({ job.slot, job.src, 'C', "C1", us(c1), us(c1e), a.faces == "vision" ? a.detUnit : "file", job.setting, -1, d.faces,
                          "queued " + std::to_string((us(c1) - job.readyUs) / 1000.0) + " ms" });
        // C2
        const auto r = seat.Update(boxes, fh);
        d.participants = r.participants; d.h360 = r.furthestH360; d.group = r0::SizeGroup(r.furthestH360);
        const auto c2e = Clock::now();
        cRows.push_back({ job.slot, job.src, 'C', "C2", us(c1e), us(c2e), "cpu", job.setting, -1, d.participants, "" });
        // C3
        d.ps = r0::ReadPowerState();
        d.state = a.energyState != "auto" ? a.energyState : d.ps.lowPower ? "lpm" : d.ps.ac ? "ac" : "battery";
        const auto c3e = Clock::now();
        cRows.push_back({ job.slot, job.src, 'C', "C3", us(c2e), us(c3e), "cpu", job.setting, -1, 0, d.state });
        // C4: late frames since the last labelled frame
        const long ss = sh.sentCount.load(), ls = sh.lateSend.load(), rr = sh.recvCount.load(), lr = sh.lateRecv.load();
        d.lateSendPct = ss > lastSent ? 100.0 * (ls - lastLateS) / (ss - lastSent) : 0;
        d.lateRecvPct = rr > lastRecv ? 100.0 * (lr - lastLateR) / (rr - lastRecv) : 0;
        lastSent = ss; lastLateS = ls; lastRecv = rr; lastLateR = lr;
        // C4 timing guard: can this chip sustain the current setting? (median of the last 30 steady frames)
        int guardPick = -1;
        {
            std::vector<double> vs, vr;
            {
                std::lock_guard<std::mutex> g(sh.svcMu);
                for (auto it = sh.sendSvc.rbegin(); it != sh.sendSvc.rend() && vs.size() < 30; ++it) if (it->first == curNow) vs.push_back(it->second);
                for (auto it = sh.recvSvc.rbegin(); it != sh.recvSvc.rend() && vr.size() < 30; ++it) vr.push_back(it->second);
            }
            auto med = [](std::vector<double> v) { std::nth_element(v.begin(), v.begin() + v.size() / 2, v.end()); return v[v.size() / 2]; };
            if (vs.size() == 30) d.sendMedMs = med(vs);
            if (vr.size() == 30) d.recvMedMs = med(vr);
            const bool over = (d.sendMedMs > a.deadlineMs) || (d.recvMedMs > a.deadlineMs);
            if (a.guard == "on" && over && (sh.want.load() < 0 || sh.want.load() == curNow)) {
                int lower = -1;  // the next allowed setting below the current one
                for (int i : ctl) if (S[i].h < S[curNow].h && !blocked.count(i)) lower = i;
                if (lower >= 0) {
                    blocked.insert(curNow); guardPick = lower;
                    std::ostringstream gs; gs.precision(1); gs << std::fixed << "dropped " << S[curNow].name << " (send median " << d.sendMedMs
                        << " ms, receive median " << d.recvMedMs << " ms, deadline " << a.deadlineMs << " ms) -> " << S[lower].name;
                    d.guard = gs.str(); guardLog.push_back("slot " + std::to_string(job.slot) + ": " + d.guard);
                    std::lock_guard<std::mutex> g(sh.svcMu); sh.recvSvc.clear();
                } else d.guard = "over the deadline at the lowest setting (nothing lower)";
            }
        }
        const auto c4e = Clock::now();
        cRows.push_back({ job.slot, job.src, 'C', "C4", us(c3e), us(c4e), "cpu", job.setting, -1, 0, d.guard });
        // C5
        d.confirmed = hold.Push(d.participants, d.group);
        int pick = -1;
        if (d.confirmed) {
            const int maxRes = d.state == "lpm" ? a.lpmMax : d.state == "battery" ? a.batteryMax : 100000;
            if (d.participants == 0) { pick = first; d.needRes = 0; }
            else {
                d.needRes = r0::NeedRes(d.h360, a.rule);
                std::vector<int> allowed; for (int i : ctl) if (S[i].h <= maxRes && !blocked.count(i)) allowed.push_back(i);
                if (allowed.empty()) allowed.push_back(ctl.front());
                for (int i : allowed) if (S[i].h >= d.needRes) { pick = i; break; }
                if (pick < 0) { pick = allowed.back(); d.miss = 1; }
            }
            d.decision = S[pick].name;
        }
        if (guardPick >= 0) { pick = guardPick; d.decision = S[pick].name; }
        const auto c5e = Clock::now();
        cRows.push_back({ job.slot, job.src, 'C', "C5", us(c4e), us(c5e), "cpu", job.setting, -1, 0, d.decision });
        // C6: agreement for the chosen setting (A2 fixed per setting at the start)
        const auto c6e = Clock::now();
        if (pick >= 0) cRows.push_back({ job.slot, job.src, 'C', "C6", us(c5e), us(c6e), "cpu", pick, -1, 0, S[pick].a2 ? "A2 on" : "A2 off" });
        // C7: request the switch; make sure the new setting is loaded (preload policy)
        if (pick >= 0 && pick != sh.want.load() && !(sh.want.load() < 0 && pick == curNow)) {
            const auto c7 = Clock::now();
            if (codecs[pick].state.load() != 2) {
                std::vector<uint8_t> tmp;
                codecs.Load(pick, frameOf(pick, 0, tmp), nullptr, nullptr, nullptr, true, !fileLoop);
                lRows.push_back({ job.slot, job.src, 'C', "LOAD", us(c7), us(Clock::now()), S[pick].encCu, pick, -1, 0,
                                  "loaded for the switch (" + a.preload + ")" });
            }
            sh.want.store(pick);
            d.requested = 1;
            cRows.push_back({ job.slot, job.src, 'C', "C7", us(c7), us(Clock::now()), "cpu", pick, -1, 0, "switch to " + S[pick].name });
            if (a.preload != "all") {  // keep: the new setting, the current one, and (neighbors) the next up and down
                std::set<int> keep = a.preload == "neighbors" ? neighbors(pick) : std::set<int>{};
                keep.insert(pick); keep.insert(curA.load());
                for (int i = 0; i < nS; ++i) {
                    if (keep.count(i) && codecs[i].state.load() == 0) {
                        const auto t = Clock::now(); std::vector<uint8_t> tmp;
                        codecs.Load(i, frameOf(i, 0, tmp), nullptr, nullptr, nullptr, true, !fileLoop);
                        lRows.push_back({ job.slot, job.src, 'C', "LOAD", us(t), us(Clock::now()), S[i].encCu, i, -1, 0, "neighbour loaded" });
                    } else if (!keep.count(i) && codecs[i].state.load() == 2) {
                        const auto t = Clock::now();
                        codecs.Unload(i);
                        lRows.push_back({ job.slot, job.src, 'C', "UNLOAD", us(t), us(Clock::now()), "cpu", i, -1, 0, "released (" + a.preload + ")" });
                    }
                }
            }
        }
        std::lock_guard<std::mutex> g(decMu);
        d.timeUs = us(Clock::now());
        decisions.push_back(d);
    };
    auto controllerLoop = [&] {
        const bool qosOk = r0::SetThreadQos(a.ctlQos);
        if (!qosOk) std::cerr << "r0: QoS " << a.ctlQos << " not applied\n";
        r0::SeatRule seat; r0::Hold hold;
        while (true) {
            Shared::Job job;
            {
                std::unique_lock<std::mutex> lk(sh.jobMu);
                sh.jobCv.wait(lk, [&] { return !sh.jobs.empty() || sh.stop; });
                if (sh.jobs.empty()) break;
                job = std::move(sh.jobs.front()); sh.jobs.pop_front();
            }
            processJob(job, seat, hold);
        }
    };

    // memory and keep-warm
    auto memLoop = [&] {
        while (running.load()) {
            { std::lock_guard<std::mutex> g(memMu); memRows.push_back({ ms(Clock::now()), static_cast<double>(r0::ResidentBytes()) / 1e6 }); }
            std::this_thread::sleep_for(std::chrono::milliseconds(500));
        }
    };
    std::vector<std::thread> warm;
    int kwThreads = 0, kwDuty = 0, kwMb = 0;
    if (a.neSched == "keepwarm") {
        const auto f = Split(a.keepwarm, ',');
        if (f.size() != 3) Die("--keepwarm threads,duty%,MB");
        kwThreads = std::stoi(f[0]); kwDuty = std::stoi(f[1]); kwMb = std::stoi(f[2]);
    }

    std::thread tMem;
    if (!offline) {
        tMem = std::thread(memLoop);
        for (int i = 0; i < kwThreads; ++i) warm.emplace_back([&] {  // memstress-like: copy for duty % of every 20 ms
            std::vector<char> x(static_cast<size_t>(kwMb) << 20, 1), y(x.size());
            size_t off = 0; const size_t chunk = 1 << 20;
            while (running.load()) {
                const auto p0 = Clock::now(), busyEnd = p0 + std::chrono::microseconds(200 * kwDuty);
                while (Clock::now() < busyEnd) { std::memcpy(y.data() + off, x.data() + off, chunk); off = (off + chunk) % x.size(); }
                std::this_thread::sleep_until(p0 + std::chrono::milliseconds(20));
            }
        });
        std::thread tCtl;
        if (a.controller && !a.detInline) tCtl = std::thread(controllerLoop);
        if (a.neSched == "turns") {  // one thread: encode frame k, then decode frame k
            std::this_thread::sleep_until(t0);
            r0::SeatRule seatI; r0::Hold holdI;  // --det-inline: the controller's state, kept in this thread
            for (long k = 0;; ++k) {
                const auto sched = unpaced ? Clock::now() : t0 + k * period;
                if (sched >= tEnd) break;
                if (!unpaced) std::this_thread::sleep_until(sched);
                bool ok;
                encodeOne(k, k % clipLen, sched, ok);
                if (a.detInline) {  // serial: the labelled frame's C1-C7 here, between its encode and its decode
                    std::deque<Shared::Job> js;
                    { std::lock_guard<std::mutex> g(sh.jobMu); js.swap(sh.jobs); }
                    for (auto& j : js) processJob(j, seatI, holdI);
                }
                if (fileLoop) {
                    const long src = k % static_cast<long>(incoming.size());
                    const int64_t r1 = us(Clock::now());
                    decodeOne(*fileDec, incoming[src], k, src, first, r1, r1, ms(sched), -1, rRows, rB);
                } else if (ok) {
                    const int64_t r1 = us(Clock::now());
                    if (k == 0) { decodeOne(*codecs[first].dec, firstAu, -1, 0, first, r1, r1, 0, firstType, rRows, rB); recvAus.push_back(firstAu); }
                    decodeOne(*codecs[sB.back().setting].dec, outAus.back(), k, k % clipLen, sB.back().setting, r1, r1, ms(sched), -1, rRows, rB);
                    recvAus.push_back(outAus.back());
                }
            }
        } else {
            std::thread tS(senderLoop), tR, tN;
            if (fileLoop) tR = std::thread(fileRecvLoop);
            else if (selfLoop) tR = std::thread(selfRecvLoop);
            else { tN = std::thread(netLoop); tR = std::thread(netDecLoop); }
            tS.join(); tR.join(); if (tN.joinable()) tN.join();
        }
        { std::lock_guard<std::mutex> g(sh.jobMu); sh.stop = true; sh.jobCv.notify_all(); }
        if (tCtl.joinable()) tCtl.join();
        running.store(false);
        for (auto& t : warm) t.join();
        tMem.join();
    }

    // ---------------------------------------------------------------- outputs
    for (auto& d : decisions) if (d.requested) {
        for (auto& s : switches) if (s.slot >= d.slot && S[s.to].name == d.decision) { d.effectiveSlot = s.slot; break; }
    }
    {
        std::ofstream f(a.outDir + "/frames.csv");
        f << "slot,src,dir,task,start_us,end_us,dur_us,processor,setting,qp,bytes,note\n";
        for (auto* v : { &sRows, &rRows, &cRows, &lRows })
            for (const auto& r : *v)
                f << r.slot << ',' << r.src << ',' << r.dir << ',' << r.task << ',' << r.startUs << ',' << r.endUs << ',' << (r.endUs - r.startUs) << ','
                  << r.proc << ',' << (r.setting >= 0 && r.setting < nS ? S[r.setting].name : "-") << ',' << r.qp << ',' << r.bytes << ",\"" << r.note << "\"\n";
    }
    {
        std::ofstream f(a.outDir + "/bench_frames.csv");
        f << "dir,slot,src,sched_ms,start_ms,end_ms,service_ms,latency_ms,late,infer_ms,call_ms,frame_type,bytes,ok,warmup,setting,qp\n";
        for (auto* v : { &sB, &rB })
            for (const auto& r : *v) {
                const double lat = r.endMs - r.schedMs;
                f << r.dir << ',' << r.k << ',' << r.src << ',' << r.schedMs << ',' << r.startMs << ',' << r.endMs << ',' << (r.endMs - r.startMs) << ','
                  << lat << ',' << (lat > a.deadlineMs) << ',' << r.inferMs << ',' << r.totalMs << ',' << r.frameType << ',' << r.bytes << ',' << r.ok
                  << ',' << (r.k < a.warmupFrames) << ',' << (r.setting >= 0 && r.setting < nS ? S[r.setting].name : "-") << ',' << r.qp << '\n';
            }
    }
    {
        std::ofstream f(a.outDir + "/decisions.csv");
        f << "slot,src,time_us,faces,participants,furthest_h360,group,ac,battery_pct,low_power,state,late_send_pct,late_recv_pct,"
             "confirmed,need_res,decision,miss,current,requested,effective_slot,detect_ms,det_unit,note,boxes_360,send_med_ms,recv_med_ms,guard\n";
        for (const auto& d : decisions)
            f << d.slot << ',' << d.src << ',' << d.timeUs << ',' << d.faces << ',' << d.participants << ','
              << (d.h360 < 0 ? std::string("") : std::to_string(d.h360)) << ',' << d.group << ',' << d.ps.ac << ',' << d.ps.batteryPct << ','
              << d.ps.lowPower << ',' << d.state << ',' << d.lateSendPct << ',' << d.lateRecvPct << ',' << d.confirmed << ',' << d.needRes << ','
              << d.decision << ',' << d.miss << ',' << d.current << ',' << d.requested << ',' << d.effectiveSlot << ',' << d.detMs << ','
              << d.unit << ",\"" << d.note << "\"," << d.boxes << ',' << d.sendMedMs << ',' << d.recvMedMs << ",\"" << d.guard << "\"\n";
    }
    {
        std::ofstream f(a.outDir + "/switches.csv");
        f << "slot,src,from,to,at_us\n";
        for (const auto& s : switches) f << s.slot << ',' << s.src << ',' << S[s.from].name << ',' << S[s.to].name << ',' << s.atUs << '\n';
    }
    if (!savedIdx.empty()) {
        std::ofstream f(a.outDir + "/decoded/received_index.csv");
        f << "slot,src,setting,file,index\n";
        for (const auto& r : savedIdx) f << r.slot << ',' << r.src << ',' << S[r.set].name << ",received_" << S[r.set].name << ".nv12," << r.index << '\n';
    }
    if (!memRows.empty()) {
        std::ofstream f(a.outDir + "/memory.csv");
        f << "t_ms,resident_mb\n";
        for (const auto& m : memRows) f << m[0] << ',' << m[1] << '\n';
    }
    if (network) {
        std::ofstream c(a.outDir + "/clock.csv");
        c << "t4_epoch_s,rtt_ms,offset_ms\n"; c.precision(6);
        for (const auto& r : clockRows) c << std::fixed << r[0] << ',' << r[1] << ',' << r[2] << '\n';
    }
    WriteAusAndMlvc(a.outDir + "/outgoing", outAus);
    if (!recvAus.empty()) WriteAusAndMlvc(a.outDir + "/received", recvAus);
    double peakMb = 0; for (auto& m : memRows) peakMb = std::max(peakMb, m[1]);
    rusage ru{}; getrusage(RUSAGE_SELF, &ru);
    const auto ps = r0::ReadPowerState();
    std::ofstream meta(a.outDir + "/run.txt");
    meta.precision(15);
    meta << "t0_epoch_ms=" << (idleMode ? t0EpochMsIdle : t0EpochMs) << "\nprogram=r0\ncommand=" << a.cmdline << "\nmode=" << a.mode
         << "\nloop_source=" << (a.mode == "loopback" ? a.loopSource : "-") << "\nmachine=" << r0::ChipName() << "\nmemory_bytes=" << r0::MemoryBytes()
         << "\nos=" << r0::OsBuild() << "\npower_ac=" << ps.ac << "\nbattery_pct=" << ps.batteryPct << "\nlow_power_mode=" << ps.lowPower
         << "\nqp=" << a.qp << "\nqp_i_offset=" << a.qpIOffset << "\nqp_ltr_offset=" << a.qpLtrOffset << "\niframe_period=" << a.iframePeriod
         << "\nfps=" << a.fps << "\nunpaced=" << (unpaced ? 1 : 0) << "\ndet_inline=" << (a.detInline ? "on" : "off") << "\ndeadline_ms=" << a.deadlineMs << "\nseconds=" << a.seconds << "\nwarmup_frames=" << a.warmupFrames
         << "\nclip_frames=" << clipLen << "\ncontroller=" << (a.controller ? "on" : "off") << "\nfixed=" << a.fixed << "\nplan=" << a.plan
         << "\nctl_settings=" << a.ctlSettings << "\nrule=" << a.rule << "\nbattery_max=" << a.batteryMax << "\nlpm_max=" << a.lpmMax
         << "\nenergy_state=" << a.energyState << "\nfaces=" << a.faces << "\ndet_every=" << a.detEvery << "\ndet_unit=" << a.detUnit
         << "\nctl_qos=" << a.ctlQos << "\nhello_tag=" << a.helloTag << "\npeer_tag=" << peerTag << "\npeer_settings=" << Join(peerOrder, ",") << "\nsettings_map=" << mapNote << "\nguard=" << a.guard << "\ninput_mmap=" << a.inputMmap << "\nslow_ms=" << a.slowMs << "\nslow_setting=" << a.slowSetting << "\nguard_events=" << guardLog.size() << "\nguard_log=" << Join(guardLog, " | ") << "\npreload=" << a.preload << "\nne_sched=" << a.neSched << "\nkeepwarm=" << (kwThreads ? a.keepwarm : "-")
         << "\na2_mode=" << a.a2 << "\npeer=" << (network ? a.peer + ":" + std::to_string(a.port) : "-") << "\npeer_chip=" << peerChip
         << "\nagreement=" << agreeNote << "\nresolved_units=" << codecs.ResolvedCus() << "\nload_ms=" << loadMs
         << "\nencoder_dropped=" << dropped << "\ndecoder_failures=" << failures << "\nframes_sent=" << outAus.size()
         << "\nframes_received=" << recvAus.size() << "\nframes_lost=" << lostFrames << "\nframes_incomplete=" << incomplete
         << "\nswitches=" << switches.size() << "\ndecisions=" << decisions.size() << "\npeak_resident_mb=" << peakMb
         << "\nmax_rss_raw=" << ru.ru_maxrss << "\nsettings=" << nS << "\n";
    for (int i = 0; i < nS; ++i)
        meta << "setting" << i << "=" << S[i].name << "|" << S[i].bundles << "|" << S[i].w << "x" << S[i].h << "|" << S[i].encCu << "|" << S[i].decCu
             << "|" << S[i].input << "|a2=" << S[i].a2 << "|peer_dec=" << S[i].peerDecCu << "\nsetting" << i << "_enc_load_ms=" << codecs[i].encLoadMs
             << "\nsetting" << i << "_dec_load_ms=" << codecs[i].decLoadMs << "\n";
    std::cerr << "done: sent " << outAus.size() << ", received/decoded " << (offline ? outAus.size() : (fileLoop ? rB.size() : recvAus.size()))
              << ", decode failures " << failures << ", dropped " << dropped << ", switches " << switches.size() << ", decisions " << decisions.size()
              << " -> " << a.outDir << "\n";
    return 0;
}
