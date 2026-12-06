"""Make the sounds of samples/PCM.SL: 8-bit unsigned mono, 80H = silence
(the form PCM_PLAY and PCM_LOOP play). Synthesized here, so they are the
project's own; the same bytes come out every time (the noise is a fixed
pseudo-random sequence).

    python3 tools/pcmsynth.py [folder]      (default: samples/)

BOOM.PCM    explosion: noise through a low-pass filter, fading (11025 Hz, 1 s:
            it goes on into the next 8K page)
LASER.PCM   laser: a tone falling from 2,000 to 150 Hz (11025 Hz, 0.4 s)
COIN.PCM    coin: two notes, B5 then E6, fading (11025 Hz, 0.45 s)
ENGINE.PCM  engine for PCM_LOOP: 64 Hz pulses with some noise (8000 Hz,
            0.5 s; whole periods, so the loop has no seam in the tone)
"""
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent


class Noise:
    """A 16-bit LFSR: -1.0 to 1.0, the same sequence every time."""

    def __init__(self, seed=0xACE1):
        self.state = seed

    def next(self):
        bit = (self.state ^ (self.state >> 2) ^ (self.state >> 3) ^ (self.state >> 5)) & 1
        self.state = (self.state >> 1) | (bit << 15)
        return self.state / 32767.5 - 1.0


def to_bytes(samples):
    """-1.0..1.0 to unsigned 8 bits around 80H (clipped)."""
    return bytes(min(255, max(0, round(128 + 120 * s))) for s in samples)


def boom(rate=11025, seconds=1.0):
    noise, out, low = Noise(), [], 0.0
    n = int(rate * seconds)
    for i in range(n):
        t = i / n
        cut = 0.25 * (1 - t) + 0.03                  # duller as it fades
        low += cut * (noise.next() - low)
        out.append(low * 1.8 * math.exp(-4.0 * t))
    return to_bytes(out)


def laser(rate=11025, seconds=0.4):
    out, phase = [], 0.0
    n = int(rate * seconds)
    for i in range(n):
        t = i / n
        phase += 2 * math.pi * 2000 * (150 / 2000) ** t / rate
        wave = math.tanh(3 * math.sin(phase))         # a soft square
        out.append(0.7 * wave * (1 - t) ** 0.5)
    return to_bytes(out)


def coin(rate=11025, seconds=0.45):
    out, phase = [], 0.0
    n = int(rate * seconds)
    first = int(rate * 0.07)
    for i in range(n):
        freq = 987.77 if i < first else 1318.51
        phase += 2 * math.pi * freq / rate
        wave = math.tanh(2 * math.sin(phase))
        env = 1.0 if i < first else math.exp(-6.0 * (i - first) / rate)
        out.append(0.6 * wave * env)
    return to_bytes(out)


def engine(rate=8000, seconds=0.5, freq=64):
    noise, out = Noise(0x1D2B), []
    n = int(rate * seconds)                           # 4000: 32 periods of 64 Hz
    for i in range(n):
        phase = (i * freq / rate) % 1.0
        pulse = math.exp(-12 * phase) * 1.6 - 0.25     # a thump each period
        out.append(0.45 * pulse + 0.12 * noise.next() + 0.15 * math.sin(2 * math.pi * 2 * freq * i / rate))
    return to_bytes(out)


SOUNDS = {"BOOM.PCM": boom, "LASER.PCM": laser, "COIN.PCM": coin, "ENGINE.PCM": engine}


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "samples"
    for name, make in SOUNDS.items():
        data = make()
        (folder / name).write_bytes(data)
        print(f"{folder / name}: {len(data)} bytes")


if __name__ == "__main__":
    main()
