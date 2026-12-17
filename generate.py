#!/usr/bin/env python3
"""Generate the naming word pool, ladders and rules.

Rule: every name is a real, short word that cannot be heard as another.
Codified like NATO reporting names: the first letter gives the kind, the
syllable count gives the effect (1 read only, 2 changes things, 3
destructive or reaches outside).

Outputs, written next to this script unless --out is given:
  pool.json     concrete nouns: word, theme, syllables, sounds, zipf, assoc
  ladders.json  same word with rising syllables (Cab, Cabin, Cabinet)
  rules.json    the rules and series patterns, for people and agents

Needs: cmudict, wordfreq, nltk (WordNet corpus is fetched on first run).

To refresh the Wordrobe page after changing this script:
  python3 generate.py      # pool.json, ladders.json, rules.json
  python3 build_page.py    # embeds them into index.html
  python3 test_page.py     # checks the page in headless Chromium
Data licenses: see NOTICE.txt; code: MIT, see LICENSE.txt.
"""
import argparse
import json
import os
import re

import cmudict
import nltk
import wordfreq

HERE = os.path.dirname(os.path.abspath(__file__))

# General themes, by WordNet ancestor of a word's first physical meaning; the
# first match in this order wins. Words with no physical meaning among their
# first two noun senses are left out: names should be things you can picture.
THEMES = [
    ('animal', ['animal.n.01']),
    ('plant', ['plant.n.02', 'plant_part.n.01', 'fungus.n.01', 'alga.n.01']),
    ('food', ['food.n.01', 'food.n.02', 'beverage.n.01']),
    ('vehicle', ['conveyance.n.03', 'vehicle.n.01', 'craft.n.02']),
    ('clothing', ['clothing.n.01', 'headdress.n.01', 'footwear.n.01', 'jewelry.n.01']),
    ('furniture', ['furnishing.n.02', 'furniture.n.01']),
    ('container', ['container.n.01', 'vessel.n.03']),
    ('building', ['structure.n.01', 'building.n.01', 'facility.n.01', 'road.n.01']),
    ('tool', ['device.n.01', 'tool.n.01', 'implement.n.01', 'equipment.n.01', 'instrument.n.01']),
    ('material', ['substance.n.01', 'substance.n.07', 'material.n.01', 'matter.n.03']),
    ('nature', ['geological_formation.n.01', 'body_of_water.n.01', 'celestial_body.n.01', 'land.n.04',
                'natural_elevation.n.01', 'atmospheric_phenomenon.n.01', 'weather.n.01', 'fire.n.01',
                'precipitation.n.03', 'natural_object.n.01', 'particle.n.02']),
    ('art', ['creation.n.02', 'representation.n.02', 'decoration.n.01', 'design.n.04']),
    ('covering', ['covering.n.02', 'fabric.n.01']),
    ('way', ['way.n.06', 'passage.n.03']),
    ('object', ['artifact.n.01', 'whole.n.02']),
]
# WordNet files: a word's first noun sense must come from one of these, which
# keeps out people, places, writings and ideas.
LEXNAMES = {'noun.animal', 'noun.plant', 'noun.artifact', 'noun.substance', 'noun.food', 'noun.object',
            'noun.phenomenon', 'noun.shape'}
PHYSICAL = ['object.n.01', 'thing.n.12', 'substance.n.01', 'matter.n.03', 'atmospheric_phenomenon.n.01',
            'cloud.n.01', 'light.n.01', 'optical_phenomenon.n.01', 'geological_phenomenon.n.01',
            'atmospheric_electricity.n.01',
            'weather.n.01', 'fire.n.01', 'precipitation.n.03', 'food.n.01', 'food.n.02']

