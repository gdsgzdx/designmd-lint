# designmd-lint

Zero-dependency CLI that checks frontend code against your project's `DESIGN.md` color palette and suggests the nearest valid token for coding agents.

## Why

Dropping a `DESIGN.md` (such as those from [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md)) into a repository tells a coding agent what your UI *should* look like, but agents still silently drift—emitting Tailwind default blues (`#3b82f6`), generic grays (`#f5f5f5`), or invented hex values that aren't in the spec.

Because `DESIGN.md` is plain text, there is no deterministic check in the loop. `designmd-lint` turns the color palette declared in `DESIGN.md` into a fast, zero-dependency linter so you—or your coding agent—can catch off-palette colors before committing.

## Quick Start

Requires Python 3.9+. No third-party packages needed.

```bash
git clone https://github.com/gdsgzdx/designmd-lint.git
cd designmd-lint
python designmd_lint.py examples/DESIGN.md examples/drifted.css
```

You can also point it at any directory or output machine-readable JSON for agent hooks and CI:

```bash
python designmd_lint.py ./DESIGN.md ./src --json
```

## Demo Placeholder

> **[Screenshot / GIF Placeholder]**
> Record a 10-second terminal GIF showing:
> 1. Running `python designmd_lint.py examples/DESIGN.md examples/drifted.css` and getting exit code `1` with off-palette hex highlights and nearest token hints (`#ffffff -> nearest: on-primary / canvas (#faf9f5, dE=2.9)`).
> 2. Replacing the flagged colors with the suggested `DESIGN.md` tokens.
> 3. Re-running the command and getting `OK` with exit code `0`.

## Supported `DESIGN.md` Formats

- **Structured YAML frontmatter** (`DESIGN.md Pro` / `alpha` style with a `colors:` map, as used in `awesome-design-md`).
- **Prose / Markdown tables** (fallback extraction of `#rgb` / `#rrggbb` hex tokens from plain Markdown `DESIGN.md` files).

## Options

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--json` | off | Print findings as JSON for scripts and coding agents |
| `--tolerance <float>` | `0.0` | Allow colors within CIELAB ΔE distance (e.g. `2.5` for tiny rounding drift) |
| `--ext <list>` | `.css,.scss,.html,.htm,.js,.jsx,.ts,.tsx,.vue,.svelte` | Comma-separated file extensions to scan |

Add `designmd-lint-ignore` on any line to skip an intentional exception (such as a third-party brand icon).

## Exit Codes

- `0` — No off-palette colors found.
- `1` — One or more off-palette colors found.
- `2` — Invalid arguments, missing file, or no colors found in `DESIGN.md`.

## Known Limitations

- **Colors only**: Does not validate typography, spacing, border radius, or shadows yet.
- **Literal colors only**: Detects `#hex`, `rgb(...)`, and `rgba(...)` literals; does not resolve CSS `var(--...)`, Tailwind utility classes (`bg-blue-500`), `hsl(...)`, `oklch(...)`, or named CSS colors (`white`, `tomato`).
- **Alpha channel ignored in comparison**: 8-digit `#rrggbbaa` and `rgba(..., a)` are compared by their base RGB value against the palette.
- **Minimal YAML parser**: Frontmatter parsing uses line-based indentation parsing (no PyYAML) to stay dependency-free; complex YAML features like anchors or multiline flow maps are not supported.
- **Regex-based source scan**: Does not run a full CSS/JS AST parser, so hex-like strings inside comments or string literals (e.g. documentation examples) may be flagged unless ignored with `designmd-lint-ignore`.
