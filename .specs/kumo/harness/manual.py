"""Write skills/kumo/manual.html, examples/output/*.txt and examples/README.md from what the build holds:
the compiled SKILL.md and reference/*.md, the tools' signatures and docstrings (read with ast, never
imported), the claims, and the K0-09 records of the examples. The only prose typed here is framing
(titles, the how-to-use note, captions); every Kumo fact on the page comes from those sources, and
every cited line carries its claims as links into the evidence table.

python manual.py            # build.py calls it; lint.py rebuilds it in memory and compares

The page follows the html-lite habits: line 2 says what the file is, every top-level element has an id
and opens and closes at column 0, the body is flat, the indexes are JSON islands, and no script runs.
"""
from __future__ import annotations

import ast
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402
from build import CITE, DOC, UPSTREAM, parse_cite  # noqa: E402
from experiments.k0 import examples_sha  # noqa: E402
from promote import current_records  # noqa: E402

SKILL = kb.SKILL
EXAMPLES = SKILL / "examples"
OUT = SKILL / "manual.html"
STATUS_ORDER = ["verified", "refuted", "mixed", "untested", "seed"]
GUIDES = [("explore", "Explore by data type"), ("tune", "Tuning the configuration")]
REFERENCE = [("tabular", "Kumo Tabular"), ("forecast", "Kumo Forecast and Chronos-2"),
             ("relational", "Kumo Relational and PQL"), ("backtest", "Backtests, baselines, leaks"),
             ("explain", "Explaining predictions"), ("route", "Routing by task"), ("ops", "Install, cost, network"),
             ("limits", "Limits from the wheels")]
TOOLS = ["tabular", "forecast", "relational"]
LINE = re.compile(r"^(#+ |```|\||- |\d+\. |<!--)")


class Page:
    def __init__(self, claims):
        self.claims, self.ids, self.cited = claims, set(), Counter()

    def uid(self, base):
        base = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")[:48] or "x"
        i, out = 1, base
        while out in self.ids:
            i += 1
            out = f"{base}-{i}"
        self.ids.add(out)
        return out

    # ------------------------------------------------------------ inline text and citations
    @staticmethod
    def inline(s):
        out = []
        for i, part in enumerate(re.split(r"(``.+?``|`[^`]+`)", s)):
            if i % 2:
                out.append("<code>" + html.escape(part.strip("`").strip(), quote=False) + "</code>")
            else:
                out.append(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(part, quote=False)))
        return "".join(out)

    def chip(self, cid, want="verified"):
        c = self.claims.get(cid, {})
        st = c.get("status", "unknown")
        self.cited[cid] += 1
        title = html.escape(f"{st}: {c.get('_body', '').strip()}", quote=True)
        return f'<a class="cite s-{st}" href="#claim-{cid}" title="{title}">{cid}</a>'

    def cites(self, line):
        """(text without its trailing citation, chips html)."""
        m, d = CITE.search(line), DOC.search(line)
        if m:
            chips = "".join(self.chip(cid, want) for cid, want in parse_cite(m.group(1)))
            return line[:m.start()].rstrip(), f' <span class="cites">{chips}</span>'
        if d:
            return line[:d.start()].rstrip(), (f' <span class="cites"><span class="cite s-doc">untested · '
                                               f'{html.escape(d.group(1))}</span></span>')
        return line, ""

    # ------------------------------------------------------------ markdown subset
    def table(self, rows, upstream):
        cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]  # noqa: E731
        head = cells(rows[0])
        body = rows[2:] if len(rows) > 1 and re.fullmatch(r"\|?[\s:|-]+\|?", rows[1]) else rows[1:]
        out = ['<div class="table"><table' + (' class="upstream"' if upstream else "") + ">",
               "<thead><tr>" + "".join(f"<th>{self.inline(c)}</th>" for c in head) + "</tr></thead><tbody>"]
        for r in body:
            text, chips = self.cites(r)
            cs = cells(text)
            if len(cs) > len(head):
                cs = cs[:len(head) - 1] + [" | ".join(cs[len(head) - 1:])]
            cs += [""] * (len(head) - len(cs))
            cs = [self.inline(c) for c in cs]
            cs[-1] += chips
            out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cs) + "</tr>")
        out.append("</tbody></table></div>")
        return "\n".join(out)

    def markdown(self, text, prefix, shift=1, skip_title=False):
        lines = text.splitlines()
        if lines and lines[0] == "---":
            lines = lines[lines.index("---", 1) + 1:]
        out, i, n, upstream, first = [], 0, len(lines), False, True
        while i < n:
            s = lines[i].strip()
            if not s or s.startswith("<!--"):
                i += 1
                continue
            if s.startswith("```"):
                lang, code, i = s[3:].strip() or "text", [], i + 1
                while i < n and not lines[i].strip().startswith("```"):
                    code.append(lines[i])
                    i += 1
                i += 1
                out.append(f'<pre class="code"><code class="language-{lang}">' + html.escape("\n".join(code), quote=False)
                           + "</code></pre>")
                continue
            hm = re.match(r"(#+) (.*)", s)
            if hm:
                i += 1
                if skip_title and first and len(hm.group(1)) == 1:
                    first = False
                    continue
                first = False
                title = hm.group(2)
                upstream = title == UPSTREAM[3:]
                lvl = min(len(hm.group(1)) + shift, 6)
                cls = ' class="upstream"' if upstream else ""
                out.append(f'<h{lvl} id="{self.uid(prefix + "-" + title)}"{cls}>{self.inline(title)}</h{lvl}>')
                continue
            cls = ' class="upstream"' if upstream else ""
            if s.startswith("|"):
                rows = []
                while i < n and lines[i].strip().startswith("|"):
                    rows.append(lines[i].strip())
                    i += 1
                out.append(self.table(rows, upstream))
                continue
            ordered = bool(re.match(r"\d+\. ", s))
            if ordered or s.startswith("- "):
                items = []
                pat = re.compile(r"\d+\. " if ordered else r"- ")
                while i < n and pat.match(lines[i].strip()):
                    text, chips = self.cites(pat.sub("", lines[i].strip(), count=1))
                    items.append(f"<li>{self.inline(text)}{chips}</li>")
                    i += 1
                tag = "ol" if ordered else "ul"
                out.append(f"<{tag}{cls}>\n" + "\n".join(items) + f"\n</{tag}>")
                continue
            text, chips = self.cites(s)                       # one paragraph per source line
            out.append(f"<p{cls}>{self.inline(text)}{chips}</p>")
            i += 1
        return out


