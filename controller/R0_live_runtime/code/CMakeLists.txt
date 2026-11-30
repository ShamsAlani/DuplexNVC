# R0, DuplexNVC's live runtime: C++20 (libmlvc needs it) + Objective-C++ for Apple Vision. macOS only.
cmake_minimum_required(VERSION 3.30)
project(r0 LANGUAGES CXX OBJCXX)
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_OBJCXX_STANDARD 20)
set(CMAKE_OBJCXX_STANDARD_REQUIRED ON)

include(FetchContent)
set(BOOST_INCLUDE_LIBRARIES json)
FetchContent_Declare(
    Boost
    URL https://github.com/boostorg/boost/releases/download/boost-1.91.0-1/boost-1.91.0-1-cmake.tar.xz
    URL_HASH SHA256=cc5dc5006ecbdf0051f90979be31b4eee5987d9ae14ae9fb9c03cfa43fa3cdad
    EXCLUDE_FROM_ALL
)
FetchContent_Declare(libmlvc GIT_REPOSITORY https://github.com/microsoft/libmlvc.git GIT_TAG main)
FetchContent_MakeAvailable(Boost libmlvc)   # -DFETCHCONTENT_SOURCE_DIR_LIBMLVC=<local libmlvc> uses the baseline's copy

add_executable(r0 r0.cpp platform_mac.mm)
set_source_files_properties(platform_mac.mm PROPERTIES COMPILE_OPTIONS "-fobjc-arc")
target_link_libraries(r0 PRIVATE libmlvc::libmlvc
    "-framework Foundation" "-framework CoreFoundation" "-framework CoreVideo" "-framework CoreML"
    "-framework Vision" "-framework IOKit" "-framework Accelerate")
