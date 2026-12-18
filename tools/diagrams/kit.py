"""Blog diagram kit: inline SVG figures that follow the blog's light/dark mode and EN/KO switch.

Colors come from _data/design-tokens.yml (the blog's single source of truth) and are emitted as
CSS custom properties: var(--bd-<token>, <value from the yml>). On a page that loads
/assets/css/design-tokens.css the --bd-* tokens win; on its own the fallbacks give the same colors.
Dark mode applies on html[data-bs-theme="dark"] (Chirpy and the reports), or under
prefers-color-scheme: dark when data-bs-theme is not set. That is the same rule as the token CSS.

AWS group colors (VPC, subnet, EC2 instance) are the AWS Architecture Icons group styles, slightly
brightened in dark mode so the strokes stay readable. Icon artwork is embedded unchanged.

One page gets one kit block: css() in a <style> and sprite() once in <body>. The sprite holds every
icon (<symbol>) and arrowhead (<marker>) the figures use, so figures carry only geometry and text.
Classes are prefixed with k- so report styles such as .ok or .box cannot leak into a figure.

Text is bilingual by default: t() emits an l-en / l-ko pair that html[data-lang] switches with CSS.
set_lang("en" | "ko") emits one language only, for a figure that sits inside an l-en or l-ko block.
"""
import base64
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ICONS = HERE / "icons"
TOKENS = HERE.parents[1] / "_data" / "design-tokens.yml"


def _scalar(v):
    v = v.strip()
    if v[:1] in ("'", '"'):
        return v[1:v.index(v[0], 1)]
    return v.split(" #", 1)[0].strip()


def load_tokens(path=TOKENS):
    """Reads the two-level mapping in design-tokens.yml (no PyYAML needed)."""
    out, sec = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)([\w-]+):\s*(.*)$", line)
        if not m:
            continue
        ind, key, val = m.groups()
        if not ind:
            sec = out.setdefault(key, {}) if not val else None
            if val:
                out[key] = _scalar(val)
        elif sec is not None:
            sec[key] = _scalar(val)
    return out


TOK = load_tokens()
FONT = TOK["font"]["sans"]

# kit variable -> blog token
ROLE = {
    "ink": "ink", "muted": "muted", "border": "border", "item": "border-strong", "line": "muted",
    "accent": "accent", "acc-text": "accent-text", "card": "surface", "card2": "surface-subtle",
    "ok": "good", "ok-bg": "good-bg", "deny": "bad", "deny-bg": "bad-bg", "on-badge": "on-accent",
}
# AWS Architecture Icons group styles (not blog tokens)
AWS = {
    "light": {"vpc": "#8C4FFF", "subnet": "#00A4A6", "subnet-bg": "#E6F6F7", "pub": "#7AA116",
              "pub-bg": "#F2F6E8", "ec2": "#ED7100", "branch-bg": "#F5F0FF"},
    "dark": {"vpc": "#A47CFF", "subnet": "#2BB8BA", "subnet-bg": "rgba(0,164,166,.10)", "pub": "#9BC23A",
             "pub-bg": "rgba(122,161,22,.12)", "ec2": "#F58A2A", "branch-bg": "rgba(140,79,255,.16)"},
}

# Chart series 1 and 2 (blue, orange), checked with the dataviz palette validator against the light and
# dark surfaces. Light orange is under 3:1, so every chart that uses it carries direct labels and a table.
SERIES = {"light": {"s1": "#0972D3", "s2": "#f47230"}, "dark": {"s1": "#539FE5", "s2": "#e76624"}}

CUR = {"lang": None, "used": {}}


def reset():
    """Start a new page: forget the icons collected for the previous sprite."""
    CUR["used"] = {}


def set_lang(lang):
    """None = bilingual (l-en/l-ko pairs), "en" or "ko" = that language only."""
    CUR["lang"] = lang


def _esc(s):
    return html.escape(s, quote=True)


def _cls(names):
    return " ".join("k-" + c for c in names.split())


def _pick(en, ko):
    return en if CUR["lang"] != "ko" or ko is None else ko


# ------------------------------------------------------------------ icons
def _minify(svg_text):
    s = re.sub(r"<\?xml[^>]*\?>", "", svg_text)
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<metadata.*?</metadata>", "", s, flags=re.S)
    s = re.sub(r"<sodipodi:namedview.*?(/>|</sodipodi:namedview>)", "", s, flags=re.S)
    s = re.sub(r"<title>.*?</title>", "", s, flags=re.S)
    return re.sub(r">\s+<", "><", s).strip()


