"""Design and accessibility gate for UI changes: AI-slop patterns, generic copy, design tokens,
WCAG text contrast, removed focus indicators and undersized tap targets.
Uniqueness of a design stays a human judgement; this module catches what is measurable."""
import os
import re

from . import extract

GRADIENT = re.compile(r"(linear|radial|conic)-gradient\(|\bbg-gradient-to-|\b(from|via|to)-(purple|violet|indigo|fuchsia|pink)-\d")
GRADIENT_TEXT = re.compile(r"background-clip\s*:\s*text|\bbg-clip-text\b")
GLASS = re.compile(r"backdrop-filter\s*:\s*blur|\bbackdrop-blur(-\w+)?\b")
GLOW = re.compile(r"\bblur-(2xl|3xl)\b|blur\(\s*([6-9]\d|\d{3,})px\s*\)")
HEX = re.compile(r"(?<![\w&])#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\b|(?<![\w&])#[0-9a-fA-F]{3}\b(?![\w-])")
TOKEN_FILE = re.compile(r"(?i)(token|theme|variables|palette|colou?rs|design-system|tailwind\.config)")
COPY = re.compile(r"(?i)\b(unleash|elevate (your|the)|seamless(ly)?|supercharge|revolutioni[sz]e|empower(s|ing)?|game[- ]chang\w*|cutting[- ]edge|"
                  r"next[- ]level|effortless(ly)?|delve|harness the power|unlock (the|your)|in today's fast-paced|transform your)\b")
SLOP = ((GRADIENT, "gradient", "gradient"), (GRADIENT_TEXT, "gradient text", "gradient text"), (GLASS, "glassmorphism blur", "glass"))

BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL = re.compile(r"([\w-]+)\s*:\s*([^;]+)")
STYLE_ATTR = re.compile(r"""style\s*=\s*["']([^"']+)["']""")
STYLE_TAG = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
OUTLINE_NONE = re.compile(r"\boutline\s*:\s*(none|0)\b")
FOCUS_RING = re.compile(r":focus-visible[^{]*\{[^}]*(outline\s*:\s*(?!none|0)|box-shadow|border)", re.S)
TW_OUTLINE_NONE = re.compile(r"(?<![\w:-])outline-none(?![\w-])")
TARGET_SELECTOR = re.compile(r"(?i)(^|[\s,>+~])(button|a|input|select|summary)\b|\.btn|role=.?button|\[type=.?(checkbox|radio)")
SIZE_DECL = ("height", "min-height", "width", "min-width")
NAMED = {"black": (0, 0, 0), "white": (255, 255, 255), "gray": (128, 128, 128), "grey": (128, 128, 128), "silver": (192, 192, 192),
         "red": (255, 0, 0), "maroon": (128, 0, 0), "yellow": (255, 255, 0), "olive": (128, 128, 0), "lime": (0, 255, 0),
         "green": (0, 128, 0), "aqua": (0, 255, 255), "teal": (0, 128, 128), "blue": (0, 0, 255), "navy": (0, 0, 128),
         "fuchsia": (255, 0, 255), "purple": (128, 0, 128), "orange": (255, 165, 0)}


# ---------------------------------------------------------------- colour maths (WCAG 2.x)
def parse_color(value):
    """(r, g, b) for an opaque colour literal, else None (variables, transparency, keywords)."""
    v = value.strip().lower().split("!")[0].strip()
    m = re.fullmatch(r"#([0-9a-f]{3,8})", v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 8 and h[6:] != "ff":
            return None
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) if len(h) in (6, 8) else None
    m = re.fullmatch(r"rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)\s*(?:[,/]\s*([\d.]+%?)\s*)?\)", v)
    if m:
        alpha = m.group(4)
        if alpha and alpha not in ("1", "1.0", "100%"):
            return None
        return tuple(min(255, int(m.group(i))) for i in (1, 2, 3))
    return NAMED.get(v)


def _luminance(rgb):
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg, bg):
    a, b = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _large_text(decls):
    size = re.match(r"([\d.]+)(px|rem|em)", decls.get("font-size", ""))
    if not size:
        return False
    px = float(size.group(1)) * (16 if size.group(2) in ("rem", "em") else 1)
    bold = decls.get("font-weight", "") in ("bold", "bolder", "600", "700", "800", "900")
    return px >= 24 or (bold and px >= 18.66)


