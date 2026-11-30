// seat_rule.h: the seat rule (controller/README.md section 1), the same algorithm as
// controller_data/scripts/participant_rule.py and E1's e1_decide.py, and the controller's decision rule (E1b).
// Units: face boxes in pixels of any frame size; heights are converted to "px at 360p" with the frame height.
#pragma once
#include <algorithm>
#include <cmath>
#include <string>
#include <tuple>
#include <vector>

namespace r0 {

struct Box { double x, y, w, h; };  // top-left corner, width, height (pixels of the analysed frame)

class SeatRule {
public:
    static constexpr double RADIUS = 1.0;  // face heights
    static constexpr int STILL = 3;        // labelled frames a new face must hold still to take a seat
    static constexpr int MISS = 2;         // labelled frames without a face near a seat empty it

    struct Result { int participants = 0; double furthestH360 = -1; };  // -1 = nobody

    // one labelled frame; frameH = height of the frame the boxes are in
    Result Update(const std::vector<Box>& boxes, double frameH)
    {
        std::vector<F> faces;
        for (const auto& b : boxes) faces.push_back({ b.x + b.w / 2, b.y + b.h / 2, b.h });
        // match faces to seats one-to-one, closest pairs first, within RADIUS seat face heights
        std::vector<std::tuple<double, int, int>> pairs;
        for (int i = 0; i < static_cast<int>(faces.size()); ++i)
            for (int j = 0; j < static_cast<int>(seats_.size()); ++j)
                pairs.emplace_back(Dist(faces[i], seats_[j]) / seats_[j].h, i, j);
        std::sort(pairs.begin(), pairs.end());
        std::vector<char> usedF(faces.size(), 0), usedS(seats_.size(), 0);
        for (const auto& [d, i, j] : pairs)
            if (d <= RADIUS && !usedF[i] && !usedS[j]) { usedF[i] = 1; usedS[j] = 1; }
        for (size_t j = 0; j < seats_.size(); ++j) seats_[j].missed = usedS[j] ? 0 : seats_[j].missed + 1;
        seats_.erase(std::remove_if(seats_.begin(), seats_.end(), [](const S& s) { return s.missed >= MISS; }), seats_.end());
        // faces near no seat: candidates that must hold still for STILL labelled frames in a row
        std::vector<F> freeF;
        for (size_t i = 0; i < faces.size(); ++i) {
            if (usedF[i]) continue;
            bool nearSeat = false;
            for (const auto& s : seats_) if (Dist(faces[i], s) <= RADIUS * s.h) { nearSeat = true; break; }
            if (!nearSeat) freeF.push_back(faces[i]);
        }
        std::vector<C> newC;
        for (const auto& f : freeF) {
            int best = -1; double bd = 0;
            for (int c = 0; c < static_cast<int>(cands_.size()); ++c) {
                const double d = Dist(f, cands_[c]);
                if (d <= RADIUS * cands_[c].h && (best < 0 || d < bd)) { best = c; bd = d; }
            }
            if (best >= 0) {
                const C c = cands_[best];
                cands_.erase(cands_.begin() + best);
                const int n = c.n + 1;
                if (n >= STILL) seats_.push_back({ f.x, f.y, f.h, 0 });
                else newC.push_back({ c.x, c.y, c.h, n });
            } else {
                newC.push_back({ f.x, f.y, f.h, 1 });
            }
        }
        cands_ = newC;  // a candidate not seen this frame starts again
        Result r;
        r.participants = static_cast<int>(seats_.size());
        for (const auto& s : seats_) {
            const double h = s.h * 360.0 / frameH;
            if (r.furthestH360 < 0 || h < r.furthestH360) r.furthestH360 = h;
        }
        return r;
    }

private:
    struct F { double x, y, h; };
    struct S { double x, y, h; int missed; };
    struct C { double x, y, h; int n; };
    template <class A, class B> static double Dist(const A& a, const B& b) { return std::hypot(a.x - b.x, a.y - b.y); }
    std::vector<S> seats_;
    std::vector<C> cands_;
};

inline std::string SizeGroup(double h)
{
    if (h < 0) return "";
    return h < 32 ? "<32" : h < 64 ? "32-63" : h < 128 ? "64-127" : ">=128";
}

// minimum coded resolution (lines) for the furthest face h (px at 360p); 0 = nobody
inline int NeedRes(double h, char rule)
{
    if (h < 0) return 0;
    if (rule == 'a') {
        for (int r : { 360, 540, 720, 1080 }) if (h * r / 360.0 >= 64.0) return r;
        return 1080;
    }
    return h >= 128 ? 360 : h >= 64 ? 540 : h >= 32 ? 720 : 1080;
}

// Step 8's hold rule: a new (participants, size group) state counts when it holds for HOLD labelled frames.
class Hold {
public:
    static constexpr int HOLD = 3;
    // returns true when this labelled frame confirms a new state
    bool Push(int participants, const std::string& group)
    {
        win_.push_back({ participants, group });
        if (win_.size() > HOLD) win_.erase(win_.begin());
        if (win_.size() < HOLD) return false;
        for (const auto& w : win_) if (w != win_[0]) return false;
        if (have_ && win_[0] == cur_) return false;
        cur_ = win_[0]; have_ = true;
        return true;
    }

private:
    std::vector<std::pair<int, std::string>> win_;
    std::pair<int, std::string> cur_;
    bool have_ = false;
};

}  // namespace r0
