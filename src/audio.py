"""Sound effects, synthesised with numpy when the game starts (no audio files, no licences).

Every sound is built from sine waves, noise and envelopes. If there is no audio
device (a test server, for example) the game simply stays silent.
"""
import math

import numpy as np
import pygame

RATE = 22050


def _t(seconds):
    return np.arange(int(RATE * seconds)) / RATE


def _env(n, attack=0.01, release=0.2):
    a, r = max(1, int(RATE * attack)), max(1, int(RATE * release))
    env = np.ones(n)
    env[:a] = np.linspace(0, 1, a)
    env[-r:] *= np.linspace(1, 0, r)
    return env


def _lowpass(x, alpha):
    """One-pole low-pass filter: smaller alpha = darker sound."""
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def _noise(seconds, seed):
    return np.random.default_rng(seed).uniform(-1, 1, int(RATE * seconds))


def synthesise():
    s = {}
    # night ambience: dark wind plus cricket chirps, 8 s loop
    t = _t(8.0)
    wind = _lowpass(_noise(8.0, 1), 0.02) * (0.6 + 0.4 * np.sin(2 * math.pi * 0.13 * t))
    chirp_gate = (np.sin(2 * math.pi * 3.2 * t) > 0.6) * (np.sin(2 * math.pi * 0.35 * t) > 0)
    crickets = np.sin(2 * math.pi * 4600 * t) * chirp_gate * 0.08
    s["ambience"] = wind * 2.2 + crickets
    # footstep on gravel: short filtered noise burst
    s["step"] = _lowpass(_noise(0.09, 2), 0.25) * _env(int(RATE * 0.09), 0.002, 0.08) * 1.6
    # laser: falling sweep
    t = _t(0.28)
    freq = np.linspace(1400, 350, t.size)
    s["laser"] = np.sin(2 * math.pi * np.cumsum(freq) / RATE) * _env(t.size, 0.005, 0.15) * 0.6
    # drone buzz: detuned saw waves with a wobble, 2 s loop
    t = _t(2.0)
    buzz = sum(((f * t) % 1.0 * 2 - 1) for f in (180, 183.5, 361))
    s["drone"] = buzz / 3 * (0.75 + 0.25 * np.sin(2 * math.pi * 7 * t)) * 0.35
    # alerts
    t = _t(0.35)
    s["suspicious"] = np.sin(2 * math.pi * 660 * t) * _env(t.size, 0.01, 0.2) * 0.5
    t = _t(0.6)
    two_tone = np.where((t * 6).astype(int) % 2 == 0, 880, 620)
    s["detected"] = np.sin(2 * math.pi * np.cumsum(two_tone) / RATE) * _env(t.size, 0.01, 0.1) * 0.55
    t = _t(0.12)
    s["mine_beep"] = np.sin(2 * math.pi * 1800 * t) * _env(t.size, 0.002, 0.06) * 0.4
    # explosion: noise burst plus a low thump
    t = _t(1.4)
    boom = _lowpass(_noise(1.4, 3), 0.08) * np.exp(-t * 3.5) * 2.5
    s["explosion"] = boom + np.sin(2 * math.pi * 55 * t) * np.exp(-t * 6) * 0.9
    # intel pickup: rising arpeggio
    notes = [523, 659, 784, 1046]
    s["pickup"] = np.concatenate([np.sin(2 * math.pi * f * _t(0.08)) * _env(int(RATE * 0.08), 0.002, 0.04)
                                  for f in notes]) * 0.45
    # helicopter: rotor thump at about 6 Hz over low noise
    t = _t(3.0)
    rotor = (np.sin(2 * math.pi * 6.2 * t) > 0.7) * _lowpass(_noise(3.0, 4), 0.06) * 3
    s["helicopter"] = (rotor + _lowpass(_noise(3.0, 5), 0.01) * 2) * _env(t.size, 0.4, 1.0)
    # mission failed: descending tones
    s["failed"] = np.concatenate([np.sin(2 * math.pi * f * _t(0.22)) * _env(int(RATE * 0.22), 0.01, 0.1)
                                  for f in (440, 349, 262)]) * 0.5
    t = _t(0.05)
    s["click"] = np.sin(2 * math.pi * 1200 * t) * _env(t.size, 0.001, 0.04) * 0.35
    return s


class Audio:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 2, 512)
            pygame.mixer.set_num_channels(16)
            for name, wave in synthesise().items():
                pcm = (np.clip(wave, -1, 1) * 32000).astype(np.int16)
                self.sounds[name] = pygame.sndarray.make_sound(np.ascontiguousarray(np.column_stack([pcm, pcm])))
            self.ambience_channel = pygame.mixer.Channel(0)
            self.drone_channel = pygame.mixer.Channel(1)
            self.ok = True
        except (pygame.error, ValueError):
            self.ok = False
        self.step_timer = 0.0
        self.attacking = set()
        self.revealed = set()
        self.alert_level = 0

    def play(self, name, volume=1.0):
        if self.ok and name in self.sounds:
            channel = self.sounds[name].play()
            if channel:
                channel.set_volume(volume)

    def ambience(self, on):
        if not self.ok:
            return
        if on and not self.ambience_channel.get_busy():
            self.ambience_channel.play(self.sounds["ambience"], loops=-1)
            self.ambience_channel.set_volume(0.35)
        elif not on:
            self.ambience_channel.stop()
            self.drone_channel.stop()

    def update(self, world, was_status, had_intel):
        """Called once a frame during a mission: turns game events into sounds."""
        if not self.ok:
            return
        playing = world.status == "playing"
        self.ambience(True)
        leader = world.squad.leader
        # footsteps: faster when running
        if playing and world.noise != "still":
            self.step_timer -= 1 / 60
            if self.step_timer <= 0:
                self.play("step", 0.35 if world.noise == "walk" else 0.6)
                self.step_timer = 0.42 if world.noise == "walk" else 0.24
        # drone buzz: louder as the nearest drone gets closer
        near = min((d.points[0].distance_to(leader) for d in world.drones), default=9999)
        volume = max(0.0, 1 - near / 450) * 0.6 if playing else 0.0
        if volume > 0.02 and not self.drone_channel.get_busy():
            self.drone_channel.play(self.sounds["drone"], loops=-1)
        self.drone_channel.set_volume(volume)
        # turrets switching to attack, mines coming into view
        for i, turret in enumerate(world.turrets):
            if turret.state == "attack" and i not in self.attacking:
                self.play("laser", 0.6)
            (self.attacking.add if turret.state == "attack" else self.attacking.discard)(i)
        for i, field in enumerate(world.minefields):
            if field.revealed and i not in self.revealed:
                self.play("mine_beep", 0.5)
            (self.revealed.add if field.revealed else self.revealed.discard)(i)
        # the commander's awareness crossing a threshold
        level = 0 if world.commander.awareness < 0.25 else (1 if world.commander.awareness < 0.6 else 2)
        if playing and level > self.alert_level:
            self.play("suspicious" if level == 1 else "detected", 0.5)
        self.alert_level = level
        if world.intel.collected and not had_intel:
            self.play("pickup", 0.7)
        if world.status != was_status:
            if world.status == "won":
                self.play("helicopter", 0.8)
            elif world.status == "failed":
                self.play("explosion" if "mine" in world.cause else "failed", 0.8)
