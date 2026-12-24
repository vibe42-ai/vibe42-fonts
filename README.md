# Vibe42 Sans & Vibe42 Mono

![Vibe42 Sans and Vibe42 Mono](documentation/specimen.png)

Latin fonts matched to CJK typesetting, adapted for mixing with major Chinese, Japanese and Korean fonts such as PingFang, Microsoft YaHei, Hiragino Sans, Apple SD Gothic Neo and Noto Sans CJK. Vibe42 Sans is for interfaces and reading, Vibe42 Mono is for code and terminals.

[Website](https://fonts.vibe42.ai/en/) · [Download](https://github.com/vibe42-ai/vibe42-fonts/releases/latest) · [简体中文](README.zh-Hans.md)

| Family | Styles | Axes |
|---|---|---|
| Vibe42 Sans | Upright, Italic | `wght` 300–700, `wdth` 75–100 |
| Vibe42 Sans Rounded | Upright, Italic | `wght` 300–700, `wdth` 75–100 |
| Vibe42 Mono | Upright, Italic | `wght` 300–700 |
| Vibe42 Mono Nerd Font | Upright, Italic | `wght` 300–700, with Nerd Fonts icons |

- All of them can be set at the same font size as the CJK text around them.
- Both axes are continuous. Static fonts are included for apps without variable font support.
- Sans Rounded has the same advance widths, kerning and line height as Sans, so the two can be swapped without reflowing text.
- Italics keep the advance widths and kerning of the upright.
- Sans has tabular figures (`tnum`). Mono has box-drawing lines and block elements.
- English and Western European languages are supported.

## Files

| Folder | Contents |
|---|---|
| `fonts/variable` | Variable TTF |
| `fonts/webfonts` | Variable WOFF2 and `vibe42.css` |
| `fonts/otf`, `fonts/ttf` | 84 static fonts in each format |
| `sources` | Python sources |

Vibe42 Mono Nerd Font is only in the [release downloads](https://github.com/vibe42-ai/vibe42-fonts/releases/latest).

## Use on the web

```css
@import url("vibe42.css");

:lang(ja) {
  font-family: "Vibe42 Sans", "Hiragino Sans", "Yu Gothic UI", "Noto Sans JP", sans-serif;
}
```

Put the CJK font after Vibe42 Sans and always set the line height. Recommended Latin weights and line heights for common CJK fonts are on the [website](https://fonts.vibe42.ai/en/).

## Build

The outlines are drawn by the Python code in `sources`; there are no separate font source files. Python 3.12 or later is required.

```bash
python -m venv .venv && .venv/bin/pip install -r sources/requirements.txt
.venv/bin/python sources/build.py fonts/webfonts                             # variable WOFF2
VIBE42_FONT_DIR=fonts/webfonts .venv/bin/python sources/check.py             # outline checks
.venv/bin/python sources/release.py build                                    # all release packages
```

## License

[SIL Open Font License 1.1](OFL.txt). You may use the fonts commercially, modify them and redistribute them. The fonts may not be sold on their own.

"Vibe42", "Vibe42 Sans" and "Vibe42 Mono" are Reserved Font Names:

- You may keep the name if you only subset the fonts or convert them to another format, and the remaining glyphs are unchanged.
- Every other modified version must use a different name.

The full wording is in [`RESERVED-FONT-NAMES.txt`](RESERVED-FONT-NAMES.txt).

The icons in Vibe42 Mono Nerd Font come from [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts). Their sources and licenses are listed in [`sources/icon-licenses.txt`](sources/icon-licenses.txt).