def indent(lines, pad="  "):
    """Indent markup lines, but never the inside of a <pre>, whose whitespace is content."""
    out, in_pre = [], False
    for block in lines:
        for line in block.split("\n"):
            out.append(line if in_pre else pad + line)
            if "<pre" in line:
                in_pre = True
            if "</pre>" in line:
                in_pre = False
    return out


def section(sid, cls, inner):
    return [f'<section id="{sid}" class="{cls}">', *indent(inner), "</section>"]


# ---------------------------------------------------------------- sources read with ast
def py_api(path):
    tree = ast.parse(path.read_text())
    items = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            items.append(("def", node.name, ast.unparse(node.args), ast.get_docstring(node) or ""))
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            items.append(("class", node.name, "", ast.get_docstring(node) or ""))
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef) and not sub.name.startswith("_"):
                    args = ast.unparse(sub.args).removeprefix("self, ").removeprefix("self")
                    items.append(("method", f"{node.name}.{sub.name}", args, ast.get_docstring(sub) or ""))
    return ast.get_docstring(tree) or "", items


def guard_cards(path):
    """Each guard: name, signature, docstring, message template, claim (from its _r(...) call)."""
    tree, out = ast.parse(path.read_text()), []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
            continue
        for call in ast.walk(node):
            if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "_r" and len(call.args) == 4:
                msg = call.args[2]
                parts = msg.values if isinstance(msg, ast.JoinedStr) else [msg]
                text = "".join(p.value if isinstance(p, ast.Constant) and isinstance(p.value, str) else "…"
                               for p in parts)
                claim = call.args[3].value if isinstance(call.args[3], ast.Constant) else None
                out.append((call.args[0].value, ast.unparse(node.args), ast.get_docstring(node) or "", text, claim))
                break
    return out


def example_docs(path):
    """(title, steps, run line) from an example's module docstring."""
    doc = ast.get_docstring(ast.parse(path.read_text())) or ""
    lines = doc.splitlines()
    title = lines[0].strip() if lines else path.stem
    steps, run = [], ""
    for line in lines[1:]:
        m = re.match(r"\s+(\d+)\.\s+(.*)", line)
        if m:
            steps.append(m.group(2).strip())
        elif line.strip().startswith("Run:"):
            run = line.strip()[4:].strip()
        elif steps and line.startswith("     ") and line.strip():
            steps[-1] += " " + line.strip()
    return title, steps, run


