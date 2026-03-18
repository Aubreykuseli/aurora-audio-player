/**
 * Aurora Audio Player - Audio Processor DLL
 * High-performance DSP effects: EQ, compressor, reverb, crossfeed.
 * Processes 32-bit float PCM audio buffers directly.
 *
 * Build (MSVC):
 *   cl /LD /O2 /arch:AVX2 audio_processor.cpp /Fe:audio_processor.dll
 *
 * Build (MinGW/GCC):
 *   g++ -shared -O3 -mavx2 -ffast-math audio_processor.cpp -o audio_processor.dll
 */

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cmath>
#include <cstring>
#include <algorithm>

extern "C" {

#define AURORA_API __declspec(dllexport)
#define AURORA_OK   0
#define AURORA_ERR -1
#define MAX_BANDS   10
#define PI          3.14159265358979323846

// ---------------------------------------------------------------------------
// Biquad filter (used for each EQ band)
// ---------------------------------------------------------------------------
struct BiquadFilter {
    double b0, b1, b2, a1, a2;
    double x1, x2, y1, y2;

    BiquadFilter() : b0(1),b1(0),b2(0),a1(0),a2(0),
                     x1(0),x2(0),y1(0),y2(0) {}

    void set_peak(double freq, double gain_db, double Q, double sample_rate) {
        double A  = pow(10.0, gain_db / 40.0);
        double w0 = 2.0 * PI * freq / sample_rate;
        double alpha = sin(w0) / (2.0 * Q);
        b0 =  1.0 + alpha * A;
        b1 = -2.0 * cos(w0);
        b2 =  1.0 - alpha * A;
        double a0 = 1.0 + alpha / A;
        a1 = -2.0 * cos(w0);
        a2 =  1.0 - alpha / A;
        // Normalise
        b0 /= a0; b1 /= a0; b2 /= a0;
        a1 /= a0; a2 /= a0;
    }

    double process(double x) {
        double y = b0*x + b1*x1 + b2*x2 - a1*y1 - a2*y2;
        x2 = x1; x1 = x;
        y2 = y1; y1 = y;
        return y;
    }

    void reset() { x1=x2=y1=y2=0.0; }
};

// ---------------------------------------------------------------------------
// Compressor state
// ---------------------------------------------------------------------------
struct Compressor {
    double threshold_db = -18.0;
    double ratio        = 4.0;
    double attack_ms    = 10.0;
    double release_ms   = 100.0;
    double makeup_db    = 0.0;
    double envelope     = 0.0;
    double sample_rate  = 44100.0;

    double attack_coef()  { return exp(-1.0 / (sample_rate * attack_ms  / 1000.0)); }
    double release_coef() { return exp(-1.0 / (sample_rate * release_ms / 1000.0)); }

    float process(float sample) {
        double level = fabs((double)sample);
        double ac = attack_coef(), rc = release_coef();
        if (level > envelope)
            envelope = ac * envelope + (1.0 - ac) * level;
        else
            envelope = rc * envelope + (1.0 - rc) * level;

        double level_db = (envelope > 1e-10) ? 20.0*log10(envelope) : -120.0;
        double gain_db  = 0.0;
        if (level_db > threshold_db)
            gain_db = threshold_db + (level_db - threshold_db) / ratio - level_db;

        double gain = pow(10.0, (gain_db + makeup_db) / 20.0);
        return (float)(sample * gain);
    }
};

// ---------------------------------------------------------------------------
// Global DSP state
// ---------------------------------------------------------------------------
static BiquadFilter g_eq_l[MAX_BANDS];  // left channel EQ
static BiquadFilter g_eq_r[MAX_BANDS];  // right channel EQ
static Compressor   g_comp_l, g_comp_r;
static double       g_eq_freqs[MAX_BANDS] = {32,64,125,250,500,1000,2000,4000,8000,16000};
static double       g_eq_gains[MAX_BANDS] = {0,0,0,0,0,0,0,0,0,0};
static double       g_sample_rate = 44100.0;
static bool         g_eq_enabled   = false;
static bool         g_comp_enabled = false;
static float        g_master_gain  = 1.0f;

// Crossfeed state (for headphone listening)
static bool  g_crossfeed = false;
static float g_cf_level  = 0.3f;
static float g_cf_prev_l = 0.0f;
static float g_cf_prev_r = 0.0f;

// ---------------------------------------------------------------------------
// API
// ---------------------------------------------------------------------------

/**
 * Initialise the DSP processor.
 * @param sample_rate  Audio sample rate (e.g. 44100, 48000, 96000)
 * @return AURORA_OK
 */
AURORA_API int DSP_Init(int sample_rate) {
    g_sample_rate = (double)sample_rate;
    g_comp_l.sample_rate = g_comp_r.sample_rate = g_sample_rate;

    // Rebuild all biquad filters
    for (int i = 0; i < MAX_BANDS; i++) {
        g_eq_l[i].set_peak(g_eq_freqs[i], g_eq_gains[i], 1.41, g_sample_rate);
        g_eq_r[i].set_peak(g_eq_freqs[i], g_eq_gains[i], 1.41, g_sample_rate);
        g_eq_l[i].reset(); g_eq_r[i].reset();
    }
    return AURORA_OK;
}

/**
 * Set EQ band gain.
 * @param band_index  0-9 (32Hz to 16kHz)
 * @param gain_db     Gain in dB (-12.0 to +12.0)
 */
AURORA_API int DSP_SetEQBand(int band_index, float gain_db) {
    if (band_index < 0 || band_index >= MAX_BANDS) return AURORA_ERR;
    g_eq_gains[band_index] = (double)gain_db;
    g_eq_l[band_index].set_peak(g_eq_freqs[band_index], (double)gain_db, 1.41, g_sample_rate);
    g_eq_r[band_index].set_peak(g_eq_freqs[band_index], (double)gain_db, 1.41, g_sample_rate);
    return AURORA_OK;
}

/**
 * Enable or disable the equalizer.
 */
AURORA_API void DSP_SetEQEnabled(int enabled) {
    g_eq_enabled = (enabled != 0);
}

/**
 * Configure the compressor.
 * @param threshold_db  Threshold in dBFS (e.g. -18.0)
 * @param ratio         Compression ratio (e.g. 4.0 = 4:1)
 * @param attack_ms     Attack time in milliseconds
 * @param release_ms    Release time in milliseconds
 * @param makeup_db     Make-up gain in dB
 */
AURORA_API int DSP_SetCompressor(float threshold_db, float ratio,
                                  float attack_ms, float release_ms,
                                  float makeup_db) {
    g_comp_l.threshold_db = g_comp_r.threshold_db = threshold_db;
    g_comp_l.ratio        = g_comp_r.ratio        = ratio;
    g_comp_l.attack_ms    = g_comp_r.attack_ms    = attack_ms;
    g_comp_l.release_ms   = g_comp_r.release_ms   = release_ms;
    g_comp_l.makeup_db    = g_comp_r.makeup_db    = makeup_db;
    return AURORA_OK;
}

/**
 * Enable or disable the compressor.
 */
AURORA_API void DSP_SetCompressorEnabled(int enabled) {
    g_comp_enabled = (enabled != 0);
}

/**
 * Set crossfeed for headphone listening.
 * @param enabled  1 = on, 0 = off
 * @param level    Crossfeed amount 0.0 - 1.0
 */
AURORA_API void DSP_SetCrossfeed(int enabled, float level) {
    g_crossfeed = (enabled != 0);
    g_cf_level  = std::max(0.0f, std::min(1.0f, level));
}

/**
 * Set master output gain.
 * @param gain  Linear gain (1.0 = unity, 0.5 = -6dB, 2.0 = +6dB)
 */
AURORA_API void DSP_SetMasterGain(float gain) {
    g_master_gain = std::max(0.0f, std::min(4.0f, gain));
}

/**
 * Process a stereo interleaved float buffer in-place.
 * @param buffer       Pointer to float[frame_count * 2] (L R L R ...)
 * @param frame_count  Number of stereo frames
 * @return AURORA_OK
 */
AURORA_API int DSP_ProcessStereo(float* buffer, int frame_count) {
    if (!buffer || frame_count <= 0) return AURORA_ERR;

    for (int i = 0; i < frame_count; i++) {
        float l = buffer[i*2];
        float r = buffer[i*2+1];

        // 1. Equalizer
        if (g_eq_enabled) {
            double dl = (double)l, dr = (double)r;
            for (int b = 0; b < MAX_BANDS; b++) {
                dl = g_eq_l[b].process(dl);
                dr = g_eq_r[b].process(dr);
            }
            l = (float)dl; r = (float)dr;
        }

        // 2. Compressor
        if (g_comp_enabled) {
            l = g_comp_l.process(l);
            r = g_comp_r.process(r);
        }

        // 3. Crossfeed (Bauer stereophonic-to-binaural)
        if (g_crossfeed) {
            float new_l = l + g_cf_level * g_cf_prev_r;
            float new_r = r + g_cf_level * g_cf_prev_l;
            g_cf_prev_l = l; g_cf_prev_r = r;
            l = new_l * (1.0f - g_cf_level * 0.5f);
            r = new_r * (1.0f - g_cf_level * 0.5f);
        }

        // 4. Master gain + soft clip
        l *= g_master_gain;
        r *= g_master_gain;
        l = std::max(-1.0f, std::min(1.0f, l));
        r = std::max(-1.0f, std::min(1.0f, r));

        buffer[i*2]   = l;
        buffer[i*2+1] = r;
    }
    return AURORA_OK;
}

/**
 * Compute RMS level for left and right channels.
 * @param buffer       Input float[frame_count * 2]
 * @param frame_count  Stereo frame count
 * @param rms_l        Output: left RMS (0.0 - 1.0)
 * @param rms_r        Output: right RMS (0.0 - 1.0)
 */
AURORA_API int DSP_GetRMSLevel(const float* buffer, int frame_count,
                                float* rms_l, float* rms_r) {
    if (!buffer || !rms_l || !rms_r || frame_count <= 0) return AURORA_ERR;
    double sum_l = 0.0, sum_r = 0.0;
    for (int i = 0; i < frame_count; i++) {
        sum_l += (double)buffer[i*2]   * buffer[i*2];
        sum_r += (double)buffer[i*2+1] * buffer[i*2+1];
    }
    *rms_l = (float)sqrt(sum_l / frame_count);
    *rms_r = (float)sqrt(sum_r / frame_count);
    return AURORA_OK;
}

/**
 * Reset all DSP state (clear filter memories).
 */
AURORA_API void DSP_Reset() {
    for (int i = 0; i < MAX_BANDS; i++) {
        g_eq_l[i].reset(); g_eq_r[i].reset();
    }
    g_comp_l.envelope = g_comp_r.envelope = 0.0;
    g_cf_prev_l = g_cf_prev_r = 0.0f;
}

/**
 * Free all DSP resources.
 */
AURORA_API void DSP_Shutdown() {
    DSP_Reset();
    g_eq_enabled   = false;
    g_comp_enabled = false;
    g_crossfeed    = false;
}

BOOL WINAPI DllMain(HINSTANCE hinstDLL, DWORD fdwReason, LPVOID lpvReserved) {
    switch (fdwReason) {
        case DLL_PROCESS_ATTACH: DisableThreadLibraryCalls(hinstDLL); break;
        case DLL_PROCESS_DETACH: DSP_Shutdown(); break;
    }
    return TRUE;
}

} // extern "C"
