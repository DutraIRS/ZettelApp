"""Compose the presentation video from the captured shots, the narration and the music.

Run with the app's environment (it draws with Qt), after capture.py and narrate.py:

    python videos/compose.py                  the video, subtitles and thumbnail, in videos/out/
    python videos/compose.py --draft          half size at 15 fps: quick, to check timing
    python videos/compose.py --stills 3,12.5  single frames as PNG (videos/build/stills/)

Every frame is drawn here: the background, the app window and its camera moves, the
spotlights on the tools in use, the pointer, the captions. Frames go straight to ffmpeg
(NVENC on an NVIDIA card, libx264 otherwise).
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import wave
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import music  # noqa: E402

# ZETTELAPP_VIDEO picks the storyboard
from pick import name, sb, shots_dir, voice_dir  # noqa: E402

BUILD, OUT = HERE / "build", HERE / "out"
SHOTS, VOICE = shots_dir(), voice_dir()
ICON = HERE.parent / "website" / "assets" / "icon-512.png"
NAME = name()

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (  # noqa: E402
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
    QTransform,
)

W, H = sb.SIZE
CX, CY = W / 2, H / 2
WIN = QRectF(180, 52, 1560, 975)  # the app window on the stage, at camera scale 1
K = WIN.width() / 1440  # stage pixels per logical pixel of the app
RADIUS = 14
GOLD, INK = QColor("#ffd166"), QColor("#1b1640")
BLUE, VIOLET = QColor("#2f6fd6"), QColor("#4b2fb8")
FONT = "Segoe UI"
CAM_MOVE = 1.0  # seconds a camera move takes
GLIDE = 0.45  # seconds a spotlight takes to glide from one tool to the next


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def ease(x: float) -> float:
    x = clamp(x)
    return 4 * x * x * x if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def ease_out(x: float) -> float:
    return 1 - (1 - clamp(x)) ** 3


def back(x: float) -> float:
    x, c = clamp(x), 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a: float, b: float, u: float) -> float:
    return a + (b - a) * u


def font(size: float, weight=QFont.Weight.Normal) -> QFont:
    f = QFont(FONT)
    f.setPixelSize(round(size))
    f.setWeight(weight)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


# Shots -------------------------------------------------------------------------------


class Shot:
    def __init__(self, name: str):
        meta = json.loads((SHOTS / name / "shot.json").read_text(encoding="utf-8"))
        self.name, self.frames, self.marks = name, meta["frames"], meta["marks"]

    def path(self, i: int) -> Path:
        return SHOTS / self.name / self.frames[i]["file"]

    def rects(self, i: int) -> dict:
        return self.frames[i]["rects"]


_shots: dict[str, Shot] = {}


def ref(text: str) -> tuple[Shot, int]:
    name, mark = text.split("/")
    if name not in _shots:
        _shots[name] = Shot(name)
    shot = _shots[name]
    if mark.startswith("#"):  # "semantic/#0": a frame by its number, for shots with few marks
        return shot, int(mark[1:])
    return shot, shot.marks[mark]


class Images:
    """Frames, pre-shrunk to the nearest of a few widths so that drawing them never
    scales down by much (which would blur text or make it shimmer)."""

    def __init__(self, scale: float):
        self.levels = [round(w * scale) for w in (1560, 2160, 2880)]
        self.cache: OrderedDict = OrderedDict()
        self.full: OrderedDict = OrderedDict()

    def get(self, frame: tuple[Shot, int], width: float) -> QImage:
        level = next((lv for lv in self.levels if lv >= width - 1), self.levels[-1])
        key = (frame[0].name, frame[1], level)
        if key in self.cache:
            self.cache.move_to_end(key)
            return self.cache[key]
        fkey = key[:2]
        if fkey not in self.full:
            self.full[fkey] = QImage(str(frame[0].path(frame[1])))
            while len(self.full) > 6:
                self.full.popitem(last=False)
        img = self.full[fkey]
        if level < img.width():
            img = img.scaledToWidth(level, Qt.TransformationMode.SmoothTransformation)
        self.cache[key] = img
        while len(self.cache) > 24:
            self.cache.popitem(last=False)
        return img


def stage_rect(r: list[int] | None) -> QRectF | None:
    if not r:
        return None
    return QRectF(WIN.x() + r[0] * K, WIN.y() + r[1] * K, r[2] * K, r[3] * K)


# The timeline ------------------------------------------------------------------------


@dataclass
class Segment:
    beat: sb.Beat
    start: float
    length: float
    cues: list = field(default_factory=list)  # (start, end, text, file)

    def at(self, u: float) -> float:
        return self.start + u * self.length

    @property
    def end(self) -> float:
        return self.start + self.length


@dataclass
class FrameEvent:
    t: float
    kind: str  # cut, play, wipe
    a: tuple
    b: tuple | None = None
    t1: float = 0.0
    fade: float = 0.0


@dataclass
class Spot:
    start: float
    end: float
    target: str
    label: str
    chained_prev: bool = False
    chained_next: bool = False


class Timeline:
    def __init__(self):
        voice = json.loads((VOICE / "voice.json").read_text(encoding="utf-8"))
        self.segments: list[Segment] = []
        t = 0.0
        for beat in sb.BEATS:
            clips = voice.get(beat.id, [])
            speech = sum(c["seconds"] for c in clips) + sb.SENTENCE_GAP * max(0, len(clips) - 1)
            seg = Segment(beat, t, beat.lead + speech + beat.tail)
            ct = t + beat.lead
            for c in clips:
                seg.cues.append((ct, ct + c["seconds"], c["text"], c["file"]))
                ct += c["seconds"] + sb.SENTENCE_GAP
            self.segments.append(seg)
            t += seg.length
        self.length = t
        self.starts = [s.start for s in self.segments]
        self._frames()
        self._camera()
        self._spots()
        self._cursor()
        self.cues = [c for s in self.segments for c in s.cues]
        # Chapters: a beat with `chapter` set opens one (features.py); the intro has none.
        self.chapters = []
        for s in self.segments:
            if getattr(s.beat, "chapter", ""):
                self.chapters.append((s.start, len(self.chapters) + 1, s.beat.chapter))
        self.chips = [(s.at(u), text, s.end) for s in self.segments for u, text in s.beat.chips]

    def index(self, t: float) -> int:
        return max(0, bisect.bisect_right(self.starts, t) - 1)

    def segment(self, t: float) -> Segment:
        return self.segments[self.index(t)]

    def chapter(self, t: float):
        """(start, number, title) of the chapter playing at t, or None."""
        i = bisect.bisect_right([c[0] for c in self.chapters], t) - 1
        return self.chapters[i] if i >= 0 else None

    def first(self, kind: str) -> Segment:
        return next(s for s in self.segments if s.beat.kind == kind)

    # Which captured frame is on screen
    def _frames(self) -> None:
        ev = []
        for s in self.segments:
            for u, r, fade in s.beat.show:
                ev.append(FrameEvent(s.at(u), "cut", ref(r), fade=fade))
            for u0, u1, ra, rb in s.beat.play:
                ev.append(FrameEvent(s.at(u0), "play", ref(ra), ref(rb), t1=s.at(u1)))
            if s.beat.wipe:
                u0, u1, r = s.beat.wipe
                ev.append(FrameEvent(s.at(u0), "wipe", ref(r), t1=s.at(u1)))
        ev.sort(key=lambda e: e.t)
        self.fevents, self.ftimes = ev, [e.t for e in ev]

    def _event(self, t: float) -> FrameEvent | None:
        i = bisect.bisect_right(self.ftimes, t) - 1
        return self.fevents[i] if i >= 0 else None

    def frame(self, t: float) -> tuple[Shot, int] | None:
        e = self._event(t)
        if e is None:
            return None
        if e.kind == "play":
            shot, i0 = e.a
            i1 = e.b[1]
            p = clamp((t - e.t) / max(1e-6, e.t1 - e.t))
            return shot, min(i1, i0 + int((i1 - i0 + 1) * p)) if i1 >= i0 else i0
        if e.kind == "wipe" and t < e.t1:
            return self.frame(e.t - 1e-4)
        return e.a

    def layers(self, t: float):
        """(frame, next frame or None, "fade" | "wipe" | None, progress)."""
        e = self._event(t)
        if e is not None and e.kind == "cut" and e.fade > 0 and t < e.t + e.fade:
            return self.frame(e.t - 1e-4), e.a, "fade", ease((t - e.t) / e.fade)
        if e is not None and e.kind == "wipe" and t < e.t1:
            return self.frame(e.t - 1e-4), e.a, "wipe", ease((t - e.t) / (e.t1 - e.t))
        return self.frame(t), None, None, 0.0

    def rect(self, t: float, target: str) -> QRectF | None:
        f = self.frame(t)
        return stage_rect(f[0].rects(f[1]).get(target)) if f else None

    # The camera: (centre x, centre y, scale) on the stage
    def _view(self, rect: QRectF | None, zoom: float) -> tuple[float, float, float]:
        if rect is None:
            return CX, CY, zoom
        cx, cy = rect.center().x(), rect.center().y() + 30 / zoom  # clear of the captions
        hw, hh = CX / zoom, CY / zoom
        lo, hi = WIN.left() - 30 + hw, WIN.right() + 30 - hw
        cx = clamp(cx, lo, hi) if lo <= hi else WIN.center().x()
        lo, hi = (
            WIN.top() - 30 + hh,
            WIN.bottom() + 150 - hh,
        )  # room to lift low tools above the captions
        cy = clamp(cy, lo, hi) if lo <= hi else WIN.center().y()
        return cx, cy, zoom

    def _camera(self) -> None:
        keys = []
        for s in self.segments:
            for u, target, zoom in s.beat.cam:
                t = s.at(u)
                rect = self.rect(t + 0.35, target) if target else None
                keys.append((t, self._view(rect, zoom)))
        keys.sort(key=lambda k: k[0])
        self.ckeys, self.ctimes, self.cfrom = keys, [k[0] for k in keys], []
        for i, (t, _view) in enumerate(keys):
            self.cfrom.append(self.camera(t) if i else (CX, CY, 1.0))

    def camera(self, t: float) -> tuple[float, float, float]:
        i = bisect.bisect_right(self.ctimes, t) - 1
        if i < 0 or i >= len(self.cfrom):
            return CX, CY, 1.0
        t0, to = self.ckeys[i]
        fr = self.cfrom[i]
        u = ease((t - t0) / CAM_MOVE)
        return (
            lerp(fr[0], to[0], u),
            lerp(fr[1], to[1], u),
            math.exp(lerp(math.log(fr[2]), math.log(to[2]), u)),
        )

    # Spotlights
    def _spots(self) -> None:
        self.spots: list[Spot] = []
        for s in self.segments:
            evs = sorted(s.beat.spots, key=lambda e: e[0])
            for i, (u, target, label) in enumerate(evs):
                if target is None:
                    continue
                end = s.at(evs[i + 1][0]) if i + 1 < len(evs) else s.end
                chained = i + 1 < len(evs) and evs[i + 1][1] is not None
                spot = Spot(s.at(u), end, target, label, chained_next=chained)
                if i > 0 and evs[i - 1][1] is not None:
                    spot.chained_prev = True
                self.spots.append(spot)

    # The pointer
    def _cursor(self) -> None:
        evs = []
        for s in self.segments:
            for u, target, click in s.beat.cursor:
                t = s.at(u)
                rect = self.rect(t - 0.02, target) or self.rect(t + 0.3, target)
                if rect is None:
                    print(f"  (no '{target}' on screen at {t:.2f}s: pointer skipped)")
                    continue
                evs.append((t, rect.center(), click))
        evs.sort(key=lambda e: e[0])
        self.cevents = evs
        self.clicks = [t for t, _p, c in evs if c]
        groups, current = [], []
        for e in evs:
            if current and e[0] - current[-1][0] > 3.0:
                groups.append(current)
                current = []
            current.append(e)
        if current:
            groups.append(current)
        self.cgroups = groups

    def pointer(self, t: float):
        """(stage point, opacity, click progress or None)."""
        for g in self.cgroups:
            first, last = g[0], g[-1]
            appear = first[0] - 0.85
            if not (appear <= t <= last[0] + 0.9):
                continue
            alpha = ease_out((t - appear) / 0.25) * (1 - ease((t - last[0] - 0.6) / 0.3))
            pos = QPointF(first[1].x() + 130, first[1].y() + 90)
            prev_t = appear + 0.1
            click = None
            for et, ep, ec in g:
                move = min(0.6, (et - prev_t) * 0.85)
                if t >= et:
                    pos = ep
                    if ec and t - et < 0.45:
                        click = (t - et) / 0.45
                elif t >= et - move:
                    u = ease((t - (et - move)) / move)
                    dx, dy = ep.x() - pos.x(), ep.y() - pos.y()
                    arc = math.sin(math.pi * u) * 0.08
                    pos = QPointF(pos.x() + dx * u - dy * arc, pos.y() + dy * u + dx * arc)
                    break
                else:
                    break
                prev_t = et
            return pos, alpha, click
        return None


# Drawing -----------------------------------------------------------------------------


class Renderer:
    def __init__(self, tl: Timeline, scale: float):
        self.tl, self.scale = tl, scale
        self.images = Images(scale)
        self.icon = QImage(str(ICON))
        rng = np.random.default_rng(42)
        n = 46
        self.nodes = rng.uniform([-150, -150], [W + 150, H + 150], (n, 2))
        self.vel = rng.uniform(-14, 14, (n, 2))
        self.sizes = rng.uniform(2.2, 5.0, n)
        self.gold = rng.random(n) < 0.12
        self.shadow = self._shadow()

    def _shadow(self) -> QImage:
        pad = 90
        img = QImage(
            int(WIN.width() + 2 * pad),
            int(WIN.height() + 2 * pad),
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor(6, 4, 30, 150))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(pad, pad + 18, WIN.width(), WIN.height()), RADIUS, RADIUS)
        p.end()
        small = img.scaled(
            img.width() // 18,
            img.height() // 18,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        return small.scaled(
            img.width(),
            img.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    # --- the pieces

    def background(self, p: QPainter, t: float, cam) -> None:
        g = QLinearGradient(0, 0, W, H)
        g.setColorAt(0, BLUE.darker(115))
        g.setColorAt(1, VIOLET.darker(125))
        p.fillRect(QRectF(0, 0, W, H), g)
        for x, y, r, color in (
            (W * 0.18 + 60 * math.sin(t * 0.21), H * 0.2, 760, QColor(120, 190, 255, 70)),
            (W * 0.85, H * 0.86 + 50 * math.cos(t * 0.17), 820, QColor(255, 209, 102, 38)),
            (W * 0.7 + 80 * math.cos(t * 0.13), H * 0.1, 600, QColor(190, 120, 255, 45)),
        ):
            rg = QRadialGradient(QPointF(x, y), r)
            rg.setColorAt(0, color)
            rg.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
            p.fillRect(QRectF(0, 0, W, H), rg)
        # Drifting, linked ideas, with a touch of parallax against the camera.
        span = np.array([W + 300, H + 300])
        pts = (self.nodes + self.vel * t + 150) % span - 150
        pts -= np.array([(cam[0] - CX) * 0.05, (cam[1] - CY) * 0.05])
        d = np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=2)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        reach = 250.0
        ii, jj = np.where(np.triu(d < reach, 1))
        for i, j in zip(ii, jj, strict=True):
            a = (1 - d[i, j] / reach) * 0.22
            p.setPen(QPen(QColor(255, 255, 255, int(255 * a)), 1.3))
            p.drawLine(QPointF(*pts[i]), QPointF(*pts[j]))
        p.setPen(Qt.PenStyle.NoPen)
        for k, (x, y) in enumerate(pts):
            p.setBrush(QColor(255, 209, 102, 150) if self.gold[k] else QColor(255, 255, 255, 80))
            p.drawEllipse(QPointF(x, y), self.sizes[k], self.sizes[k])

    def presence(self, t: float) -> tuple[float, float, float]:
        """The window's (opacity, scale, drop): it arrives after a title card and leaves
        for an end card."""
        i = self.tl.index(t)
        seg = self.tl.segments[i]
        prev = self.tl.segments[i - 1] if i else None
        after_card = prev is None or prev.beat.kind != "app"
        if seg.beat.kind == "app":
            if not after_card:
                return 1.0, 1.0, 0.0
            u = ease_out((t - seg.start) / 0.9)
            return u, lerp(0.9, 1.0, u), lerp(70, 0, u)
        if prev is not None and prev.beat.kind == "app":
            u = ease((t - seg.start) / 0.8)
            return 1 - u, lerp(1.0, 0.9, u), lerp(0, -40, u)
        return 0.0, 1.0, 0.0

    def world(self, cam, pres) -> QTransform:
        """Stage to screen: the window's entrance, then the camera."""
        tf = QTransform()
        tf.translate(CX, CY)
        tf.scale(cam[2], cam[2])
        tf.translate(-cam[0], -cam[1])
        c = WIN.center()
        tf.translate(c.x(), c.y() + pres[2])
        tf.scale(pres[1], pres[1])
        tf.translate(-c.x(), -c.y())
        return tf

    def _textured(
        self, p: QPainter, frame, cam, pres, path: QPainterPath, opacity: float = 1.0
    ) -> None:
        if frame is None:
            return
        need = WIN.width() * cam[2] * pres[1] * self.scale
        img = self.images.get(frame, need)
        brush = QBrush(img)
        m = QTransform()
        m.translate(WIN.x(), WIN.y())
        m.scale(WIN.width() / img.width(), WIN.height() / img.height())
        brush.setTransform(m)
        p.setOpacity(opacity)
        p.fillPath(path, brush)
        p.setOpacity(1.0)

    def window(self, p: QPainter, t: float, cam, pres) -> None:
        base, top, mode, prog = self.tl.layers(t)
        p.drawImage(QPointF(WIN.x() - 90, WIN.y() - 90), self.shadow)
        frame_path = QPainterPath()
        frame_path.addRoundedRect(WIN, RADIUS, RADIUS)
        self._textured(p, base, cam, pres, frame_path)
        if mode == "fade" and top is not None:
            self._textured(p, top, cam, pres, frame_path, prog)
        elif mode == "wipe" and top is not None:
            slant = 0.45
            reach = WIN.width() + WIN.height() * slant + 40
            x = WIN.left() - WIN.height() * slant - 20 + reach * prog
            band = QPolygonF(
                [
                    QPointF(WIN.left() - 400, WIN.top() - 10),
                    QPointF(x + WIN.height() * slant, WIN.top() - 10),
                    QPointF(x, WIN.bottom() + 10),
                    QPointF(WIN.left() - 400, WIN.bottom() + 10),
                ]
            )
            clip = QPainterPath()
            clip.addPolygon(band)
            self._textured(p, top, cam, pres, frame_path.intersected(clip))
            if 0 < prog < 1:
                p.save()
                p.setClipPath(frame_path)
                for width, alpha in ((22, 40), (9, 90), (3, 255)):
                    p.setPen(QPen(QColor(255, 209, 102, alpha), width / cam[2]))
                    p.drawLine(
                        QPointF(x + WIN.height() * slant, WIN.top()), QPointF(x, WIN.bottom())
                    )
                p.restore()
        p.setPen(QPen(QColor(255, 255, 255, 50), 1.2 / cam[2]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(WIN, RADIUS, RADIUS)

    def spot_state(self, t: float):
        """(hole on the stage, dim opacity, label, label opacity) or None."""
        tl = self.tl
        for i, s in enumerate(tl.spots):
            if s.start <= t < s.end + (0 if s.chained_next else 0.3):
                rect = tl.rect(min(t, s.end - 1e-3), s.target)
                if rect is None:
                    return None
                if t >= s.end:  # fading out
                    a = 1 - ease((t - s.end) / 0.3)
                    return rect, a, s.label, a
                if s.chained_prev and t < s.start + GLIDE:
                    prev = tl.spots[i - 1]
                    old = tl.rect(s.start - 1e-3, prev.target) or rect
                    u = ease((t - s.start) / GLIDE)
                    rect = QRectF(
                        lerp(old.x(), rect.x(), u),
                        lerp(old.y(), rect.y(), u),
                        lerp(old.width(), rect.width(), u),
                        lerp(old.height(), rect.height(), u),
                    )
                    return rect, 1.0, s.label, ease((t - s.start - 0.15) / 0.3)
                a = ease_out((t - s.start) / 0.35)
                return rect, a, s.label, ease((t - s.start - 0.1) / 0.3)
        return None

    def spotlight(self, p: QPainter, state, cam) -> None:
        rect, alpha, _label, _la = state
        hole = rect.adjusted(-6, -6, 6, 6)
        dim = QPainterPath()
        dim.addRoundedRect(WIN, RADIUS, RADIUS)
        cut = QPainterPath()
        cut.addRoundedRect(hole, 10, 10)
        p.fillPath(dim.subtracted(cut), QColor(10, 8, 34, int(118 * alpha)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for width, a in ((12, 45), (6, 90), (2.6, 255)):
            p.setPen(QPen(QColor(255, 209, 102, int(a * alpha)), width / cam[2]))
            p.drawRoundedRect(hole, 10, 10)

    def label(self, p: QPainter, text: str, box: QRectF, alpha: float) -> None:
        if not text or alpha <= 0:
            return
        f = font(27, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        w, h = fm.horizontalAdvance(text) + 36, fm.height() + 14
        x = clamp(box.left(), 24, W - w - 24)
        y = box.top() - h - 14
        if y < 20:
            y = box.bottom() + 14
            if y + h > H - 150:
                x, y = clamp(box.left() + 16, 24, W - w - 24), max(20, box.top() + 16)
        y += (1 - alpha) * 10
        p.setOpacity(alpha)
        pill = QRectF(x, y, w, h)
        self.label_box = (pill, alpha)  # the chapter tag steps aside for it
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(pill.translated(0, 3), h / 2, h / 2)
        p.setBrush(GOLD)
        p.drawRoundedRect(pill, h / 2, h / 2)
        p.setPen(INK)
        p.setFont(f)
        p.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)
        p.setOpacity(1.0)

    def pointer(self, p: QPainter, pos: QPointF, alpha: float, click) -> None:
        if click is not None:
            r = lerp(6, 38, ease_out(click))
            p.setPen(QPen(QColor(255, 209, 102, int(230 * (1 - click) * alpha)), 4))
            p.setBrush(QColor(255, 209, 102, int(70 * (1 - click) * alpha)))
            p.drawEllipse(pos, r, r)
        press = 1 - 0.12 * math.sin(math.pi * click) if click is not None else 1.0
        arrow = QPolygonF(
            [
                QPointF(x * press, y * press)
                for x, y in (
                    (0, 0),
                    (0, 27),
                    (6.5, 21),
                    (11, 31),
                    (15.5, 29),
                    (11.2, 19.6),
                    (19.5, 19.6),
                )
            ]
        )
        p.save()
        p.translate(pos)
        p.setOpacity(alpha)
        p.translate(2.5, 3.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawPolygon(arrow)
        p.translate(-2.5, -3.5)
        p.setPen(
            QPen(
                QColor("#111111"),
                1.8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        p.setBrush(QColor("#ffffff"))
        p.drawPolygon(arrow)
        p.restore()

    def chips(self, p: QPainter, t: float) -> None:
        live = [(at, text, end) for at, text, end in self.tl.chips if at <= t < end]
        if not live:
            return
        f = font(30, QFont.Weight.DemiBold)
        fm = QFontMetricsF(f)
        widths = [fm.horizontalAdvance(text) + 76 for _a, text, _e in live]
        all_widths = [
            fm.horizontalAdvance(text) + 76 for at, text, end in self.tl.chips if end == live[0][2]
        ]
        gap = 22
        x = CX - (sum(all_widths) + gap * (len(all_widths) - 1)) / 2
        h = fm.height() + 24
        y = 800
        for (at, text, end), w in zip(live, widths, strict=True):
            u = (t - at) / 0.45
            s = back(u)
            a = clamp(u * 2) * (1 - ease((t - (end - 0.3)) / 0.3))
            pill = QRectF(x, y, w, h)
            p.save()
            p.setOpacity(a)
            c = pill.center()
            p.translate(c)
            p.scale(s, s)
            p.translate(-c)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRoundedRect(pill.translated(0, 4), h / 2, h / 2)
            p.setBrush(QColor(255, 255, 255, 242))
            p.drawRoundedRect(pill, h / 2, h / 2)
            p.setBrush(GOLD.darker(108))
            p.drawEllipse(QPointF(pill.left() + 30, c.y()), 9, 9)
            p.setPen(INK)
            p.setFont(f)
            p.drawText(
                pill.adjusted(48, 0, -14, 0),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                text,
            )
            p.restore()
            x += w + gap

    def centered(
        self,
        p: QPainter,
        text: str,
        y: float,
        f: QFont,
        color: QColor,
        alpha: float,
        rise: float = 0,
    ) -> None:
        p.setOpacity(clamp(alpha))
        p.setFont(f)
        p.setPen(color)
        p.drawText(
            QRectF(0, y + rise, W, QFontMetricsF(f).height() + 10),
            Qt.AlignmentFlag.AlignHCenter,
            text,
        )
        p.setOpacity(1.0)

    def icon_at(self, p: QPainter, center: QPointF, size: float, alpha: float) -> None:
        if size <= 1 or alpha <= 0:
            return
        p.setOpacity(clamp(alpha))
        p.drawImage(QRectF(center.x() - size / 2, center.y() - size / 2, size, size), self.icon)
        p.setOpacity(1.0)

    def title_card(self, p: QPainter, t: float) -> None:
        seg = self.tl.segment(t)
        tau, out = t - seg.start, ease((t - (seg.end - 0.55)) / 0.55)
        lift = -40 * out
        fade = 1 - out
        self.icon_at(
            p,
            QPointF(CX, 365 + lift),
            230 * back((tau - 0.15) / 0.7),
            ease_out((tau - 0.15) / 0.3) * fade,
        )
        self.centered(
            p,
            "ZettelApp",
            505 + lift,
            font(124, QFont.Weight.Bold),
            QColor("white"),
            ease_out((tau - 0.55) / 0.5) * fade,
            26 * (1 - ease_out((tau - 0.55) / 0.6)),
        )
        self.centered(
            p,
            sb.SUBTITLE,
            680 + lift,
            font(44, QFont.Weight.DemiBold),
            QColor(255, 255, 255, 225),
            ease_out((tau - 0.95) / 0.5) * fade,
            18 * (1 - ease_out((tau - 0.95) / 0.6)),
        )

    def end_card(self, p: QPainter, t: float) -> None:
        seg = self.tl.segment(t)
        tau = t - seg.start
        card = sb.END_CARD

        def rise(d):
            return 22 * (1 - ease_out((tau - d) / 0.6))

        self.icon_at(
            p, QPointF(CX, 285), 190 * back((tau - 0.35) / 0.7), ease_out((tau - 0.35) / 0.3)
        )
        self.centered(
            p,
            card["title"],
            395,
            font(108, QFont.Weight.Bold),
            QColor("white"),
            ease_out((tau - 0.6) / 0.5),
            rise(0.6),
        )
        self.centered(
            p,
            card["tagline"],
            545,
            font(40, QFont.Weight.DemiBold),
            QColor(255, 255, 255, 235),
            ease_out((tau - 0.9) / 0.5),
            rise(0.9),
        )
        a = ease_out((tau - 1.2) / 0.5)
        if a > 0:
            f = font(40, QFont.Weight.DemiBold)
            fm = QFontMetricsF(f)
            w, h = fm.horizontalAdvance(card["url"]) + 70, fm.height() + 26
            pill = QRectF(CX - w / 2, 640 + rise(1.2), w, h)
            p.setOpacity(a)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRoundedRect(pill.translated(0, 5), h / 2, h / 2)
            p.setBrush(GOLD)
            p.drawRoundedRect(pill, h / 2, h / 2)
            p.setPen(INK)
            p.setFont(f)
            p.drawText(pill, Qt.AlignmentFlag.AlignCenter, card["url"])
            p.setOpacity(1.0)
        self.centered(
            p,
            card["stores"],
            765,
            font(32),
            QColor(255, 255, 255, 210),
            ease_out((tau - 1.5) / 0.5),
            rise(1.5),
        )

    def chapter(self, p: QPainter, t: float) -> None:
        """A chapter opens with its number and title over the dimmed screen, which then
        settle into a small tag in the corner until the next chapter."""
        ch = self.tl.chapter(t)
        if ch is None or self.tl.segment(t).beat.kind != "app":
            return
        start, number, title = ch
        tau = t - start
        num = f"{number:02d}"
        if tau < 2.0:
            show = ease_out(tau / 0.35) * (1 - ease((tau - 1.45) / 0.45))
            p.fillRect(QRectF(0, 0, W, H), QColor(10, 8, 34, int(165 * show)))
            rise = 30 * (1 - ease_out(tau / 0.5))
            self.centered(p, num, 365 + rise, font(70, QFont.Weight.Bold), GOLD, show)
            self.centered(
                p,
                title,
                445 + rise * 1.3,
                font(100, QFont.Weight.Bold),
                QColor("white"),
                ease_out((tau - 0.08) / 0.35) * show,
            )
            line = 340 * ease_out((tau - 0.2) / 0.45)
            if line > 1:
                p.setOpacity(show)
                p.fillRect(QRectF(CX - line / 2, 590 + rise, line, 5), GOLD)
                p.setOpacity(1.0)
        a = ease_out((tau - 1.6) / 0.4)
        if a <= 0:
            return
        f_num, f_title = font(24, QFont.Weight.Bold), font(24, QFont.Weight.DemiBold)
        w_num = QFontMetricsF(f_num).horizontalAdvance(num)
        w = w_num + QFontMetricsF(f_title).horizontalAdvance(title) + 52
        h = QFontMetricsF(f_title).height() + 14
        pill = QRectF(22, 12 - (1 - a) * 10, w, h)
        if self.label_box and self.label_box[0].intersects(pill.adjusted(-14, -10, 14, 10)):
            a *= 1 - self.label_box[1]
            if a <= 0.01:
                return
        p.setOpacity(a)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(14, 10, 40, 185))
        p.drawRoundedRect(pill, h / 2, h / 2)
        p.setFont(f_num)
        p.setPen(GOLD)
        p.drawText(
            pill.adjusted(18, 0, 0, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            num,
        )
        p.setFont(f_title)
        p.setPen(QColor("white"))
        p.drawText(
            pill.adjusted(18 + w_num + 12, 0, 0, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            title,
        )
        p.setOpacity(1.0)

    def caption(self, p: QPainter, t: float) -> None:
        for start, end, text, _file in self.tl.cues:
            if start - 0.1 <= t < end + 0.25:
                a = ease_out((t - start + 0.1) / 0.18) * (1 - ease((t - end - 0.05) / 0.2))
                f = font(40, QFont.Weight.DemiBold)
                fm = QFontMetricsF(f)
                flags = Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap
                box = fm.boundingRect(QRectF(0, 0, 1380, 400), int(flags), text)
                w, h = box.width() + 52, box.height() + 24
                r = QRectF(CX - w / 2, H - 44 - h, w, h)
                p.setOpacity(a)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(14, 10, 40, 205))
                p.drawRoundedRect(r, 16, 16)
                p.setFont(f)
                p.setPen(QColor("white"))
                p.drawText(
                    r.adjusted(26, 12, -26, -12), int(flags | Qt.AlignmentFlag.AlignVCenter), text
                )
                p.setOpacity(1.0)
                return

    # --- a whole frame

    def draw(self, img: QImage, t: float) -> None:
        tl = self.tl
        p = QPainter(img)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
            | QPainter.RenderHint.TextAntialiasing
        )
        p.scale(self.scale, self.scale)
        base = p.transform()
        cam = tl.camera(t)
        self.label_box = None
        self.background(p, t, cam)
        pres = self.presence(t)
        state = None
        world = self.world(cam, pres)
        if pres[0] > 0:
            p.setTransform(world * base)
            p.setOpacity(pres[0])
            p.save()
            self.window(p, t, cam, pres)
            p.restore()
            state = self.spot_state(t)
            if state is not None:
                self.spotlight(p, state, cam)
            p.setTransform(base)
            p.setOpacity(1.0)
            if state is not None:
                box = world.mapRect(state[0].adjusted(-6, -6, 6, 6))
                self.label(p, state[2], box, state[3] * pres[0])
            self.chips(p, t)
            pointer = tl.pointer(t)
            if pointer is not None:
                pos = world.map(pointer[0])
                self.pointer(p, pos, pointer[1] * pres[0], pointer[2])
        seg = tl.segment(t)
        if seg.beat.kind == "title":
            self.title_card(p, t)
        if seg.beat.kind == "end":
            self.end_card(p, t)
        self.chapter(p, t)
        self.caption(p, t)
        black = max(1 - t / 0.4, (t - (tl.length - 0.7)) / 0.7)
        if black > 0:
            p.fillRect(QRectF(0, 0, W, H), QColor(0, 0, 0, int(255 * clamp(black))))
        p.end()


# Sound -------------------------------------------------------------------------------


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as w:
        rate, n, ch = w.getframerate(), w.getnframes(), w.getnchannels()
        data = np.frombuffer(w.readframes(n), dtype="<i2").astype(np.float64) / 32768
    return (data.reshape(-1, ch).mean(axis=1) if ch > 1 else data), rate


def to_rate(x: np.ndarray, rate: int, target: int) -> np.ndarray:
    """Resample by zero-padding the spectrum (exact for 24 kHz to 48 kHz)."""
    if rate == target:
        return x
    n = len(x)
    m = round(n * target / rate)
    return np.fft.irfft(np.fft.rfft(x), m) * (m / n)


def cached_music(duration: float, **cues) -> np.ndarray:
    """music.render() takes over a minute for five minutes of music: keep each result,
    keyed by the arguments and music.py itself, so a re-render with the same timing reuses it."""
    source = Path(music.__file__).read_bytes()
    key = hashlib.sha1(
        source + repr((round(duration, 3), sorted(cues.items()))).encode()
    ).hexdigest()[:16]
    path = BUILD / "music" / f"{key}.npy"
    if path.exists():
        return np.load(path)
    track = music.render(duration, **cues)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, track)
    return track


def mix_audio(tl: Timeline, path: Path) -> None:
    rate = music.RATE
    n = int(math.ceil(tl.length * rate)) + rate
    voice = np.zeros(n)
    active = np.zeros(int(tl.length * 1000) + 2000, dtype=bool)  # 1 ms steps
    for start, end, _text, file in tl.cues:
        x, r = read_wav(VOICE / file)
        x = to_rate(x, r, rate)
        loud = x[np.abs(x) > 0.02]
        x *= 0.1 / max(
            1e-4, float(np.sqrt(np.mean(loud**2))) if len(loud) else 0.1
        )  # same loudness for every clip
        s = int(start * rate)
        voice[s : s + len(x)] += x[: n - s]
        active[int((start - 0.18) * 1000) : int((end + 0.12) * 1000)] = True

    write, end_seg = tl.first("app"), tl.first("end")
    track = cached_music(
        tl.length + 0.5,
        groove_at=write.start,
        outro_at=end_seg.start + 0.6,
        sections=[c[0] for c in tl.chapters[1:]],
    )
    track = track / max(1e-4, float(np.sqrt(np.mean(track**2)))) * 0.1
    target = np.where(active, 0.2, 0.46)
    gain = np.empty_like(target)
    g = target[0]
    for i, v in enumerate(target):  # quick to duck under the voice, slow to come back
        g += (v - g) * (1 - math.exp(-1 / (75 if v < g else 420)))
        gain[i] = g
    gain = np.interp(np.arange(n) / rate, np.arange(len(gain)) / 1000, gain)

    sfx = np.zeros(n)
    tt = np.arange(int(0.06 * rate)) / rate
    rng = np.random.default_rng(9)
    tick = 0.5 * np.sin(2 * np.pi * 2300 * tt) * np.exp(-tt / 0.005)
    tick += 0.5 * music.fft_filter(rng.standard_normal(len(tt)), 2000, 9000) * np.exp(-tt / 0.0025)
    for t in tl.clicks:
        s = int(t * rate)
        sfx[s : s + len(tick)] += tick[: n - s] * 0.12
    tw = np.arange(int(0.9 * rate)) / rate
    whoosh = (
        music.fft_filter(rng.standard_normal(len(tw)), 300, 3500) * np.sin(np.pi * tw / 0.9) ** 3
    )
    s = int((write.start - 0.55) * rate)
    sfx[s : s + len(whoosh)] += whoosh * 0.05
    for start, _n, _title in tl.chapters[1:]:
        s = int((start - 0.45) * rate)
        sfx[s : s + len(whoosh)] += whoosh[: n - s] * 0.035

    out = np.zeros((n, 2))
    m = min(n, len(track))
    out[:m] += track[:m] * gain[:m, None]
    out += (voice + sfx)[:, None]
    out = out[: int(tl.length * rate)]
    out /= max(1.0, float(np.max(np.abs(out))) / 0.95)
    music.write_wav(path, out)
    # Loudness for the web: about -16 LUFS, measured by ffmpeg and set with one gain.
    meter = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    ).stderr
    found = re.findall(r"I:\s+(-?[\d.]+) LUFS", meter)
    if found:
        lufs = float(found[-1])
        boost = 10 ** ((-16.0 - lufs) / 20)
        out *= boost
        peak = float(np.max(np.abs(out)))
        if peak > 0.92:  # soft-limit only the rare peaks
            over = np.abs(out) > 0.8
            out[over] = np.sign(out[over]) * (
                0.8 + 0.12 * np.tanh((np.abs(out[over]) - 0.8) / 0.12)
            )
        music.write_wav(path, out)
        print(f"  audio: {lufs:.1f} LUFS -> -16 LUFS")


# Output ------------------------------------------------------------------------------


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(tl: Timeline, path: Path) -> None:
    lines = []
    for i, (start, end, text, _f) in enumerate(tl.cues, 1):
        lines += [str(i), f"{srt_time(start)} --> {srt_time(end + 0.2)}", text, ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_chapters(tl: Timeline, path: Path) -> None:
    if not tl.chapters:
        return
    lines = ["0:00 Intro"] if tl.chapters[0][0] > 1 else []
    for start, _n, title in tl.chapters:
        whole = int(start)
        lines.append(f"{whole // 60}:{whole % 60:02d} {title}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def encoder() -> list[str]:
    probe = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-f",
            "lavfi",
            "-i",
            "color=s=256x256:d=0.1",
            "-c:v",
            "h264_nvenc",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
    )
    if probe.returncode == 0:
        return [
            "-c:v",
            "h264_nvenc",
            "-preset",
            "p7",
            "-tune",
            "hq",
            "-rc",
            "vbr",
            "-cq",
            "19",
            "-b:v",
            "0",
            "-profile:v",
            "high",
            "-spatial-aq",
            "1",
        ]
    return ["-c:v", "libx264", "-preset", "slow", "-crf", "18"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--draft", action="store_true", help="half size, 15 fps")
    ap.add_argument("--stills", help="comma-separated times (seconds) to render as PNG")
    ap.add_argument(
        "--from", dest="start", type=float, default=0.0, help="start at this time (with --to)"
    )
    ap.add_argument("--to", type=float, default=None)
    args = ap.parse_args()
    app = QGuiApplication([sys.argv[0]])  # noqa: F841  (fonts need it)
    tl = Timeline()
    print(f"Timeline: {tl.length:.1f}s, {len(tl.segments)} beats, {len(tl.cues)} captions")
    for s in tl.segments:
        print(f"  {s.start:6.2f}  {s.beat.id:<9} {s.length:5.2f}s")

    if args.stills:
        out = BUILD / "stills"
        out.mkdir(parents=True, exist_ok=True)
        r = Renderer(tl, 1.0)
        for t in [float(x) for x in args.stills.split(",")]:
            img = QImage(W, H, QImage.Format.Format_RGB32)
            r.draw(img, t)
            img.save(str(out / f"still-{t:06.2f}.png"))
        print("Stills in", out)
        return

    scale, fps = (0.5, 15) if args.draft else (1.0, sb.FPS)
    OUT.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    wav = BUILD / f"{NAME}-mix.wav"  # one per video, so two renders can run side by side
    print("Mixing sound...")
    mix_audio(tl, wav)
    write_srt(tl, OUT / f"{NAME}.{sb.LOCALE}.srt")
    write_chapters(tl, OUT / f"{NAME}.chapters.txt")

    w, h = int(W * scale), int(H * scale)
    t0 = args.start
    t1 = tl.length if args.to is None else min(tl.length, args.to)
    frames = int(math.ceil((t1 - t0) * fps))
    suffix = "-draft" if args.draft else ""
    if args.start > 0 or args.to is not None:
        suffix += "-clip"  # a part never overwrites the whole video
    target = OUT / f"{NAME}{suffix}.mp4"
    video_codec = encoder()
    print(
        f"Rendering {frames} frames at {w}x{h}, {fps} fps, with {video_codec[1]} -> {target.name}"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgra",
        "-s",
        f"{w}x{h}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-ss",
        f"{t0:.3f}",
        "-t",
        f"{t1 - t0:.3f}",
        "-i",
        str(wav),
        "-map",
        "0:v",
        "-map",
        "1:a",
        *video_codec,
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-metadata",
        f"title={sb.TITLE}",
        "-shortest",
        str(target),
    ]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    r = Renderer(tl, scale)
    img = QImage(w, h, QImage.Format.Format_RGB32)
    import time

    clock = time.time()
    for i in range(frames):
        r.draw(img, t0 + i / fps)
        ff.stdin.write(img.constBits().tobytes())
        if i % (fps * 5) == 0:
            done = i / max(1, frames)
            spent = time.time() - clock
            eta = spent / done - spent if done else 0
            print(f"  {i:5d}/{frames}  {spent:5.0f}s spent, ~{eta:4.0f}s left", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"Done in {time.time() - clock:.0f}s: {target}")
    if not args.draft:
        thumb = QImage(W, H, QImage.Format.Format_RGB32)
        Renderer(tl, 1.0).draw(thumb, tl.first("title").end - 0.9)
        thumb.save(str(OUT / f"{NAME}-thumbnail.png"))


if __name__ == "__main__":
    main()
