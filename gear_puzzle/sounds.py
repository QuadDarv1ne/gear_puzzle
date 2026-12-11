# -*- coding: utf-8 -*-
"""Звук игры: клики, скольжение, фанфары, гул механизма и фоновая музыка.

Эффекты синтезируются и требуют numpy (pip install numpy); фоновая музыка —
MP3-треки из gear_puzzle/music (меню / настройки / игра) — играет через
встроенный микшер и без numpy. Если треков нет, музыка тоже синтезируется
(тогда нужен numpy).
"""

import os

import pygame

try:
    import numpy as np
except ImportError:
    np = None


class Sounds:
    def __init__(self):
        self.ok = False           # синтез эффектов доступен (numpy есть)
        self.enabled = True
        self.whirr_ch = None
        self.music_ch = None
        self.music_vol = 0.5      # громкость музыки по умолчанию
        # MP3-треки: {"menu": путь, "settings": путь, "play": путь} или {}
        self.tracks = self._find_tracks()
        self.track = None         # имя текущего трека ("menu"/"settings"/"play")
        # музыка доступна, если есть треки (numpy не нужен) или numpy для лупа
        self.music_ok = bool(self.tracks) or np is not None
        if not self.music_ok:
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            if np is None:
                return          # MP3 через mixer.music, синтез эффектов недоступен
            # каналы 0 и 1 закреплены: 0 — гул механизма, 1 — фоновая музыка;
            # одноразовые звуки (клики, фанфары) их не займут
            pygame.mixer.set_reserved(2)
            self.s_click = self._make_click()
            self.s_slide = self._make_slide()
            self.s_deny = self._make_deny()
            self.s_win = self._make_win()
            self.s_whirr = self._make_whirr()
            self.s_music = self._make_music()
            self.ok = True
        except Exception:
            self.ok = False
            if not self.tracks:
                self.music_ok = False

    @staticmethod
    def _find_tracks():
        """MP3-треки рядом с пакетом: music/menu|settings|play.mp3."""
        base = os.path.dirname(os.path.abspath(__file__))
        out = {}
        for name in ("menu", "settings", "play"):
            p = os.path.join(base, "music", name + ".mp3")
            if os.path.isfile(p):
                out[name] = p
        return out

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

    def _make_music(self):
        """Фоновая музыка: мягкий эмбиент-луп Am — F — C — G.

        Тёплый пэд (мягкие гармоники, без резких атак) + редкие "капли"
        пентатоники как капли воды. Длина 24 с; все частоты огибающих —
        целые циклы на отрезке, поэтому стык бесшовный. Тихая: пик 0.30.
        """
        sr = 22050
        bar = 6.0                       # 4 такта по 6 с = 24 c, стык бесшовный
        t = np.arange(int(sr * 4 * bar)) / sr
        buf = np.zeros_like(t)
        # аккорд на такт (частоты целые циклы на 6 c: any f с шагом 1/6 Гц)
        chords = [(220.0, 261.63, 329.63),      # Am
                  (174.61, 220.0, 261.63),      # F
                  (130.81, 196.0, 261.63),      # C
                  (196.0, 246.94, 293.66)]      # G
        for i, chord in enumerate(chords):
            st = int(i * bar * sr)
            en = min(len(buf), int((i + 1) * bar * sr) + int(sr * 2))
            if st >= len(buf):
                break
            seg_t = t[:en - st]
            pad = np.zeros_like(seg_t)
            for f in chord:
                # мягкий пэд: основная + приглушённые гармоники
                pad += (np.sin(2 * np.pi * f * seg_t)
                        + 0.35 * np.sin(2 * np.pi * 2 * f * seg_t)
                        + 0.12 * np.sin(2 * np.pi * 3 * f * seg_t))
            pad /= 3.0
            # огибающая такта: целые циклы на bar -> бесшовность
            env = 0.5 - 0.5 * np.cos(2 * np.pi * seg_t / bar)   # 1 цикл
            # медленное "дыхание" 5 циклов на такт — тоже целое
            env *= 0.8 + 0.2 * np.sin(2 * np.pi * 5 * seg_t / bar)
            buf[st:en] += pad * env[:en - st]
        # "капли" пентатоники: редкие колокольчики поверх пэда
        drops = [(440.0, 6.5), (523.25, 11.2), (659.25, 17.8), (587.33, 21.4),
                 (440.0, 27.1), (523.25, 33.6)]
        for f, at in drops:
            st = int(at * sr)
            dur = 3.0
            tt = np.arange(int(sr * dur)) / sr
            tone = (np.sin(2 * np.pi * f * tt)
                    + 0.3 * np.sin(2 * np.pi * 2 * f * tt)) \
                * np.exp(-2.2 * tt) \
                * (0.5 - 0.5 * np.cos(2 * np.pi * tt / dur))
            en = min(len(buf), st + len(tt))
            buf[st:en] += tone[:en - st] * 0.18
        buf /= np.max(np.abs(buf)) or 1.0
        # фейд на стыке: первые/последние 30 мс без щелчка не нужны —
        # сигнал и так начинается и кончается в нуле огибающих
        pcm = (buf * 0.30 * 32000).astype(np.int16)
        stereo = np.ascontiguousarray(np.column_stack([pcm, pcm]))
        return pygame.sndarray.make_sound(stereo)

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

    # -- фоновая музыка -------------------------------------------------
    def start_music(self, track="menu"):
        """Запустить фоновую музыку (MP3-трек или синтезированный луп).

        track — желаемая тема: "menu" (меню/кампания), "settings" (настройки)
        или "play" (игра). Смена темы перезапускает музыку с нового трека;
        та же тема не перезапускается, пока она реально играет (если поток
        оборвался — update()/громкость поднимут снова).
        """
        if not (self.music_ok and self.enabled):
            return
        want = track if track in self.tracks else None
        if want:
            if want == self.track and pygame.mixer.music.get_busy():
                return
            if self.music_ch and self.music_ch.get_busy():
                self.music_ch.stop()
                self.music_ch = None
            if self.track:
                pygame.mixer.music.stop()
            self.track = want
            pygame.mixer.music.load(self.tracks[want])
            pygame.mixer.music.set_volume(self.music_vol)
            pygame.mixer.music.play(loops=-1)
            return
        if self.track is None and self.music_ch and self.music_ch.get_busy():
            return
        if self.track:
            pygame.mixer.music.stop()
            self.track = None
        if not self.ok:
            return
        self.music_ch = pygame.mixer.Channel(1)
        self.music_ch.play(self.s_music, loops=-1)
        self.music_ch.set_volume(self.music_vol)

    def stop_music(self):
        if self.music_ch:
            self.music_ch.stop()
            self.music_ch = None
        if self.track:
            pygame.mixer.music.stop()
            self.track = None

    def set_music_volume(self, vol):
        """Громкость музыки 0..1; при 0 музыка останавливается."""
        self.music_vol = max(0.0, min(1.0, float(vol)))
        if self.music_vol <= 0:
            # тишина: гасим и трек, и синтез-луп, чтобы автопродолжение
            # в update() не подняло музыку снова
            if self.music_ch:
                self.music_ch.stop()
                self.music_ch = None
            if self.track:
                pygame.mixer.music.stop()
                self.track = None
            return self.music_vol
        if self.track:
            pygame.mixer.music.set_volume(self.music_vol)
        if self.music_ch:
            self.music_ch.set_volume(self.music_vol)
        return self.music_vol

    def music_busy(self):
        """Играет ли сейчас фоновая музыка (любая)."""
        if self.track:
            return pygame.mixer.music.get_busy()
        return bool(self.music_ch and self.music_ch.get_busy())

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_whirr()
            self.stop_music()      # выключение звука глушит и музыку
        return self.enabled
