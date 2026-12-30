"""Signal-level regression tests for causal pitch and percussion tracking."""

import unittest
from importlib.util import find_spec

if find_spec("scipy"):
    import numpy as np

    from kodama_viz.hearing import Audible
    from kodama_viz.perception import Perception

RATE = 48000


@unittest.skipUnless(find_spec("scipy"), "requires scipy")
class PerceptionTests(unittest.TestCase):
    def analyze(self, wave, hop=480):
        ear, detector = Audible(RATE, 2048), Perception()
        frames = []
        # Anti-phase stereo would cancel if analyzed as a mono waveform.
        stereo = np.column_stack((wave, -wave)).astype("<f4")
        for i in range(0, len(stereo) - hop + 1, hop):
            ear.push(stereo[i : i + hop].tobytes())
            p = detector.advance(ear.samples(), hop / RATE)
            frames.append((p.kick, p.snare, p.hat, p.note, p.tone, p.lift, p.lift_time))
        return np.array(frames).T

    def test_fast_kicks_under_a_held_lead(self):
        times = np.arange(2 * RATE) / RATE
        beat = times % 0.14
        wave = np.sin(2 * np.pi * 90 * beat) * np.exp(-beat / 0.035)
        wave += 0.6 * np.sin(2 * np.pi * 45 * times) + np.sin(2 * np.pi * 880 * times)
        for level in (0.25, 0.0025):
            kicks, *_, lift, duration = self.analyze(wave * level)
            hits = (np.flatnonzero(kicks > 0.18) + 1) * 0.01
            target = np.arange(0, 2, 0.14)
            np.testing.assert_allclose(hits, target, atol=0.04)
            self.assertGreater(duration[-1], 1.9)
            self.assertGreater(lift[-1], lift[90])

    def test_vibrato_and_release(self):
        times = np.arange(3 * RATE) / RATE
        pitch = 880 * (1 + 0.025 * np.sin(2 * np.pi * 5 * times))
        voice = np.sin(2 * np.pi * np.cumsum(pitch) / RATE)
        voice[(times > 1) & (times < 1.05)] = 0
        voice[times > 2.3] = 0
        kicks, _, _, notes, tone, lift, duration = self.analyze(voice * 0.25)
        self.assertFalse(any(kicks > 0.18))
        self.assertAlmostEqual(notes[180], 0.75, delta=0.015)
        self.assertGreater(duration[220], 2)
        self.assertLess(lift[60], lift[150])
        self.assertLess(lift[150], lift[220])
        self.assertEqual(duration[-1], 0)
        self.assertLess(tone[-1], 0.05)
        self.assertLess(lift[-1], 0.1)

    def test_loud_second_harmonic(self):
        times = np.arange(RATE) / RATE
        phase = times * 2 * np.pi * 440
        wave = (
            0.18 * np.sin(phase) + 0.35 * np.sin(2 * phase) + 0.14 * np.sin(3 * phase)
        )
        for hop in (480, 800):
            kicks, _, _, notes, tone, _, duration = self.analyze(wave, hop)
            self.assertFalse(any(kicks > 0.18))
            self.assertAlmostEqual(notes[-1], 0.5, delta=0.01)
            self.assertGreater(tone[-1], 0.9)
            self.assertGreater(duration[-1], 0.9)

    def test_noise_attacks_are_band_specific(self):
        times = np.arange(RATE) / RATE
        rng = np.random.default_rng(42)
        freq = np.fft.rfftfreq(RATE, 1 / RATE)
        for low, high, channel in ((700, 3600, 1), (6500, 14500, 2)):
            noise = np.fft.rfft(rng.standard_normal(RATE))
            noise[(freq < low) | (freq > high)] = 0
            signal = 0.15 * np.fft.irfft(noise) * np.exp(-(times % 0.25) / 0.025)
            out = self.analyze(signal)
            self.assertEqual(sum(out[channel] > 0.18), 4)
            self.assertFalse(any(out[0] > 0.18))
            self.assertLess(max(out[-1]), 0.1)
