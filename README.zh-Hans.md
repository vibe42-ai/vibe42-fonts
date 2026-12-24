# Vibe42 Sans 和 Vibe42 Mono

![Vibe42 Sans 和 Vibe42 Mono](documentation/specimen.png)

一套匹配 CJK 排版的英文字体，为主流中日韩字体的混排适配，包括苹方、微软雅黑、思源黑体、ヒラギノ角ゴ、Apple SD Gothic Neo 等。Vibe42 Sans 用于界面和正文，Vibe42 Mono 用于代码和终端。

[网站](https://fonts.vibe42.ai/zh/) · [下载](https://github.com/vibe42-ai/vibe42-fonts/releases/latest) · [English](README.md)

| 字体 | 样式 | 可变轴 |
|---|---|---|
| Vibe42 Sans | 正体、斜体 | 字重 300–700，宽度 75–100 |
| Vibe42 Sans Rounded | 正体、斜体 | 字重 300–700，宽度 75–100 |
| Vibe42 Mono | 正体、斜体 | 字重 300–700 |
| Vibe42 Mono Nerd Font | 正体、斜体 | 字重 300–700，带 Nerd Fonts 图标 |

- 和中日韩文字用同一个字号。
- 字重和宽度连续可调，另附静态字体，给不支持可变字体的软件用。
- 圆体 Sans Rounded 的字宽、字距和行高与 Sans 相同，两款互换不会重新换行。
- 斜体的字宽和字距与正体相同。
- Sans 有等宽数字（`tnum`），Mono 有制表线和色块。
- 支持英语和西欧语言。

## 文件

| 目录 | 内容 |
|---|---|
| `fonts/variable` | 可变字体 TTF |
| `fonts/webfonts` | 可变字体 WOFF2 和 `vibe42.css` |
| `fonts/otf`、`fonts/ttf` | 两种格式各 84 款静态字体 |
| `sources` | Python 源码 |

Vibe42 Mono Nerd Font 只在 [Release 下载](https://github.com/vibe42-ai/vibe42-fonts/releases/latest)里提供。

## 网页里使用

```css
@import url("vibe42.css");

:lang(zh-Hans) {
  font-family: "Vibe42 Sans", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", sans-serif;
}
```

中文字体写在 Vibe42 Sans 后面，行高一定要写明。常见中日韩字体对应的英文字重和行高见[网站](https://fonts.vibe42.ai/zh/)。

## 构建

字形由 `sources` 里的 Python 代码画出，没有单独的字体源文件。需要 Python 3.12 或更高版本。

```bash
python -m venv .venv && .venv/bin/pip install -r sources/requirements.txt
.venv/bin/python sources/build.py fonts/webfonts                             # 可变字体 WOFF2
VIBE42_FONT_DIR=fonts/webfonts .venv/bin/python sources/check.py             # 轮廓检查
.venv/bin/python sources/release.py build                                    # 全部下载包
```

## 授权

[SIL Open Font License 1.1](OFL.txt)。可以商用、修改和再分发，不能单独出售字体文件。

“Vibe42”“Vibe42 Sans”“Vibe42 Mono”是保留字体名：

- 只裁剪字符或转换格式、不改动其余字形的版本，可以继续使用原名。
- 其他任何修改过的版本都必须换名字。

完整条款见 [`RESERVED-FONT-NAMES.txt`](RESERVED-FONT-NAMES.txt)（英文）。

Vibe42 Mono Nerd Font 的图标来自 [Nerd Fonts](https://github.com/ryanoasis/nerd-fonts)，来源和授权见 [`sources/icon-licenses.txt`](sources/icon-licenses.txt)。
