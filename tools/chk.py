"""Validate Chapters data. Run from anywhere:  python3 tools/chk.py [--vectors]

Errors (exit 1): manual.json parse/shape, duplicate ids, vector rows != sections,
figures whose lecture pack or image is missing, table rows with the wrong cell count,
h3 ids not listed in subs (or the reverse), unbalanced tags.
Warnings: two tables back to back with nothing between, src ids with no data/ file,
section text out of step with its html, banned words.
--vectors also lists sections whose stored vector has drifted from the current text."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dvm

def cells(row):
    n = 0
    for m in re.finditer(r"<t[dh]((?:\s[^>]*)?)>", row):
        cs = re.search(r'colspan=["\']?(\d+)', m.group(1) or "")
        n += int(cs.group(1)) if cs else 1
    return n

def main(argv):
    err, warn = [], []
    try:
        M = dvm.load_manual()
    except Exception as x:
        print("ERROR manual.json does not parse:", x); return 1
    eids, sids = set(), set()
    packs = {}
    def pack(l):
        if l not in packs:
            p = dvm.P("img", l + ".pk.json")
            packs[l] = json.load(open(p)) if os.path.exists(p) else None
        return packs[l]
    n = 0
    for c in M["chapters"]:
        for k in ("id", "title", "entries"):
            if k not in c: err.append("chapter missing %s: %s" % (k, c.get("id")))
        for e in c["entries"]:
            for k in ("id", "title", "species", "keywords", "src", "secs"):
                if k not in e: err.append("entry %s missing %s" % (e.get("id"), k))
            if e["id"] in eids: err.append("duplicate entry id " + e["id"])
            eids.add(e["id"])
            src = e.get("src", [])
            if isinstance(src, str): src = [x.strip() for x in src.split(",") if x.strip()]
            for sid in src:
                if not os.path.exists(dvm.P("data", sid + ".json")):
                    warn.append("%s: src %s has no data/%s.json" % (e["id"], sid, sid))
            for s in e["secs"]:
                n += 1
                where = s["id"]
                if s["id"] in sids: err.append("duplicate section id " + s["id"])
                sids.add(s["id"])
                h = s["html"]
                for l, i in re.findall(r'<figure data-l="([^"]*)" data-i="([^"]*)"', h):
                    p = pack(l)
                    if p is None: err.append("%s: no image pack img/%s.pk.json" % (where, l))
                    elif i not in p: err.append("%s: image %s not in pack %s" % (where, i, l))
                if h.count("<figure") != len(re.findall(r'<figure data-l="[^"]*" data-i="[^"]*"', h)):
                    err.append("%s: figure without data-l/data-i" % where)
                for t in re.findall(r"<table>.*?</table>", h, re.S):
                    rows = re.findall(r"<tr>(.*?)</tr>", t, re.S)
                    if not rows: err.append("%s: empty table" % where); continue
                    want = cells(rows[0])
                    for r_i, r in enumerate(rows[1:], 1):
                        if cells(r) != want:
                            err.append("%s: table row %d has %d cells, header has %d (%s)" % (
                                where, r_i, cells(r), want, re.sub(r"<[^>]+>", " ", r)[:60].strip()))
                if re.search(r"</table></div>\s*<div class=['\"]tw['\"]><table>", h):
                    warn.append("%s: two tables back to back with nothing between" % where)
                hs = re.findall(r'<h3 id="([^"]+)"', h)
                ss = [x[0] for x in s["subs"]] if isinstance(s["subs"], list) else []
                if hs != ss: err.append("%s: h3 ids %s != subs %s" % (where, hs, ss))
                for tag in ("ul", "ol", "li", "table", "tr", "figure", "div", "b", "i", "p"):
                    o = len(re.findall(r"<%s[\s>]" % tag, h)); cl = h.count("</%s>" % tag)
                    if o != cl: err.append("%s: <%s> opened %d closed %d" % (where, tag, o, cl))
                t = dvm.html_text(h)
                if t != s["text"]:
                    warn.append("%s: text field differs from html (search uses text)" % where)
                if re.search(r"\bhonestly\b", t, re.I):
                    warn.append("%s: contains 'honestly'" % where)
    rows = dvm.load_rows()
    if len(rows) != n:
        err.append("sem.manual.bin has %d rows, manual.json has %d sections" % (len(rows), n))
    if "--vectors" in argv and len(rows) == n:
        drift = []
        for (c, e, s), r in zip(dvm.sections(M), rows):
            cs = dvm.cosine(r, dvm.embed_section(e, s))
            if cs < 0.98: drift.append((cs, s["id"]))
        drift.sort()
        print("vectors: %d of %d sections drifted (cos < 0.98); worst:" % (len(drift), n))
        for cs, i in drift[:15]: print("   %.3f %s" % (cs, i))
    tw = [w for w in warn if "text field differs" in w]
    other = [w for w in warn if "text field differs" not in w]
    print("chapters %d, entries %d, sections %d, vector rows %d" % (len(M["chapters"]), len(eids), n, len(rows)))
    for w in other: print("WARN", w)
    if tw: print("WARN %d sections have a text field out of step with html (older figure-free text)" % len(tw))
    for x in err: print("ERROR", x)
    print("OK" if not err else "%d errors" % len(err))
    return 1 if err else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