def _uri(name):
    raw = _minify((ICONS / name).read_text(encoding="utf-8"))
    return "data:image/svg+xml;base64," + base64.b64encode(raw.encode()).decode()


def _key(name):
    return "bdk-i-" + re.sub(r"[^a-z0-9]+", "-", name.lower().rsplit(".", 1)[0]).strip("-")


def icon(name, x, y, size):
    """Places an icon from icons/ (drawn once per page in the sprite)."""
    CUR["used"][_key(name)] = name
    return f'<use href="#{_key(name)}" x="{x}" y="{y}" width="{size}" height="{size}"/>'


# ------------------------------------------------------------------ primitives
def t(x, y, en, ko=None, size=13, weight=400, cls="ink", anchor="start"):
    """Text. Bilingual mode: one <text> when EN == KO, else an l-en / l-ko pair at the same spot."""
    a = f'x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}"'
    c = _cls(cls)
    if CUR["lang"] or ko is None or ko == en:
        return f'<text {a} class="{c}">{_esc(_pick(en, ko))}</text>'
    return f'<text {a} class="{c} l-en">{_esc(en)}</text><text {a} class="{c} l-ko" lang="ko">{_esc(ko)}</text>'


def lines(x, y, rows, step=17, anchor="start"):
    """rows: (en, ko, size, weight, cls) per line."""
    return "".join(t(x, y + i * step, en, ko, size, w, cls, anchor) for i, (en, ko, size, w, cls) in enumerate(rows))


