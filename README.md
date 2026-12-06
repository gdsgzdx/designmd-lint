# designmd-lint

Catch off-palette colors that AI coding agents (or humans) sneak into your frontend code, and get the closest valid replacement from your `DESIGN.md`.

![designmd-lint terminal demo](assets/demo.svg)

## What Problem Does This Solve?

A popular workflow (see [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md)) is dropping a `DESIGN.md` into your repo so AI coding agents—like Cursor, Claude Code, or Codex—match a brand's design system.

In practice, agents still drift when writing CSS or HTML:

| Your `DESIGN.md` rule | What the AI actually writes | What `designmd-lint` tells you |
| :--- | :--- | :--- |
| Warm ivory background `#faf9f5` | Pure white `#ffffff` | Line 3 is off-palette → use `canvas (#faf9f5)` |
| Warm gray border `#dedcd1` | Tailwind gray `#e5e7eb` | Line 9 is off-palette → use `surface-card (#f5f4ed)` |
| Terracotta CTA `#d97757` | Default Tailwind blue `#3b82f6` | Line 13 is off-palette → nearest palette token + exit code `1` |

`designmd-lint` reads the allowed colors from your `DESIGN.md`, scans your frontend files, flags every stray color with its exact file/line, and returns exit code `1` until everything matches.

## Quick Start

Requires Python 3.9+. Zero third-party dependencies.

```bash
git clone https://github.com/gdsgzdx/designmd-lint.git
cd designmd-lint
python designmd_lint.py examples/DESIGN.md examples/drifted.css
```

> `examples/drifted.css` intentionally contains 3 off-palette colors, so the command above exits with code `1` and lists all 3 violations with suggestions.
> Run `python designmd_lint.py examples/DESIGN.md examples/clean.css` to see a passing check (`OK`, exit code `0`).

Scan your own project directory (or emit JSON for scripts and agent hooks):

```bash
python designmd_lint.py ./DESIGN.md ./src
python designmd_lint.py ./DESIGN.md ./src --json
```

## Using It With a Coding Agent

Add one line to your `AGENTS.md`, `CLAUDE.md`, or `.cursorrules`:

```markdown
After editing UI files, run `python designmd_lint.py DESIGN.md src/` and fix any off-palette colors until it exits 0.
```

## Supported `DESIGN.md` Formats

- **Structured YAML frontmatter** (`DESIGN.md Pro` / `alpha` style with a `colors:` map, as used in `awesome-design-md`).
- **Prose / Markdown tables** (fallback extraction of `#rgb` / `#rrggbb` hex tokens from plain Markdown `DESIGN.md` files).

## Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--json` | off | Print findings as JSON for scripts and coding agents |
| `--color <mode>` | `auto` | ANSI 24-bit color swatches: `auto` (TTY only, respects `NO_COLOR`), `always`, or `never` |
| `--tolerance <float>` | `0.0` | Allow colors within CIELAB ΔE distance (e.g. `2.5` for tiny rounding drift) |
| `--ext <list>` | `.css,.scss,.html,.htm,.js,.jsx,.ts,.tsx,.vue,.svelte` | Comma-separated file extensions to scan |

Add `designmd-lint-ignore` on any line to skip an intentional exception (such as a third-party brand icon).

## Exit Codes

- `0` — All scanned colors match `DESIGN.md`.
- `1` — One or more off-palette colors found.
- `2` — Invalid arguments, missing file, or no colors found in `DESIGN.md`.

## Known Limitations

- **Colors only**: Does not validate typography, spacing, border radius, or shadows yet.
- **Literal colors only**: Detects `#hex`, `rgb(...)`, and `rgba(...)` literals; does not resolve CSS `var(--...)`, Tailwind utility classes (`bg-blue-500`), `hsl(...)`, `oklch(...)`, or named CSS colors (`white`, `tomato`).
- **Alpha channel ignored in comparison**: 8-digit `#rrggbbaa` and `rgba(..., a)` are compared by their base RGB value against the palette.
- **Minimal YAML parser**: Frontmatter parsing uses line-based indentation parsing (no PyYAML) to stay dependency-free; complex YAML features like anchors or multiline flow maps are not supported.
- **Regex-based source scan**: Does not run a full CSS/JS AST parser, so hex-like strings inside comments or string literals (e.g. documentation examples) may be flagged unless ignored with `designmd-lint-ignore`.