def example_record():
    spec = kb.load_specs()["K0-09"]
    p, recs = current_records(spec, kb.load_records("K0-09"))
    if not recs:
        raise SystemExit("manual.py: no current K0-09 record; run: python run.py --experiment K0-09 --pass full")
    r = recs[-1]
    m = r["metrics"]
    now = examples_sha(EXAMPLES)
    if m.get("examples_sha") != now:
        raise SystemExit(f"manual.py: K0-09 recorded examples {m.get('examples_sha')}, the scripts are now {now}; "
                         "bump K0-09's revision and rerun it")
    if not m.get("all_ok"):
        raise SystemExit(f"manual.py: K0-09 recorded failures: {m.get('failed')}")
    return r, spec["arms"]["examples"]["scripts"]


# ---------------------------------------------------------------- the page
CSS = """\
:root {
  --paper: #fbfaf7; --ink: #1f1d1a; --muted: #6b665e; --tint: #f3f0e9; --tint-2: #ebe7de;
  --accent: #5a3d8a; --accent-tint: #ece6f5;
  --ok: #2f6a47; --ok-tint: #e3efe7; --bad: #9a4433; --bad-tint: #f5e6e1;
  --mix: #7d5f17; --mix-tint: #f3ecd9; --none: #5e5953; --none-tint: #ebe8e2;
  --serif: "Iowan Old Style", Charter, Georgia, serif;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  --mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #161519; --ink: #e9e6e0; --muted: #a39e96; --tint: #1f1e23; --tint-2: #29272e;
    --accent: #bba5e8; --accent-tint: #2b2538;
    --ok: #8fc6a3; --ok-tint: #1c2a21; --bad: #e6a291; --bad-tint: #2f1f1b;
    --mix: #e0c17c; --mix-tint: #2c2618; --none: #aaa59d; --none-tint: #27252a;
  }
}
html { scroll-padding-top: 1.2rem; }
body { margin: 0 0 0 17.5rem; padding: 3rem 3.5rem 5rem; max-width: 52rem; background: var(--paper); color: var(--ink);
  font: 16px/1.62 var(--sans); -webkit-font-smoothing: antialiased; }
a { color: var(--accent); text-decoration: none; border-radius: 3px; }
a:hover { background: var(--accent-tint); }
h1, h2, h3 { font-family: var(--serif); font-weight: 600; line-height: 1.2; letter-spacing: -0.01em; }
h2 { font-size: 1.75rem; margin: 0 0 1rem; }
h3 { font-size: 1.22rem; margin: 2.2rem 0 .6rem; }
h4 { font: 600 .78rem/1.4 var(--sans); text-transform: uppercase; letter-spacing: .08em; color: var(--muted); margin: 1.8rem 0 .5rem; }
p, li { max-width: 46rem; }
ul, ol { padding-left: 1.3rem; }
li { margin: .38rem 0; }
code { font: .86em var(--mono); background: var(--tint); padding: .08em .32em; border-radius: 4px; overflow-wrap: anywhere; }
p, li, td, h4 { overflow-wrap: break-word; }
pre { margin: 1rem 0; padding: 1rem 1.2rem; background: var(--tint); border-radius: 8px; overflow-x: auto;
  font: .8rem/1.55 var(--mono); }
pre code { background: none; padding: 0; font-size: inherit; }
pre.output { background: var(--tint-2); white-space: pre-wrap; overflow-wrap: anywhere; }
section { margin: 4.2rem 0 0; }
.table { overflow-x: auto; margin: 1rem 0; }
table { border-collapse: collapse; font-size: .88rem; width: 100%; }
th { text-align: left; font: 600 .72rem/1.4 var(--sans); text-transform: uppercase; letter-spacing: .07em; color: var(--muted);
  padding: .5rem .65rem; }
td { padding: .5rem .65rem; vertical-align: top; }
td:first-child code, h4 code { overflow-wrap: normal; white-space: nowrap; }
h4 code { white-space: normal; overflow-wrap: anywhere; }
tbody tr:nth-child(odd) td { background: var(--tint); }
.cites { white-space: normal; }
.cite { display: inline-block; font: .68rem/1.5 var(--mono); padding: 0 .45rem; margin: .1rem 0 0 .25rem; border-radius: 999px;
  white-space: nowrap; vertical-align: .08em; }
.s-verified { color: var(--ok); background: var(--ok-tint); }
.s-refuted { color: var(--bad); background: var(--bad-tint); }
.s-mixed { color: var(--mix); background: var(--mix-tint); }
.s-untested, .s-seed, .s-unknown, .s-doc { color: var(--none); background: var(--none-tint); }
.cite.s-doc { white-space: normal; }
.upstream { color: var(--muted); }
.lede { font: 1.2rem/1.5 var(--serif); max-width: 42rem; }
.meta { color: var(--muted); font-size: .86rem; }
.caption { color: var(--muted); font-size: .84rem; margin: .2rem 0 .4rem; }
details { margin: .8rem 0; }
summary { cursor: pointer; color: var(--accent); font-size: .92rem; }
.legend .cite { margin-left: 0; }
#masthead { margin: 0; }
#masthead .kicker { font: 600 .74rem/1 var(--sans); letter-spacing: .14em; text-transform: uppercase; color: var(--accent); }
#masthead h1 { font-size: 3rem; margin: .5rem 0 .8rem; }
#toc { position: fixed; top: 0; left: 0; bottom: 0; width: 15rem; overflow-y: auto; padding: 2.4rem 1.2rem 2rem 1.7rem;
  background: var(--tint); font-size: .86rem; line-height: 1.45; }
#toc .group { font: 600 .68rem/1 var(--sans); letter-spacing: .12em; text-transform: uppercase; color: var(--muted);
  margin: 1.5rem 0 .5rem; }
#toc ul { list-style: none; padding: 0; margin: 0; }
#toc li { margin: .2rem 0; }
#toc a { display: block; padding: .12rem .4rem; margin-left: -.4rem; }
#toc .home { font: 600 1.05rem var(--serif); color: var(--ink); }
#how { background: var(--accent-tint); padding: 1.4rem 1.6rem; border-radius: 10px; }
#how h2 { font-size: 1.25rem; }
#how p { margin: .5rem 0; }
#colophon { margin-top: 5rem; color: var(--muted); font-size: .82rem; }
@media (max-width: 62rem) {
  body { margin: 0; padding: 1.6rem 1.2rem 4rem; }
  #toc { position: static; width: auto; margin: 2rem -1.2rem 0; padding: 1rem 1.2rem; }
}
@media print { #toc { display: none; } body { margin: 0; max-width: none; } }"""


