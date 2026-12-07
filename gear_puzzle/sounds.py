# -*- coding: utf-8 -*-
"""Синтезированный звук: клики, скольжение, фанфары и гул механизма.

Звук включается автоматически, если установлен numpy (pip install numpy).
"""

import pygame

try:
    import numpy as np
except ImportError:
    np = None


class Sounds:
    def __init__(self):
        self.ok = False
        self.enabled = True
        self.whirr_ch = None
        try:
            if np is None:
                return
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            pygame.mixer.set_reserved(1)   # канал 0 закреплён за гулом механизма
            self.s_click = self._make_click()
            self.s_slide = self._make_slide()
            self.s_deny = self._make_deny()
            self.s_win = self._make_win()
            self.s_whirr = self._make_whirr()
            self.ok = True
        except Exception:
            self.ok = False

    # -- синтез ---------------------------------------------------------
    def _snd(self, mono):
        a = np.asarray(mono, dtype=np.float64)
        peak = float(np.max(np.abs(a))) or 1.0
        a = a / peak
        pcm = (a * 32000).astype(np.int16)
        st = np.ascontiguousarray(np.column_stack([pcm, pcm]))
        return pygame.sndarray.make_sound(st)

    def _tone(self, dur, f0, f1=None, vol=0.6, decay=8.0, harm=0.0):
        sr = 22050
        t = np.arange(int(sr * dur)) / sr
        if f1 is None:
            ph = 2 * np.pi * f0 * t
        else:
            ph = 2 * np.pi * (f0 * t + (f1 - f0) * t * t / (2 * dur))
        w = np.sin(ph)
        if harm:
            w = w + harm * np.sin(2 * ph)
        return vol * w * np.exp(-decay * t)

    def _make_click(self):
        sr = 22050
        t = np.arange(int(sr * 0.05)) / sr
        rng = np.random.default_rng(7)
        noise = rng.standard_normal(len(t)) * np.exp(-55 * t)
        tap = 0.7 * np.sin(2 * np.pi * 1250 * t) * np.exp(-80 * t)
        return self._snd(noise * 0.9 + tap)

    def _make_slide(self):
        return self._snd(self._tone(0.12, 175, 92, vol=0.75, decay=15.0, harm=0.35))

    def _make_deny(self):
        return self._snd(self._tone(0.10, 115, 88, vol=0.5, decay=18.0))

    def _make_win(self):
        sr = 22050
        buf = np.zeros(int(sr * 1.6))
        notes = [523.25, 659.25, 783.99, 1046.5]
        for i, f in enumerate(notes):
            st = int(i * 0.11 * sr)
            t = np.arange(int(sr * 0.5)) / sr
            tone = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)) * np.exp(-6 * t)
            buf[st:st + len(t)] += tone * 0.5
        st = int(0.44 * sr)
        t = np.arange(int(sr * 1.1)) / sr
        for f in notes:
            buf[st:st + len(t)] += np.sin(2 * np.pi * f * t) * np.exp(-2.2 * t) * 0.14
        return self._snd(buf)

    def _make_whirr(self, hz=90):
        hz = int(max(70, min(110, hz)) // 5) * 5    # кратно 5: целые циклы на 1.2 c
        sr = 22050
        t = np.arange(int(sr * 1.2)) / sr
        w = (np.sin(2 * np.pi * hz * t)
             + 0.5 * np.sin(2 * np.pi * 2 * hz * t)
             + 0.3 * np.sin(2 * np.pi * 3 * hz * t))
        w *= 0.75 + 0.25 * np.sin(2 * np.pi * 5 * t)  # 5 Гц — тоже целое число циклов
        return self._snd(w * 0.5)

    # -- публичные ------------------------------------------------------
    def click(self):
        if self.ok and self.enabled:
            self.s_click.play()

    def slide(self, dist=1):
        if self.ok and self.enabled:
            self.s_slide.set_volume(min(1.0, 0.45 + 0.12 * dist))
            self.s_slide.play()

    def deny(self):
        if self.ok and self.enabled:
            self.s_deny.set_volume(0.5)
            self.s_deny.play()

    def win(self):
        if self.ok and self.enabled:
            self.s_win.play()

    def start_whirr(self, hz=90):
        if self.ok and self.enabled:
            self.stop_whirr()
            self.s_whirr = self._make_whirr(hz)   # тон гула — по размеру цепи
            # играем на зарезервированном канале: одноразовые звуки (клики,
            # фанфары) не смогут его занять — гул не пропадёт при загруженном
            # микшере (Channel.play возвращает None, поэтому канал пишем сами)
            self.whirr_ch = pygame.mixer.Channel(0)
            self.whirr_ch.play(self.s_whirr, loops=-1)
            self.whirr_ch.set_volume(0.5)

    def stop_whirr(self):
        if self.whirr_ch:
            self.whirr_ch.stop()
            self.whirr_ch = None

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_whirr()
        return self.enabled
