# -*- coding: utf-8 -*-
"""
Aurora DLL Builder - Python fallback.
Tries every available compiler to build the DLLs.
Run: python3 build_dlls_python.py
"""
import os, sys, subprocess, shutil, platform
from pathlib import Path

HERE = Path(__file__).parent
SRC  = HERE / "src"

def run(cmd, **kw):
    print(f"  >> {' '.join(cmd)}")
    return subprocess.run(cmd, **kw).returncode == 0

def find_msvc():
    """Find vcvarsall.bat for MSVC."""
    import glob
    patterns = [
        r"C:\Program Files\Microsoft Visual Studio\*\*\VC\Auxiliary\Build\vcvars64.bat",
        r"C:\Program Files (x86)\Microsoft Visual Studio\*\*\VC\Auxiliary\Build\vcvars64.bat",
    ]
    for pat in patterns:
        matches = glob.glob(pat)
        if matches:
            return matches[-1]  # newest
    return None

def find_gcc():
    for p in ["g++", "x86_64-w64-mingw32-g++"]:
        if shutil.which(p):
            return p
    for d in [r"C:\msys64\mingw64\bin", r"C:\mingw64\bin", r"C:\mingw\bin"]:
        exe = os.path.join(d, "g++.exe")
        if os.path.exists(exe):
            return exe
    return None

def build_with_gcc(gpp: str):
    results = {}
    os.chdir(HERE)

    # audio_processor.dll (no Windows libs needed - most likely to succeed)
    ok = run([gpp, "-shared", "-O2", "-ffast-math",
              "-o", "audio_processor.dll",
              str(SRC / "audio_processor.cpp")])
    results["audio_processor.dll"] = ok

    # wasapi_wrapper.dll
    ok = run([gpp, "-shared", "-O2",
              "-o", "wasapi_wrapper.dll",
              str(SRC / "wasapi_wrapper.cpp"),
              "-I", str(HERE / "include"),
              "-lole32", "-loleaut32", "-luuid", "-lavrt"])
    results["wasapi_wrapper.dll"] = ok

    # asio_wrapper.dll
    ok = run([gpp, "-shared", "-O2",
              "-o", "asio_wrapper.dll",
              str(SRC / "asio_wrapper.cpp"),
              "-I", str(HERE / "include"),
              "-lole32"])
    results["asio_wrapper.dll"] = ok

    return results

def build_with_msvc(vcvars: str):
    """Compile using MSVC via a temp batch file."""
    import tempfile
    bat = tempfile.NamedTemporaryFile(suffix=".bat", delete=False, mode="w")
    bat.write(f'@call "{vcvars}" >nul 2>&1\n')
    for dll, src, libs in [
        ("audio_processor.dll", "audio_processor.cpp", ""),
        ("wasapi_wrapper.dll",  "wasapi_wrapper.cpp",  "Ole32.lib Oleaut32.lib Avrt.lib"),
        ("asio_wrapper.dll",    "asio_wrapper.cpp",    "Ole32.lib"),
    ]:
        bat.write(
            f'cl /nologo /LD /O2 /W3 /I "{HERE}\\include" '
            f'"{SRC}\\{src}" /Fe:"{HERE}\\{dll}" {libs} '
            f'/link /DLL /NODEFAULTLIB:MSVCRT >nul 2>&1\n'
            f'if exist "{HERE}\\{dll}" (echo [OK] {dll}) else (echo [FAIL] {dll})\n'
        )
    bat.write("exit /b 0\n")
    bat.close()
    subprocess.run(["cmd", "/c", bat.name])
    os.unlink(bat.name)
    return {dll: (HERE / dll).exists()
            for dll in ["audio_processor.dll","wasapi_wrapper.dll","asio_wrapper.dll"]}

def main():
    if platform.system() != "Windows":
        print("DLLs are Windows-only. On Linux/Mac, the player uses pygame.")
        return

    print("\n Aurora DLL Builder (Python)\n" + "="*44)

    # Try MSVC first
    vcvars = find_msvc()
    if vcvars:
        print(f"\n[INFO] Using MSVC: {vcvars}")
        results = build_with_msvc(vcvars)
    else:
        gcc = find_gcc()
        if gcc:
            print(f"\n[INFO] Using g++: {gcc}")
            results = build_with_gcc(gcc)
        else:
            print("\n[ERROR] No compiler found.")
            print("\nOptions:")
            print("  1. Install Visual Studio Build Tools (free):")
            print("     https://aka.ms/vs/17/release/vs_BuildTools.exe")
            print("     Workload: 'Desktop development with C++'")
            print()
            print("  2. Install MSYS2 + MinGW64:")
            print("     https://www.msys2.org/")
            print("     Then: pacman -S mingw-w64-x86_64-gcc")
            print()
            print("  The player works fine without DLLs (uses pygame fallback).")
            return

    print("\n Results:")
    for dll, ok in results.items():
        status = "[OK]  " if ok else "[SKIP]"
        print(f"  {status} {dll}")

    built = [d for d,ok in results.items() if ok]
    print(f"\n {len(built)}/3 DLLs built successfully.")
    if built:
        print(" Run 'python3 main.py' from the project root to use them.")

if __name__ == "__main__":
    main()
