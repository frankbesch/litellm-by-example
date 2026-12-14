#!/usr/bin/env python3
"""Flatten exported diagram SVGs to Quoin colours, and gate every README SVG.

  python3 docs/figures/quoin_svg.py flatten <file-light.svg|file-dark.svg> ...
  python3 docs/figures/quoin_svg.py check   <svg> ...

flatten: opens each SVG in headless Chrome, writes every element's drawn
colours, strokes and type onto the element, then drops the stylesheets
except @font-face. Archify's unused preset colours disappear with them.
A grey that is not a Quoin token (Archify's mixed 'external' tone) becomes
ink2; any other stray colour stops the run. Each snap is printed.

check: every colour in the file must be an exact Quoin token for its theme
(-light or -dark in the name), and every text label must reach 4.5:1
against what is drawn behind it. Exits nonzero on any failure.

Needs Google Chrome (set CHROME to its path if it is not in the default place).
"""
import html
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
TOKENS = json.loads((HERE / "quoin_tokens.json").read_text())
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
MIN_TEXT = 4.5

JS = r"""
(function () {
  const svg = document.querySelector('body > svg');
  const MODE = '__MODE__';
  const TEXT = new Set(['text', 'tspan', 'textPath']);
  const CONTAINER = new Set(['svg', 'g', 'a', 'defs', 'marker', 'pattern', 'clipPath', 'mask', 'symbol', 'switch',
                             'linearGradient', 'radialGradient', 'filter']);
  const SKIP = new Set(['style', 'title', 'desc', 'metadata', 'script', 'foreignObject']);
  const DEF = {'fill-opacity': '1', 'stroke': 'none', 'stroke-opacity': '1', 'stroke-width': '1px',
    'stroke-dasharray': 'none', 'stroke-dashoffset': '0px', 'stroke-linecap': 'butt', 'stroke-linejoin': 'miter',
    'opacity': '1', 'display': 'inline', 'visibility': 'visible', 'font-style': 'normal', 'letter-spacing': 'normal',
    'text-anchor': 'start', 'dominant-baseline': 'auto', 'paint-order': 'normal', 'marker-start': 'none',
    'marker-mid': 'none', 'marker-end': 'none', 'filter': 'none', 'clip-path': 'none', 'mask': 'none',
    'rx': 'auto', 'ry': 'auto', 'text-decoration-line': 'none', 'white-space': 'normal'};
  const SHAPE_PROPS = ['fill', 'fill-opacity', 'stroke', 'stroke-opacity', 'stroke-width', 'stroke-dasharray',
    'stroke-dashoffset', 'stroke-linecap', 'stroke-linejoin', 'opacity', 'display', 'visibility', 'paint-order',
    'marker-start', 'marker-mid', 'marker-end', 'filter', 'clip-path', 'mask', 'rx', 'ry'];
  const TEXT_PROPS = SHAPE_PROPS.concat(['font-family', 'font-size', 'font-weight', 'font-style', 'letter-spacing',
    'text-anchor', 'dominant-baseline', 'text-decoration-line', 'white-space']);
  const BOX_PROPS = ['opacity', 'display', 'visibility', 'filter', 'clip-path', 'mask'];
  const PAINT = new Set(['fill', 'stroke', 'stop-color', 'flood-color', 'lighting-color']);
  const OPAC = {'fill': 'fill-opacity', 'stroke': 'stroke-opacity', 'stop-color': 'stop-opacity', 'flood-color': 'flood-opacity'};

  function rgba(v) {
    const m = /rgba?\(([^)]+)\)/.exec(v); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  }
  const hex = c => '#' + c.slice(0, 3).map(x => Math.round(x).toString(16).padStart(2, '0')).join('').toUpperCase();

  if (MODE === 'flatten') {
    const plan = [];
    for (const el of svg.querySelectorAll('*')) {
      const tag = el.localName;
      if (SKIP.has(tag) || el.closest('foreignObject')) continue;
      const cs = getComputedStyle(el);
      let props = TEXT.has(tag) ? TEXT_PROPS : CONTAINER.has(tag) ? BOX_PROPS : SHAPE_PROPS;
      if (tag === 'stop') props = ['stop-color', 'stop-opacity', 'offset'];
      if (tag === 'feFlood' || tag === 'feDropShadow') props = ['flood-color', 'flood-opacity'];
      const out = {};
      for (const p of props) {
        let v = cs.getPropertyValue(p).trim();
        if (!v) continue;
        if (PAINT.has(p)) {
          const c = rgba(v);
          if (c) {
            if (c[3] === 0) { v = 'none'; }
            else {
              v = hex(c);
              if (c[3] < 1) {
                const o = OPAC[p], base = parseFloat(cs.getPropertyValue(o) || '1');
                out[o] = String(+(base * c[3]).toFixed(3));
              }
            }
          }
          out[p] = v;
        } else if (!(p in out) && (DEF[p] === undefined || DEF[p] !== v)) {
          out[p] = v;
        }
      }
      plan.push([el, out]);
    }
    const faces = [];
    for (const s of svg.querySelectorAll('style')) {
      for (const r of s.sheet ? s.sheet.cssRules : []) if (r instanceof CSSFontFaceRule) faces.push(r.cssText);
      s.remove();
    }
    for (const [el, out] of plan) {
      el.removeAttribute('style');
      for (const a of ['fill', 'stroke', 'opacity', 'fill-opacity', 'stroke-opacity', 'stop-color', 'stop-opacity']) el.removeAttribute(a);
      el.setAttribute('style', Object.entries(out).map(([k, v]) => k + ':' + v).join(';'));
    }
    svg.removeAttribute('style');
    svg.setAttribute('width', svg.viewBox.baseVal.width); svg.setAttribute('height', svg.viewBox.baseVal.height);
    if (faces.length) {
      const st = document.createElementNS('http://www.w3.org/2000/svg', 'style');
      st.textContent = faces.join('\n');
      svg.insertBefore(st, svg.firstChild);
    }
    for (const s of svg.querySelectorAll('script')) s.remove();
    return {svg: new XMLSerializer().serializeToString(svg)};
  }

  // check: contrast of each text element against what is painted under its centre
  const probe = document.createElement('style');
  probe.textContent = 'svg * { pointer-events: visiblePainted !important; }';
  document.head.appendChild(probe);
  const PAPER = rgba(getComputedStyle(document.body).backgroundColor);
  function cum(el) { let o = 1; for (let e = el; e && e !== svg.parentNode; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity || '1'); return o; }
  function fillOf(el) {
    const cs = getComputedStyle(el), c = rgba(cs.fill);
    if (!c || c[3] === 0) return null;
    return [c[0], c[1], c[2], c[3] * parseFloat(cs.fillOpacity || '1') * cum(el)];
  }
  function over(top, bot) { const a = top[3]; return [0, 1, 2].map(i => top[i] * a + bot[i] * (1 - a)).concat([1]); }
  function lum(c) { const f = v => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); }
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const rows = [];
  for (const t of svg.querySelectorAll('text')) {
    const cs = getComputedStyle(t);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cum(t) === 0 || !t.textContent.trim()) continue;
    if (t.closest('defs, marker, pattern, clipPath, mask, symbol')) continue;
    const r = t.getBoundingClientRect(); if (!r.width) continue;
    const stack = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    const layers = [];
    for (const e of stack) {
      if (!(e instanceof SVGGeometryElement) || TEXT.has(e.localName) || e.closest('text')) continue;
      const f = fillOf(e); if (!f) continue;
      if (/url\(/.test(getComputedStyle(e).fill)) continue;
      layers.push(f); if (f[3] >= 1) break;
    }
    let bg = PAPER;
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    const fg0 = fillOf(t); if (!fg0) continue;
    const fg = over(fg0, bg);
    rows.push({text: t.textContent.trim().slice(0, 40), fg: hex(fg0), ratio: +ratio(fg, bg).toFixed(2)});
  }
  return {rows};
})()
"""


