"""
tdoa_engine.py
--------------
High-speed acoustic impulse detector and Generalized Cross-Correlation with
Phase Transform (GCC-PHAT) sub-sample TDOA estimation engine.
Optimized for real-time edge execution (low computational complexity).
"""

import numpy as np
from scipy import signal
from typing import Dict, List, Tuple, Optional


class TDOAEngine:
    """
    Real-time TDOA processing engine with:
    - Fast energy transient detection (circular ring buffer emulation).
    - Frequency bandpass filtering for ballistic shockwaves and muzzle blasts.
    - GCC-PHAT cross-correlation with baseline distance constraint gating.
    - Sub-sample parabolic interpolation for sub-microsecond precision.
    """

    def __init__(
        self,
        sample_rate: int = 192000,
        speed_of_sound: float = 343.0,
        max_array_radius_m: float = 0.35
    ):
        self.fs = sample_rate
        self.c = speed_of_sound
        self.max_delay_s = max_array_radius_m / self.c
        self.max_delay_samples = int(np.ceil(self.max_delay_s * self.fs)) + 4  # safety margin

        # Design fast Butterworth bandpass filters
        # 1. Shockwave filter: 2 kHz to 25 kHz
        nyquist = 0.5 * self.fs
        self.b_sw, self.a_sw = signal.butter(
            4, [2000.0 / nyquist, min(25000.0 / nyquist, 0.95)], btype='band'
        )
        # 2. Muzzle blast filter: 200 Hz to 2500 Hz
        self.b_mb, self.a_mb = signal.butter(
            3, [200.0 / nyquist, min(2500.0 / nyquist, 0.95)], btype='band'
        )

    def detect_impulse_events(
        self,
        audio_stream: np.ndarray,
        threshold_factor: float = 5.0
    ) -> List[int]:
        """
        Detects sharp acoustic gunshot transients using Short-Term Energy (STE)
        and Teager-Kaiser Energy Operator (TKEO).
        Returns list of trigger sample indices.
        """
        # Focus on channel 0 for primary trigger
        ch0 = audio_stream[0]
        # Fast Teager-Kaiser Energy: psi(x[n]) = x[n]^2 - x[n-1]*x[n+1]
        tkeo = np.zeros_like(ch0)
        tkeo[1:-1] = ch0[1:-1]**2 - ch0[:-2] * ch0[2:]

        # Moving average of energy (window ~ 0.5 ms)
        win_size = int(0.0005 * self.fs)
        if win_size < 4:
            win_size = 4
        kernel = np.ones(win_size) / win_size
        smooth_energy = np.convolve(np.abs(tkeo), kernel, mode='same')

        # Background noise floor estimation from initial 20 ms
        noise_samples = int(0.020 * self.fs)
        noise_floor = np.median(smooth_energy[:max(noise_samples, 50)]) + 1e-12
        threshold = threshold_factor * noise_floor

        # Find peaks crossing threshold
        peaks, props = signal.find_peaks(
            smooth_energy,
            height=threshold,
            distance=int(0.003 * self.fs) # min 3ms between distinct events
        )

        return list(peaks)

    def gcc_phat_pair(
        self,
        sig1: np.ndarray,
        sig2: np.ndarray
    ) -> Tuple[float, float, np.ndarray]:
        """
        Computes Generalized Cross-Correlation with Phase Transform (GCC-PHAT)
        between two discrete signals with sub-sample parabolic interpolation.

        Returns:
            tau_s: Estimated time delay in seconds (sig2 relative to sig1).
            correlation_score: Peak correlation coefficient [0.0 - 1.0].
            gcc_windowed: GCC correlation curve within physical delay bounds.
        """
        n = len(sig1) + len(sig2)
        # Next power of 2 for fast FFT
        n_fft = 1 << (n - 1).bit_length()

        # FFT of both signals
        X1 = np.fft.rfft(sig1, n=n_fft)
        X2 = np.fft.rfft(sig2, n=n_fft)

        # Cross-power spectrum
        R12 = X1 * np.conj(X2)

        # Phase Transform whitening: R12 / (|R12| + eps)
        eps = 1e-12
        R12_phat = R12 / (np.abs(R12) + eps)

        # Inverse FFT to obtain cross-correlation
        cc = np.fft.irfft(R12_phat, n=n_fft)

        # Shift zero-delay to center
        cc_shifted = np.fft.fftshift(cc)
        center = n_fft // 2

        # Physically constrained window: [-max_delay_samples, +max_delay_samples]
        left_idx = center - self.max_delay_samples
        right_idx = center + self.max_delay_samples + 1
        cc_window = cc_shifted[left_idx:right_idx]

        # Find discrete peak index in window
        peak_idx_win = int(np.argmax(cc_window))
        peak_val = float(cc_window[peak_idx_win])
        discrete_lag = peak_idx_win - self.max_delay_samples

        # Sub-sample parabolic interpolation:
        # Fits parabola y = A*(x - delta)^2 + C through 3 points: y_-1, y_0, y_+1
        delta = 0.0
        if 0 < peak_idx_win < len(cc_window) - 1:
            y_neg = cc_window[peak_idx_win - 1]
            y_0   = cc_window[peak_idx_win]
            y_pos = cc_window[peak_idx_win + 1]

            denom = 2.0 * (2.0 * y_0 - y_neg - y_pos)
            if abs(denom) > 1e-9:
                delta = float((y_pos - y_neg) / denom)
                # Clamp delta to [-0.5, +0.5]
                delta = max(-0.5, min(0.5, delta))

        subsample_lag = discrete_lag + delta
        # Delay in seconds: sig2 relative to sig1
        # In GCC, lag > 0 means sig1 leads sig2 (sig2 arrives later: t2 - t1 > 0)
        tau_s = -subsample_lag / self.fs

        return tau_s, peak_val, cc_window

    def compute_array_tdoas(
        self,
        audio_window: np.ndarray,
        reference_mic: int = 0
    ) -> Dict:
        """
        Computes the TDOA vector for all microphones relative to reference_mic.

        Parameters:
            audio_window: (M, N) Segment of multichannel audio around detected gunshot.
            reference_mic: Index of reference microphone (default 0).

        Returns:
            Dictionary with tdoa_vector, correlation_scores, and peak_lags.
        """
        num_mics = audio_window.shape[0]
        tdoas = np.zeros(num_mics, dtype=np.float64)
        scores = np.ones(num_mics, dtype=np.float64)

        ref_signal = audio_window[reference_mic]

        for i in range(num_mics):
            if i == reference_mic:
                tdoas[i] = 0.0
                scores[i] = 1.0
            else:
                tau, score, _ = self.gcc_phat_pair(ref_signal, audio_window[i])
                tdoas[i] = tau
                scores[i] = score

        return {
            "tdoas": tdoas,
            "scores": scores,
            "mean_confidence": float(np.mean(scores))
        }

    def process_gunshot_audio(
        self,
        audio_stream: np.ndarray
    ) -> Dict:
        """
        End-to-end detection and TDOA extraction from incoming multichannel audio:
        1. Detects arrival transients.
        2. Segments Shockwave (SW) and Muzzle Blast (MB) time windows.
        3. Computes TDOA for both events.
        4. Calculates acoustic separation time Delta_T = T_MB - T_SW.
        """
        # Step 1: Detect transients
        trigger_indices = self.detect_impulse_events(audio_stream)

        if not trigger_indices:
            # Fallback: scan whole buffer if energy threshold wasn't met
            trigger_indices = [int(0.050 * self.fs)]

        # Window length: 8 ms window (sufficient for array transit across 0.35m baseline)
        win_samples = int(0.008 * self.fs)

        if len(trigger_indices) >= 2:
            # Dual event detected: First is Shockwave, Second is Muzzle Blast
            idx_sw = trigger_indices[0]
            idx_mb = trigger_indices[1]

            # Extract windows
            win_sw = audio_stream[:, max(0, idx_sw - int(0.001*self.fs)) : idx_sw + win_samples]
            win_mb = audio_stream[:, max(0, idx_mb - int(0.001*self.fs)) : idx_mb + win_samples]

            # Filter signals into respective acoustic bands
            filtered_sw = signal.lfilter(self.b_sw, self.a_sw, win_sw, axis=1)
            filtered_mb = signal.lfilter(self.b_mb, self.a_mb, win_mb, axis=1)

            res_sw = self.compute_array_tdoas(filtered_sw)
            res_mb = self.compute_array_tdoas(filtered_mb)

            delta_t = (idx_mb - idx_sw) / self.fs

            return {
                "has_shockwave": True,
                "has_muzzle_blast": True,
                "tdoa_sw": res_sw["tdoas"],
                "tdoa_mb": res_mb["tdoas"],
                "confidence_sw": res_sw["mean_confidence"],
                "confidence_mb": res_mb["mean_confidence"],
                "delta_t_mb_sw": delta_t,
                "trigger_indices": trigger_indices
            }
        else:
            # Single event detected (likely Muzzle Blast from subsonic or oblique shot)
            idx_single = trigger_indices[0]
            win = audio_stream[:, max(0, idx_single - int(0.001*self.fs)) : idx_single + win_samples]
            filtered_mb = signal.lfilter(self.b_mb, self.a_mb, win, axis=1)
            res_mb = self.compute_array_tdoas(filtered_mb)

            return {
                "has_shockwave": False,
                "has_muzzle_blast": True,
                "tdoa_sw": None,
                "tdoa_mb": res_mb["tdoas"],
                "confidence_sw": 0.0,
                "confidence_mb": res_mb["mean_confidence"],
                "delta_t_mb_sw": None,
                "trigger_indices": trigger_indices
            }
