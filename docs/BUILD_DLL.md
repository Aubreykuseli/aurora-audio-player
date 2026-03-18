# Building Aurora Native DLLs

Aurora includes three C++ DLLs that provide Windows-native audio features.
The player works without them (using pygame), but building them enables:

| DLL | What it enables |
|---|---|
| `wasapi_wrapper.dll` | WASAPI Exclusive mode, ultra-low latency, bit-perfect output |
| `asio_wrapper.dll` | ASIO professional driver support (<1ms latency) |
| `audio_processor.dll` | Native DSP: EQ, compressor, crossfeed (faster than Python) |

---

## Quick Build (Automated)

```
cd audio_engine\dll
build_dlls.bat
```

The script auto-detects Visual Studio or MinGW and builds everything.

---

## Manual Build - Visual Studio

### Prerequisites
- Visual Studio 2019 or 2022 (any edition, including free Community)
  https://visualstudio.microsoft.com/
- Windows 10/11 SDK (included with Visual Studio)
- CMake 3.16+ (included with Visual Studio, or https://cmake.org/)

### Steps

```cmd
cd audio_engine\dll

:: Create build directory
mkdir build_msvc && cd build_msvc

:: Configure
cmake .. -G "Visual Studio 17 2022" -A x64 -DCMAKE_BUILD_TYPE=Release

:: Build
cmake --build . --config Release

:: Copy DLLs to dll/ folder
cmake --install . --config Release
```

---

## Manual Build - MinGW (MSYS2)

### Prerequisites
- MSYS2: https://www.msys2.org/
- Inside MSYS2: `pacman -S mingw-w64-x86_64-gcc mingw-w64-x86_64-cmake`

### Steps

```bash
cd audio_engine/dll
mkdir build_mingw && cd build_mingw
cmake .. -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release
cmake --build .
cmake --install .
```

---

## ASIO Support (Optional)

ASIO requires the Steinberg ASIO SDK (free to download, not redistributable):

1. Go to https://www.steinberg.net/developers/
2. Download the ASIO SDK zip
3. Extract to `audio_engine/dll/include/asio/`
4. Rebuild - CMake will detect the SDK automatically

---

## Code Signing (for Distribution)

After building, sign the DLLs so Windows trusts them:

```
scripts\sign_and_trust.bat
```

Options:
- **Self-signed** (free): removes "blocked" flag but shows "Unknown Publisher"
- **Commercial cert** (~$100-400/yr): full SmartScreen trust
  - DigiCert: https://www.digicert.com/code-signing/
  - Sectigo: https://sectigo.com/ssl-certificates-tls/code-signing

---

## Full Release Build

To build everything (DLLs + PyInstaller exe + NSIS installer + sign):

```
scripts\build_release.bat
```

Output: `dist\AuroraAudioPlayer-Setup-2.0.0.exe`

---

## Verifying DLLs Are Loaded

Run the player and check the log:

```
python3 main.py --debug
```

Look for lines like:
```
[INFO] Loaded: wasapi_wrapper.dll
[INFO] Loaded: audio_processor.dll
[INFO] WASAPI backend ready
```

Or in Python:
```python
from audio_engine.bindings.ctypes_interface import dll_status
print(dll_status())
# {'wasapi_wrapper.dll': True, 'asio_wrapper.dll': False, 'audio_processor.dll': True}
```
