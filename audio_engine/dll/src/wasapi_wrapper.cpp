/**
 * Aurora Audio Player - WASAPI Wrapper DLL
 * Provides Windows Audio Session API (WASAPI) exclusive/shared mode access.
 *
 * Build (requires Windows SDK + Visual Studio or MSYS2/MinGW):
 *   cl /LD /O2 /W3 wasapi_wrapper.cpp /Fe:wasapi_wrapper.dll
 *     Ole32.lib Oleaut32.lib Mmdevapi.lib Avrt.lib /link /DLL
 *
 * Or with CMake (see CMakeLists.txt in the dll/ folder).
 */

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <mmdeviceapi.h>
#include <audioclient.h>
#include <audiopolicy.h>
#include <avrt.h>
#include <functiondiscoverykeys_devpkey.h>
#include <comdef.h>
#include <string>
#include <vector>
#include <cstring>

#pragma comment(lib, "Ole32.lib")
#pragma comment(lib, "Oleaut32.lib")
#pragma comment(lib, "Avrt.lib")

// ---------------------------------------------------------------------------
// Exported C API  (callable from Python ctypes)
// ---------------------------------------------------------------------------
extern "C" {

#define AURORA_API __declspec(dllexport)

// Mode constants (match Python side)
#define WASAPI_SHARED    0
#define WASAPI_EXCLUSIVE 1

// Error codes
#define AURORA_OK        0
#define AURORA_ERR      -1

// Internal state
static IMMDeviceEnumerator* g_enumerator = nullptr;
static IMMDevice*           g_device     = nullptr;
static IAudioClient*        g_client     = nullptr;
static IAudioRenderClient*  g_render     = nullptr;
static HANDLE               g_event      = nullptr;
static int                  g_mode       = WASAPI_SHARED;
static bool                 g_initialised = false;
static UINT32               g_buffer_frames = 0;
static WAVEFORMATEX*        g_format     = nullptr;

/**
 * Initialise WASAPI.
 * @param mode  0 = shared, 1 = exclusive
 * @return AURORA_OK on success, AURORA_ERR on failure
 */
AURORA_API int WASAPI_Init(int mode) {
    if (g_initialised) return AURORA_OK;

    HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if (FAILED(hr) && hr != RPC_E_CHANGED_MODE) return AURORA_ERR;

    hr = CoCreateInstance(
        __uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL,
        __uuidof(IMMDeviceEnumerator), (void**)&g_enumerator);
    if (FAILED(hr)) return AURORA_ERR;

    g_mode = mode;
    g_initialised = true;
    return AURORA_OK;
}

/**
 * Return the number of audio output devices.
 */
AURORA_API int WASAPI_GetDeviceCount() {
    if (!g_enumerator) return 0;
    IMMDeviceCollection* col = nullptr;
    HRESULT hr = g_enumerator->EnumAudioEndpoints(
        eRender, DEVICE_STATE_ACTIVE, &col);
    if (FAILED(hr)) return 0;
    UINT count = 0;
    col->GetCount(&count);
    col->Release();
    return (int)count;
}

/**
 * Get the friendly name of device at index.
 * @param index    Device index (0-based)
 * @param buf      Output buffer (UTF-8)
 * @param buf_len  Buffer size in bytes
 * @return AURORA_OK on success
 */
AURORA_API int WASAPI_GetDeviceName(int index, char* buf, int buf_len) {
    if (!g_enumerator || !buf) return AURORA_ERR;

    IMMDeviceCollection* col = nullptr;
    HRESULT hr = g_enumerator->EnumAudioEndpoints(
        eRender, DEVICE_STATE_ACTIVE, &col);
    if (FAILED(hr)) return AURORA_ERR;

    IMMDevice* dev = nullptr;
    hr = col->Item((UINT)index, &dev);
    col->Release();
    if (FAILED(hr)) return AURORA_ERR;

    IPropertyStore* props = nullptr;
    hr = dev->OpenPropertyStore(STGM_READ, &props);
    dev->Release();
    if (FAILED(hr)) return AURORA_ERR;

    PROPVARIANT var;
    PropVariantInit(&var);
    hr = props->GetValue(PKEY_Device_FriendlyName, &var);
    props->Release();
    if (FAILED(hr)) return AURORA_ERR;

    // Convert wide string to UTF-8
    if (var.vt == VT_LPWSTR && var.pwszVal) {
        WideCharToMultiByte(CP_UTF8, 0, var.pwszVal, -1,
                            buf, buf_len, nullptr, nullptr);
    }
    PropVariantClear(&var);
    return AURORA_OK;
}

/**
 * Open a specific device for rendering.
 * @param device_id  Wide-char device ID string (from WASAPI enumeration)
 *                   Pass NULL to use the default device.
 * @return AURORA_OK on success
 */
AURORA_API int WASAPI_SetDevice(const wchar_t* device_id) {
    if (!g_enumerator) return AURORA_ERR;

    // Release previous device
    if (g_client)  { g_client->Release();  g_client  = nullptr; }
    if (g_device)  { g_device->Release();  g_device  = nullptr; }

    HRESULT hr;
    if (device_id == nullptr) {
        hr = g_enumerator->GetDefaultAudioEndpoint(eRender, eConsole, &g_device);
    } else {
        hr = g_enumerator->GetDevice(device_id, &g_device);
    }
    if (FAILED(hr)) return AURORA_ERR;

    hr = g_device->Activate(__uuidof(IAudioClient), CLSCTX_ALL,
                             nullptr, (void**)&g_client);
    if (FAILED(hr)) return AURORA_ERR;

    // Get mix format
    hr = g_client->GetMixFormat(&g_format);
    if (FAILED(hr)) return AURORA_ERR;

    AUDCLNT_SHAREMODE share =
        (g_mode == WASAPI_EXCLUSIVE) ? AUDCLNT_SHAREMODE_EXCLUSIVE
                                     : AUDCLNT_SHAREMODE_SHARED;

    DWORD flags = AUDCLNT_STREAMFLAGS_EVENTCALLBACK;
    REFERENCE_TIME buf_dur = 200000; // 20ms in 100ns units

    hr = g_client->Initialize(share, flags, buf_dur, 0, g_format, nullptr);
    if (FAILED(hr)) return AURORA_ERR;

    hr = g_client->GetBufferSize(&g_buffer_frames);
    if (FAILED(hr)) return AURORA_ERR;

    g_event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    g_client->SetEventHandle(g_event);

    hr = g_client->GetService(__uuidof(IAudioRenderClient), (void**)&g_render);
    if (FAILED(hr)) return AURORA_ERR;

    return AURORA_OK;
}

/**
 * Start audio stream playback.
 */
AURORA_API int WASAPI_Start() {
    if (!g_client) return AURORA_ERR;
    HRESULT hr = g_client->Start();
    return FAILED(hr) ? AURORA_ERR : AURORA_OK;
}

/**
 * Stop audio stream playback.
 */
AURORA_API int WASAPI_Stop() {
    if (!g_client) return AURORA_ERR;
    HRESULT hr = g_client->Stop();
    return FAILED(hr) ? AURORA_ERR : AURORA_OK;
}

/**
 * Get current stream latency in milliseconds.
 */
AURORA_API int WASAPI_GetLatencyMs() {
    if (!g_client) return -1;
    REFERENCE_TIME lat = 0;
    g_client->GetStreamLatency(&lat);
    return (int)(lat / 10000); // 100ns to ms
}

/**
 * Get current sample rate of the active device.
 */
AURORA_API int WASAPI_GetSampleRate() {
    if (!g_format) return 44100;
    return (int)g_format->nSamplesPerSec;
}

/**
 * Get current bit depth of the active device.
 */
AURORA_API int WASAPI_GetBitDepth() {
    if (!g_format) return 16;
    return (int)g_format->wBitsPerSample;
}

/**
 * Set master volume (0.0 - 1.0) via the session volume API.
 */
AURORA_API int WASAPI_SetVolume(float volume) {
    if (!g_device) return AURORA_ERR;
    ISimpleAudioVolume* vol_ctrl = nullptr;
    if (!g_client) return AURORA_ERR;
    HRESULT hr = g_client->GetService(
        __uuidof(ISimpleAudioVolume), (void**)&vol_ctrl);
    if (FAILED(hr)) return AURORA_ERR;
    hr = vol_ctrl->SetMasterVolume(volume, nullptr);
    vol_ctrl->Release();
    return FAILED(hr) ? AURORA_ERR : AURORA_OK;
}

/**
 * Release all WASAPI resources.
 */
AURORA_API void WASAPI_Shutdown() {
    if (g_render)     { g_render->Release();     g_render     = nullptr; }
    if (g_client)     { g_client->Release();     g_client     = nullptr; }
    if (g_device)     { g_device->Release();     g_device     = nullptr; }
    if (g_enumerator) { g_enumerator->Release(); g_enumerator = nullptr; }
    if (g_event)      { CloseHandle(g_event);    g_event      = nullptr; }
    if (g_format)     { CoTaskMemFree(g_format); g_format     = nullptr; }
    CoUninitialize();
    g_initialised = false;
}

/**
 * DLL entry point.
 */
BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    switch (fdwReason) {
        case DLL_PROCESS_ATTACH:
            DisableThreadLibraryCalls(hinstDLL);
            break;
        case DLL_PROCESS_DETACH:
            WASAPI_Shutdown();
            break;
    }
    return TRUE;
}

} // extern "C"
