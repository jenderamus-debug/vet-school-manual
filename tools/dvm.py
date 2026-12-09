"""Build helpers for the DVM Notebook Chapters data (manual.json + data/sem.manual.bin).

manual.json      {"chapters":[{id,title,entries:[{id,title,species,keywords,src,secs:[{h,id,html,subs,text}]}]}],"srcTitles":{}}
sem.manual.bin   int8, one row of K (=80) per section, in chapter > entry > section order.
                 Row = round(127 * unit( sum_w ln(1+tf_w) * idf_w * T_w )), tokens from
                 entry title + keywords + section h + section text (sem.js tokenizer and stop list).
sem.terms.bin    int8 term vectors (vocab x K), sem.meta.json {k, vocab, idf}. Read only here:
                 words not in the vocab are ignored, exactly as the browser does for queries.

Rule: never edit manual.json by hand. Use integrate(), which keeps the vector rows for every
untouched section and computes rows only for new or replaced entries, so row count == section count.
"""
import json, math, os, re, html as _html
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)

# ---------------------------------------------------------------- files
def load_manual():
    with open(P("manual.json"), encoding="utf-8") as f:
        return json.load(f)

def dump_manual(M):
    return json.dumps(M, ensure_ascii=False, separators=(",", ":"))

def save_manual(M):
    with open(P("manual.json"), "w", encoding="utf-8") as f:
        f.write(dump_manual(M))

def sections(M):
    for c in M["chapters"]:
        for e in c["entries"]:
            for s in e["secs"]:
                yield c, e, s

# ---------------------------------------------------------------- vectors
_SEM = None
STOP = set("a an and are as at be by for from has in is it its of on or that the to was were with this these those which what when how do does if not can will may than then also into other such more most".split())

def tok(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]

def sem():
    global _SEM
    if _SEM is None:
        with open(P("data", "sem.meta.json")) as f:
            meta = json.load(f)
        K = meta["k"]
        T = open(P("data", "sem.terms.bin"), "rb").read()
        assert len(T) == K * len(meta["vocab"]), "sem.terms.bin does not match vocab size"
        _SEM = dict(K=K, idf=meta["idf"], T=T, vi={w: i for i, w in enumerate(meta["vocab"])})
    return _SEM

def _i8(b):
    return b - 256 if b > 127 else b

def embed_text(text):
    S = sem(); K = S["K"]; T = S["T"]
    z = [0.0] * K
    for w, c in Counter(tok(text)).items():
        i = S["vi"].get(w)
        if i is None:
            continue
        wt = math.log1p(c) * S["idf"][i]
        row = T[i * K:(i + 1) * K]
        for j in range(K):
            z[j] += wt * _i8(row[j])
    n = math.sqrt(sum(x * x for x in z)) or 1.0
    return bytes((max(-127, min(127, round(127 * x / n))) & 0xFF) for x in z)

def doc_text(e, s):
    return e["title"] + " " + e["keywords"] + " " + s["h"] + " " + s["text"]

def embed_section(e, s):
    return embed_text(doc_text(e, s))

def load_rows():
    K = sem()["K"]
    b = open(P("data", "sem.manual.bin"), "rb").read()
    assert len(b) % K == 0
    return [b[i:i + K] for i in range(0, len(b), K)]

def save_rows(rows):
    with open(P("data", "sem.manual.bin"), "wb") as f:
        f.write(b"".join(rows))

def cosine(a, b):
    a = [_i8(x) for x in a]; b = [_i8(x) for x in b]
    na = math.sqrt(sum(x * x for x in a)) or 1; nb = math.sqrt(sum(x * x for x in b)) or 1
    return sum(x * y for x, y in zip(a, b)) / na / nb

# ---------------------------------------------------------------- markup
def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def inline(s):
    """**bold**, *italic*, [text](href). Raw HTML tags pass through untouched."""
    parts = re.split(r"(</?[a-zA-Z][^<>]*>)", s)
    out = []
    for p in parts:
        if re.fullmatch(r"</?[a-zA-Z][^<>]*>", p):
            out.append(p); continue
        p = re.sub(r"&(?!#?\w+;)", "&amp;", p).replace("<", "&lt;").replace(">", "&gt;")
        p = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", p)
        p = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])", r"<i>\1</i>", p)
        p = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', p)
        out.append(p)
    return "".join(out)

def figure(lec, img, cap):
    return ('<figure data-l="%s" data-i="%s"><div class="ph">Loading image</div>'
            '<figcaption>%s</figcaption></figure>' % (lec, img, inline(cap.strip())))

