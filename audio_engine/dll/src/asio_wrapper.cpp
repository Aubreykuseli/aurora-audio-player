/**
 * Aurora Audio Player - ASIO Wrapper DLL
 * Provides ASIO (Audio Stream Input/Output) driver access for
 * ultra-low-latency professional audio output (<1ms).
 *
 * NOTE: ASIO SDK is NOT redistributable. You must download it from:
 *   https://www.steinberg.net/developers/
 * Place the ASIO SDK headers in: audio_engine/dll/include/asio/
 *
 * Build (MSVC):
 *   cl /LD /O2 /I include/asio asio_wrapper.cpp /Fe:asio_wrapper.dll
 *
 * Build (MinGW):
 *   g++ -shared -O2 -I include/asio asio_wrapper.cpp -o asio_wrapper.dll
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <string>
#include <vector>
#include <cstring>

// ---------------------------------------------------------------------------
// ASIO SDK stubs (replace with real ASIO SDK headers when available)
// ---------------------------------------------------------------------------
#ifdef ASIO_SDK_AVAILABLE
  #include "asiosys.h"
  #include "asio.h"
  #include "asiodrivers.h"
#else
  // Minimal type definitions so the file compiles without the ASIO SDK.
  // These are replaced by real ASIO types when the SDK is present.
  typedef long          ASIOError;
  typedef long          ASIOSampleRate;
  typedef long          ASIOBool;
  #define ASE_OK        0
  #define ASE_NotPresent -1000
  struct AsioDrivers { int driverCount = 0; };
  static AsioDrivers g_asio_drivers;
#endif

// ---------------------------------------------------------------------------
// Internal registry helpers (Windows registry contains ASIO driver list)
// ---------------------------------------------------------------------------
static std::vector<std::string> s_driver_names;
static int                      s_loaded_driver = -1;

static void _enumerate_asio_drivers() {
    s_driver_names.clear();
    HKEY hkey;
    if (RegOpenKeyExA(HKEY_LOCAL_MACHINE,
                      "SOFTWARE\\ASIO", 0, KEY_READ, &hkey) != ERROR_SUCCESS) {
        return;
    }
    char name[256];
    DWORD idx = 0, name_len = sizeof(name);
    while (RegEnumKeyExA(hkey, idx++, name, &name_len,
                         nullptr, nullptr, nullptr, nullptr) == ERROR_SUCCESS) {
        s_driver_names.push_back(std::string(name));
        name_len = sizeof(name);
    }
    RegCloseKey(hkey);
}

// ---------------------------------------------------------------------------
// Exported C API
// ---------------------------------------------------------------------------
extern "C" {

#define AURORA_API __declspec(dllexport)
#define AURORA_OK   0
#define AURORA_ERR -1

/**
 * Initialise the ASIO subsystem and enumerate available drivers.
 * @return AURORA_OK on success, AURORA_ERR if no ASIO drivers found.
 */
AURORA_API int ASIO_Init() {
    _enumerate_asio_drivers();
    return s_driver_names.empty() ? AURORA_ERR : AURORA_OK;
}

/**
 * Return the number of installed ASIO drivers.
 */
AURORA_API int ASIO_GetDriverCount() {
    return (int)s_driver_names.size();
}

/**
 * Get the name of an ASIO driver by index.
 * @param index    0-based driver index
 * @param buf      Output buffer (UTF-8)
 * @param buf_len  Buffer length in bytes
 * @return AURORA_OK on success
 */
AURORA_API int ASIO_GetDriverName(int index, char* buf, int buf_len) {
    if (index < 0 || index >= (int)s_driver_names.size() || !buf)
        return AURORA_ERR;
    strncpy_s(buf, buf_len, s_driver_names[index].c_str(), buf_len - 1);
    return AURORA_OK;
}

/**
 * Load and activate an ASIO driver by name.
 * @param name  Driver name (as returned by ASIO_GetDriverName)
 * @return AURORA_OK on success
 */
AURORA_API int ASIO_LoadDriver(const char* name) {
    if (!name) return AURORA_ERR;
    for (int i = 0; i < (int)s_driver_names.size(); i++) {
        if (s_driver_names[i] == std::string(name)) {
            s_loaded_driver = i;
            // In production: CoCreateInstance with driver CLSID from registry
            return AURORA_OK;
        }
    }
    return AURORA_ERR;
}

/**
 * Get the hardware latency in samples for the loaded driver.
 * Returns -1 if no driver is loaded.
 */
AURORA_API long ASIO_GetLatency() {
    if (s_loaded_driver < 0) return -1;
    // In production: call ASIOGetLatencies()
    return 64; // typical ASIO buffer size
}

/**
 * Get supported sample rate for the loaded driver.
 */
AURORA_API int ASIO_GetSampleRate() {
    if (s_loaded_driver < 0) return 44100;
    // In production: call ASIOGetSampleRate()
    return 44100;
}

/**
 * Get the preferred buffer size for the loaded driver.
 */
AURORA_API int ASIO_GetPreferredBufferSize() {
    if (s_loaded_driver < 0) return 256;
    // In production: call ASIOGetBufferSize()
    return 256;
}

/**
 * Start the ASIO stream.
 */
AURORA_API int ASIO_Start() {
    if (s_loaded_driver < 0) return AURORA_ERR;
    // In production: call ASIOStart()
    return AURORA_OK;
}

/**
 * Stop the ASIO stream.
 */
AURORA_API int ASIO_Stop() {
    if (s_loaded_driver < 0) return AURORA_ERR;
    // In production: call ASIOStop()
    return AURORA_OK;
}

/**
 * Unload the ASIO driver and free resources.
 */
AURORA_API void ASIO_Shutdown() {
    s_loaded_driver = -1;
    s_driver_names.clear();
}

BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    switch (fdwReason) {
        case DLL_PROCESS_ATTACH: DisableThreadLibraryCalls(hinstDLL); break;
        case DLL_PROCESS_DETACH: ASIO_Shutdown(); break;
    }
    return TRUE;
}

} // extern "C"
