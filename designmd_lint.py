#!/usr/bin/env python3
"""Zero-dependency linter checking frontend colors against DESIGN.md."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

DEFAULT_EXTS = {
    ".css", ".scss", ".html", ".htm", ".js",
    ".jsx", ".ts", ".tsx", ".vue", ".svelte",
}
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", ".next",
    ".nuxt", "coverage", "__pycache__", ".venv", "venv",
}

HEX_RE = re.compile(
    r"(?<![&A-Za-z0-9_-])#([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![0-9a-fA-F_-])"
)
RGB_RE = re.compile(
    r"\brgba?\(\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})\s*[,\s]\s*(\d{1,3})(?:\s*[,/]\s*[\d.%]+)?\s*\)",
    re.IGNORECASE,
)
URL_FRAG_RE = re.compile(r"""(?:url\(\s*|href\s*=\s*["']|to\s*=\s*["'])$""", re.IGNORECASE)
YAML_KV_RE = re.compile(r"^(\s*)([A-Za-z0-9_.-]+)\s*:\s*(.*)$")


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    col: int
    raw: str
    found: str
    nearest_token: str
    nearest_hex: str
    delta_e: float


def normalize_hex(raw_digits: str) -> str:
    d = raw_digits.lower()
    if len(d) in (3, 4):
        return f"#{d[0]*2}{d[1]*2}{d[2]*2}"
    return f"#{d[:6]}"


def hex_to_rgb(hx: str) -> tuple[int, int, int]:
    return int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)


def enable_windows_vt() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not k32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        return bool(k32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def should_use_color(mode: str) -> bool:
    if mode == "always":
        return True
    if mode == "never" or "NO_COLOR" in os.environ or not sys.stdout.isatty():
        return False
    return enable_windows_vt()


def color_swatch(hx: str, use_color: bool) -> str:
    if not use_color:
        return ""
    r, g, b = hex_to_rgb(hx)
    return f"\x1b[48;2;{r};{g};{b}m  \x1b[0m "


def rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    def to_lin(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (to_lin(c) for c in rgb)
    x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047
    y = (r * 0.2126729 + g * 0.7151522 + b * 0.0721750) / 1.00000
    z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 0.008856 else (7.787 * t) + (16 / 116)

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16), 500 * (fx - fy), 200 * (fy - fz)


def delta_e(hex_a: str, hex_b: str) -> float:
    la, aa, ba = rgb_to_lab(hex_to_rgb(hex_a))
    lb, ab, bb = rgb_to_lab(hex_to_rgb(hex_b))
    return math.sqrt((la - lb) ** 2 + (aa - ab) ** 2 + (ba - bb) ** 2)


def add_token(palette: dict[str, list[str]], hx: str, name: str) -> None:
    names = palette.setdefault(hx, [])
    if name and name not in names:
        names.append(name)


def parse_yaml_colors(frontmatter: str) -> dict[str, list[str]]:
    palette: dict[str, list[str]] = {}
    in_colors = False
    colors_indent = -1
    stack: list[tuple[int, str]] = []

    for line in frontmatter.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = YAML_KV_RE.match(line)
        if not m:
            continue
        indent = len(m.group(1))
        key, val = m.group(2), m.group(3).strip()

        if not in_colors:
            if indent == 0 and key == "colors":
                in_colors = True
                colors_indent = indent
                stack = []
            continue

        if indent <= colors_indent:
            break

        while stack and stack[-1][0] >= indent:
            stack.pop()

        hm = HEX_RE.search(val)
        if hm:
            full_key = ".".join([k for _, k in stack] + [key])
            add_token(palette, normalize_hex(hm.group(1)), full_key)
        elif not val or val.startswith("# "):
            stack.append((indent, key))
    return palette


def slugify(text: str) -> str:
    cleaned = re.sub(r"[`*_~]", "", text).strip().lower()
    cleaned = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return cleaned[:40]


def infer_prose_name(line: str, match_start: int, index: int) -> str:
    prefix = line[:match_start]
    if "|" in line:
        cells = [c.strip() for c in prefix.split("|") if c.strip()]
        if cells:
            cand = slugify(cells[0])
            if cand:
                return cand
    labeled = re.findall(r"(?:`([^`]+)`|\*\*([^*]+)\*\*|([A-Za-z0-9_.-]+)\s*:)", prefix)
    if labeled:
        raw = next((g for g in labeled[-1] if g), "")
        cand = slugify(raw)
        if cand:
            return cand
    return f"color-{index}"


def parse_design_md(text: str) -> tuple[dict[str, list[str]], str]:
    content = text.lstrip("\ufeff")
    lines = content.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                fm = "\n".join(lines[1:i])
                palette = parse_yaml_colors(fm)
                if palette:
                    return palette, "yaml"
                break

    palette: dict[str, list[str]] = {}
    idx = 0
    for line in lines:
        for m in HEX_RE.finditer(line):
            idx += 1
            hx = normalize_hex(m.group(1))
            add_token(palette, hx, infer_prose_name(line, m.start(), idx))
    return palette, "markdown"


def iter_source_files(targets: Iterable[Path], exts: set[str]) -> list[Path]:
    files: list[Path] = []
    for target in targets:
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for path in sorted(target.rglob("*")):
                if any(part in SKIP_DIRS for part in path.parts):
                    continue
                if path.is_file() and path.suffix.lower() in exts:
                    files.append(path)
    return sorted(dict.fromkeys(files))


def extract_colors_from_line(line: str) -> list[tuple[int, str, str]]:
    if "designmd-lint-ignore" in line:
        return []
    found: list[tuple[int, str, str]] = []
    for m in HEX_RE.finditer(line):
        if URL_FRAG_RE.search(line[:m.start()]):
            continue
        found.append((m.start() + 1, m.group(0), normalize_hex(m.group(1))))
    for m in RGB_RE.finditer(line):
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if max(r, g, b) <= 255:
            found.append((m.start() + 1, m.group(0), f"#{r:02x}{g:02x}{b:02x}"))
    found.sort(key=lambda item: item[0])
    return found


def find_nearest(hx: str, palette: dict[str, list[str]]) -> tuple[str, str, float]:
    best_hex = ""
    best_dist = float("inf")
    for p_hex in palette:
        dist = delta_e(hx, p_hex)
        if dist < best_dist:
            best_dist = dist
            best_hex = p_hex
    token_label = " / ".join(palette[best_hex])
    return token_label, best_hex, round(best_dist, 1)


def lint_files(
    files: list[Path],
    palette: dict[str, list[str]],
    tolerance: float,
    root: Path,
) -> list[Finding]:
    findings: list[Finding] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        try:
            rel = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = path.as_posix()

        for lineno, line in enumerate(text.splitlines(), start=1):
            for col, raw, hx in extract_colors_from_line(line):
                if hx in palette:
                    continue
                token, nearest_hex, dist = find_nearest(hx, palette)
                if dist <= tolerance:
                    continue
                findings.append(
                    Finding(
                        file=rel,
                        line=lineno,
                        col=col,
                        raw=raw,
                        found=hx,
                        nearest_token=token,
                        nearest_hex=nearest_hex,
                        delta_e=dist,
                    )
                )
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="designmd-lint",
        description="Check frontend files for colors outside DESIGN.md and suggest nearest tokens.",
    )
    parser.add_argument("design_md", type=Path, help="Path to DESIGN.md")
    parser.add_argument("targets", nargs="+", type=Path, help="Files or directories to scan")
    parser.add_argument("--json", action="store_true", help="Output findings as JSON")
    parser.add_argument("--color", choices=("auto", "always", "never"), default="auto", help="ANSI color swatches (default: auto)")
    parser.add_argument("--tolerance", type=float, default=0.0, help="Allowed CIELAB dE distance (default: 0)")
    parser.add_argument("--ext", default=",".join(sorted(DEFAULT_EXTS)), help="Comma-separated file extensions")
    args = parser.parse_args(argv)

    if not args.design_md.is_file():
        print(f"error: DESIGN.md not found: {args.design_md}", file=sys.stderr)
        return 2

    palette, mode = parse_design_md(args.design_md.read_text(encoding="utf-8", errors="ignore"))
    if not palette:
        print(f"error: no hex colors found in {args.design_md}", file=sys.stderr)
        return 2

    exts = {e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}" for e in args.ext.split(",") if e.strip()}
    missing = [str(t) for t in args.targets if not t.exists()]
    if missing:
        print(f"error: target path not found: {', '.join(missing)}", file=sys.stderr)
        return 2

    files = iter_source_files(args.targets, exts)
    findings = lint_files(files, palette, args.tolerance, Path.cwd())

    if args.json:
        print(json.dumps({
            "design_md": args.design_md.as_posix(),
            "parse_mode": mode,
            "palette_colors": len(palette),
            "files_scanned": len(files),
            "violations": [asdict(f) for f in findings],
        }, indent=2))
    else:
        use_color = should_use_color(args.color)
        tag_fail = "\x1b[31moff-palette\x1b[0m" if use_color else "off-palette"
        tag_ok = "\x1b[32mOK:\x1b[0m" if use_color else "OK:"
        for f in findings:
            sw_found = color_swatch(f.found, use_color)
            sw_near = color_swatch(f.nearest_hex, use_color)
            print(
                f"{f.file}:{f.line}:{f.col}  {tag_fail} {sw_found}{f.raw}  -> nearest: {sw_near}{f.nearest_token} ({f.nearest_hex}, dE={f.delta_e})"
            )
        if findings:
            print(f"\nFound {len(findings)} off-palette color(s) across {len(files)} file(s) ({len(palette)} colors from {mode} DESIGN.md).")
        else:
            print(f"{tag_ok} 0 off-palette colors across {len(files)} file(s) ({len(palette)} colors from {mode} DESIGN.md).")

    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
