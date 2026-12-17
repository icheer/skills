#!/usr/bin/env python
"""
Edge TTS Podcast — TTS Generation Script

Usage:
  python tts.py <workdir>              # Process all undone lines
  python tts.py <workdir> --line N     # Process a specific line (1-indexed)
  python tts.py <workdir> --delay 0.5  # Seconds to wait between lines
  python tts.py <workdir> --export-webui  # Write a separate WebUI script only
  python tts.py --check                # Check backend configuration

Two backends, selected automatically:

  1. DIRECT (default, zero-config)
     Talks to Microsoft Edge TTS directly, reproducing the auth flow of the
     MS Translator Android app. No environment variables, no proxy service.

  2. PROXY (opt-in fallback)
     If TTS_BASE_URL is set, requests go to an edgetts-cloudflare-workers
     deployment instead. Use this when direct access is blocked or rate
     limited. TTS_API_KEY is optional (only needed if the worker sets one).

Environment variables (priority: system env > ~/.env):
  TTS_BASE_URL  — optional; Edge TTS Cloudflare Worker base URL
  TTS_API_KEY   — optional; Bearer token, only if the worker requires one

Python: 3.7+  (stdlib only, no third-party dependencies)
"""

from __future__ import annotations

import os
import re
import sys
import csv
import time
import json
import math
import tempfile
import base64
import hashlib
import hmac
import uuid
import urllib.request
import urllib.error
from email.utils import formatdate
from functools import lru_cache
from urllib.parse import urlparse, quote
from xml.sax.saxutils import escape, quoteattr

# ---------------------------------------------------------------------------
# Safe print for mixed-encoding environments
# ---------------------------------------------------------------------------

def safe_print(text):
    """Print text, gracefully downgrading Unicode on encoding errors.

    Windows GBK consoles can't encode ✓/✗ and many Chinese chars. This
    wrapper catches UnicodeEncodeError and retries with ASCII-safe fallbacks.
    """
    try:
        print(text)
    except UnicodeEncodeError:
        # Replace common symbols, then force ASCII with backslashreplace
        fallback = text.replace("✓", "[OK]").replace("✗", "[X]")
        print(fallback.encode(sys.stdout.encoding or "utf-8", "replace").decode(sys.stdout.encoding or "utf-8", "ignore"))

# ---------------------------------------------------------------------------
# Env loading
# ---------------------------------------------------------------------------

