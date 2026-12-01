# Vet School Manual

Static site plus one small Worker (`worker.js`) for the Ask box.

- `index.html` manual, `library.html` source library, `images.html` image search
- `sem.js` and `data/sem.*`, `data/abbr.json`: meaning-based search helpers
- `data/images.json`: image text and picture fingerprints
- `worker.js` + `wrangler.jsonc`: `/api/ask`. Uses Cloudflare Workers AI by default. Add a secret named `ANTHROPIC_API_KEY` to answer with Claude instead.