def build_page():
    claims = kb.load_claims()
    pg = Page(claims)
    for sid in ("masthead", "data-sections", "data-claims", "toc", "how", "start", "examples", "tools", "guards",
                "evidence", "colophon"):
        pg.ids.add(sid)
    for key, _ in GUIDES + REFERENCE:
        pg.ids.add(f"ref-{key}")
    caps = json.loads((SKILL / "reference" / "capabilities.json").read_text())
    vers = caps.get("versions", {})
    rec, scripts = example_record()
    for name in scripts:
        pg.ids.add(f"ex-{name}")
    skill_text = (SKILL / "SKILL.md").read_text()
    meta, body = kb.parse_front(skill_text)
    counts = Counter(c.get("status") for c in claims.values())

    sections, nav = [], []

    # how to use (framing) and the compiled SKILL.md
    sections += section("how", "note", [
        "<h2>How to use this skill</h2>",
        "<p><strong>People.</strong> Copy the <code>kumo</code> folder to <code>~/.claude/skills/kumo</code> (every project) or to "
        "a project's <code>.claude/skills/kumo</code>. Ask Claude to forecast, classify, rank or run a scenario with Kumo and it "
        "loads <code>SKILL.md</code>, then the one reference file its route names. To learn the models yourself, read "
        "<a href=\"#ref-explore\">Explore by data type</a> and run the matching script under <a href=\"#examples\">Examples</a>.</p>",
        "<p><strong>Agents.</strong> <code>SKILL.md</code> is the entry point and holds the same text as <a href=\"#start\">Start "
        "here</a>; this page adds the examples' recorded output, the tools' signatures and the evidence. Every section has a stable "
        "id; <code>data-sections</code> and <code>data-claims</code> are JSON indexes of this page.</p>",
        "<p class=\"legend\"><strong>Citations.</strong> Each instruction ends with the claims it rests on: "
        + pg.chip("tab-context-more") + " verified, " + pg.chip("rel-inprocess") + " refuted (the line states the refutation), "
        + pg.chip("tab-estimators") + " mixed (the line states the narrowed scope); grey lines under <em>Upstream documentation, "
        "untested</em> were not tested here. Hover a citation for the claim; click it for its evidence.</p>"])
    pg.cited.clear()
    start = [f"<h2>Start here</h2>", f'<p class="lede">{pg.inline(meta.get("description", ""))}</p>']
    start += pg.markdown(body, "start", shift=1, skip_title=True)
    sections += section("start", "skill", start)
    nav.append(("Start here", [("start", "SKILL.md")] + [
        (h, t) for h, t in re.findall(r'<h3 id="([^"]+)">([^<]+)</h3>', "\n".join(start))]))

    # guides and reference files
    for group, items in (("Guides", GUIDES), ("Reference", REFERENCE)):
        entries = []
        for key, title in items:
            text = (SKILL / "reference" / f"{key}.md").read_text()
            inner = [f"<h2>{html.escape(title)}</h2>",
                     f'<p class="meta">reference/{key}.md</p>'] + pg.markdown(text, key, shift=1, skip_title=True)
            sections += section(f"ref-{key}", "reference", inner)
            entries.append((f"ref-{key}", title))
            if key == "tune":                                  # the examples follow the guides
                ex = example_sections(pg, rec, scripts)
                sections += ex["html"]
                nav.append(("Guides", entries))
                nav.append(("Examples", ex["nav"]))
                entries = None
        if entries:
            nav.append((group, entries))

    sections += tools_section(pg)
    sections += guards_section(pg)
    nav.append(("API", [("tools", "Tools"), ("guards", "Guards")]))
    sections += evidence_section(pg, claims, counts)
    nav.append(("Evidence", [("evidence", "Claims and their status")]))

    sect_index = [{"id": sid, "title": t, "group": g} for g, entries in nav for sid, t in entries]
    claim_index = [{"id": cid, "status": c.get("status"), "tested_by": c.get("tested_by", []),
                    "statement": c.get("_body", "").strip(), "cited_on_page": pg.cited.get(cid, 0)}
                   for cid, c in sorted(claims.items())]
    head_meta = (f"structured-data-models {vers.get('structured-data-models', vers.get('sdm', '?'))}, "
                 f"kumo-relational-client {vers.get('kumo-relational-client', '?')}, "
                 f"kumo-relational-engine {vers.get('kumo-relational-engine', '?')}, torch {vers.get('torch', '?')}")
    status_line = ", ".join(f"{counts[s]} {s}" for s in STATUS_ORDER if counts.get(s))
    toc = ['<nav id="toc" aria-label="Contents">', '  <a class="home" href="#masthead">Kumo skill</a>']
    for group, entries in nav:
        toc.append(f'  <div class="group">{html.escape(group)}</div>')
        toc.append("  <ul>")
        toc += [f'    <li><a href="#{sid}">{html.escape(html.unescape(t))}</a></li>' for sid, t in entries]
        toc.append("  </ul>")
    toc.append("</nav>")
    page = [
        "<!doctype html>",
        "<!-- what: manual for the kumo agent skill (NVIDIA structured-data models): route, steps by data type, tuning, "
        "examples with recorded output, tools, guards, evidence | for: people learning the skill and agents reading it; "
        "generated by .specs/kumo/harness/manual.py, do not edit -->",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8" id="charset">',
        '<meta name="viewport" content="width=device-width, initial-scale=1" id="viewport">',
        '<meta name="description" content="How to use the kumo agent skill: NVIDIA Kumo Tabular, Kumo Forecast, Kumo Relational '
        'and Chronos-2 with baselines, leak guards and rules tested on synthetic data." id="description">',
        '<title id="title">Kumo skill: manual</title>',
        '<style id="base">', *("  " + l for l in CSS.splitlines()), "</style>",
        "</head>",
        "<body>",
        '<header id="masthead">',
        '  <div class="kicker">Agent skill · manual</div>',
        "  <h1>Kumo</h1>",
        '  <p class="lede">How to model panels, classifications, regressions and time series with NVIDIA\'s open structured-data '
        "models, and what each step rests on: every instruction cites a claim that an experiment on synthetic data verified, "
        "refuted or narrowed.</p>",
        f'  <p class="meta">Built from {html.escape(head_meta)}. Claims: {status_line}.</p>',
        "</header>",
        '<script type="application/json" id="data-sections">',
        "[", ",\n".join("  " + json.dumps(s) for s in sect_index), "]",
        "</script>",
        '<script type="application/json" id="data-claims">',
        "[", ",\n".join("  " + json.dumps(c) for c in claim_index), "]",
        "</script>",
        *toc,
        *sections,
        '<footer id="colophon">',
        "  <p>Generated from <code>skills/kumo</code> and <code>.specs/kumo/kb</code> by <code>.specs/kumo/harness/manual.py</code>; "
        "the build drops any instruction whose claim lost its status, and the examples' output is quoted from the K0-09 record. "
        "<code>.specs/kumo/RESULTS.md</code> in the source repository has every experiment's numbers.</p>",
        "</footer>",
        "</body>",
        "</html>",
    ]
    return "\n".join(page) + "\n", rec, scripts


