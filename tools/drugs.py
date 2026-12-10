"""Build data/drugs.json from tools/drugs/*.md (one or more @drug blocks per file).

    @drug amoxicillin                 id (lowercase, hyphens)
    @name Amoxicillin                 shown title
    @aka Amoxi-Tabs, Amoxil           other names, brands (optional)
    @class Aminopenicillin (beta-lactam antibiotic)
    @group Antibacterials             heading in the "By class" list
    @species Dog, Cat, Horse          species the materials mention (optional)
    @src deck-id, deck-id             data/ lecture ids the facts came from
    @see amoxicillin-clavulanate, ampicillin   related drug ids (optional)
    ## Section heading
    section markup, same as chapter entry files (see dvm.md)

Run: python3 tools/drugs.py   (validates ids, see-links, src ids, figure ids)
"""
import json, os, re, sys, glob
sys.path.insert(0, os.path.dirname(__file__))
import dvm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ("drug", "name", "aka", "class", "group", "species", "src", "see")
GROUPS = ["Antibacterials", "Antifungals and antivirals", "Antiparasitics", "Analgesics and local anesthetics",
          "Sedatives and anesthetic agents", "NSAIDs and anti-NGF antibodies", "Glucocorticoids and immunosuppressants",
          "Antipruritics", "Cardiovascular", "Respiratory", "Gastrointestinal", "Urinary", "Endocrine", "Reproductive hormones", "Anticonvulsants",
          "Behavior", "Ophthalmic", "Musculoskeletal and growth promotants", "Chemotherapy",
          "Fluids and electrolytes", "Antidotes and decontaminants", "Euthanasia agents", "Supplements and other"]

def parse(path):
    out = []; cur = None; sec = None
    for l in open(path, encoding="utf-8").read().split("\n"):
        m = re.match(r"@(%s)\s+(.*)" % "|".join(KEYS), l)
        if m and (sec is None or m.group(1) == "drug"):
            if m.group(1) == "drug":
                cur = {"id": m.group(2).strip(), "secs": []}; out.append(cur); sec = None
            else:
                cur[m.group(1)] = m.group(2).strip()
            continue
        if l.startswith("## "):
            sec = [l[3:].strip(), []]; cur["secs"].append(sec); continue
        if sec is not None:
            sec[1].append(l)
        elif l.strip() and cur is not None:
            sys.exit("%s: text before first section in %s: %r" % (path, cur["id"], l))
    return out

def lst(s):
    return [x.strip() for x in (s or "").split(",") if x.strip()]

def build():
    raw = []
    for f in sorted(glob.glob(os.path.join(ROOT, "tools", "drugs", "*.md"))):
        raw += parse(f)
    ids = [d["id"] for d in raw]
    dup = {i for i in ids if ids.count(i) > 1}
    err = ["duplicate id " + i for i in sorted(dup)]; warn = []
    decks = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ROOT, "data", "*.json"))}
    listed = {x["id"] for x in json.load(open(os.path.join(ROOT, "data", "index.json")))}
    drugs = []
    for d in raw:
        for k in ("name", "class", "group", "src"):
            if not d.get(k): err.append("%s: missing @%s" % (d["id"], k))
        if d.get("group") not in GROUPS: err.append("%s: unknown group %r" % (d["id"], d.get("group")))
        for s in lst(d.get("src")):
            if s not in decks: err.append("%s: unknown src %s" % (d["id"], s))
            elif s not in listed: err.append("%s: src %s is not in data/index.json (no page to link)" % (d["id"], s))
        for s in lst(d.get("see")):
            if s not in ids: (err if "--strict" in sys.argv else warn).append("%s: unknown see %s" % (d["id"], s))
        secs = []
        for n, (h, b) in enumerate(d["secs"]):
            sid = "%s-s%d" % (d["id"], n)
            html, subs = dvm.md("\n".join(b), sid)
            if not html.strip(): err.append("%s: empty section %s" % (d["id"], h))
            for t in re.findall(r"<table>.*?</table>", html, re.S):
                cols = {len(re.findall(r"<t[hd]>", r)) for r in re.findall(r"<tr>.*?</tr>", t, re.S)}
                if len(cols) > 1: err.append("%s: uneven table in %s" % (d["id"], h))
            for l, i in re.findall(r'data-l="([^"]+)" data-i="([^"]+)"', html):
                pk = os.path.join(ROOT, "img", l + ".pk.json")
                if not os.path.exists(pk) or i not in json.load(open(pk)): err.append("%s: missing figure %s %s" % (d["id"], l, i))
            secs.append({"h": h, "id": sid, "html": html})
        drugs.append({"id": d["id"], "name": d["name"], "aka": d.get("aka", ""), "cls": d["class"],
                      "group": d["group"], "species": lst(d.get("species")), "src": ", ".join(lst(d.get("src"))),
                      "see": [x for x in lst(d.get("see")) if x in ids], "secs": secs})
    if warn: print("%d see-links to drugs not written yet (use --strict to fail)" % len(warn))
    if err:
        print("\n".join(err)); sys.exit(1)
    idx = {x["id"]: x for x in json.load(open(os.path.join(ROOT, "data", "index.json")))}
    used = sorted({s for d in drugs for s in lst(d["src"])})
    decks_t = {s: ("%s: %s" % (idx[s].get("class", ""), idx[s].get("title", s))) if s in idx else s for s in used}
    drugs.sort(key=lambda d: d["name"].lower())
    with open(os.path.join(ROOT, "data", "drugs.json"), "w", encoding="utf-8") as f:
        json.dump({"groups": GROUPS, "decks": decks_t, "drugs": drugs}, f, ensure_ascii=False, separators=(",", ":"))
    print("%d drugs written to data/drugs.json" % len(drugs))

if __name__ == "__main__":
    build()
