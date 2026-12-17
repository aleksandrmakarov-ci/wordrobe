#!/usr/bin/env python3
"""Embed pool.json, ladders.json and the theme list into index.html, and write the site files.

Run after generate.py. The page carries its data inline so it works as a
single file with no server; this rewrites those inline constants in place
(POOL, THEMES, NGEN, LAD, LADFULL), the word count in the About section, and
the metadata block between <!-- site --> markers (canonical link, Open Graph
URL and image, JSON-LD). It also writes llms.txt and robots.txt, and
sitemap.xml once the site address is known.

  python3 build_page.py --site-url https://<user>.github.io/<repo>/

The address is kept in the page, so later runs can leave it out.
Needs only the Python standard library.
"""
import argparse
import datetime
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))

# The page stores each ARPAbet sound as one character.
ARPA = 'AA AE AH AO AW AY B CH D DH EH ER EY F G HH IH IY JH K L M N NG OW OY P R S SH T TH UH UW V W Y Z ZH'.split()
CHAR = dict(zip(ARPA, 'aAbcdDeEfgGhiIjJklmnNoOpPqrsStTuUvwxyzZ'))

# General themes in page order: (generate.py theme, label shown on the page).
GENERAL = [('animal', 'Animals'), ('plant', 'Plants'), ('nature', 'Nature'), ('food', 'Food'),
           ('material', 'Materials'), ('tool', 'Tools and devices'), ('container', 'Containers'),
           ('furniture', 'Furniture'), ('clothing', 'Clothing'), ('vehicle', 'Vehicles'),
           ('building', 'Buildings and places'), ('way', 'Paths and passages'),
           ('covering', 'Coverings and fabrics'), ('art', 'Art and signs'), ('object', 'Other objects')]


def enc(sounds):
    return ''.join(CHAR[x] for x in sounds.split())


def replace_once(page, pattern, new):
    out, n = re.subn(pattern, lambda _: new, page, count=1, flags=re.S)
    if n != 1:
        raise SystemExit(f'index.html: pattern not found: {pattern}')
    return out


def site_block(url, n_words, rules):
    abs_ = lambda path: url + path if url else path
    desc = ('Concrete English nouns of one to three syllables, none sounding like another common word, '
            'with ARPAbet pronunciations, themes, association themes and familiarity (zipf). '
            'Built for naming the parts of a system: ' + rules['rule'])
    ld = [{
        '@context': 'https://schema.org', '@type': 'WebApplication', 'name': 'Wordrobe',
        'description': 'Pick names that are real, short words nobody can mishear. '
                       'The first letter gives the kind, the syllable count gives the effect.',
        'applicationCategory': 'DeveloperApplication', 'operatingSystem': 'Any web browser',
        'isAccessibleForFree': True, 'license': 'https://opensource.org/licenses/MIT',
        'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
    }, {
        '@context': 'https://schema.org', '@type': 'Dataset', 'name': 'Wordrobe word pool',
        'description': f'{n_words:,} {desc[0].lower()}{desc[1:]}',
        'license': 'https://creativecommons.org/licenses/by-sa/4.0/', 'isAccessibleForFree': True,
        'keywords': ['naming', 'phonetics', 'pronunciation', 'ARPAbet', 'WordNet', 'word list'],
        'isBasedOn': ['https://github.com/cmusphinx/cmudict', 'https://wordnet.princeton.edu/',
                      'https://github.com/rspeer/wordfreq'],
        'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': abs_(f)}
                         for f in ('pool.json', 'ladders.json', 'rules.json')],
    }]
    if url:
        ld[0]['url'] = ld[1]['url'] = url
    lines = ['<!-- site: written by build_page.py -->']
    if url:
        lines += [f'<link rel="canonical" href="{html.escape(url)}">',
                  f'<meta property="og:url" content="{html.escape(url)}">',
                  f'<meta property="og:image" content="{html.escape(url)}preview.png">',
                  '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">']
    lines.append('<script type="application/ld+json">' + json.dumps(ld, separators=(',', ':')).replace('</', '<\\/') + '</script>')
    lines.append('<!-- /site -->')
    return '\n'.join(lines)