def example_sections(pg, rec, scripts):
    m = rec["metrics"]
    when = rec["run_id"][:8]
    when = f"{when[:4]}-{when[4:6]}-{when[6:8]}"
    out, navs = [], []
    intro = ["<h2>Examples</h2>",
             "<p>One script per data type and one for tuning, each on seeded synthetic data with the skill's wrappers. The output "
             f"under each is what it printed when K0-09 ran it on {when} with sdm {rec.get('sdm')} and torch {rec.get('torch')} "
             "on Apple silicon; your numbers will match only on the same versions and device."
             + pg.cites(" [claim: skill-examples-run]")[1] + "</p>",
             '<pre class="code"><code class="language-bash">cd skills/kumo/examples\npython panel_forecast.py</code></pre>']
    out += section("examples", "examples", intro)
    navs.append(("examples", "Running them"))
    for name in scripts:
        path = EXAMPLES / f"{name}.py"
        title, steps, run = example_docs(path)
        code = path.read_text()
        inner = [f"<h3>{pg.inline(title)}</h3>", f'<p class="meta">examples/{name}.py · {m["seconds"][name]} s when recorded</p>']
        if steps:
            inner.append("<ol>\n" + "\n".join(f"<li>{pg.inline(s)}</li>" for s in steps) + "\n</ol>")
        if run:
            inner.append(f'<p class="caption">Run: {pg.inline(run)}</p>')
        inner.append('<p class="caption">What it printed:</p>')
        inner.append('<pre class="output"><code>' + html.escape(m["outputs"][name].rstrip(), quote=False) + "</code></pre>")
        inner.append(f"<details><summary>The script ({len(code.splitlines())} lines)</summary>")
        inner.append('<pre class="code"><code class="language-python">' + html.escape(code.rstrip(), quote=False)
                     + "</code></pre>")
        inner.append("</details>")
        out += section(f"ex-{name}", "example", inner)
        navs.append((f"ex-{name}", title.split(":")[0]))
    return {"html": out, "nav": navs}