# Crude, drug, body, death and religious words: never names.
BLOCK = set('''cock ass bitch pussy dick tit tits booby boob faggot fag coon dyke chink crack meth
heroin cocaine coke dope smack weed pot joint bong condom dildo tampon noose swastika spic gook jap
kike wetback hooker whore slut rape anus penis vagina scrotum dong knob shaft prick butt crap turd
piss shit fart bum hump screw sperm semen diaper toilet urine feces dung manure vomit corpse coffin
casket gallows guillotine fetus female male nude naked clothes placenta synagogue mosque church
temple cathedral chapel shrine altar crucifix bible koran cunt fuck fucker damn hell bastard slave
slavery nazi terror terrorist terrorism kill killer murder murderer rapist bomb bomber suicide drug
drugs cannabis marijuana opium narcotic porn sex sexy sexual gay lesbian racist racism jihad cancer death dead die dying bully
bullying hate hatred abuse abuser victim weapon gun guns assault prison prisoner crime criminal
bullshit punish punishment refugee refuge scandal scandalous girlfriend boyfriend daddy yellowish
divergent chad mike maria benjamin spam python sup mogul crotch rosary incision roulette cola murphy
benny timothy brent clarence toby anime mankind footage stuff remains bot android drone gig must
shoulder head lip honesty galaxy china geneva charlotte manhattan danish argentine elves horseback
adjunct inversion scraping binary requisite bonanza champaign xerox scrabble joss sham calculus
carcass crux catheter hepatic gunpoint pathogen parasite hookup rump snippet byproduct output standby
import loading stripper shotgun
lingerie thong bra nipple master mistress poison toxin tobacco cigarette cigar nicotine'''.split())

# Function words and fragments that make poor ladder roots.
LADDER_SKIP = set('''off out after own care pro sub sup imp aft gal pub men teen fell ling rand stud
opt end dip rim bill hope thank urge faith grace force numb flat bit prop'''.split())

# Association themes: word families a domain already uses (knots for network
# nodes, cloud names for cloud services). Hand-picked from existing naming
# standards; each word still has to pass the length, syllable, blocklist and
# sound-alike rules. Known in their field, so they skip the familiarity floor.
ASSOC = {
    'network: knots': """bowline hitch bend splice reef knot sheepshank slipknot lanyard becket bight toggle
        lariat cleat clove halyard hawser overhand""",
    'network: webs and spiders': """spider web weaver recluse huntsman orb gossamer silk strand thread mesh
        net seine trawl snare skein spinneret cobweb tarantula""",
    'cloud: cloud names': """cirrus cumulus stratus nimbus fractus incus arcus velum pileus mammatus
        humilis congestus virga fog mist haze billow""",
    'cloud: weather': """squall gale gust breeze drizzle monsoon zephyr mistral chinook tempest flurry
        deluge downpour cyclone typhoon hurricane tornado blizzard hail sleet thaw frost dew rime""",
    'storage: vessels': """cask keg urn vat jar crock silo vault coffer chest crate hopper bin trough
        cistern reservoir barrel hamper locker satchel pouch amphora larder granary cellar""",
    'data flow: water': """creek brook rill stream delta fjord channel canal sluice weir dam spillway
        confluence eddy rapids cascade torrent tide ford inlet estuary""",
    'security: forts and locks': """bastion rampart parapet moat bailey redoubt palisade portcullis drawbridge
        citadel bulwark stockade turret padlock latch bolt deadbolt hasp warden sentry garrison""",
    'timing: timepieces': """sundial hourglass metronome gnomon pendulum escapement ticker clock chime bell
        timer stopwatch almanac calendar chronometer""",
    'messaging: signals': """beacon flare semaphore herald courier pigeon raven envoy bugle horn siren
        pennant banner telegraph dispatch carrier relay gong""",
    'compute: workshop': """anvil forge kiln crucible lathe loom mill furnace bellows foundry vise smelter""",
    'monitoring: lookouts': """lens prism periscope lookout sentinel watchtower spyglass telescope lantern
        searchlight tripwire scout picket""",
    'testing: lab bench': """swab probe slide petri assay litmus pipette beaker dropper stopper tongs cohort
        reagent sample specimen centrifuge vial flask syringe dish funnel placebo lancet ampoule cuvette
        burette""",
    'telemetry: bedside monitor': """pulse drip chart bleep trace scan tempo alarm pager rhythm holter sonogram
        heartbeat monitor ultrasound cuff beacon sonar clip electrode patch ward""",
    'diagnosis: clinic': """triage scope reflex splint sling gauze clamp stent shunt scalpel suture tonic
        salve cortex retina pupil plasma crutch forceps tweezers endoscope platelet marrow cornea serum
        remedy clinic lozenge inhaler implant marker pill capsule tablet dose vaccine bandage plaster
        stitch gurney stretcher iris otoscope cannula curette trocar speculum""",
}
# Pronunciations the CMU dictionary lacks (ARPAbet).
EXTRA_PRON = {
    'cumulus': 'K Y UW1 M Y AH0 L AH0 S', 'fractus': 'F R AE1 K T AH0 S', 'incus': 'IH1 NG K AH0 S',
    'arcus': 'AA1 R K AH0 S', 'velum': 'V IY1 L AH0 M', 'pileus': 'P IH1 L IY0 AH0 S',
    'mammatus': 'M AE0 M EY1 T AH0 S', 'humilis': 'HH Y UW1 M IH0 L IH0 S',
    'congestus': 'K AH0 N JH EH1 S T AH0 S', 'sheepshank': 'SH IY1 P SH AE2 NG K',
    'slipknot': 'S L IH1 P N AA2 T', 'halyard': 'HH AE1 L Y ER0 D', 'overhand': 'OW1 V ER0 HH AE2 N D',
    'hawser': 'HH AO1 Z ER0', 'trawl': 'T R AO1 L', 'spinneret': 'S P IH2 N ER0 EH1 T',
    'satchel': 'S AE1 CH AH0 L', 'granary': 'G R EY1 N ER0 IY0', 'portcullis': 'P AO0 R T K AH1 L AH0 S',
    'hasp': 'HH AE1 S P', 'metronome': 'M EH1 T R AH0 N OW2 M', 'gnomon': 'N OW1 M AA0 N',
    'semaphore': 'S EH1 M AH0 F AO2 R', 'watchtower': 'W AA1 CH T AW2 ER0', 'tripwire': 'T R IH1 P W AY2 R',
    'ampoule': 'AE1 M P UW2 L', 'cuvette': 'K Y UW0 V EH1 T', 'burette': 'B Y UH0 R EH1 T',
    'otoscope': 'OW1 T AH0 S K OW2 P', 'cannula': 'K AE1 N Y AH0 L AH0', 'curette': 'K Y UH0 R EH1 T',
    'trocar': 'T R OW1 K AA2 R', 'speculum': 'S P EH1 K Y AH0 L AH0 M',
}
# Kinds WordNet gets wrong for the sense people hear: None keeps the word out of the general pool.
THEME_FIX = {'lancet': 'tool', 'stretcher': 'vehicle', 'medic': None}
ASSOC_MIN_ZIPF = 1.5    # must still be a word people use
# Words WordNet leaves out but that a name must still not sound like.
FUNCTION_WORDS = set('''i me my we our you your he him his she her it its they them their what which who
whom this that these those am is are was were be been being have has had do does did a an the and but
if or because as until while of at by for with about against between into through during before after
above below to from up down in out on off over under again further then once here there when where why
how all any both each few more most other some such no nor not only own same so than too very can will
just should now oh ah yeah'''.split())
POOL_MIN_ZIPF = 3.0    # recognisable
LADDER_MIN_ZIPF = 3.2
HOMOPHONE_MIN_ZIPF = 2.8


