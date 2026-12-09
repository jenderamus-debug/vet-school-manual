# Build tools (not served; listed in .assetsignore)

Python 3, no packages needed. Run from the repo root.

- `dvm.py` library: load/save `manual.json` (compact, byte-stable), section markup to HTML (`md`, `entry`, `parse_entry_file`), search vectors (`embed_section`), `integrate()` and `reorder()`.
- `integrate.py` CLI: `add FILE.md --chapter ID [--after ENTRY]`, `remove ENTRY`, `preview FILE.md`, `refresh [ENTRY ...]`, `roundtrip`.
- `chk.py` validator: `python3 tools/chk.py [--vectors]`. Exit 1 on errors.

## Entry file

```
@entry gi-example
@title GI Example: Topic, Topic, Topic
@species Dog, Cat
@keywords comma, separated, search, terms
@src data-lecture-id-1, data-lecture-id-2
## Overview
### Optional subheading
- **Bold term**: explanation
  - sub-bullet (2 spaces per level)
@fig LECTURE_ID IMAGE.jpg Caption beside the text it shows
| Column A | Column B |
|---|---|
| cell | {@fig LECTURE_ID IMAGE.jpg caption inside a cell} |

| Second table | needs a blank line before it |
## Next section
```

Consecutive `@fig` lines become a side-by-side gallery. Plain lines become paragraphs.

## Search vectors

`data/sem.manual.bin` holds one int8 row of K=80 per section, in chapter > entry > section order.
Row = round(127 * unit(sum over tokens of ln(1+tf) * idf * term_vector)), tokens from
entry title + keywords + section heading + section text (sem.js tokenizer). Term vectors and idf come
from `data/sem.terms.bin` and `data/sem.meta.json` and are never rebuilt here; words outside the vocab
are ignored. `integrate()` keeps rows of untouched sections and computes rows only for new/replaced
entries, so row count always equals section count. Never hand-edit `manual.json`.

Pathology entries (path-g-*, x-path-g-*) currently carry vectors from slightly older text
(`chk.py --vectors` lists them); `integrate.py refresh path-g-foundations ...` brings them up to date.

## Process
1. Write the entry file. 2. `integrate.py preview` it. 3. `integrate.py add`. 4. `chk.py`.
5. Commit `manual.json` and `data/sem.manual.bin` together.
