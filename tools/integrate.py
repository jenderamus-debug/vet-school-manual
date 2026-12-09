"""Add, replace or remove Chapters entries and keep search vectors in step.

  python3 tools/integrate.py add FILE.md [FILE2.md ...] --chapter gi [--after entry-id]
  python3 tools/integrate.py remove ENTRY_ID [ENTRY_ID ...]
  python3 tools/integrate.py preview FILE.md        # print the generated html, change nothing
  python3 tools/integrate.py refresh [ENTRY_ID ...]      # recompute vectors for these entries (all if none)
  python3 tools/integrate.py roundtrip              # no-op integrate; proves files come back byte-identical

Entry file format: see dvm.parse_entry_file. An entry whose id already exists is replaced in place.
Run tools/chk.py afterwards, then commit manual.json and data/sem.manual.bin together."""
import argparse, os, sys, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dvm

def h(p):
    return hashlib.sha256(open(dvm.P(*p.split("/")), "rb").read()).hexdigest()[:16]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["add", "remove", "preview", "roundtrip", "refresh"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--chapter"); ap.add_argument("--after")
    a = ap.parse_args()
    if a.cmd == "preview":
        for f in a.args:
            for e in dvm.parse_entry_file(f):
                print("=== %s | %s | %s" % (e["id"], e["title"], ", ".join(e["species"])))
                for s in e["secs"]:
                    print("--- %s (%s)" % (s["h"], s["id"])); print(s["html"])
        return 0
    if a.cmd == "roundtrip":
        before = (h("manual.json"), h("data/sem.manual.bin"))
        M = dvm.load_manual()
        M2, rows = dvm.integrate([], [], write=False, M=M)
        same_json = dvm.dump_manual(M2).encode() == open(dvm.P("manual.json"), "rb").read()
        same_bin = b"".join(rows) == open(dvm.P("data", "sem.manual.bin"), "rb").read()
        # a replaced entry with identical content must also keep its rows' order and count
        print("manual.json identical:", same_json, "| sem.manual.bin identical:", same_bin, "| sha", before)
        return 0 if same_json and same_bin else 1
    if a.cmd == "refresh":
        M = dvm.load_manual(); rows = dvm.load_rows(); want = set(a.args); n = 0
        assert len(rows) == sum(1 for _ in dvm.sections(M))
        for k, (c, e, s) in enumerate(dvm.sections(M)):
            if not want or e["id"] in want:
                r = dvm.embed_section(e, s); n += r != rows[k]; rows[k] = r
        dvm.save_rows(rows); print("refreshed; %d rows changed" % n)
        return 0
    if a.cmd == "add":
        ents = [e for f in a.args for e in dvm.parse_entry_file(f)]
        M, rows = dvm.integrate(ents, chapter=a.chapter, after=a.after)
        print("integrated %d entries; sections %d, rows %d" % (len(ents), sum(1 for _ in dvm.sections(M)), len(rows)))
    if a.cmd == "remove":
        M, rows = dvm.integrate([], a.args)
        print("removed %s; sections %d, rows %d" % (", ".join(a.args), sum(1 for _ in dvm.sections(M)), len(rows)))
    return 0

if __name__ == "__main__":
    sys.exit(main())