FIG = re.compile(r"@fig\s+(\S+)\s+(\S+)\s*(.*)")

def cell(s):
    """Table cell text; may hold one or more {@fig lecture img caption} figures."""
    s = s.strip()
    s = re.sub(r"\{@fig\s+(\S+)\s+(\S+)\s*([^}]*)\}", lambda m: figure(*m.groups()), s)
    return inline(s)

def _table(lines):
    rows = [[c for c in l.strip().strip("|").split("|")] for l in lines]
    rows = [r for r in rows if not all(re.fullmatch(r"\s*:?-{2,}:?\s*", c) for c in r)]
    head, body = rows[0], rows[1:]
    h = "".join("<th>%s</th>" % cell(c) for c in head)
    b = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % cell(c) for c in r) for r in body)
    return "<div class='tw'><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>" % (h, b)

def _list(items):
    """items: [(depth, text)] -> nested <ul>, matching the site's '<li>\\n...\\n</li>' layout."""
    out = []; stack = []
    for d, t in items:
        if not stack:
            out.append("<ul><li>\n"); stack.append(d)
        elif d > stack[-1]:
            out.append("\n<ul><li>\n"); stack.append(d)
        else:
            while len(stack) > 1 and d < stack[-1]:
                out.append("\n</li></ul>"); stack.pop()
            out.append("\n</li><li>\n")
        out.append(inline(t))
    while stack:
        out.append("\n</li></ul>"); stack.pop()
    return "".join(out)

def md(markup, sid):
    """Section markup -> (html, subs).

    - bullet           ('- ', nest with 2 spaces per level)
    ### Subheading     (h3, listed in "On this page")
    | a | b |          (first row = header; '|---|' rows ignored; blank line between two tables)
    @fig LECTURE IMG caption   (consecutive @fig lines become a side-by-side gallery)
    {@fig LECTURE IMG caption} (figure inside a table cell)
    plain line         (<p>)
    **bold**  *italic*  [text](href)  and raw HTML pass through.
    """
    blocks = []; subs = []
    lines = markup.strip("\n").split("\n") + [""]
    i = 0
    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1; continue
        if re.match(r"\s*- ", l):
            items = []
            while i < len(lines) and lines[i].strip():
                m = re.match(r"(\s*)- (.*)", lines[i])
                if m:
                    items.append((len(m.group(1).expandtabs(2)) // 2, m.group(2)))
                elif lines[i].startswith("  ") and not lines[i].lstrip().startswith(("|", "@fig", "### ")):
                    items[-1] = (items[-1][0], items[-1][1] + " " + lines[i].strip())  # wrapped line
                else:
                    break
                i += 1
            blocks.append(_list(items)); continue
        if l.startswith("### "):
            n = len(subs) + 1; hid = "%s-h%d" % (sid, n); t = l[4:].strip()
            subs.append([hid, re.sub(r"<[^>]+>|\*\*", "", t)])
            blocks.append('<h3 id="%s">%s</h3>' % (hid, inline(t))); i += 1; continue
        if l.lstrip().startswith("|"):
            tl = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                tl.append(lines[i]); i += 1
            blocks.append(_table(tl)); continue
        if FIG.match(l.strip()):
            figs = []
            while i < len(lines) and FIG.match(lines[i].strip()):
                figs.append(figure(*FIG.match(lines[i].strip()).groups())); i += 1
            blocks.append(figs[0] if len(figs) == 1 else '<div class="gal">' + "\n".join(figs) + "</div>")
            continue
        blocks.append("<p>%s</p>" % inline(l.strip())); i += 1
    return "\n".join(blocks), subs

def html_text(h):
    """Plain text used by keyword search and vectors (same rule as the existing data)."""
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h)))

def section(eid, n, h, markup):
    sid = "%s-s%d" % (eid, n)
    html, subs = md(markup, sid)
    return {"h": h, "id": sid, "html": html, "subs": subs, "text": html_text(html)}

def entry(id, title, keywords, src, secs, species=("Dog", "Cat")):
    """secs: [(heading, markup), ...]. src: list or comma string of data/ lecture ids.
    Stored as a comma string: index.html calls e.src.split(",")."""
    if isinstance(src, str):
        src = [s.strip() for s in src.split(",") if s.strip()]
    if isinstance(species, str):
        species = [s.strip() for s in species.split(",") if s.strip()]
    return {"id": id, "title": title, "species": list(species), "keywords": keywords,
            "src": ", ".join(src), "secs": [section(id, n, h, m) for n, (h, m) in enumerate(secs)]}

