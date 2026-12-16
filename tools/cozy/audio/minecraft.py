"""Minecraft's own fire sounds, played as the game plays them (2026-11-24, the Enchanter's Tower: Truman asked for the
game's fire as one of the fire options). The files come from the user's Minecraft: Java Edition install, read through
its newest asset index and pinned by sha1, never copied into the repo; the aquarium's water came the same way
(tools/water_bed.py). Mojang's guidelines allow game sounds in Minecraft content, which a video in a Minecraft look is.

  game_sound(asset, sha1)   a game sound, mono float64 at SR; stops if the game's file isn't the pinned one
  repitch(x, p)             x played p times as fast, as the game's pitch does (band-limited)
  GAME_FIRES                scene audio fire_style -> the sounds, how often and at what pitch and volume they play
  GameFire(style, pan)      the style's grains on seeded per-second slots: block(slot_rng, t0, n) is the same for a
                            block alone or in any order, like the synthesized layers' grains
"""
import functools
import json

import numpy as np

from cozy.audio.dsp import SR, pan_gains, peak_limit

FIRE_BLOCK = [("minecraft/sounds/fire/fire.ogg", "132b4cd65581c2a3658af6a0d4eedc6a0c1e17ed")]
CAMPFIRE = [(f"minecraft/sounds/block/campfire/crackle{i}.ogg", h) for i, h in enumerate((
    "5edb78c26e7c33f3b063ac681edd7b61dd3381a0", "2af9e14d4d56044ab96b5fed96a4af261eb230d2",
    "cb437915751e333e7054a2deb4e449612ae353dd", "f6824f8bedd23384944188bf00f9bcb91c6ca759",
    "40a50a72c02cd6b80815c5e9fe7c225cfab2f48b", "46169daee2ece0a3d3018578c80e8d175d48d49e"), 1)]
# The game's numbers (BaseFireBlock and CampfireBlock animateTick, ClientLevel.animateTick): the client picks 667 random
# blocks within 16 and as many within 32 of the player each tick (20 a second), so a block about 4 blocks off gets an
# animate tick about 2.5 times a second.
#   minecraft: BaseFireBlock plays block.fire.ambient (fire/fire.ogg, 1.8 s) on 1 in 24 of them, volume 1-2, pitch
#              0.3-1.0: 0.1 a second for each fire block. At the game's rate a fireplace of six swelled and faded 8 dB
#              (the gaps between plays), so it plays 0.9 a second: a fire that never drops out.
#   campfire:  CampfireBlock plays block.campfire.crackle (six crackles, 2.3-3.9 s) on 1 in 10, volume 0.5-1.5, pitch
#              0.6-1.3: 0.25 a second for a campfire; 0.8 a second, for the same reason.
# A sound's gain is its volume (up to 1) times the linear fall-off over 16 blocks times its volume (when over 1); the
# camera stands `dist` blocks from the fire. `variants` pitches evenly spread over the game's range for each sound.
GAME_FIRES = {
    "minecraft": {"sounds": FIRE_BLOCK, "rate": 0.9, "volume": [1.0, 2.0], "pitch": [0.3, 1.0], "variants": 32,
                  "dist": 4.0, "spread": 0.12},
    "campfire": {"sounds": CAMPFIRE, "rate": 0.8, "volume": [0.5, 1.5], "pitch": [0.6, 1.3], "variants": 8,
                 "dist": 4.0, "spread": 0.08},
}


@functools.lru_cache(maxsize=16)
def game_sound(asset, sha1):
    from cozy.media import run_ffmpeg
    from mc_music import minecraft_dir
    mc = minecraft_dir(None)
    idx = max((mc / "assets" / "indexes").glob("*.json"), key=lambda p: p.stat().st_mtime)
    h = json.loads(idx.read_text())["objects"][asset]["hash"]
    if h != sha1:
        raise RuntimeError(f"{asset} in the game ({idx.name}) is {h[:12]}, not the pinned {sha1[:12]}: listen to it, then re-pin")
    raw = run_ffmpeg(["-v", "error", "-i", str(mc / "assets" / "objects" / h[:2] / h), "-ac", "1", "-ar", str(SR),
                      "-f", "f32le", "-"]).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    x.setflags(write=False)
    return x