def tools_section(pg):
    inner = ["<h2>Tools</h2>",
             "<p>The wrappers in <code>tools/</code> run the guards before each model call. Signatures and docstrings below are "
             "read from the source.</p>"]
    for mod in TOOLS:
        doc, items = py_api(SKILL / "tools" / f"{mod}.py")
        inner.append(f'<h3 id="{pg.uid("tools-" + mod)}">tools/{mod}.py</h3>')
        if doc:
            first, _, rest = doc.partition("\n")
            inner.append(f"<p>{pg.inline(first)}</p>")
            if rest.strip():
                inner.append('<pre class="code"><code class="language-python">' + html.escape(rest.strip("\n"), quote=False)
                             + "</code></pre>")
        for kind, name, args, d in items:
            sig = f"class {name}" if kind == "class" else f"{name}({args})"
            inner.append(f'<h4 id="{pg.uid("api-" + mod + "-" + name)}"><code>{html.escape(sig)}</code></h4>')
            if d:
                inner.append(f"<p>{pg.inline(' '.join(d.split()))}</p>")
    doc, _ = py_api(SKILL / "tools" / "capabilities.py")
    inner.append(f'<h3 id="{pg.uid("tools-capabilities")}">tools/capabilities.py</h3>')
    inner.append(f"<p>{pg.inline(' '.join(doc.split()))}</p>")
    return section("tools", "api", inner)