def parse_entry_file(path):
    """Entry file format:
        @entry gi-foo
        @title Title shown in the chapter
        @species Dog, Cat
        @keywords comma, separated, search terms
        @src lecture-id-1, lecture-id-2
        ## Section heading
        (section markup, see md())
    Several @entry blocks may share one file."""
    out = []; cur = None; sec = None
    for l in open(path, encoding="utf-8").read().split("\n"):
        m = re.match(r"@(entry|title|species|keywords|src)\s+(.*)", l)
        if m and (sec is None or m.group(1) == "entry"):
            if m.group(1) == "entry":
                cur = {"id": m.group(2).strip(), "secs": []}; out.append(cur); sec = None
            else:
                cur[m.group(1)] = m.group(2).strip()
            continue
        if l.startswith("## "):
            sec = [l[3:].strip(), []]; cur["secs"].append(sec); continue
        if sec is not None:
            sec[1].append(l)
    return [entry(c["id"], c["title"], c.get("keywords", ""), c.get("src", ""),
                  [(h, "\n".join(b)) for h, b in c["secs"]], c.get("species", "Dog, Cat")) for c in out]

# ---------------------------------------------------------------- integrate
def integrate(new_entries=(), remove_ids=(), chapter=None, after=None, write=True, M=None):
    """Insert or replace entries and remove others, keeping sem.manual.bin in step.

    new_entries: entry dicts. One whose id already exists is replaced in place (any chapter).
                 Others go into `chapter` (chapter id), after entry `after` (or at the end).
    remove_ids:  entry ids to delete.
    Rows for every section outside the touched entries are carried over unchanged."""
    M = M or load_manual()
    old = load_rows()
    oldsecs = [s["id"] for _, _, s in sections(M)]
    assert len(old) == len(oldsecs), "sem.manual.bin rows (%d) != sections (%d) before integrate" % (len(old), len(oldsecs))
    keep = dict(zip(oldsecs, old))
    remove_ids = set(remove_ids)
    touched = set(remove_ids)
    where = {e["id"]: (c, k) for c in M["chapters"] for k, e in enumerate(c["entries"])}
    for e in new_entries:
        touched.add(e["id"])
        if e["id"] in where:
            c, k = where[e["id"]]; c["entries"][k] = e
        else:
            if chapter is None:
                raise ValueError("entry %s is new: give chapter=" % e["id"])
            ch = next((c for c in M["chapters"] if c["id"] == chapter), None)
            if ch is None:
                raise ValueError("no chapter %s" % chapter)
            pos = len(ch["entries"])
            if after:
                ids = [x["id"] for x in ch["entries"]]
                if after not in ids:
                    raise ValueError("no entry %s in chapter %s" % (after, chapter))
                pos = ids.index(after) + 1
            ch["entries"].insert(pos, e); after = e["id"]
            where = {x["id"]: (c, k) for c in M["chapters"] for k, x in enumerate(c["entries"])}
    for c in M["chapters"]:
        c["entries"] = [e for e in c["entries"] if e["id"] not in remove_ids]
    # srcTitles for new source ids
    idx = {}
    try:
        idx = {x["id"]: x["title"] for x in json.load(open(P("data", "index.json")))}
    except Exception:
        pass
    for e in new_entries:
        src = e["src"].split(",") if isinstance(e["src"], str) else e["src"]
        for s in (x.strip() for x in src):
            if s not in M["srcTitles"] and s in idx:
                M["srcTitles"][s] = idx[s]
    rows = []
    for _, e, s in sections(M):
        if e["id"] in touched or s["id"] not in keep:
            rows.append(embed_section(e, s))
        else:
            rows.append(keep[s["id"]])
    n = sum(1 for _ in sections(M))
    assert len(rows) == n, "row count %d != section count %d" % (len(rows), n)
    ids = [s["id"] for _, _, s in sections(M)]
    assert len(ids) == len(set(ids)), "duplicate section ids"
    if write:
        save_manual(M); save_rows(rows)
    return M, rows

def reorder(order_fn, write=True):
    """Move chapters/entries around (order_fn mutates M in place); vector rows follow their sections."""
    M = load_manual(); old = load_rows()
    keep = dict(zip([s["id"] for _, _, s in sections(M)], old))
    order_fn(M)
    rows = [keep[s["id"]] if s["id"] in keep else embed_section(e, s) for _, e, s in sections(M)]
    if write:
        save_manual(M); save_rows(rows)
    return M, rows
