#!/usr/bin/env python3
"""Simplified PixelJoy BLE LED matrix bridge for Pi4Agent.

Adapted from DaliCam's `scripts/pixeljoy_send.py` / vendored PixelJoy protocol
client (MIT licensed; PixelJoy package LICENSE included under app/pixeljoy/).

Changes for Pi4Agent:
- No upside-down FLIP mode (always left-scrolling, font_mode=1).
- Keeps DaliCam's colors (including Mixed/Rainbow), sizes (10/12/16 px), and
  scroll speeds (Slow 12 / Normal 25 / Fast 50).
- Scan mode prints `name<TAB>address<TAB>model<TAB>rssi=N` lines for the server.
- Live mode keeps one BLE connection open, streams chunks continuously, and
  reconnects automatically if the panel drops.
- Forces a large BLE write chunk (512 MTU) like DaliCam to avoid slow uploads.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import signal
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

log = logging.getLogger("pixeljoy-send")
_live_stop_requested = False


def _handle_live_stop(_signum, _frame) -> None:
    global _live_stop_requested
    _live_stop_requested = True


class PatchedPixelJoy:
    """Lazy wrapper so --scan works even if bleak import failed at module load."""

    def __new__(cls, *args, **kwargs):
        from pixeljoy.client import PixelJoy

        class _Patched(PixelJoy):
            @property
            def mtu(self) -> int:
                return 512

            async def refresh_write_size(self) -> None:
                """BlueZ can report the characteristic MTU as 20 just after connect."""
                char = self._client.services.get_characteristic(self.model.write_uuid)
                for _ in range(20):
                    size = getattr(char, "max_write_without_response_size", None)
                    if size and size > 20:
                        self._max_write = size
                        return
                    await asyncio.sleep(0.1)
                backend = getattr(self._client, "_backend", None)
                acquire = getattr(backend, "_acquire_mtu", None)
                if acquire is not None:
                    try:
                        await acquire()
                    except Exception as exc:  # noqa: BLE001
                        log.debug("AcquireWrite MTU probe failed: %r", exc)
                mtu = getattr(backend, "mtu_size", 23) or 23
                if mtu > 23:
                    self._max_write = min(512, mtu - 3)
                    log.info("acquired BLE MTU %d (write chunk %d)", mtu, self._max_write)
                else:
                    size = getattr(char, "max_write_without_response_size", None)
                    if size and size > 20:
                        self._max_write = size

        return _Patched(*args, **kwargs)


def fit_panel_text(text: str, limit: int) -> str:
    """Trim to the panel's glyph limit, preferring a clause boundary + ellipsis."""
    if len(text) <= limit:
        return text
    if limit <= 3:
        return text[:limit]
    cut = text[:limit - 3]
    for punct in (".", "!", "?", ",", ";", ":"):
        pos = cut.rfind(punct)
        if pos >= max(8, limit // 2):
            return (cut[:pos + 1].rstrip() + "...")[:limit]
    space = cut.rfind(" ")
    if space >= max(1, limit // 2):
        cut = cut[:space]
    return cut.rstrip()[:limit - 3].rstrip() + "..."


def split_text_chunks(text: str, limit: int) -> list[str]:
    """Split a full message into panel-sized marquee chunks without dropping words."""
    normalized = " ".join(text.split())
    if not normalized:
        return []
    if limit <= 0 or len(normalized) <= limit:
        return [normalized]
    chunks: list[str] = []
    remaining = normalized
    while len(remaining) > limit:
        window = remaining[:limit]
        cut = -1
        for punct in (". ", "! ", "? ", "; ", ", "):
            pos = window.rfind(punct)
            if pos >= limit // 2:
                cut = max(cut, pos + 1)
        if cut < 0:
            space = window.rfind(" ")
            if space >= limit // 2:
                cut = space
        if cut <= 0:
            cut = limit
        chunk = remaining[:cut].strip()
        if not chunk:
            chunk = window.strip()
            cut = len(chunk)
        chunks.append(chunk)
        remaining = remaining[cut:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


COLOR_PRESETS = {
    "red": "ff0000",
    "green": "00ff44",
    "blue": "2f7cff",
    "cyan": "00e5ff",
    "yellow": "ffe000",
    "orange": "ff8a00",
    "purple": "b14cff",
    "white": "ffffff",
}
MIXED_PALETTE = [
    (255, 0, 0),
    (255, 138, 0),
    (255, 224, 0),
    (0, 255, 68),
    (0, 229, 255),
    (47, 124, 255),
    (177, 76, 255),
]


def parse_color(value: str) -> tuple[int, int, int]:
    raw = (value or "").strip().lower()
    if raw in COLOR_PRESETS:
        raw = COLOR_PRESETS[raw]
    text = raw.lstrip("#")
    if len(text) != 6:
        return (255, 0, 0)
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return (255, 0, 0)


def mixed_color_runs(text: str) -> list[tuple[int, int, tuple[int, int, int]]]:
    """Assign a rotating palette color to each word, covering every character."""
    runs: list[tuple[int, int, tuple[int, int, int]]] = []
    word_index = 0
    i = 0
    n = len(text)
    while i < n:
        if text[i].isspace():
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            color = MIXED_PALETTE[word_index % len(MIXED_PALETTE)]
            runs.append((i, j - 1, color))
            i = j
            continue
        j = i
        while j < n and not text[j].isspace():
            j += 1
        color = MIXED_PALETTE[word_index % len(MIXED_PALETTE)]
        runs.append((i, j - 1, color))
        word_index += 1
        i = j
    if not runs:
        runs.append((0, 0, MIXED_PALETTE[0]))
    return runs


ICON_MOTE = "\ue000"
ICON_GROQ = "\ue001"
ICON_PATTERNS = {
    "mote": [
        "....######....",
        "..##########..",
        ".############.",
        ".############.",
        "##############",
        "###..####..###",
        "###..####..###",
        "##############",
        "##############",
        "#####....#####",
        "#####....#####",
        "##############",
        ".############.",
        "..##########..",
        "....######....",
        "..............",
    ],
    "groq": [
        "......####....",
        "....########..",
        "...##########.",
        "..############",
        ".#############",
        "##############",
        "##############",
        "##############",
        "##############",
        "##############",
        ".############.",
        "..##########..",
        "...########...",
        "....######....",
        "..............",
        "..............",
    ],
}


def normalize_speaker(value: str) -> str:
    raw = str(value or "").strip().lower()
    if raw in ("groq", "cloud"):
        return "groq"
    if raw in ("mote", "local", "thought"):
        return "mote"
    return ""


def icon_glyph(kind: str, panel_height: int):
    from pixeljoy import protocol as P

    pattern = ICON_PATTERNS.get(normalize_speaker(kind))
    if not pattern:
        return None
    rows = [[1 if ch == "#" else 0 for ch in line] for line in pattern]
    if panel_height > 0 and len(rows) != panel_height:
        scaled = []
        for y in range(panel_height):
            src_y = min(len(rows) - 1, int(y * len(rows) / panel_height))
            scaled.append(list(rows[src_y]))
        rows = scaled
    return P.Glyph(rows)


def render_glyphs_fitted(text: str, font_size: int, panel_height: int):
    """Rasterise glyphs at font_size using full ascender+descender box."""
    from PIL import Image, ImageDraw, ImageFont
    from pixeljoy import protocol as P

    def load_font(size: int):
        try:
            return ImageFont.load_default(size=size)
        except TypeError:  # Pillow < 10.1
            return ImageFont.load_default()

    reference = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    size = max(6, min(int(font_size), panel_height))
    while size > 5:
        font = load_font(size)
        boxes = [font.getbbox(ch) for ch in reference]
        top = min(b[1] for b in boxes)
        bottom = max(b[3] for b in boxes)
        if bottom - top <= panel_height:
            break
        size -= 1
    boxes = [font.getbbox(ch) for ch in reference]
    top = min(b[1] for b in boxes)
    bottom = max(b[3] for b in boxes)
    extent = bottom - top
    draw_y = (panel_height - extent) // 2 - top

    glyphs = []
    for ch in text:
        if ch in (ICON_MOTE, ICON_GROQ):
            kind = "mote" if ch == ICON_MOTE else "groq"
            glyphs.append(icon_glyph(kind, panel_height))
            continue
        if ch == " ":
            w = max(3, size // 3)
            glyphs.append(P.Glyph([[0] * w for _ in range(panel_height)]))
            continue
        if ord(ch) < 32 or ord(ch) >= 127:
            # Avoid missing-glyph boxes from unsupported Unicode characters.
            ch = "?"
        left, _, right, _ = font.getbbox(ch)
        w = max(1, right - min(left, 0))
        img = Image.new("L", (w, panel_height), 0)
        ImageDraw.Draw(img).text((-min(left, 0), draw_y), ch, fill=255, font=font)
        px = img.load()
        rows = [[1 if px[x, y] >= 96 else 0 for x in range(w)]
                for y in range(panel_height)]
        glyphs.append(P.Glyph(rows))
    return glyphs


def infer_model(name: str | None, models):
    from pixeljoy import protocol as P

    if not name:
        return None
    base = name.split("_", 1)[0].upper()
    for model in models:
        if model.pid.upper() == base:
            return model
    return None


async def find_panel(timeout: float, address: str | None, name: str | None):
    from bleak import BleakScanner
    from pixeljoy import protocol as P

    models = P.load_models()
    hits = []

    def match(dev, adv):
        adv_name = adv.local_name or dev.name or ""
        if address and dev.address.lower() != address.lower():
            return False
        if name and name.lower() not in adv_name.lower():
            return False
        model = P.match_model(adv_name, adv.service_uuids, models)
        if model is None:
            model = infer_model(adv_name, models)
        if model is None:
            return False
        hits.append((dev, model, adv_name))
        return True

    device = await BleakScanner.find_device_by_filter(match, timeout=timeout)
    if device is None or not hits:
        raise RuntimeError(
            "PixelJoy panel not found (is the phone app connected or out of range?)"
        )
    await asyncio.sleep(0.5)
    return hits[-1]


async def scan_panels(timeout: float) -> int:
    from bleak import BleakScanner
    from pixeljoy import protocol as P

    models = P.load_models()
    seen = await BleakScanner.discover(timeout=timeout, return_adv=True)
    rows = []
    for dev, adv in seen.values():
        adv_name = adv.local_name or dev.name or ""
        model = P.match_model(adv_name, adv.service_uuids, models) or infer_model(
            adv_name, models
        )
        if model is None:
            continue
        rows.append(
            (
                adv.rssi if adv.rssi is not None else -999,
                dev.address,
                adv_name,
                f"{model.pid} {model.width}x{model.height}",
            )
        )
    rows.sort(reverse=True)
    if not rows:
        print("No PixelJoy panels found.")
        return 1
    for rssi, address, name, model in rows:
        print(f"{name}\t{address}\t{model}\trssi={rssi}")
    return 0


def model_by_pid(model_pid: str | None):
    from pixeljoy import protocol as P

    if not model_pid:
        return None
    base = model_pid.strip().split("_", 1)[0].upper()
    if not base:
        return None
    for model in P.load_models():
        if model.pid.upper() == base:
            return model
    return None


def prepare_text_payload(pj, text: str, color: str, speed: int, font_height: int,
                         trim: bool = True, speaker: str = ""):
    from pixeljoy import protocol as P

    props = pj.properties
    max_chars = 600 if (props and props.support_600_txt) else 100
    trailing_spaces = 1
    speaker = normalize_speaker(speaker)
    icon = ICON_MOTE if speaker == "mote" else ICON_GROQ if speaker == "groq" else ""
    prefix = (icon + " ") if icon else ""
    suffix = (" " + icon) if icon else ""
    content_limit = max(1, max_chars - trailing_spaces - len(prefix) - len(suffix))
    if trim:
        content = fit_panel_text(text, content_limit)
        if len(content) < len(text):
            log.info("trimmed text from %d to %d chars for panel limit",
                     len(text), len(content))
    else:
        content = " ".join(text.split())
        if len(content) > content_limit:
            content = content[:content_limit].rstrip()
    effective_text = prefix + content + suffix + (" " * trailing_spaces)
    requested_height = max(6, min(int(font_height), pj.model.height))
    glyphs = render_glyphs_fitted(effective_text, requested_height, pj.model.height)
    if not glyphs:
        raise RuntimeError("empty text")
    mixed = (color or "").strip().lower() == "mixed"
    color_runs = mixed_color_runs(effective_text) if mixed else []
    if mixed:
        style = P.TextStyle(color_runs=color_runs, font_mode=1,
                            speed=max(0, min(255, int(speed))))
    else:
        style = P.TextStyle(color=parse_color(color), font_mode=1,
                            speed=max(0, min(255, int(speed))))
    text_width = sum(g.width for g in glyphs) + max(0, len(glyphs) - 1)
    pixels_per_second = max(1.0, 2.0 * max(1, int(speed)))
    duration = max(2.0, (text_width + pj.model.width) / pixels_per_second + 0.8)
    return effective_text, glyphs, style, requested_height, duration


async def stop_panel_playback(pj) -> None:
    """Clear/stop the current marquee after a play-once message finishes."""
    from pixeljoy import protocol as P
    try:
        await pj._write(P.clear_drawing_board())
        await asyncio.sleep(0.15)
        # Some firmware keeps the marquee activity alive despite the clear
        # command; replace it with a single static blank glyph so it cannot
        # loop the last text chunk.
        blank = P.Glyph([[0] for _ in range(max(1, pj.model.height))])
        style = P.TextStyle(color=(0, 0, 0), font_mode=0, speed=1)
        await pj.show_text([blank], style)
        await asyncio.sleep(0.25)
        log.info("cleared panel after play-once message")
    except Exception as exc:  # noqa: BLE001
        log.warning("clear panel failed: %r", exc)


async def open_panel(address: str | None, model_pid: str | None,
                     name: str | None, timeout: float):
    model = model_by_pid(model_pid) if address else None
    if model is not None:
        dev = address
        log.info("panel %s (%s) model=%s (direct connect)",
                 model.pid, address, model.name)
    else:
        dev, model, adv_name = await find_panel(timeout, address, name)
        log.info("panel %s (%s) model=%s",
                 adv_name, getattr(dev, "address", str(dev)), model.name)
    pj = PatchedPixelJoy(dev, model, auto_time_sync=False)
    await pj.__aenter__()
    try:
        await pj.refresh_write_size()
    except Exception:
        await pj.__aexit__(None, None, None)
        raise
    return pj


async def close_panel(pj) -> None:
    if pj is None:
        return
    try:
        await pj.__aexit__(None, None, None)
    except Exception:  # noqa: BLE001
        pass


async def send_text(text: str, address: str | None, name: str | None,
                    color: str, speed: int, timeout: float,
                    font_height: int = 10, model_pid: str | None = None,
                    speaker: str = "mote") -> None:
    last_error = None
    for attempt in range(2):
        try:
            pj = await open_panel(address, model_pid, name, timeout)
            try:
                effective_text, glyphs, style, requested_height, _ = (
                    prepare_text_payload(pj, text, color, speed, font_height,
                                         speaker=speaker)
                )
                log.info("sending %d chars, height=%d, speed=%d, color=%s, speaker=%s",
                         len(effective_text), requested_height, speed, color,
                         normalize_speaker(speaker) or "none")
                await pj.show_text(glyphs, style)
                await asyncio.sleep(0.8)
                log.info("text sent (%d chars, %d glyphs, write=%s)",
                         len(effective_text), len(glyphs), pj._max_write)
                return
            finally:
                await close_panel(pj)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            log.warning("attempt %d failed: %r", attempt + 1, exc)
            if attempt == 0:
                await asyncio.sleep(1.0)
    if last_error is not None:
        raise last_error


def process_alive(pid: int) -> bool:
    if pid <= 0:
        return True
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def read_live_state(path: str) -> dict | None:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def write_status(live_file: str, connected: bool, message: str = "") -> None:
    try:
        path = Path(live_file).with_name("pixeljoy_status.json")
        temp = path.with_name(path.name + ".tmp")
        temp.write_text(
            json.dumps(
                {
                    "connected": bool(connected),
                    "message": str(message or "")[:300],
                    "ts": int(time.time()),
                }
            ),
            encoding="utf-8",
        )
        temp.replace(path)
    except OSError:
        pass


async def run_live(live_file: str, parent_pid: int, timeout: float) -> int:
    from pixeljoy import protocol as P

    global _live_stop_requested
    _live_stop_requested = False
    previous_sigterm = signal.signal(signal.SIGTERM, _handle_live_stop)
    log.info("live stream starting: file=%s parent=%s", live_file, parent_pid)
    pj = None
    connected_key = None
    active_sig = None
    chunks: list[str] = []
    chunk_index = 0
    next_send = 0.0
    done = False
    cleared = False
    last_logged_state = None
    live_names: list[str] = []
    try:
        while not _live_stop_requested:
            if not process_alive(parent_pid):
                break
            state = read_live_state(live_file)
            if state is None:
                await asyncio.sleep(0.2)
                continue
            if not state.get("enabled", True):
                break
            text = " ".join(str(state.get("text", "")).split())
            if not text:
                await asyncio.sleep(0.2)
                continue
            address = str(state.get("address", "")).strip() or None
            model_pid = str(state.get("model", "")).strip() or None
            panel_name = str(state.get("name", "")).strip() or None
            color = str(state.get("color", "red"))
            speaker = normalize_speaker(str(state.get("speaker", "")))
            repeat = bool(state.get("repeat", False))
            try:
                font_height = int(state.get("font_height", 10))
                speed = int(state.get("speed", 25))
                trigger = int(state.get("trigger", 0) or 0)
            except (TypeError, ValueError):
                font_height, speed, trigger = 10, 25, 0
            conn_key = (address or "", model_pid or "")
            if pj is not None and connected_key != conn_key:
                await close_panel(pj)
                pj = None
                active_sig = None
                live_names = []
            if pj is None or not getattr(pj._client, "is_connected", False):
                if pj is not None:
                    await close_panel(pj)
                    pj = None
                try:
                    pj = await open_panel(address, model_pid, None, timeout)
                    connected_key = conn_key
                    log.info("live connected, write=%s", pj._max_write)
                    write_status(live_file, True, "connected")
                except Exception as exc:  # noqa: BLE001
                    log.warning("live direct connect failed: %r", exc)
                    pj = None
                    if address:
                        try:
                            pj = await open_panel(None, None, panel_name, timeout)
                            connected_key = ("", model_pid or "")
                            log.info("live connected via scan, write=%s", pj._max_write)
                            write_status(live_file, True, "connected")
                        except Exception as scan_exc:  # noqa: BLE001
                            log.warning("live scan fallback failed: %r", scan_exc)
                    if pj is None:
                        write_status(live_file, False, f"connect failed: {exc}")
                        await asyncio.sleep(1.5)
                        continue
            sig = (text, color, font_height, speed, speaker, repeat, trigger)
            if sig != active_sig:
                max_chars = 600 if (pj.properties and pj.properties.support_600_txt) else 100
                icon_reserve = 4 if speaker else 0
                chunks = split_text_chunks(text, max(1, max_chars - 1 - icon_reserve))
                chunk_index = 0
                done = False
                cleared = False
                active_sig = sig
                next_send = 0.0
                if sig != last_logged_state:
                    log.info(
                        "live text: %d chars in %d chunk(s), color=%s, font=%d, speed=%d, "
                        "speaker=%s, repeat=%s, trigger=%d",
                        len(text), len(chunks), color, font_height, speed,
                        speaker or "none", "yes" if repeat else "no", trigger)
                    last_logged_state = sig
            now = time.monotonic()
            if chunks and not done and now >= next_send:
                chunk = chunks[chunk_index]
                try:
                    effective_text, glyphs, style, requested_height, duration = (
                        prepare_text_payload(pj, chunk, color, speed, font_height,
                                             trim=False, speaker=speaker)
                    )
                    log.info(
                        "sending chunk %d/%d (%d chars), height=%d, speed=%d, color=%s, speaker=%s",
                        chunk_index + 1, len(chunks), len(effective_text),
                        requested_height, speed, color, speaker or "none")
                    live_name = P.file_name("text")
                    while live_name in live_names:
                        live_name = P.file_name("text")
                    await pj.show_text(glyphs, style, name=live_name)
                    live_names.append(live_name)
                    while len(live_names) > 2:
                        old_name = live_names.pop(0)
                        try:
                            await pj.request(P.delete_file(old_name), P.Cmd.DELETE_FILE,
                                             timeout=2.0)
                        except Exception as exc:  # noqa: BLE001
                            log.debug("delete %s failed: %r", old_name, exc)
                    await asyncio.sleep(0.3)
                    log.info("live chunk sent (%d chars, %d glyphs, next in %.1fs, file=%s)",
                             len(effective_text), len(glyphs), duration, live_name)
                    chunk_index += 1
                    if chunk_index >= len(chunks):
                        if repeat:
                            chunk_index = 0
                        else:
                            done = True
                    next_send = time.monotonic() + duration
                except Exception as exc:  # noqa: BLE001
                    log.warning("live send failed: %r; reconnecting", exc)
                    write_status(live_file, False, f"send failed: {exc}")
                    await close_panel(pj)
                    pj = None
                    await asyncio.sleep(1.5)
                    continue
            if chunks and done and not repeat and not cleared and now >= next_send:
                await stop_panel_playback(pj)
                cleared = True
                next_send = float("inf")
            await asyncio.sleep(0.15)
    finally:
        await close_panel(pj)
        write_status(live_file, False, "stopped")
        log.info("live stream stopped")
        try:
            signal.signal(signal.SIGTERM, previous_sigterm)
        except Exception:  # noqa: BLE001
            pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="PixelJoy LED panel bridge")
    parser.add_argument("text", nargs="?", default="")
    parser.add_argument("--address", default="")
    parser.add_argument("--name", default="")
    parser.add_argument("--model", default="",
                        help="PixelJoy model PID (e.g. P0AD) for direct connect")
    parser.add_argument("--color", default="red",
                        help="Color id (red/green/blue/cyan/yellow/orange/purple/white/mixed) or hex RRGGBB")
    parser.add_argument("--font-height", type=int, default=10,
                        help="Rasterised glyph height in pixels (10/12/16)")
    parser.add_argument("--speed", type=int, default=25,
                        help="Scroll speed step (12 slow, 25 normal, 50 fast)")
    parser.add_argument("--speaker", default="mote",
                        help="Speaker icon: mote or groq (empty for none)")
    parser.add_argument("--timeout", type=float, default=12.0)
    parser.add_argument("--scan", action="store_true")
    parser.add_argument("--live-file", default="")
    parser.add_argument("--parent-pid", type=int, default=0)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    if args.scan:
        try:
            return asyncio.run(scan_panels(args.timeout))
        except Exception as exc:  # noqa: BLE001
            print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    if args.live_file:
        try:
            return asyncio.run(run_live(args.live_file, args.parent_pid, args.timeout))
        except KeyboardInterrupt:
            return 0
        except Exception as exc:  # noqa: BLE001
            print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    text = " ".join(args.text.split())
    if not text:
        print("error: no text to send", file=sys.stderr)
        return 1
    if len(text) > 600:
        text = text[:600]
    try:
        asyncio.run(send_text(text,
                              args.address.strip() or None,
                              args.name.strip() or None,
                              args.color,
                              args.speed,
                              args.timeout,
                              args.font_height,
                              args.model.strip() or None,
                              args.speaker))
    except Exception as exc:  # noqa: BLE001
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
