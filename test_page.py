#!/usr/bin/env python3
"""Browser test for index.html: drives the page in headless Chromium and checks what a user sees.

Usage: python3 test_page.py [path/to/index.html] [--preview]
  --preview  also save preview.png (1200x630), the image link previews show
Needs playwright with Chromium (pip install playwright; playwright install chromium).
Like generate.py, it runs outside the build container. Exits non-zero on the first failure.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))


def check(cond, what):
    if not cond:
        raise SystemExit(f'FAIL: {what}')
    print(f'ok   {what}')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    page_path = os.path.abspath(args[0] if args else os.path.join(HERE, 'index.html'))
    rules = json.load(open(os.path.join(HERE, 'rules.json')))
    n_themes = 15 + len(rules['associations']['themes'])
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        # What a crawler that runs no JavaScript sees.
        bare = browser.new_context(java_script_enabled=False).new_page()
        bare.goto('file://' + page_path)
        about = bare.inner_text('#about')
        check('first letter gives the kind' in about and 'holds 0 ' not in about, 'About section readable without JavaScript')
        check(len(bare.get_attribute('meta[name=description]', 'content') or '') > 80, 'meta description present')
        ld = json.loads(bare.inner_html('script[type="application/ld+json"]').replace('<\\/', '</'))
        check([x['@type'] for x in ld] == ['WebApplication', 'Dataset'], 'JSON-LD has WebApplication and Dataset')
        bare.context.close()

        ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
        ctx.grant_permissions(['clipboard-read', 'clipboard-write'])
        pg = ctx.new_page()
        pg.on('console', lambda m: m.type == 'error' and errors.append(m.text))
        pg.on('pageerror', lambda e: errors.append(str(e)))
        pg.goto('file://' + page_path)
        pg.wait_for_timeout(500)
        wait = lambda: pg.wait_for_timeout(150)

        check(pg.locator('#c-letters button').count() == 26, 'letter picker has A to Z')
        check(pg.locator('input[name=cth]').count() == n_themes, f'{n_themes} theme chips')

        # Names in use strike out sound-alikes everywhere.
        pg.fill('#used', 'atlas, west, npm, flash, log_sync')
        wait()
        used = pg.inner_text('#used-out')
        check('log' in used and 'sync' in used, 'compound name split into spoken parts')
        pg.click('#c-letters button[data-letter="N"]')
        wait()
        struck = pg.eval_on_selector_all('#c-list button.used', 'els => els.map(e => e.title)')
        check(any('west (in use)' in t for t in struck), 'a word sounding like "west" is struck out')

        # Pick and copy.
        btn = pg.locator('#c-list button:not(.used)').first
        word = btn.inner_text().split('\n')[0].rstrip('0123')
        btn.click()
        wait()
        pg.click('#copy')
        pg.wait_for_timeout(300)
        check(pg.evaluate('navigator.clipboard.readText()') == word, f'copy puts the pick ({word}) on the clipboard')

        # One theme on its own filters the list.
        pg.locator('input[name=cth]').evaluate_all('els => els.forEach(e => { if (e.checked) e.click() })')
        pg.locator('label:has-text("Art and signs")').click()
        pg.click('#c-letters button[data-letter="S"]')
        wait()
        check('Sketch' in pg.inner_text('#c-list'), 'Art and signs alone shows Sketch under S')
        pg.locator('input[name=cth]').evaluate_all('els => els.forEach(e => { if (!e.checked) e.click() })')

        # Search by letters, then by sound.
        pg.fill('#q', 'fs')
        wait()
        check('Fuselage' in pg.inner_text('#q-out'), 'letters "fs" find Fuselage')
        pg.select_option('#q-mode', 'sounds')
        for q in ('fone', 'f oh n', 'phone'):
            pg.fill('#q', q)
            wait()
            check(pg.inner_text('#q-heard') == 'Heard as: f · oh · n' and 'Telephone' in pg.inner_text('#q-out'),
                  f'sound search "{q}" is heard as f oh n and finds Telephone')
        pg.fill('#q', '')
        for s in ('s', 't', 'aw'):
            pg.click(f'#q-btns button[data-snd="{s}"]')
        check(pg.input_value('#q') == 's t aw' and 'Stall' in pg.inner_text('#q-out'), 'sound buttons build "s t aw"')
        pg.click('#q-back')
        check(pg.input_value('#q') == 's t', 'remove last sound')

        # Series patterns.
        for pat, expect in (('ladder', 'Fact'), ('set', 'Pick all'), ('run', 'Animals')):
            pg.select_option('#s-pat', pat)
            pg.wait_for_timeout(250)
            check(expect in pg.inner_text('#s-out'), f'series {pat} shows {expect}')

        pg.reload()
        pg.wait_for_timeout(500)
        check(pg.input_value('#used') == 'atlas, west, npm, flash, log_sync' and pg.input_value('#q-mode') == 'sounds',
              'settings survive a reload')

        if '--preview' in sys.argv:
            shot = browser.new_page(viewport={'width': 1200, 'height': 630})
            shot.goto('file://' + page_path)
            shot.wait_for_timeout(500)
            shot.screenshot(path=os.path.join(HERE, 'preview.png'))
            shot.close()
            print('wrote preview.png')

        # Narrow screen: nothing wider than the viewport.
        pg.set_viewport_size({'width': 390, 'height': 800})
        pg.wait_for_timeout(200)
        over = pg.evaluate('document.documentElement.scrollWidth - innerWidth')
        check(over <= 0, f'no sideways scrolling at 390 px (overflow {over} px)')

        browser.close()
    check(not errors, 'no console errors' + (': ' + '; '.join(errors) if errors else ''))


if __name__ == '__main__':
    main()
