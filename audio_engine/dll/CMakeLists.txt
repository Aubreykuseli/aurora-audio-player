cmake_minimum_required(VERSION 3.16)
project(AuroraAudioEngine VERSION 2.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# ---------------------------------------------------------------------------
# Output directory - DLLs go into the dll/ folder directly
# ---------------------------------------------------------------------------
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR})
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_SOURCE_DIR})

# ---------------------------------------------------------------------------
# Compiler flags
# ---------------------------------------------------------------------------
if(MSVC)
    add_compile_options(/O2 /W3 /arch:AVX2 /MP)
    add_compile_definitions(_CRT_SECURE_NO_WARNINGS NOMINMAX WIN32_LEAN_AND_MEAN)
else()
    add_compile_options(-O3 -mavx2 -ffast-math -Wall -Wextra)
    add_compile_definitions(NOMINMAX WIN32_LEAN_AND_MEAN)
endif()

# ---------------------------------------------------------------------------
# WASAPI Wrapper DLL
# ---------------------------------------------------------------------------
add_library(wasapi_wrapper SHARED src/wasapi_wrapper.cpp)
target_include_directories(wasapi_wrapper PRIVATE include)
target_link_libraries(wasapi_wrapper
    Ole32 Oleaut32 Mmdevapi Avrt Propsys)
set_target_properties(wasapi_wrapper PROPERTIES
    OUTPUT_NAME "wasapi_wrapper"
    PREFIX ""
    SUFFIX ".dll")

# ---------------------------------------------------------------------------
# ASIO Wrapper DLL
# ---------------------------------------------------------------------------
add_library(asio_wrapper SHARED src/asio_wrapper.cpp)
target_include_directories(asio_wrapper PRIVATE include include/asio)

# Check if ASIO SDK is present
if(EXISTS "${CMAKE_SOURCE_DIR}/include/asio/asio.h")
    target_compile_definitions(asio_wrapper PRIVATE ASIO_SDK_AVAILABLE)
    message(STATUS "ASIO SDK found - building with full ASIO support")
else()
    message(WARNING
        "ASIO SDK not found in include/asio/ - building stub DLL.\n"
        "Download the ASIO SDK from https://www.steinberg.net/developers/\n"
        "and place headers in: audio_engine/dll/include/asio/")
endif()

target_link_libraries(asio_wrapper Ole32)
set_target_properties(asio_wrapper PROPERTIES
    OUTPUT_NAME "asio_wrapper"
    PREFIX ""
    SUFFIX ".dll")

# ---------------------------------------------------------------------------
# Audio Processor DLL (DSP effects)
# ---------------------------------------------------------------------------
add_library(audio_processor SHARED src/audio_processor.cpp)
target_include_directories(audio_processor PRIVATE include)
set_target_properties(audio_processor PROPERTIES
    OUTPUT_NAME "audio_processor"
    PREFIX ""
    SUFFIX ".dll")

# ---------------------------------------------------------------------------
# Install targets (copies DLLs to project root for Python to find)
# ---------------------------------------------------------------------------
install(TARGETS wasapi_wrapper asio_wrapper audio_processor
        RUNTIME DESTINATION ${CMAKE_SOURCE_DIR})

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
message(STATUS "")
message(STATUS "Aurora DLL build configuration:")
message(STATUS "  Compiler    : ${CMAKE_CXX_COMPILER_ID}")
message(STATUS "  Build type  : ${CMAKE_BUILD_TYPE}")
message(STATUS "  Output dir  : ${CMAKE_SOURCE_DIR}")
message(STATUS "")
message(STATUS "After build, DLLs will be in: audio_engine/dll/")
message(STATUS "Run build_dlls.bat to compile automatically.")
message(STATUS "")
