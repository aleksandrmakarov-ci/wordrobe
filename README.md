# Wordrobe

Names for the parts of a system: real, short words that cannot be heard as another.

**Open it:** https://aleksandrmakarov-ci.github.io/wordrobe/

![Wordrobe](preview.png)

Wordrobe picks names for services, tools, commands and roles that survive being said aloud. As with NATO reporting names, each name carries a code:

| First letter | Kind | | Syllables | Effect |
|---|---|---|---|---|
| C | command | | 1 | read only |
| T | tool or API call | | 2 | changes things |
| S | service | | 3 | destructive or reaches outside |
| R | role | | | |
| D | document | | | |
| E | event | | | |
| P | policy | | | |

The pool holds about 1,800 concrete nouns of one to three syllables. A word is left out if it sounds exactly like another common word, and two names clash when their sounds differ by one sound or less.

## Using the page

Open `index.html` in a browser; it needs no server or install.

- **Pick a letter** to see every word for it, grouped by syllable count, filtered by themes (animals, tools, knots, cloud names, lab bench and more) and familiarity.
- **Names in use**: paste the names you already have. Anything that sounds like one of them is struck out.
- **Search** by letters in order ("fs" finds fuselage) or by sound ("fone" finds phone, telephone, headphone).
- **Series** builds ladders (Cab, Cabin, Cabinet), sets of peers and alphabetical runs, none of which clash.
- **Copy picks** puts the chosen names on the clipboard, one per line.

## For agents and scripts

| File | Contents |
|---|---|
| `rules.json` | The rule, kind and effect codes, clash rule, series patterns, themes |
| `pool.json` | Every word: theme, syllables, sounds (ARPAbet), familiarity (zipf), association themes |
| `ladders.json` | Words with rising syllables sharing a start |
| `llms.txt` | A short summary with links to the above |

## Rebuilding

The word data is generated from the CMU Pronouncing Dictionary, WordNet and wordfreq:

```sh
pip install cmudict wordfreq nltk playwright && playwright install chromium
python3 generate.py      # pool.json, ladders.json, rules.json
python3 build_page.py    # embeds the data into index.html; writes llms.txt, robots.txt
python3 test_page.py     # checks the page in headless Chromium (--preview refreshes preview.png)
```

## Publishing

GitHub Pages serves this repository's root from the `main` branch (Settings → Pages → Deploy from a branch). `.nojekyll` makes it serve the files as they are. The public address is set in the page; after renaming the repository, set it again:

```sh
python3 build_page.py --site-url https://<user>.github.io/<repo>/
```

This rewrites the canonical link, the Open Graph image and URL, the links in `llms.txt`, `robots.txt` and `sitemap.xml`.

## License

Code (`index.html`, `*.py`): MIT, see [LICENSE.txt](LICENSE.txt).
Word data (`pool.json`, `ladders.json`, and the copies embedded in `index.html`): CC BY-SA 4.0, built from the CMU Pronouncing Dictionary (BSD), WordNet 3.0 (Princeton) and wordfreq (CC BY-SA 4.0); see [NOTICE.txt](NOTICE.txt).