def guards_section(pg):
    inner = ["<h2>Guards</h2>",
             "<p>Each guard is a check in <code>tools/guards.py</code>; the wrappers call it and raise <code>GuardError</code> "
             "with this message when it fails. Override one with <code>allow={\"name\": \"reason\"}</code>; every override is "
             "logged." + pg.cites(" [claim: guards-tested]")[1] + "</p>",
             '<div class="table"><table>', "<thead><tr><th>Guard</th><th>Refuses</th><th>Claim</th></tr></thead><tbody>"]
    for name, args, doc, msg, claim in guard_cards(SKILL / "tools" / "guards.py"):
        text = " ".join((doc + " " if doc else "").split()) + msg
        inner.append(f'<tr id="{pg.uid("guard-" + name)}"><td><code>{name}({html.escape(args)})</code></td>'
                     f"<td>{pg.inline(text)}</td><td>{pg.chip(claim) if claim else ''}</td></tr>")
    inner.append("</tbody></table></div>")
    return section("guards", "api", inner)


def evidence_section(pg, claims, counts):
    inner = ["<h2>Claims and their status</h2>",
             "<p>Every claim has one status, written only by <code>promote.py</code> from the experiment records: "
             + ", ".join(f"{counts[s]} {s}" for s in STATUS_ORDER if counts.get(s)) + ". A refuted claim is still useful: "
             "the skill states what was found instead.</p>"]
    for st in STATUS_ORDER:
        rows = [(cid, c) for cid, c in sorted(claims.items()) if c.get("status") == st]
        if not rows:
            continue
        inner.append(f'<h3 id="{pg.uid("evidence-" + st)}">{st.capitalize()} ({len(rows)})</h3>')
        inner.append('<div class="table"><table>')
        inner.append("<thead><tr><th>Claim</th><th>Statement</th><th>Tested by</th></tr></thead><tbody>")
        for cid, c in rows:
            pg.ids.add(f"claim-{cid}")
            scope = c.get("scope")
            note = f'<br><span class="meta">{pg.inline(scope)}</span>' if scope and st in ("untested", "mixed") else ""
            inner.append(f'<tr id="claim-{cid}"><td><span class="cite s-{st}">{cid}</span></td>'
                         f"<td>{pg.inline(c.get('_body', '').strip())}{note}</td>"
                         f"<td>{html.escape(', '.join(c.get('tested_by') or []))}</td></tr>")
        inner.append("</tbody></table></div>")
    return section("evidence", "evidence", inner)


def side_files(rec, scripts):
    """examples/output/<name>.txt and examples/README.md, both from the record and the docstrings."""
    m = rec["metrics"]
    (EXAMPLES / "output").mkdir(exist_ok=True)
    for name in scripts:
        (EXAMPLES / "output" / f"{name}.txt").write_text(
            f"# printed by examples/{name}.py when K0-09 ran it (run {rec['run_id']}, sdm {rec.get('sdm')}, "
            f"torch {rec.get('torch')}); regenerate: .specs/kumo/harness/run.py --experiment K0-09\n" + m["outputs"][name])
    lines = ["<!-- generated by .specs/kumo/harness/manual.py from the scripts' docstrings; do not edit -->",
             "# Examples", "",
             "Each script runs on seeded synthetic data with the wrappers in `../tools`, prints its data hash, and does the "
             "steps of one section of `../reference/explore.md` (or `../reference/tune.md`). `output/` holds what each printed "
             "when last recorded; `../manual.html` shows both.", "",
             "| Script | What it shows | Run |", "| --- | --- | --- |"]
    for name in scripts:
        title, steps, run = example_docs(EXAMPLES / f"{name}.py")
        lines.append(f"| `{name}.py` | {title} | `{run.split('(')[0].strip()}` |")
    lines += ["", "Needs the packages under Install in `../reference/ops.md`; `timeseries.py` also uses statsmodels."]
    (EXAMPLES / "README.md").write_text("\n".join(lines) + "\n")


def render():
    page, rec, scripts = build_page()
    return page


def main():
    page, rec, scripts = build_page()
    OUT.write_text(page)
    side_files(rec, scripts)
    print(f"wrote {OUT.relative_to(kb.REPO)} ({len(page):,} bytes), examples/output/*.txt and examples/README.md")


if __name__ == "__main__":
    main()
