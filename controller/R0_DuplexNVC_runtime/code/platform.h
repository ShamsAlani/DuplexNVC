// platform.h: what R0 needs from the operating system. platform_mac.mm implements it with Apple Vision, IOKit,
// Accelerate (vImage) and pthread QoS; platform_mock.cpp is a stand-in used only to test R0 off the Mac.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

#include "seat_rule.h"

namespace r0 {

struct PowerState {
    bool ac = true;          // drawing from AC power
    int batteryPct = -1;     // -1 = unknown
    bool lowPower = false;   // Low Power Mode on
};

// Apple Vision face detection (VNDetectFaceRectanglesRequest) on an NV12 frame. unit: auto | ne | gpu | cpu
// (Vision's compute-device option, macOS 14+). Boxes in pixels of this frame, top-left origin.
// ok = false if the request failed or the unit could not be set (then 'note' says why).
struct Detection { std::vector<Box> boxes; bool ok = true; std::string unitUsed, note; };
Detection DetectFaces(const uint8_t* nv12, int w, int h, const std::string& unit);

PowerState ReadPowerState();

// NV12 downscale (Lanczos) from src (sw x sh) into dst (dw x dh); buffers tightly packed.
void ScaleNv12(const uint8_t* src, int sw, int sh, uint8_t* dst, int dw, int dh);

// quality-of-service class of the calling thread: user-interactive | user-initiated | default | utility | background
// returns false if not applied
bool SetThreadQos(const std::string& qos);

std::string ChipName();       // e.g. "Apple M4 Pro"
std::string OsBuild();        // e.g. "macOS 26.6.2 (25G83)"
long long MemoryBytes();
long long ResidentBytes();     // this process's physical memory now (macOS: phys_footprint)

}  // namespace r0