def load_env():
    """Load optional TTS_BASE_URL / TTS_API_KEY.

    Priority: system env → ~/.env
    Both are optional: an empty base_url selects the direct backend.
    Returns (base_url, api_key), either of which may be "".
    """
    base_url = os.environ.get("TTS_BASE_URL", "").strip()
    api_key  = os.environ.get("TTS_API_KEY",  "").strip()

    if not base_url or not api_key:
        env_file = os.path.join(os.path.expanduser("~"), ".env")
        if os.path.isfile(env_file):
            with open(env_file, encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("#") or "=" not in line:
                        continue
                    k, _, v = line.partition("=")
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k == "TTS_BASE_URL" and not base_url:
                        base_url = v
                    elif k == "TTS_API_KEY" and not api_key:
                        api_key = v

    return base_url.rstrip("/"), api_key


# ---------------------------------------------------------------------------
# Workdir validation and normalization
# ---------------------------------------------------------------------------

def validate_workdir(workdir_arg):
    """Validate and normalize the working directory.

    1. Convert to absolute path (relative paths resolved against CWD)
    2. Check directory name follows YYYY-MM-DD_topic convention
    3. Create workdir and subdirectories (sources/, voices/) if missing
    4. Write a .workdir_anchor file containing the absolute path

    This prevents agent hallucination paths from scattering files across
    wrong locations during multi-turn conversations.

    Args:
        workdir_arg: path string from command line (relative or absolute)

    Returns:
        str: normalized absolute path

    Raises:
        SystemExit: if the resolved path is clearly invalid
    """
    # 1. Convert to absolute path
    workdir = os.path.abspath(workdir_arg)

    # 2. Check naming convention (YYYY-MM-DD_topic)
    dirname = os.path.basename(workdir)
    if not re.match(r'^\d{4}-\d{2}-\d{2}_', dirname):
        safe_print(f"[警告] 工作目录命名不符合技能约定（应为 YYYY-MM-DD_topic）: {dirname}")
        safe_print(f"       当前路径: {workdir}")
        safe_print("       这可能是 Agent 上下文污染导致的幻觉路径。")
        # Don't exit — just warn. The user may have a valid reason for a custom name.

    # 3. Create directory structure
    try:
        os.makedirs(workdir, exist_ok=True)
        os.makedirs(os.path.join(workdir, "sources"), exist_ok=True)
        os.makedirs(os.path.join(workdir, "voices"), exist_ok=True)
    except OSError as e:
        safe_print(f"[FATAL] 无法创建工作目录: {workdir}")
        safe_print(f"        错误: {e}")
        sys.exit(1)

    # 4. Write anchor file
    anchor_file = os.path.join(workdir, ".workdir_anchor")
    try:
        with open(anchor_file, "w", encoding="utf-8") as f:
            f.write(f"{workdir}\n")
    except Exception:
        pass  # Non-critical; continue even if anchor write fails

    safe_print(f"[INFO] 工作目录（已规范化）: {workdir}")
    return workdir


# ---------------------------------------------------------------------------
# CSV helpers
# ---------------------------------------------------------------------------

HEADER = ["done", "voice_id", "content", "speed", "pitch"]


@lru_cache(maxsize=1)
def voice_styles():
    path = os.path.join(os.path.dirname(os.path.realpath(__file__)),
                        "..", "references", "voice_styles.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_voice(row):
    """Resolve voice_id[__style[__degree]] without changing the CSV row."""
    parts = [s.strip() for s in row["voice_id"].split("__")]
    voice = parts[0]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", voice):
        raise ValueError(f"无效的音色 ID {voice!r}")
    if len(parts) == 1:
        # WebUI exports use named columns. A suffix overrides both fields.
        style = (row.get("style") or "").strip() or "general"
        raw_degree = (row.get("style_degree") or "").strip() or "1"
    else:
        if len(parts) > 3 or not all(parts):
            raise ValueError("voice_id 应为 音色ID、音色ID__风格 或 音色ID__风格__强度")
        style = parts[1]
        raw_degree = parts[2] if len(parts) == 3 else "1"

    style = style.lower()
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", style):
        raise ValueError(f"无效的表达风格 {style!r}，请使用英文风格名")
    try:
        degree = float(raw_degree)
    except ValueError:
        raise ValueError(f"style_degree 必须为数字，收到 {raw_degree!r}") from None
    if not math.isfinite(degree) or not 0.01 <= degree <= 2:
        raise ValueError(f"style_degree 必须在 0.01 到 2 之间，收到 {raw_degree!r}")
    if style == "general":
        return voice, style, 1.0

    supported = voice_styles().get(voice)
    if supported is None:
        raise ValueError(f"音色 {voice} 未收录，无法验证 {style}，请去掉风格或补充 voice_styles.json")
    if style not in supported:
        available = ", ".join(["general"] + supported)
        raise ValueError(f"音色 {voice} 不支持 {style}，可用风格为 {available}")
    return voice, style, degree


def read_csv(workdir):
    """Validate the entire script before synthesis, preserving input columns.

    Structure validation (fatal on violation):
      - Header must contain the 3 required columns: done / voice_id / content.
        speed and pitch are optional (rows may omit trailing columns).
      - Every data row must provide at least those 3 fields. A stray Tab in
        content shifts columns into an extra field; an embedded newline
        truncates the row — both would synthesize wrong audio, so we abort
        with the physical file line number instead of guessing.
    """
    csv_path = os.path.join(workdir, "lines.csv")
    if not os.path.isfile(csv_path):
        safe_print(f"[FATAL] 找不到 lines.csv: {csv_path}")
        sys.exit(1)

    REQUIRED = HEADER[:3]  # done / voice_id / content
    rows = []
    errors = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t")
        if not reader.fieldnames:
            safe_print(f"[FATAL] lines.csv 为空或缺少表头: {csv_path}")
            sys.exit(1)
        if len(set(reader.fieldnames)) != len(reader.fieldnames):
            sys.exit("[FATAL] lines.csv 表头存在重复列名，请修复后重试")
        missing_cols = [c for c in REQUIRED if c not in reader.fieldnames]
        if missing_cols:
            safe_print(f"[FATAL] lines.csv 表头缺少必需列 {missing_cols}，实际表头: {reader.fieldnames}")
            sys.exit(1)

        for row in reader:
            line_no = reader.line_num  # physical line number in the file
            # Extra fields land under the None key.
            if None in row:
                errors.append(f"第 {line_no} 行: 字段数超出表头（content 中可能混入了 Tab）")
                continue
            # Missing trailing columns become None values; speed/pitch may be
            # absent, but the 3 required columns must all exist.
            absent = [c for c in REQUIRED if row.get(c) is None]
            if absent:
                errors.append(f"第 {line_no} 行: 缺少必需字段 {absent}（可能被换行截断）")
                continue
            try:
                parse_voice(row)
            except ValueError as exc:
                errors.append(f"第 {line_no} 行: {exc}")
                continue
            if not row["content"].strip() or re.search(r"[\t\r\n]", row["content"]):
                errors.append(f"第 {line_no} 行: content 不能为空或含有 Tab、换行")
                continue
            for col in ("speed", "pitch"):
                val = (row.get(col) or "").strip()
                if val:
                    try:
                        if not math.isfinite(float(val)):
                            raise ValueError
                    except ValueError:
                        errors.append(
                            f"第 {line_no} 行: {col} 列为非数值文本 {val[:20]!r}"
                            f"（content 中可能混入了 Tab 导致列错位）")
                        break
            else:
                rows.append({k: v or "" for k, v in row.items()})

    if errors:
        safe_print(f"[FATAL] lines.csv 格式错误，共 {len(errors)} 行异常，已中止：")
        for msg in errors[:10]:
            safe_print(f"  - {msg}")
        if len(errors) > 10:
            safe_print(f"  - …另有 {len(errors) - 10} 行异常")
        safe_print("       请修复 lines.csv 后重新运行。")
        sys.exit(1)
    return rows


def write_csv(workdir, rows, filename="lines.csv"):
    """Preserve header order and all original fields, including WebUI metadata."""
    csv_path = os.path.join(workdir, filename)
    if not rows:
        return
    tmp_path = csv_path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    os.replace(tmp_path, csv_path)


def export_webui(workdir):
    """Expand suffixes only in the optional copy for the WebUI importer."""
    rows = read_csv(workdir)
    if not rows:
        sys.exit("lines.csv 没有台词")
    for row in rows:
        row["voice_id"], row["style"], row["style_degree"] = parse_voice(row)
    write_csv(workdir, rows, "lines.webui.csv")
    safe_print(f"[完成] 已导出 {os.path.join(workdir, 'lines.webui.csv')}")


def mark_done(workdir, row_index, rows):
    """Mark rows[row_index] as done=1 and persist immediately."""
    rows[row_index]["done"] = "1"
    write_csv(workdir, rows)


def check_meta_phase(workdir, phase_label):
    """Tick a phase checkbox in meta.md (e.g. 'Phase 4: TTS 生成').

    Best-effort: missing meta.md or unmatched label is silently ignored —
    progress tracking must never break audio generation. Only ticks an
    unticked box; already-checked phases are left untouched.
    """
    meta_path = os.path.join(workdir, "meta.md")
    if not os.path.isfile(meta_path):
        return
    try:
        with open(meta_path, encoding="utf-8") as f:
            content = f.read()
        # Match "- [ ] Phase 4: TTS 生成" allowing flexible spacing/label text
        pattern = re.compile(r"(- \[ \] )(Phase \d+[^\n]*)")
        def _tick(match):
            label = match.group(2)
            if label.startswith(phase_label):
                return f"- [x] {label}"
            return match.group(0)
        new_content = pattern.sub(_tick, content)
        if new_content != content:
            with open(meta_path, "w", encoding="utf-8", newline="") as f:
                f.write(new_content)
    except OSError:
        pass  # Non-critical


# ---------------------------------------------------------------------------
# Backend 1: direct Microsoft Edge TTS
#
# Port of the non-streaming path in edgetts-cloudflare-workers-webui/worker.js.
# Concurrency and streaming are deliberately omitted: podcast lines are short
# and processed one at a time, so a sequential chunk loop is enough.
# ---------------------------------------------------------------------------

# HMAC key of the MS Translator Android app, same one the worker uses.
_SIGN_KEY = base64.b64decode(
    "oik6PdDdMnOXemTbwvMn9de/h9lFnfBaCWbGMMZqqoSaQaqUOqjVGm5NqsmjcBI1x"
    "+sS9ugjB55HEJWRiFXYFw=="
)
_ENDPOINT_URL = "https://dev.microsofttranslator.com/apps/endpoint?api-version=1.0"
# 48kHz/96kbps: verified working against the direct endpoint (2026-08).
# Falls back naturally via HTTP error if the endpoint ever rejects it.
_OUTPUT_FORMAT = "audio-48khz-96kbitrate-mono-mp3"
_CHUNK_SIZE = 300
_TOKEN_REFRESH_MARGIN = 300  # refresh the token 5 min before it expires

# Process-wide token cache. A token lasts ~40 min, so one fetch covers a
# whole podcast run.
_token_cache = {"endpoint": None, "expired_at": 0.0}


def _ms_signature(url_str):
    """Build the X-MT-Signature header value.

    Mirrors worker.js sign(): only the string being signed is lowercased —
    the date and uuid echoed back in the header keep their original case.
    """
    url = url_str.split("://", 1)[1]
    # encodeURIComponent leaves -_.!~*'() untouched; urllib.quote does not.
    encoded_url = quote(url, safe="-_.!~*'()")
    uuid_str = uuid.uuid4().hex
    formatted_date = formatdate(usegmt=True)  # same shape as JS toUTCString()

    to_sign = f"MSTranslatorAndroidApp{encoded_url}{formatted_date}{uuid_str}".lower()
    digest = hmac.new(_SIGN_KEY, to_sign.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.b64encode(digest).decode("ascii")

    return f"MSTranslatorAndroidApp::{sig_b64}::{formatted_date}::{uuid_str}"


def _jwt_expiry(token):
    """Extract the exp claim from a JWT without verifying it."""
    payload_b64 = token.split(".")[1]
    payload_b64 += "=" * (-len(payload_b64) % 4)  # base64url has no padding
    return json.loads(base64.urlsafe_b64decode(payload_b64))["exp"]


def _ms_get_endpoint(force=False):
    """Fetch (and cache) the Microsoft TTS region + auth token."""
    now = time.time()
    if (not force and _token_cache["endpoint"]
            and now < _token_cache["expired_at"] - _TOKEN_REFRESH_MARGIN):
        return _token_cache["endpoint"]

    req = urllib.request.Request(
        _ENDPOINT_URL,
        data=b"",
        method="POST",
        headers={
            "Accept-Language": "zh-Hans",
            "X-ClientVersion": "4.0.530a 5fe1dc6c",
            "X-UserId": "0f04d16a175c411e",
            "X-HomeGeographicRegion": "zh-Hans-CN",
            "X-ClientTraceId": uuid.uuid4().hex,
            "X-MT-Signature": _ms_signature(_ENDPOINT_URL),
            "User-Agent": "okhttp/4.5.0",
            "Content-Type": "application/json; charset=utf-8",
            "Content-Length": "0",
            # No Accept-Encoding: urllib will not decompress gzip for us.
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        _token_cache["endpoint"] = data
        _token_cache["expired_at"] = _jwt_expiry(data["t"])
        return data
    except Exception:
        # Fall back to a stale token rather than failing outright.
        if _token_cache["endpoint"]:
            safe_print("  [提示] 换取新 token 失败，沿用缓存的旧 token")
            return _token_cache["endpoint"]
        raise


_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F680-\U0001F6FF"  # transport & map
    "\U0001F900-\U0001F9FF"  # supplemental symbols
    "\U0001FA70-\U0001FAFF"  # extended-A
    "\U0001F1E6-\U0001F1FF"  # regional indicators (flags)
    "☀-➿"          # misc symbols & dingbats
    "⬀-⯿"          # misc symbols & arrows
    "️"                 # variation selector-16
    "]+",
    flags=re.UNICODE,
)


def clean_text(text):
    """Port of worker.js cleanText() with all options enabled."""
    t = text
    t = re.sub(r"https?://\S+", "", t)              # urls
    t = re.sub(r"!\[.*?\]\(.*?\)", "", t)           # md images
    t = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", t)       # md links → text
    t = re.sub(r"(\*\*|__)(.*?)\1", r"\2", t)       # bold
    t = re.sub(r"(\*|_)(.*?)\1", r"\2", t)          # italic
    t = re.sub(r"`{1,3}(.*?)`{1,3}", r"\1", t)      # code
    t = re.sub(r"#{1,6}\s", "", t)                  # headings
    t = _EMOJI_RE.sub("", t)                        # emoji
    t = re.sub(r"\s\d{1,2}(?=[.。，,;；:：]|$)", "", t)  # citation numbers
    t = re.sub(r"\s+", " ", t)                      # collapse whitespace
    return t.strip()


# Only self-closing pauses may pass through as markup. Keep a decimal time
# together even when a chunk boundary would fall inside it.
_TIME = r"[0-9]{1,5}(?:\.[0-9]{1,3})?m?s"
_BREAK = rf"""<break(?:\s+time=(?:"{_TIME}"|'{_TIME}'))?\s*/>"""


def chunk_text(text, max_len=_CHUNK_SIZE):
    """Port of worker.js smartChunkText(): split on punctuation boundaries."""
    if not text:
        return []

    chunks = []
    current = ""
    # Capturing group keeps the separators, same as the JS split.
    for part in re.split(rf"({_BREAK}|[.?!,;:\n。？！，；：\r]+)", text, flags=re.I):
        if not part:
            continue
        if len(current) + len(part) <= max_len:
            current += part
        else:
            if current.strip():
                chunks.append(current.strip())
            current = part
    if current.strip():
        chunks.append(current.strip())

    # A run with no punctuation never splits above, so it can still exceed
    # max_len. worker.js leaves it oversized; hard split it here instead so
    # the SSML body stays bounded. No effect on normal punctuated text.
    out = []
    for c in chunks:
        if len(c) <= max_len:
            out.append(c)
        else:
            out.extend(c[i:i + max_len] for i in range(0, len(c), max_len))

    return [c for c in out if c]


def build_ssml(text, voice, rate, pitch, style="general", style_degree=1.0):
    """Escape spoken text separately from validated pauses and attributes."""
    parts = re.split(f"({_BREAK})", text, flags=re.I)
    escaped = "".join(part.lower() if i % 2 else escape(part)
                      for i, part in enumerate(parts))
    content = f'<prosody rate="{rate}%" pitch="{pitch}%">{escaped}</prosody>'
    if style != "general":
        content = (f'<mstts:express-as style={quoteattr(style)} '
                   f'styledegree={quoteattr(str(style_degree))}>'
                   f'{content}</mstts:express-as>')
    match = re.match(r"^[a-z]{2,3}-[A-Z]{2}(?=-)", voice)
    lang = match.group() if match else "zh-CN"
    return (
        '<speak xmlns="http://www.w3.org/2001/10/synthesis" '
        f'xmlns:mstts="http://www.w3.org/2001/mstts" version="1.0" xml:lang="{lang}">'
        f'<voice name={quoteattr(voice)}>{content}</voice></speak>'
    )


def _ms_synth_chunk(endpoint, text, voice, rate, pitch, style="general", style_degree=1.0):
    """Synthesize one chunk, returning raw MP3 bytes."""
    url = f"https://{endpoint['r']}.tts.speech.microsoft.com/cognitiveservices/v1"
    req = urllib.request.Request(
        url,
        data=build_ssml(text, voice, rate, pitch, style, style_degree).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": endpoint["t"],  # raw JWT, no "Bearer " prefix
            "Content-Type": "application/ssml+xml",
            "User-Agent": "okhttp/4.5.0",
            "X-Microsoft-OutputFormat": _OUTPUT_FORMAT,
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def direct_synthesize(content, voice_id, speed, pitch, style="general", style_degree=1.0):
    """Direct backend entry point. Returns MP3 bytes."""
    rate = f"{(speed - 1) * 100:.0f}"
    pit  = f"{(pitch - 1) * 100:.0f}"

    chunks = chunk_text(clean_text(content))
    if not chunks:
        return b""

    endpoint = _ms_get_endpoint()
    parts = []
    for chunk in chunks:
        args = (chunk, voice_id, rate, pit, style, style_degree)
        try:
            audio = _ms_synth_chunk(endpoint, *args)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                # Token went stale mid-run; refresh once and retry this chunk.
                endpoint = _ms_get_endpoint(force=True)
                audio = _ms_synth_chunk(endpoint, *args)
            else:
                raise
        if not audio:
            raise RuntimeError("TTS 分片返回空音频")
        parts.append(audio)
    # Microsoft returns bare MPEG frames, so plain concatenation is valid.
    return b"".join(parts)


# ---------------------------------------------------------------------------
# Backend 2: edgetts-cloudflare-workers proxy
# ---------------------------------------------------------------------------

def proxy_synthesize(base_url, api_key, content, voice_id, speed, pitch,
                     style="general", style_degree=1.0):
    """Proxy backend entry point. Returns MP3 bytes."""
    payload = {
        "voice": voice_id,
        "input": content,
        "speed": speed,
        "pitch": pitch,
        "style": style,
        "style_degree": style_degree,
        "stream": False,
        "cleaning_options": {
            "remove_markdown": True,
            "remove_emoji": True,
            "remove_urls": True,
            "remove_line_breaks": True,
            "remove_citation_numbers": True,
            "custom_keywords": "",
        },
    }
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"

    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "*/*",
        # A browser-ish UA keeps Cloudflare from challenging the request.
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/131.0.0.0 Safari/537.36"),
        "Origin": origin,
        "Referer": f"{origin}/",
    }
    if api_key:  # the worker only enforces auth when it has an API_KEY set
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        f"{base_url}/v1/audio/speech",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


# ---------------------------------------------------------------------------
# Backend dispatch
# ---------------------------------------------------------------------------

def _to_float(value, default):
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def call_tts(base_url, api_key, voice_id, content, speed, pitch, output_path,
             max_retries=3, *, style="general", style_degree=1.0):
    """Synthesize one line and save it to output_path.

    Routes to the proxy backend when base_url is set, otherwise direct.
    Returns True on success, False on failure.
    """
    speed_f = _to_float(speed, 1.0)
    pitch_f = _to_float(pitch, 1.0)
    direct  = not base_url
    expression = dict(style=style, style_degree=style_degree)

    for attempt in range(1, max_retries + 1):
        try:
            if direct:
                audio = direct_synthesize(content, voice_id, speed_f, pitch_f, **expression)
            else:
                audio = proxy_synthesize(base_url, api_key, content, voice_id,
                                         speed_f, pitch_f, **expression)
            if not audio:
                raise RuntimeError("TTS 返回空音频")

            directory = os.path.dirname(os.path.abspath(output_path))
            os.makedirs(directory, exist_ok=True)
            # Keep the old take intact until the replacement is fully written.
            tmp = tempfile.NamedTemporaryFile(dir=directory, delete=False)
            try:
                with tmp:
                    tmp.write(audio)
                os.replace(tmp.name, output_path)
            finally:
                if os.path.exists(tmp.name):
                    os.unlink(tmp.name)
            return True

        except urllib.error.HTTPError as e:
            body_text = e.read().decode("utf-8", errors="replace")
            safe_print(f"  [错误] HTTP {e.code}: {body_text[:200]}")
            if direct:
                if e.code == 401:
                    _token_cache["endpoint"] = None  # force a fresh token
                elif e.code == 429:
                    safe_print("  [提示] 被微软限流，建议加大 --delay 或改用 TTS_BASE_URL 代理。")
            elif e.code in (401, 403):
                safe_print("  [提示] 请检查 TTS_API_KEY 是否正确。")
                return False  # bad credentials will not fix themselves
        except urllib.error.URLError as e:
            safe_print(f"  [错误] 网络错误: {e.reason}")
        except Exception as e:
            safe_print(f"  [错误] 未知错误: {e}")

        if attempt < max_retries:
            wait = attempt * 10
            safe_print(f"  [重试] 第 {attempt} 次失败，{wait}s 后重试…")
            time.sleep(wait)

    return False


# ---------------------------------------------------------------------------
# Core processing
# ---------------------------------------------------------------------------

def process_lines(workdir, base_url, api_key, target_line=None, delay=None):
    """Process undone lines in lines.csv, one at a time.

    target_line: int (1-indexed) to process only that line, or None for all.
    delay:       seconds to sleep between lines; None picks a backend default.
    """
    rows = read_csv(workdir)
    voices_dir = os.path.join(workdir, "voices")
    os.makedirs(voices_dir, exist_ok=True)

    direct = not base_url
    if delay is None:
        # Space out direct calls a little — they all leave from one IP.
        delay = 0.3 if direct else 0.0

    safe_print(f"[INFO] 后端: {'直连微软 Edge TTS' if direct else base_url}")

    total = len(rows)
    done_count = sum(1 for r in rows if str(r.get("done", "")).strip() == "1")

    if target_line is not None:
        idx = target_line - 1
        if idx < 0 or idx >= total:
            safe_print(f"[FATAL] 行号 {target_line} 超出范围（共 {total} 行）")
            sys.exit(1)
        indices = [idx]
        # A failed or interrupted retake must be picked up by batch resume.
        if rows[idx]["done"].strip() == "1":
            rows[idx]["done"] = "0"
            write_csv(workdir, rows)
        safe_print(f"[INFO] 处理第 {target_line} 行（共 {total} 行）")
    else:
        indices = [i for i, r in enumerate(rows)
                   if str(r.get("done", "")).strip() != "1"]
        safe_print(f"[INFO] 共 {total} 行，已完成 {done_count} 行，待处理 {len(indices)} 行")

    if not indices:
        safe_print("[INFO] 没有需要处理的行，全部已完成。")
        return

    success = 0
    failed  = []

    for i, row_idx in enumerate(indices, 1):
        row      = rows[row_idx]
        line_num = row_idx + 1  # 1-indexed for filename
        voice_id, style, degree = parse_voice(row)
        content  = (row.get("content")  or "").strip()
        speed    = (row.get("speed")    or "").strip()
        pitch    = (row.get("pitch")    or "").strip()

        output_path = os.path.join(voices_dir, f"{line_num}.mp3")
        preview = content[:40] + ("…" if len(content) > 40 else "")
        expression = "general" if style == "general" else f"{style} × {degree}"
        safe_print(f"  [{i}/{len(indices)}] 行 {line_num} [{voice_id}] [{expression}]: {preview}")

        ok = call_tts(base_url, api_key, voice_id, content, speed, pitch, output_path,
                      style=style, style_degree=degree)
        if ok:
            mark_done(workdir, row_idx, rows)
            success += 1
            safe_print(f"    ✓ 已保存 voices/{line_num}.mp3")
        else:
            failed.append(line_num)
            safe_print(f"    ✗ 行 {line_num} 生成失败，音频未更新")

        if delay and i < len(indices):
            time.sleep(delay)

    safe_print(f"\n[完成] 成功 {success} 行，失败 {len(failed)} 行。")
    if failed:
        safe_print(f"[警告] 失败行号: {failed}")
        safe_print("       请重新运行此脚本补录失败行，完成前不要拼合。")
        sys.exit(1)
    # Tick the Phase 4 checkbox in meta.md (best-effort, never fatal)
    if all(row["done"].strip() == "1" for row in rows):
        check_meta_phase(workdir, "Phase 4")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run_check():
    """Report the active backend and check connectivity for direct mode."""
    base_url, api_key = load_env()

    if base_url:
        masked = (api_key[:4] + "****" + api_key[-4:]) if len(api_key) > 8 else "****"
        safe_print("[模式] 代理服务（TTS_BASE_URL 已配置）")
        safe_print(f"  TTS_BASE_URL = {base_url}")
        safe_print(f"  TTS_API_KEY  = {masked if api_key else '(未设置，worker 需未启用鉴权)'}")
        return

    safe_print("[模式] 直连微软 Edge TTS（零配置，无需 TTS_BASE_URL / TTS_API_KEY）")
    try:
        ep = _ms_get_endpoint()
        ttl = (_token_cache["expired_at"] - time.time()) / 60
        safe_print(f"  ✓ 连接正常  region={ep['r']}  token 有效期 {ttl:.1f} 分钟")
    except Exception as e:
        safe_print(f"  ✗ 连接失败: {e}")
        safe_print("  [提示] 若你的网络无法直连微软，可配置 TTS_BASE_URL 改用代理服务：")
        safe_print("         TTS_BASE_URL=https://your-worker.workers.dev")
        sys.exit(1)


def main():
    args = sys.argv[1:]

    if not args or args[0] == "--check":
        run_check()
        return

    workdir     = None
    target_line = None
    delay       = None
    export_only = False

    i = 0
    while i < len(args):
        if args[i] == "--export-webui":
            export_only = True
            i += 1
        elif args[i] == "--line" and i + 1 < len(args):
            try:
                target_line = int(args[i + 1])
            except ValueError:
                safe_print(f"[FATAL] --line 参数必须是整数，收到: {args[i+1]}")
                sys.exit(1)
            i += 2
        elif args[i] == "--delay" and i + 1 < len(args):
            try:
                delay = float(args[i + 1])
            except ValueError:
                safe_print(f"[FATAL] --delay 参数必须是数字，收到: {args[i+1]}")
                sys.exit(1)
            i += 2
        else:
            workdir = args[i]
            i += 1

    if not workdir:
        safe_print("用法: python tts.py <workdir> [--line N] [--delay SECONDS] 或 --export-webui")
        safe_print("      python tts.py --check")
        sys.exit(1)

    # Validate and normalize workdir (handles relative paths, creates subdirs)
    workdir = validate_workdir(workdir)
    if export_only:
        export_webui(workdir)
        return

    base_url, api_key = load_env()
    process_lines(workdir, base_url, api_key,
                  target_line=target_line, delay=delay)


if __name__ == "__main__":
    main()