# ---------------------------------------------------------------- CSS blocks
def _css_sources(path, text):
    """[(css_text, line_offset)] of the CSS inside a UI file."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".css", ".scss", ".less"):
        return [(text, 0)]
    return [(m.group(1), text[:m.start(1)].count("\n")) for m in STYLE_TAG.finditer(text)]


def blocks(path, text):
    """[(selector, {prop: value}, first_line, last_line)] for innermost CSS rule blocks."""
    out = []
    for css, offset in _css_sources(path, text):
        css = CSS_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), css)
        for m in BLOCK.finditer(css):
            decls = {k.lower(): v.strip() for k, v in DECL.findall(m.group(2))}
            first = offset + css[:m.start(2)].count("\n") + 1
            out.append((m.group(1).strip().split("\n")[-1].strip(), decls, first, first + m.group(2).count("\n")))
    return out


def _contrast_rule(where, decls, rep, path):
    fg = parse_color(decls.get("color", ""))
    bg = parse_color(decls.get("background-color", decls.get("background", "")))
    if not (fg and bg):
        return
    need = 3.0 if _large_text(decls) else 4.5
    ratio = contrast(fg, bg)
    if ratio < need:
        rep.error(f"{where}: text contrast {ratio:.2f}:1 is below WCAG AA {need}:1 ({decls['color']} on "
                  f"{decls.get('background-color', decls.get('background'))})", "design", path)


def _focus_rule(where, selector, decls, text, rep, path):
    if ":focus" in selector and ":focus-visible" not in selector and OUTLINE_NONE.search(f"outline: {decls.get('outline', '')}") \
            and not FOCUS_RING.search(text) and "box-shadow" not in decls:
        rep.error(f"{where}: focus outline removed without a visible :focus-visible replacement", "design", path)


def _target_rule(where, selector, decls, rep):
    if not TARGET_SELECTOR.search(selector):
        return
    for prop in SIZE_DECL:
        m = re.match(r"([\d.]+)px", decls.get(prop, ""))
        if m and float(m.group(1)) < 24:
            rep.warn(f"{where}: {selector} {prop} {m.group(0)} is under the 24px minimum target size (WCAG 2.5.8)")
            return


def _block_rules(path, text, lines, rep):
    for selector, decls, a, b in blocks(path, text):
        if not any(a <= n <= b for n in lines):
            continue
        where = f"{path}:{a}"
        _contrast_rule(where, decls, rep, path)
        _focus_rule(where, selector, decls, text, rep, path)
        _target_rule(where, selector, decls, rep)


# ---------------------------------------------------------------- per added line
def _line_rules(path, n, line, rep, design_doc):
    where = f"{path}:{n}"
    for rx, what, keyword in SLOP:
        if rx.search(line):
            if keyword in design_doc:
                rep.warn(f"{where}: {what} - documented in DESIGN.md, Reviewer confirms it is intentional")
            else:
                rep.error(f"{where}: {what} is a default AI-design pattern; record a deliberate decision in docs/DESIGN.md or remove it", "design", path)
    if GLOW.search(line):
        rep.warn(f"{where}: large blur glow - check it is not decorative AI slop")
    copy = COPY.search(line) if extract.is_ui(path) else None
    if copy:
        rep.error(f"{where}: generic AI marketing copy '{copy.group(0)}' - write specific product language", "copy", path)
    for style in STYLE_ATTR.findall(line):
        _contrast_rule(where, {k.lower(): v.strip() for k, v in DECL.findall(style)}, rep, path)
    if TW_OUTLINE_NONE.search(line) and "focus-visible:" not in line and "focus:ring" not in line:
        rep.error(f"{where}: outline-none without a focus-visible: replacement", "design", path)
    return bool(HEX.search(line)) and not TOKEN_FILE.search(path)


def check(top, added, rep):
    design_path = os.path.join(top, "docs", "DESIGN.md")
    design_doc = open(design_path, encoding="utf-8").read().lower() if os.path.isfile(design_path) else ""
    ui_paths = [p for p in added if extract.is_ui(p) or extract.language(p) == "js"]
    if any(extract.is_ui(p) for p in ui_paths) and not design_doc:
        rep.error("branch changes UI files but docs/DESIGN.md does not exist (palette, type, layout decisions)", "design", "docs/DESIGN.md")
    for path in ui_paths:
        lines = added[path]
        hexes = sum(_line_rules(path, n, line, rep, design_doc) for n, line in sorted(lines.items()))
        if hexes:
            rep.warn(f"{path}: {hexes} hard-coded colour(s) outside a token/theme file - use the design tokens")
        if extract.is_ui(path):
            with open(os.path.join(top, path), encoding="utf-8", errors="replace") as fh:
                _block_rules(path, fh.read(), lines, rep)