def sounds(pron):
    return ' '.join(re.sub(r'\d', '', p) for p in pron)


def syllables(pron):
    return sum(1 for p in pron if p[-1].isdigit())


def lowercase_lemma(word, synsets):
    return any(word in [l for l in s.lemma_names() if l == l.lower()] for s in synsets)


def build(out):
    try:
        wn_ok = nltk.data.find('corpora/wordnet')
    except LookupError:
        wn_ok = None
    if not wn_ok:
        nltk.download('wordnet', quiet=True)
    from nltk.corpus import wordnet as wn

    d = cmudict.dict()
    zipf = lambda w: wordfreq.zipf_frequency(w, 'en')

    anc = [(t, [wn.synset(x) for x in xs]) for t, xs in THEMES]
    phys = [wn.synset(x) for x in PHYSICAL]

    def classify(senses):
        for sense in senses:
            up = {h for path in sense.hypernym_paths() for h in path}
            if not any(x in up for x in phys):
                continue
            for theme, xs in anc:
                if any(x in up for x in xs):
                    return theme
            # Natural things WordNet files elsewhere (marsh, river, smoke) and made places (farm, studio).
            # Pieces (chip, scrap) are objects; abstract places (opening, track) are left out.
            if any(wn.synset(x) in up for x in ('part.n.02', 'part.n.03')):
                return 'object'
            if sense.lexname() in ('noun.object', 'noun.phenomenon') and wn.synset('location.n.01') not in up \
                    and wn.synset('inessential.n.01') not in up:
                return 'nature'
            if sense.lexname() == 'noun.artifact' and wn.synset('location.n.01') in up:
                return 'building'
        return None

    homophones = {}
    for w, prons in d.items():
        if w.isalpha() and zipf(w) >= HOMOPHONE_MIN_ZIPF:
            homophones.setdefault(sounds(prons[0]), set()).add(w)
    # Strict for generated words: a name sound-alike also rules a word out,
    # which keeps words read mostly as names (john, billy) out of the pool.
    sounds_like_other = lambda w, s: any(x != w for x in homophones.get(s, ()))

    # Hand-picked association words are known nouns, so only real words count
    # against them: web may sound like Webb, but knot is heard as not.
    def real_word(w):
        if w in FUNCTION_WORDS:
            return True
        base = wn.morphy(w) or w
        return lowercase_lemma(base, wn.synsets(base))
    sounds_like_word = lambda w, s: any(x != w and real_word(x) for x in homophones.get(s, ()))

    # Pool: real concrete nouns, 1-3 syllables.
    pool = []
    for w, prons in d.items():
        if not (w.isalpha() and w.islower() and 3 <= len(w) <= 9) or w in BLOCK:
            continue
        f = zipf(w)
        if f < POOL_MIN_ZIPF:
            continue
        nouns = wn.synsets(w, 'n')
        if not nouns or wn.morphy(w, 'n') != w:
            continue
        if w.endswith('s') and w[:-1] in d and wn.synsets(w[:-1], 'n'):
            continue  # plural
        if not lowercase_lemma(w, nouns):
            continue  # name or acronym
        other = [s for s in wn.synsets(w) if s.pos() != 'n']
        n_count = sum(l.count() for s in nouns for l in s.lemmas() if l.name() == w)
        o_count = sum(l.count() for s in other for l in s.lemmas() if l.name() == w)
        if o_count > n_count or (n_count == 0 and o_count == 0 and len(other) > len(nouns)):
            continue  # mainly not a noun
        if nouns[0].lexname() not in LEXNAMES:
            continue
        theme = classify([n for n in nouns[:2] if n.lexname() in LEXNAMES])
        theme = THEME_FIX.get(w, theme)
        sy = syllables(prons[0])
        s = sounds(prons[0])
        if not theme or not 1 <= sy <= 3 or sounds_like_other(w, s):
            continue
        pool.append({'word': w, 'theme': theme, 'syllables': sy, 'sounds': s, 'zipf': round(f, 1)})
    # Association themes: tag pool words, add the rest.
    by_word = {x['word']: x for x in pool}
    dropped = []
    for theme, words in ASSOC.items():
        for w in words.split():
            if w in by_word:
                by_word[w].setdefault('assoc', []).append(theme)
                continue
            pron = d[w][0] if w in d else EXTRA_PRON.get(w, '').split()
            f = zipf(w)
            why = ('no pronunciation' if not pron else 'blocked' if w in BLOCK
                   else 'not 3-10 letters' if not 3 <= len(w) <= 10
                   else f'{syllables(pron)} syllables' if not 1 <= syllables(pron) <= 3
                   else f'rare (zipf {f:.1f})' if f < ASSOC_MIN_ZIPF
                   else 'sounds like another word' if sounds_like_word(w, sounds(pron)) else '')
            if why:
                dropped.append(f'{w} ({theme}): {why}')
                continue
            by_word[w] = {'word': w, 'theme': None, 'syllables': syllables(pron), 'sounds': sounds(pron),
                          'zipf': round(f, 1), 'assoc': [theme]}
            pool.append(by_word[w])
    pool.sort(key=lambda x: (-x['zipf'], x['word']))

    # Ladders: any common word, sharing written and spoken start.
    broad = []
    for w, prons in d.items():
        if not (w.isalpha() and w.islower() and 3 <= len(w) <= 11) or w in BLOCK:
            continue
        f = zipf(w)
        if f < LADDER_MIN_ZIPF:
            continue
        syn = wn.synsets(w)
        if not syn or not lowercase_lemma(w, syn):
            continue
        if w.endswith('s') and w[:-1] in d:
            continue
        s = sounds(prons[0])
        sy = syllables(prons[0])
        if not 1 <= sy <= 3 or sounds_like_other(w, s):
            continue
        if re.search(r'(ly|ing|ed|ness)$', w) or w in LADDER_SKIP:
            continue
        broad.append({'word': w, 'syllables': sy, 'sounds': s, 'zipf': f, 'noun': bool(wn.synsets(w, 'n'))})
    by = {k: [x for x in broad if x['syllables'] == k] for k in (1, 2, 3)}
    # Compare whole sounds: 'N' must not match the start of 'NG'.
    grows = lambda a, b: b['word'].startswith(a['word']) and (b['sounds'] + ' ').startswith(a['sounds'] + ' ')
    step = lambda *xs: {'words': [x['word'] for x in xs], 'syllables': [x['syllables'] for x in xs],
                        'sounds': [x['sounds'] for x in xs], 'zipf_min': round(min(x['zipf'] for x in xs), 1)}
    full, pairs = [], []
    for a in by[1]:
        for b in by[2]:
            if not grows(a, b):
                continue
            cs = [c for c in by[3] if grows(b, c)]
            for c in cs:
                if sum((a['noun'], b['noun'], c['noun'])) >= 2:
                    full.append({'kind': 'full', **step(a, b, c)})
            if not cs and a['noun'] and b['noun']:
                pairs.append({'kind': 'pair', **step(a, b)})
    tops = {f['words'][1] for f in full}
    for b in by[2]:
        for c in by[3]:
            if grows(b, c) and b['noun'] and c['noun'] and b['word'] not in tops:
                pairs.append({'kind': 'pair', **step(b, c)})
    full.sort(key=lambda x: (-x['zipf_min'], x['words']))
    pairs.sort(key=lambda x: (-x['zipf_min'], x['words']))
    ladders = full + pairs

    rules = {
        'rule': 'Every name is a real, short word that cannot be heard as another.',
        'codified': {
            'first_letter_is_kind': {'command': 'C', 'tool or API call': 'T', 'service': 'S', 'role': 'R',
                                     'document': 'D', 'event': 'E', 'policy': 'P'},
            'syllables_are_effect': {'1': 'read only', '2': 'changes things', '3': 'destructive or reaches outside'},
            'letters_note': 'Letters are fixed: one letter per kind, so each kind draws its own words. Themes filter every kind alike.',
            'origin': 'NATO reporting names (ASCC): first letter is the category, syllable count the engine type.'},
        'clash': 'Two names clash when their sounds (ARPAbet, stress removed) differ by at most one sound '
                 'changed, added or removed. Exact sound-alikes of other common words are already excluded.',
        'series': {
            'ladder': 'Words sharing their written and spoken start, each adding syllables (Cab, Cabin, Cabinet). '
                      'For tiers such as network nodes; syllables then mean tier, not effect. Data: ladders.json.',
            'set': 'N words with the same first letter and syllable count, none clashing with each other or with '
                   'names in use, optionally one theme. For peers such as services. Data: pool.json.',
            'run': 'One theme, one word per letter in alphabet order from a start letter, optionally one syllable '
                   'count, letters with no word skipped. For numbered instances. Data: pool.json.'},
        'associations': {'themes': list(ASSOC),
                         'meaning': 'Word families a domain already uses: knots for network nodes, cloud names '
                                    'for cloud services, vessels for storage. pool.json lists them per word under '
                                    '"assoc"; words that are only there have theme null.',
                         'familiarity': f'Known in their field, so any familiarity setting shows them (zipf >= {ASSOC_MIN_ZIPF}).'},
        'familiarity': {'everyday': 4.0, 'familiar': 3.5, 'rarer': 3.0},
        'how_to_ask': 'State the pattern (ladder, set or run), the letter, syllable count, size or length, any theme, '
                      'and the names already in use. Check every chosen name against the clash rule.'}

    def dump(name, rows):
        with open(os.path.join(out, name), 'w') as fh:
            fh.write('[\n' + ',\n'.join(json.dumps(r) for r in rows) + '\n]\n')
    dump('pool.json', pool)
    dump('ladders.json', ladders)
    with open(os.path.join(out, 'rules.json'), 'w') as fh:
        json.dump(rules, fh, indent=1)
        fh.write('\n')
    print(f'pool {len(pool)}, ladders {len(full)} full + {len(pairs)} pairs -> {out}')
    for line in dropped:
        print('  association word left out:', line)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--out', default=HERE, help='output directory (default: next to this script)')
    build(ap.parse_args().out)