def llms_txt(url, n_words, rules):
    link = lambda f: (url or '') + f
    kinds = ', '.join(f'{v} {k}' for k, v in rules['codified']['first_letter_is_kind'].items())
    effects = ', '.join(f'{k} {v}' for k, v in rules['codified']['syllables_are_effect'].items())
    return f"""# Wordrobe

> Names for the parts of a system. {rules['rule']} The first letter gives the kind ({kinds}); the syllable count gives the effect ({effects}).

Pick names from the word pool, never invent them. Before using a name, check it against the clash rule: {rules['clash']}

## Rules

- [rules.json]({link('rules.json')}): the rule, the kind and effect codes, the clash rule, series patterns (ladder, set, run), themes, familiarity levels and how to ask.

## Data

- [pool.json]({link('pool.json')}): {n_words:,} words. Fields: word, theme, syllables, sounds (ARPAbet, stress removed), zipf (familiarity), assoc (association themes).
- [ladders.json]({link('ladders.json')}): words sharing their written and spoken start with rising syllables (Cab, Cabin, Cabinet).

## Licenses

- Word data CC BY-SA 4.0, from the CMU Pronouncing Dictionary, WordNet 3.0 and wordfreq: [NOTICE.txt]({link('NOTICE.txt')}).
- Code MIT: [LICENSE.txt]({link('LICENSE.txt')}).
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--site-url', help='public address of the page, ending in /; kept in the page for later runs')
    args = ap.parse_args()
    load = lambda name: json.load(open(os.path.join(HERE, name)))
    pool, ladders, rules = load('pool.json'), load('ladders.json'), load('rules.json')
    assoc = rules['associations']['themes']
    keys = [k for k, _ in GENERAL]

    rows = []
    for p in pool:
        t = keys.index(p['theme']) if p['theme'] else -1
        a = '.'.join(str(len(GENERAL) + assoc.index(x)) for x in p.get('assoc', []))
        row = f"{p['word']}|{t}|{p['syllables']}|{enc(p['sounds'])}|{round(p['zipf'] * 10)}"
        rows.append(row + (f'|{a}' if a else ''))

    ladders.sort(key=lambda r: r['kind'] != 'full')  # full ladders first, stable
    full = sum(r['kind'] == 'full' for r in ladders)
    lad = ';'.join(','.join(f'{w}:{s}:{enc(ph)}' for w, s, ph in zip(r['words'], r['syllables'], r['sounds']))
                   for r in ladders)

    labels = [l for _, l in GENERAL] + [x[0].upper() + x[1:] for x in assoc]
    path = os.path.join(HERE, 'index.html')
    page = open(path).read()
    page = replace_once(page, r'const POOL="[^"]*";', 'const POOL="' + ';'.join(rows) + '";')
    page = replace_once(page, r'const LAD="[^"]*";', 'const LAD="' + lad + '";')
    page = replace_once(page, r'const LADFULL=\d+;', f'const LADFULL={full};')
    page = replace_once(page, r'const THEMES=\[[^\]]*\];\s*const NGEN=\d+;',
                        'const THEMES=[' + ','.join(json.dumps(l) for l in labels) + f'];\nconst NGEN={len(GENERAL)};')
    url = args.site_url or (re.search(r'<link rel="canonical" href="([^"]+)">', page) or [None, None])[1]
    if url and not url.endswith('/'):
        url += '/'
    page = replace_once(page, r'<!-- site: written by build_page.py -->.*?<!-- /site -->',
                        site_block(url, len(rows), rules))
    page = replace_once(page, r'<span id="n-words">[\d,]+</span>', f'<span id="n-words">{len(rows):,}</span>')
    open(path, 'w').write(page)

    write = lambda name, text: open(os.path.join(HERE, name), 'w').write(text)
    write('llms.txt', llms_txt(url, len(rows), rules))
    write('robots.txt', 'User-agent: *\nAllow: /\n' + (f'Sitemap: {url}sitemap.xml\n' if url else ''))
    if url:
        today = datetime.date.today().isoformat()
        write('sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n'
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
              f'  <url><loc>{html.escape(url)}</loc><lastmod>{today}</lastmod></url>\n</urlset>\n')
    print(f'site: {url or "address not set (run with --site-url)"}')
    print(f'{len(rows)} words, {len(ladders)} ladders ({full} full), {len(GENERAL)} + {len(assoc)} themes -> {path}')


if __name__ == '__main__':
    main()