def repitch(x, p):
    """x played p times as fast, as the game's pitch does (p < 1: lower and longer), band-limited (FFT resampling)."""
    n = len(x)
    pad = np.concatenate([x, np.zeros(n // 4)])
    N = len(pad)
    M = int(round(N / p))
    X = np.fft.rfft(pad)
    Y = np.zeros(M // 2 + 1, complex)
    k = min(len(Y), len(X))
    Y[:k] = X[:k]
    return np.fft.irfft(Y, M)[: int(round(n / p))] * (M / N)


def gain(volume, dist):
    """The game's gain for a sound at `volume` heard `dist` blocks away (linear fall-off over 16 x max(volume, 1))."""
    return min(volume, 1.0) * max(0.0, 1.0 - dist / (16.0 * max(volume, 1.0)))


class GameFire:
    """A fire style of GAME_FIRES as seeded grains around `pan`, scaled to unit RMS per channel at its rate (the bed's
    levels then set it like the other layers). block() looks back the longest grain, so a sound that began before the
    block plays on into it."""

    def __init__(self, style, pan):
        c = GAME_FIRES[style]
        self.c, self.pan = c, float(pan)
        # each sound's peaks limited to 15 dB over its RMS, as the recorded layers' are: the crackles in fire.ogg reach
        # 32 dB over it, and played at the video's loudness they clipped at +11 dBFS (2026-11-24)
        self.bank = [peak_limit(y[:, None], 20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-12) + 15.0, release=0.02)[:, 0]
                     for y in (repitch(game_sound(a, h), p) for a, h in c["sounds"] for p in np.linspace(*c["pitch"], int(c["variants"])))]
        self.maxlen = max(len(y) for y in self.bank)
        vols = np.linspace(*c["volume"], 1001)
        g2 = float(np.mean([gain(v, c["dist"]) ** 2 for v in vols]))
        energy = float(np.mean([(y ** 2).sum() for y in self.bank]))
        self.norm = 1.0 / np.sqrt(c["rate"] * g2 * energy * 0.5 / SR)
        self.key = [style, [h for _, h in c["sounds"]], c]

    def block(self, slot_rng, t0, n):
        """(n, 2) from time t0 (s): every grain of the seconds from t0 - longest grain to t0 + n / SR. slot_rng(s) is the
        generator of second s; each second's draws are made whole, whether its grains fall in the block or not."""
        out = np.zeros((n, 2))
        c = self.c
        for s in range(int(np.floor(t0 - self.maxlen / SR)), int(np.ceil(t0 + n / SR))):
            r = slot_rng(s)
            for _ in range(int(r.poisson(c["rate"]))):
                ts = s + r.random()
                y = self.bank[int(r.integers(len(self.bank)))]
                g = gain(r.uniform(*c["volume"]), c["dist"])
                L, R = pan_gains(np.array([self.pan + r.uniform(-c["spread"], c["spread"])]))
                i0 = int(round((ts - t0) * SR))
                a, b = max(0, i0), min(n, i0 + len(y))
                if b > a:
                    out[a:b, 0] += y[a - i0: b - i0] * (g * L[0])
                    out[a:b, 1] += y[a - i0: b - i0] * (g * R[0])
        return out * self.norm

    def grain(self, r, max_s=1.4):
        """One of the bank's sounds at a game gain, at most max_s long, faded out: for a log settling in the fire."""
        y = self.bank[int(r.integers(len(self.bank)))][: int(max_s * SR)].copy()
        m = min(len(y), int(0.25 * SR))
        y[-m:] *= np.cos(np.linspace(0, np.pi / 2, m)) ** 2
        return y * gain(r.uniform(*self.c["volume"]), self.c["dist"]) / np.sqrt((y ** 2).sum() + 1e-20)