def theme_of(path):
    m = re.search(r"-(light|dark)\.svg$", str(path))
    if not m:
        sys.exit(f"{path}: name must end in -light.svg or -dark.svg")
    return m.group(1)


def palette(theme):
    return {v.upper() for v in TOKENS[theme].values() if isinstance(v, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", v)}


def run_in_chrome(svg_text, mode, paper):
    body = re.sub(r"^<\?xml[^>]*\?>\s*", "", svg_text)
    page = (f"<!doctype html><html><head><meta charset='utf-8'></head>"
            f"<body style='margin:0;background:{paper}'>{body}"
            f"<textarea id='__out'></textarea><script>document.getElementById('__out').textContent="
            f"JSON.stringify({JS.replace('__MODE__', mode)});</script></body></html>")
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "page.html"
        p.write_text(page)
        dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=6000", "--dump-dom",
                              p.as_uri()], capture_output=True, text=True, timeout=120).stdout
    m = re.search(r'<textarea id="__out">(.*?)</textarea>', dom, re.S)
    if not m:
        sys.exit("Chrome returned no result")
    return json.loads(html.unescape(m.group(1)))


def snap_target(h, theme):
    """A grey that is not a token (Archify's mixed 'external' tone) becomes ink2. Any other stray colour stops the run."""
    c = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
    if max(c) - min(c) <= 40:
        return TOKENS[theme]["ink2"].upper()
    sys.exit(f"non-token colour {h} is not a grey; add a rule for it before flattening")


def flatten(path):
    th = theme_of(path)
    allowed = palette(th)
    out = run_in_chrome(path.read_text(), "flatten", TOKENS[th]["paper"])["svg"]
    snaps = {}
    def snap(m):
        h = m.group(0).upper()
        if h in allowed:
            return h
        snaps[h] = snap_target(h, th)
        return snaps[h]
    out = re.sub(r"#[0-9A-Fa-f]{6}\b", snap, out)
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + out + "\n")
    print(f"flattened {path.name}: {len(out) // 1024} KB" + (f", snapped {snaps}" if snaps else ""))


def check(path):
    th = theme_of(path)
    allowed = palette(th)
    text = re.sub(r"base64,[A-Za-z0-9+/=]+", "", path.read_text())
    bad_hex = sorted({h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", text)} - allowed)
    bad_fn = sorted(set(re.findall(r"(?:rgba?|hsla?)\([^)]*\)|var\(--[\w-]+\)", text)))
    rows = run_in_chrome(path.read_text(), "check", TOKENS[th]["paper"])["rows"]
    low = [r for r in rows if r["ratio"] < MIN_TEXT]
    worst = min((r["ratio"] for r in rows), default=None)
    ok = bool(rows) and not bad_hex and not bad_fn and not low
    print(f"{'PASS' if ok else 'FAIL'} {path.name}: {len(rows)} labels, lowest {worst}:1"
          + (f"; non-token {bad_hex}" if bad_hex else "") + (f"; colour functions {bad_fn[:4]}" if bad_fn else "")
          + (f"; below {MIN_TEXT}: {low[:6]}" if low else ""))
    return ok


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("flatten", "check"):
        sys.exit(__doc__)
    paths = [pathlib.Path(p) for p in sys.argv[2:]]
    if sys.argv[1] == "flatten":
        for p in paths:
            flatten(p)
        return
    results = [check(p) for p in paths]
    print(f"{sum(results)} of {len(results)} pass")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
