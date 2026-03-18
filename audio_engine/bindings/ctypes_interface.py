# -*- coding: utf-8 -*-
"""Aurora ctypes bindings for native DLLs (WASAPI, ASIO, DSP)."""
from __future__ import annotations
import ctypes, logging, platform
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)
DLL_DIR = Path(__file__).parent.parent / "dll"

def _load(name: str):
    if platform.system() != "Windows": return None
    p = DLL_DIR / f"{name}.dll"
    if not p.exists():
        log.debug("DLL not built yet: %s  (run audio_engine/dll/build_dlls.bat)", name)
        return None
    try:
        dll = ctypes.WinDLL(str(p))
        log.info("Loaded: %s", p.name)
        return dll
    except OSError as e:
        log.warning("Cannot load %s: %s", name, e)
        return None

class WASAPIWrapper:
    SHARED=0; EXCLUSIVE=1
    def __init__(self):
        self._d = _load("wasapi_wrapper")
        if self._d:
            self._d.WASAPI_Init.argtypes=[ctypes.c_int]; self._d.WASAPI_Init.restype=ctypes.c_int
            self._d.WASAPI_GetDeviceCount.restype=ctypes.c_int
            self._d.WASAPI_GetDeviceName.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int]; self._d.WASAPI_GetDeviceName.restype=ctypes.c_int
            self._d.WASAPI_SetDevice.argtypes=[ctypes.c_wchar_p]; self._d.WASAPI_SetDevice.restype=ctypes.c_int
            self._d.WASAPI_GetLatencyMs.restype=ctypes.c_int
            self._d.WASAPI_GetSampleRate.restype=ctypes.c_int
            self._d.WASAPI_GetBitDepth.restype=ctypes.c_int
            self._d.WASAPI_SetVolume.argtypes=[ctypes.c_float]; self._d.WASAPI_SetVolume.restype=ctypes.c_int
            self._d.WASAPI_Shutdown.restype=None
    @property
    def available(self): return self._d is not None
    def init(self, mode=0): return self._d and self._d.WASAPI_Init(mode)==0
    def get_device_count(self): return self._d.WASAPI_GetDeviceCount() if self._d else 0
    def get_device_names(self):
        names=[]
        for i in range(self.get_device_count()):
            buf=ctypes.create_string_buffer(256)
            if self._d.WASAPI_GetDeviceName(i,buf,256)==0: names.append(buf.value.decode("utf-8","replace"))
        return names
    def get_latency_ms(self): return self._d.WASAPI_GetLatencyMs() if self._d else -1
    def get_sample_rate(self): return self._d.WASAPI_GetSampleRate() if self._d else 44100
    def get_bit_depth(self): return self._d.WASAPI_GetBitDepth() if self._d else 16
    def set_volume(self, v): return self._d and self._d.WASAPI_SetVolume(ctypes.c_float(v))==0
    def shutdown(self):
        if self._d: self._d.WASAPI_Shutdown()

class ASIOWrapper:
    def __init__(self):
        self._d = _load("asio_wrapper")
        if self._d:
            self._d.ASIO_Init.restype=ctypes.c_int
            self._d.ASIO_GetDriverCount.restype=ctypes.c_int
            self._d.ASIO_GetDriverName.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int]; self._d.ASIO_GetDriverName.restype=ctypes.c_int
            self._d.ASIO_LoadDriver.argtypes=[ctypes.c_char_p]; self._d.ASIO_LoadDriver.restype=ctypes.c_int
            self._d.ASIO_GetLatency.restype=ctypes.c_long
            self._d.ASIO_Shutdown.restype=None
    @property
    def available(self): return self._d is not None
    def init(self): return self._d and self._d.ASIO_Init()==0
    def get_driver_names(self):
        if not self._d: return []
        names=[]
        for i in range(self._d.ASIO_GetDriverCount()):
            buf=ctypes.create_string_buffer(256)
            if self._d.ASIO_GetDriverName(i,buf,256)==0: names.append(buf.value.decode("ascii","ignore"))
        return names
    def load_driver(self, name): return self._d and self._d.ASIO_LoadDriver(name.encode("ascii"))==0
    def get_latency_samples(self): return self._d.ASIO_GetLatency() if self._d else 0
    def shutdown(self):
        if self._d: self._d.ASIO_Shutdown()

class AudioProcessor:
    EQ_BANDS={"32":0,"64":1,"125":2,"250":3,"500":4,"1k":5,"2k":6,"4k":7,"8k":8,"16k":9}
    def __init__(self):
        self._d = _load("audio_processor")
        if self._d:
            self._d.DSP_Init.argtypes=[ctypes.c_int]; self._d.DSP_Init.restype=ctypes.c_int
            self._d.DSP_SetEQBand.argtypes=[ctypes.c_int,ctypes.c_float]; self._d.DSP_SetEQBand.restype=ctypes.c_int
            self._d.DSP_SetEQEnabled.argtypes=[ctypes.c_int]; self._d.DSP_SetEQEnabled.restype=None
            self._d.DSP_SetCompressor.argtypes=[ctypes.c_float]*5; self._d.DSP_SetCompressor.restype=ctypes.c_int
            self._d.DSP_SetCompressorEnabled.argtypes=[ctypes.c_int]; self._d.DSP_SetCompressorEnabled.restype=None
            self._d.DSP_SetCrossfeed.argtypes=[ctypes.c_int,ctypes.c_float]; self._d.DSP_SetCrossfeed.restype=None
            self._d.DSP_SetMasterGain.argtypes=[ctypes.c_float]; self._d.DSP_SetMasterGain.restype=None
            self._d.DSP_Reset.restype=None; self._d.DSP_Shutdown.restype=None
    @property
    def available(self): return self._d is not None
    def init(self, sr=44100): return self._d and self._d.DSP_Init(sr)==0
    def set_eq_bands(self, bands):
        if not self._d: return
        for k,db in bands.items():
            idx=self.EQ_BANDS.get(k)
            if idx is not None: self._d.DSP_SetEQBand(idx, ctypes.c_float(float(db)))
    def set_eq_enabled(self, v):
        if self._d: self._d.DSP_SetEQEnabled(1 if v else 0)
    def set_compressor(self, threshold=-18.0, ratio=4.0, attack=10.0, release=100.0, makeup=0.0):
        if self._d: self._d.DSP_SetCompressor(*[ctypes.c_float(x) for x in (threshold,ratio,attack,release,makeup)])
    def set_compressor_enabled(self, v):
        if self._d: self._d.DSP_SetCompressorEnabled(1 if v else 0)
    def set_crossfeed(self, enabled, level=0.3):
        if self._d: self._d.DSP_SetCrossfeed(1 if enabled else 0, ctypes.c_float(level))
    def set_master_gain(self, gain):
        if self._d: self._d.DSP_SetMasterGain(ctypes.c_float(gain))
    def reset(self):
        if self._d: self._d.DSP_Reset()
    def shutdown(self):
        if self._d: self._d.DSP_Shutdown()

_wasapi=None; _asio=None; _proc=None
def get_wasapi():
    global _wasapi
    if not _wasapi: _wasapi=WASAPIWrapper()
    return _wasapi
def get_asio():
    global _asio
    if not _asio: _asio=ASIOWrapper()
    return _asio
def get_processor():
    global _proc
    if not _proc: _proc=AudioProcessor()
    return _proc
def dll_status():
    return {"wasapi_wrapper.dll":get_wasapi().available,
            "asio_wrapper.dll":get_asio().available,
            "audio_processor.dll":get_processor().available}
