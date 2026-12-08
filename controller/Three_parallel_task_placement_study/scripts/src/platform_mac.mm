// platform_mac.mm: R0's macOS layer (Objective-C++, ARC): Apple Vision face detection, power state (IOKit and
// NSProcessInfo), NV12 scaling (vImage, Lanczos), thread QoS, machine information.
#import <Accelerate/Accelerate.h>
#import <CoreML/CoreML.h>
#import <CoreVideo/CoreVideo.h>
#import <Foundation/Foundation.h>
#import <IOKit/ps/IOPSKeys.h>
#import <IOKit/ps/IOPowerSources.h>
#import <Vision/Vision.h>
#include <pthread.h>
#include <pthread/qos.h>
#include <mach/mach.h>
#include <sys/sysctl.h>

#include <cstring>

#include "platform.h"

namespace r0 {

static CVPixelBufferRef MakeNv12Buffer(const uint8_t* nv12, int w, int h)
{
    CVPixelBufferRef pb = nullptr;
    NSDictionary* attrs = @{ (__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey : @{} };
    if (CVPixelBufferCreate(kCFAllocatorDefault, w, h, kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
                            (__bridge CFDictionaryRef)attrs, &pb) != kCVReturnSuccess)
        return nullptr;
    CVPixelBufferLockBaseAddress(pb, 0);
    for (int plane = 0; plane < 2; ++plane) {
        uint8_t* dst = static_cast<uint8_t*>(CVPixelBufferGetBaseAddressOfPlane(pb, plane));
        const size_t stride = CVPixelBufferGetBytesPerRowOfPlane(pb, plane);
        const int rows = plane == 0 ? h : h / 2;
        const uint8_t* src = nv12 + (plane == 0 ? 0 : static_cast<size_t>(w) * h);
        for (int r = 0; r < rows; ++r) std::memcpy(dst + r * stride, src + static_cast<size_t>(r) * w, w);
    }
    CVPixelBufferUnlockBaseAddress(pb, 0);
    return pb;
}

// Pins every compute stage of the request to one kind of device. Returns the name used, or "" if not possible.
static std::string PinRequest(VNRequest* req, const std::string& unit, std::string& note)
{
    if (unit == "auto") return "auto";
    if (@available(macOS 14.0, *)) {
        NSError* err = nil;
        NSDictionary* stages = [req supportedComputeStageDevicesAndReturnError:&err];
        if (!stages) { note = "no compute stages"; return ""; }
        bool all = true;
        for (NSString* stage in stages) {
            id<MLComputeDeviceProtocol> pick = nil;
            for (id d in (NSArray*)stages[stage]) {
                const bool isNe = [d isKindOfClass:[MLNeuralEngineComputeDevice class]];
                const bool isGpu = [d isKindOfClass:[MLGPUComputeDevice class]];
                const bool isCpu = [d isKindOfClass:[MLCPUComputeDevice class]];
                if ((unit == "ne" && isNe) || (unit == "gpu" && isGpu) || (unit == "cpu" && isCpu)) { pick = d; break; }
            }
            if (pick) [req setComputeDevice:pick forComputeStage:(VNComputeStage)stage];
            else all = false;
        }
        if (!all) note = "some stages have no " + unit + " device (they keep Vision's choice)";
        return unit;
    }
    if (unit == "cpu") {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
        req.usesCPUOnly = YES;
#pragma clang diagnostic pop
        return "cpu";
    }
    note = "compute devices need macOS 14";
    return "";
}

Detection DetectFaces(const uint8_t* nv12, int w, int h, const std::string& unit)
{
    Detection out;
    @autoreleasepool {
        CVPixelBufferRef pb = MakeNv12Buffer(nv12, w, h);
        if (!pb) { out.ok = false; out.note = "pixel buffer"; return out; }
        VNDetectFaceRectanglesRequest* req = [[VNDetectFaceRectanglesRequest alloc] init];
        out.unitUsed = PinRequest(req, unit, out.note);
        if (out.unitUsed.empty()) out.ok = false;
        VNImageRequestHandler* handler = [[VNImageRequestHandler alloc] initWithCVPixelBuffer:pb options:@{}];
        NSError* err = nil;
        if (![handler performRequests:@[ req ] error:&err]) {
            out.ok = false;
            out.note = err ? std::string([[err localizedDescription] UTF8String]) : "perform failed";
        }
        for (VNFaceObservation* o in req.results) {
            const CGRect b = o.boundingBox;  // normalised, origin bottom-left
            out.boxes.push_back({ b.origin.x * w, (1.0 - b.origin.y - b.size.height) * h, b.size.width * w, b.size.height * h });
        }
        CVPixelBufferRelease(pb);
    }
    return out;
}

PowerState ReadPowerState()
{
    PowerState s;
    CFTypeRef blob = IOPSCopyPowerSourcesInfo();
    if (blob) {
        CFStringRef type = IOPSGetProvidingPowerSourceType(blob);
        if (type) s.ac = CFStringCompare(type, CFSTR(kIOPMACPowerKey), 0) == kCFCompareEqualTo;
        CFArrayRef list = IOPSCopyPowerSourcesList(blob);
        if (list) {
            for (CFIndex i = 0; i < CFArrayGetCount(list); ++i) {
                CFDictionaryRef d = IOPSGetPowerSourceDescription(blob, CFArrayGetValueAtIndex(list, i));
                if (!d) continue;
                CFNumberRef cur = (CFNumberRef)CFDictionaryGetValue(d, CFSTR(kIOPSCurrentCapacityKey));
                CFNumberRef max = (CFNumberRef)CFDictionaryGetValue(d, CFSTR(kIOPSMaxCapacityKey));
                int c = 0, m = 0;
                if (cur && max && CFNumberGetValue(cur, kCFNumberIntType, &c) && CFNumberGetValue(max, kCFNumberIntType, &m) && m > 0)
                    s.batteryPct = static_cast<int>(100.0 * c / m + 0.5);
            }
            CFRelease(list);
        }
        CFRelease(blob);
    }
    s.lowPower = [[NSProcessInfo processInfo] isLowPowerModeEnabled];
    return s;
}

void ScaleNv12(const uint8_t* src, int sw, int sh, uint8_t* dst, int dw, int dh)
{
    vImage_Buffer sy{ const_cast<uint8_t*>(src), static_cast<vImagePixelCount>(sh), static_cast<vImagePixelCount>(sw), static_cast<size_t>(sw) };
    vImage_Buffer dy{ dst, static_cast<vImagePixelCount>(dh), static_cast<vImagePixelCount>(dw), static_cast<size_t>(dw) };
    vImageScale_Planar8(&sy, &dy, nullptr, kvImageHighQualityResampling);
    vImage_Buffer suv{ const_cast<uint8_t*>(src) + static_cast<size_t>(sw) * sh, static_cast<vImagePixelCount>(sh / 2),
                       static_cast<vImagePixelCount>(sw / 2), static_cast<size_t>(sw) };
    vImage_Buffer duv{ dst + static_cast<size_t>(dw) * dh, static_cast<vImagePixelCount>(dh / 2), static_cast<vImagePixelCount>(dw / 2),
                       static_cast<size_t>(dw) };
    vImageScale_CbCr8(&suv, &duv, nullptr, kvImageHighQualityResampling);
}

bool SetThreadQos(const std::string& q)
{
    qos_class_t c = QOS_CLASS_DEFAULT;
    if (q == "user-interactive") c = QOS_CLASS_USER_INTERACTIVE;
    else if (q == "user-initiated") c = QOS_CLASS_USER_INITIATED;
    else if (q == "default") c = QOS_CLASS_DEFAULT;
    else if (q == "utility") c = QOS_CLASS_UTILITY;
    else if (q == "background") c = QOS_CLASS_BACKGROUND;
    else return false;
    return pthread_set_qos_class_self_np(c, 0) == 0;
}

static std::string Sysctl(const char* name)
{
    size_t n = 0;
    if (sysctlbyname(name, nullptr, &n, nullptr, 0) != 0 || n == 0) return "";
    std::string s(n, '\0');
    if (sysctlbyname(name, s.data(), &n, nullptr, 0) != 0) return "";
    while (!s.empty() && s.back() == '\0') s.pop_back();
    return s;
}

std::string ChipName() { return Sysctl("machdep.cpu.brand_string"); }

std::string OsBuild()
{
    NSString* v = [[NSProcessInfo processInfo] operatingSystemVersionString];
    return std::string("macOS ") + [v UTF8String];
}

long long MemoryBytes()
{
    long long m = 0; size_t n = sizeof m;
    return sysctlbyname("hw.memsize", &m, &n, nullptr, 0) == 0 ? m : 0;
}

long long ResidentBytes()
{
    task_vm_info_data_t info{}; mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&info), &n) != KERN_SUCCESS) return 0;
    return static_cast<long long>(info.phys_footprint);
}

}  // namespace r0