def rect(x, y, w, h, cls, rx=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{_cls(cls)}"/>'


def line(x1, y1, x2, y2, cls="rule"):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{_cls(cls)}"/>'


GROUPS = {"vpc": ("g-vpc", "Virtual-private-cloud-VPC_32.svg", "vpc"),
          "subnet": ("g-sub", "Private-subnet_32.svg", "subnet"),
          "public": ("g-pub", "Public-subnet_32.svg", "pub"),
          "ec2": ("g-ec2", "EC2-instance-contents_32.svg", "ink")}


def group(kind, x, y, w, h, title, sub=None, size=28, tsize=13, ssize=11):
    """AWS group box: group icon flush in the top-left corner, title (and sub-title) next to it."""
    cls, ic, tcls = GROUPS[kind]
    s = rect(x, y, w, h, cls) + icon(ic, x, y, size)
    s += t(x + size + 8, y + 18, *title, tsize, 700, tcls)
    if sub:
        s += t(x + size + 8, y + 35, *sub, ssize, 400, "muted")
    return s


PATHS = {"ok": "p-ok", "deny": "p-deny", "route": "p-route", "plain": "p-plain"}


def path(d, kind, end="arrow"):
    """kind: ok (solid), deny (dashed), route (accent), plain (neutral). end: arrow, stop or none."""
    mk = {"arrow": f"bdk-m-{kind}", "stop": "bdk-m-stop", "none": None}[end]
    m = f' marker-end="url(#{mk})"' if mk else ""
    return f'<path d="{d}" class="{_cls(PATHS[kind])}"{m}/>'


def attach(x_eni, y, x_node):
    """Solid 'attached' connector: dot on the ENI edge, square port on the node edge."""
    return (line(x_eni, y, x_node, y, "att") + f'<circle cx="{x_eni}" cy="{y}" r="4" class="k-fill-line"/>'
            f'<rect x="{x_node - 6}" y="{y - 10}" width="12" height="20" rx="2" class="k-fill-line"/>')


def num(x, y, n, kind, r=10):
    """Numbered badge. Use tag() for labels longer than one character."""
    return (f'<circle cx="{x}" cy="{y}" r="{r}" class="k-fill-{kind}"/>'
            f'<text x="{x}" y="{y + 4.5}" font-size="{r + 3}" font-weight="700" text-anchor="middle" class="k-onb">{n}</text>')


def tag(x, y, label, kind, h=22, size=13):
    """Pill badge centred on (x, y) for labels such as 4a."""
    w = 12 + len(label) * size * 0.62
    return (f'<rect x="{x - w / 2:.1f}" y="{y - h / 2}" width="{w:.1f}" height="{h}" rx="{h / 2}" class="k-fill-{kind}"/>'
            f'<text x="{x}" y="{y + size * 0.36:.1f}" font-size="{size}" font-weight="700" text-anchor="middle" class="k-onb">{label}</text>')


def mark(x, y, ok, r=11):
    """Outcome badge: check (allowed) or cross (blocked), drawn as paths so no font is needed."""
    if ok:
        g = f'M{x - 5},{y} L{x - 1.5},{y + 4} L{x + 5.5},{y - 4}'
    else:
        g = f'M{x - 4.5},{y - 4.5} L{x + 4.5},{y + 4.5} M{x + 4.5},{y - 4.5} L{x - 4.5},{y + 4.5}'
    return f'<circle cx="{x}" cy="{y}" r="{r}" class="k-fill-{"ok" if ok else "deny"}"/><path d="{g}" class="k-glyph"/>'


def legend_icon(x, y, ic, en, ko, size=20, fs=12):
    return icon(ic, x, y - size + 5, size) + t(x + size + 6, y, en, ko, fs, 400, "muted")


def legend_line(x, y, kind, en, ko, fs=12):
    """Legend sample for a line style. kind: ok, deny, route, plain or attach. ok/deny carry their badge."""
    if kind == "attach":
        g = line(x, y - 4, x + 26, y - 4, "att") + f'<rect x="{x + 22}" y="{y - 11}" width="8" height="14" rx="1.5" class="k-fill-line"/>'
        return g + t(x + 38, y, en, ko, fs, 400, "muted")
    g = f'<line x1="{x}" y1="{y - 4}" x2="{x + 30}" y2="{y - 4}" class="{_cls(PATHS[kind])}"/>'
    if kind in ("ok", "deny"):
        return g + mark(x + 44, y - 4, kind == "ok", 8) + t(x + 58, y, en, ko, fs, 400, "muted")
    return g + t(x + 38, y, en, ko, fs, 400, "muted")


# ------------------------------------------------------------------ figure, sprite and css
def svg(w, h, body, label_en, label_ko, cls=""):
    """One figure. role=img with an accessible name in the current language; in bilingual mode the
    page's language script swaps aria-label and <title> from data-label-en / data-label-ko."""
    c = f"bdk {cls}".strip()
    if CUR["lang"]:
        lab = label_ko if CUR["lang"] == "ko" else label_en
        data = ""
    else:
        lab = label_en
        data = f' data-label-en="{_esc(label_en)}" data-label-ko="{_esc(label_ko)}"'
    return (f'<svg class="{c}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-label="{_esc(lab)}"{data}><title>{_esc(lab)}</title>{body}</svg>')


def sprite():
    """Icons and arrowheads used since reset(), once per page. Not display:none, so <use> and markers work."""
    m = ""
    for k, c in (("ok", "ok"), ("deny", "deny"), ("route", "accent"), ("plain", "line")):
        m += (f'<marker id="bdk-m-{k}" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" refX="11" refY="6" '
              f'orient="auto"><path d="M1,1 L11,6 L1,11 z" style="fill:var(--k-{c})"/></marker>')
    m += ('<marker id="bdk-m-stop" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="22" refX="6" refY="11" '
          'orient="auto"><path d="M6,1 L6,21" style="stroke:var(--k-deny);stroke-width:3.5"/></marker>')
    sym = "".join(f'<symbol id="{k}" viewBox="0 0 48 48"><image href="{_uri(n)}" width="48" height="48"/></symbol>'
                  for k, n in sorted(CUR["used"].items()))
    return ('<svg class="bdk bdk-sprite" aria-hidden="true" focusable="false" width="0" height="0" '
            f'style="position:absolute;width:0;height:0;overflow:hidden"><defs>{m}{sym}</defs></svg>')


def _vars(mode):
    v = [f"--k-{k}:var(--bd-{tok},{TOK[mode][tok]})" for k, tok in ROLE.items()]
    v += [f"--k-{k}:{c}" for k, c in {**AWS[mode], **SERIES[mode]}.items()]
    return ";".join(v)


# A .bdk-resp box shows its wide SVG only when the box is at least this wide, else the narrow one.
# Wide figures are 800-820 units wide with 12-unit text, so at 760 px their smallest text renders at
# about 11 px (820 -> 11.1 px, 800 -> 11.4 px). Below that the narrow layout keeps text at 11 px or more.
WIDE_MIN = 760


def css():
    """Kit stylesheet (class-scoped). Responsive pairs: put a wide and a narrow <svg> in a .bdk-resp box."""
    r = f"""
.bdk{{{_vars("light")}}}
html[data-bs-theme="dark"] .bdk{{{_vars("dark")}}}
@media (prefers-color-scheme: dark){{html:not([data-bs-theme]) .bdk{{{_vars("dark")}}}}}
svg.bdk{{display:block;width:100%;height:auto}}
.bdk text{{font-family:var(--bd-font-sans,{FONT})}}
.bdk .k-ink{{fill:var(--k-ink)}} .bdk .k-muted{{fill:var(--k-muted)}} .bdk .k-ok{{fill:var(--k-ok)}}
.bdk .k-deny{{fill:var(--k-deny)}} .bdk .k-acc{{fill:var(--k-acc-text)}} .bdk .k-vpc{{fill:var(--k-vpc)}}
.bdk .k-subnet{{fill:var(--k-subnet)}} .bdk .k-pub{{fill:var(--k-pub)}} .bdk .k-onb{{fill:var(--k-on-badge)}}
.bdk .k-line-t{{fill:var(--k-line)}}
.bdk .k-g-vpc{{fill:none;stroke:var(--k-vpc);stroke-width:2}}
.bdk .k-g-sub{{fill:var(--k-subnet-bg);stroke:var(--k-subnet);stroke-width:1.5}}
.bdk .k-g-pub{{fill:var(--k-pub-bg);stroke:var(--k-pub);stroke-width:1.5}}
.bdk .k-g-ec2{{fill:var(--k-card);stroke:var(--k-ec2);stroke-width:2.5}}
.bdk .k-card{{fill:var(--k-card);stroke:var(--k-item);stroke-width:1.2}}
.bdk .k-card2{{fill:var(--k-card2);stroke:var(--k-border);stroke-width:1.2}}
.bdk .k-ghost{{fill:none;stroke:var(--k-item);stroke-width:1.2;stroke-dasharray:6 4}}
.bdk .k-branch{{fill:var(--k-branch-bg);stroke:var(--k-item);stroke-width:1.2}}
.bdk .k-okbox{{fill:var(--k-ok-bg);stroke:var(--k-ok);stroke-width:1.5}}
.bdk .k-denybox{{fill:var(--k-deny-bg);stroke:var(--k-deny);stroke-width:1.5;stroke-dasharray:6 4}}
.bdk .k-p-ok{{fill:none;stroke:var(--k-ok);stroke-width:2.5;stroke-linejoin:round}}
.bdk .k-p-deny{{fill:none;stroke:var(--k-deny);stroke-width:2.5;stroke-dasharray:7 5;stroke-linejoin:round}}
.bdk .k-p-route{{fill:none;stroke:var(--k-accent);stroke-width:2.5;stroke-linejoin:round}}
.bdk .k-p-plain{{fill:none;stroke:var(--k-line);stroke-width:2;stroke-linejoin:round}}
.bdk .k-att{{fill:none;stroke:var(--k-line);stroke-width:2.5}}
.bdk .k-rule{{stroke:var(--k-border);stroke-width:1}}
.bdk .k-fill-ok{{fill:var(--k-ok)}} .bdk .k-fill-deny{{fill:var(--k-deny)}} .bdk .k-fill-acc{{fill:var(--k-accent)}}
.bdk .k-fill-line{{fill:var(--k-line)}}
.bdk .k-glyph{{fill:none;stroke:var(--k-on-badge);stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}}
.bdk .k-pill{{fill:var(--k-card);stroke:var(--k-accent);stroke-width:1.5}}
.bdk .k-p-s1{{fill:none;stroke:var(--k-s1);stroke-width:2;stroke-linejoin:round}}
.bdk .k-p-s2{{fill:none;stroke:var(--k-s2);stroke-width:2;stroke-linejoin:round}}
.bdk .k-area-s1{{fill:var(--k-s1);stroke:var(--k-card);stroke-width:2;stroke-linejoin:round}}
.bdk .k-area-s2{{fill:var(--k-s2);stroke:var(--k-card);stroke-width:2;stroke-linejoin:round}}
.bdk .k-fill-s1{{fill:var(--k-s1);stroke:var(--k-card);stroke-width:2}} .bdk .k-fill-s2{{fill:var(--k-s2);stroke:var(--k-card);stroke-width:2}}html[data-lang="ko"] .bdk .l-en,html:not([data-lang="ko"]) .bdk .l-ko{{display:none}}
.bdk-resp{{container-type:inline-size}}
.bdk-resp>svg.bdk-narrow{{display:none}}
@container (max-width: {WIDE_MIN - 0.02}px){{.bdk-resp>svg.bdk-wide{{display:none}}.bdk-resp>svg.bdk-narrow{{display:block;max-width:420px;margin:0 auto}}}}
"""
    return re.sub(r"\n\s*", "\n", r).strip()


LANG_SCRIPT = """(function(){var r=document.documentElement;function put(){var ko=r.getAttribute('data-lang')==='ko';
document.querySelectorAll('svg.bdk[data-label-en]').forEach(function(s){var v=s.getAttribute(ko?'data-label-ko':'data-label-en');
s.setAttribute('aria-label',v);var t=s.querySelector('title');if(t)t.textContent=v})}
put();new MutationObserver(put).observe(r,{attributes:true,attributeFilter:['data-lang']})})();"""
