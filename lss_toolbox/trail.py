"""Step cards: an exploration's trail, checked and drawn as a flowchart with a figure at each step.

This is AGENTS.md rule 17, a trial (owner, 2026-12-09: "a decision flowchart for the development, with figures
at each step"; "what about when things are moving fast"). A trail is a folder of cards, one file per step, named
``sNN-<topic>.md`` (``s04-fit-every-scan.md``); the card's id is the part of the name before the first '-'. Each
card is a header, written as a study's summary header is (``lss_toolbox.studies.read_header``), with free text
below it:

    ---
    after: s03                 # the card(s) it came from, by id; none for the first
    date: 2026-12-08
    who: gidder
    question: Can Fit lines fit every real EXAFS scan?
    baby step: Fit all of them three ways and look at every page.
    data: real                 # real | synthetic | none (reading, a decision)
    why synthetic:             # with data: synthetic, why real data cannot answer it
    figures: figs/s04a-pages.png  # each figure labelled sNNa, sNNb, ...; its panels sNNa1, sNNa2, ...
    found: With the line named, every scan fits; six raise on empty points.
    decision: adopt ce931288   # next | adopt <commit> | drop | ask owner | open
    fork: no                   # yes: it starts machinery (a grid, a benchmark, a synthetic study, a framework)
    because:                   # for a fork: the real card that showed the simple way failing
    owner:                     # for a fork: the owner's answer
    source:                    # backfilled only: the record it was rebuilt from (a note, a commit, an issue)
    ---
    Musing, numbers, links.

``python -m lss_toolbox.trail <folder>`` checks the trail and draws it into that folder: ``flowchart.png``, each
card as a box with its first figure, and ``README.md``, the flowchart and then every card with its figures, which
GitHub shows when the folder is opened. The exit status is 1 when a check fails.

**A backfilled card** is one rebuilt later from a written record (a note, a study's summary, a commit, an issue
comment, a committed figure, the owner's quoted words) rather than written at the time. It names that record in
``source:``, is drawn marked "backfilled", and leaves empty what the record does not say.

**The checks** fail on these:
- an ``after`` that names no card, or a card that comes after itself;
- a synthetic card with no real card before it on its path ("real first"), or with no ``why synthetic``;
- a card adopted with no real card on its path, itself included (rule 16);
- a fork that names no real card before it as ``because``, or that other cards follow before the owner answered;
- a figure in the folder that no card names, and a figure a card names that is not there.

They list these, without failing: open cards (no decision yet), cards with data and no figure, and forks
waiting for the owner.
"""
import argparse
import os
import re
import sys
import textwrap
from dataclasses import dataclass, field

from lss_toolbox.studies import read_header

IMAGES = ('.png', '.jpg', '.jpeg', '.gif')
FLOWCHART = 'flowchart.png'
README = 'README.md'
KINDS = ('next', 'adopt', 'drop', 'ask', 'open')


@dataclass
class Card:
    id: str
    file: str
    fields: dict
    body: str = ''
    after: list = field(default_factory=list)
    figures: list = field(default_factory=list)

    def get(self, key):
        return self.fields.get(key, '')

    @property
    def data(self):
        """'real', 'synthetic', 'none', or what the card says when it is none of these."""
        return self.get('data').split()[0].lower() if self.get('data') else ''

    @property
    def kind(self):
        """The decision's kind: next, adopt, drop, ask (the owner) or open."""
        words = self.get('decision').lower().split()
        if not words:
            return 'open'
        return words[0] if words[0] in KINDS else 'next'

    @property
    def backfilled(self):
        """Rebuilt later from the record ``source`` names, not written when the step was taken."""
        return bool(self.get('source'))

    @property
    def fork(self):
        return self.get('fork').lower().startswith(('y', 'true'))


def _split(text):
    return [x.strip() for x in re.split(r'[,\s]+', text or '') if x.strip()]


def _sort_key(card_id):
    m = re.match(r'^(\D*)(\d+)(.*)$', card_id)
    return (m.group(1), int(m.group(2)), m.group(3)) if m else (card_id, -1, '')


def read_card(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        fields, body = read_header(f.read().lstrip('﻿'))
    # a comment after a value, as in the template ('data: real   # real | synthetic'), is not part of it
    fields = {k: v for k, v in ((k, re.sub(r'\s{2,}#\s.*$', '', v).strip()) for k, v in fields.items()) if v}
    name = os.path.basename(path)
    return Card(name[:-3].split('-', 1)[0], name, fields, body.strip(), _split(fields.get('after')),
                [x.strip() for x in fields.get('figures', '').split(',') if x.strip()])


def read_trail(folder):
    """The cards in ``folder``, in the order of their ids (s2 before s10)."""
    cards = []
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if name.lower().endswith('.md') and name != README and os.path.isfile(path):
            card = read_card(path)
            if card.get('question'):
                cards.append(card)
    return sorted(cards, key=lambda c: _sort_key(c.id))


def ancestors(cards):
    """{id: the ids before it on its paths}, and the ids found in a cycle."""
    by_id = {c.id: c for c in cards}
    memo, cycle = {}, set()

    def walk(cid, stack):
        if cid in memo:
            return memo[cid]
        if cid in stack:
            cycle.update(stack[stack.index(cid):])
            return set()
        out = set()
        for p in by_id[cid].after if cid in by_id else []:
            if p in by_id:
                out |= {p} | walk(p, stack + [cid])
        memo[cid] = out
        return out

    for c in cards:
        walk(c.id, [])
    return memo, cycle


def check(cards, folder):
    """[(level, card id or '', message)], level 'fail' or 'note', in the cards' order."""
    out = []
    by_id = {c.id: c for c in cards}
    before, cycle = ancestors(cards)
    children = {c.id: [d.id for d in cards if c.id in d.after] for c in cards}
    named = set()
    for c in cards:
        path = [c] + [by_id[a] for a in before.get(c.id, ())]
        real_before = [by_id[a] for a in before.get(c.id, ()) if by_id[a].data == 'real']
        for p in c.after:
            if p not in by_id:
                out.append(('fail', c.id, 'comes after %s, which is no card here' % p))
        if c.id in cycle:
            out.append(('fail', c.id, 'comes after itself'))
        if c.data == 'synthetic':
            if not real_before:
                out.append(('fail', c.id, 'synthetic before any real case on its path (real first)'))
            if not c.get('why synthetic'):
                out.append(('fail', c.id, 'synthetic, and does not say why real data cannot answer'))
        if c.kind == 'adopt' and not any(x.data == 'real' for x in path):
            out.append(('fail', c.id, 'adopted with no real card on its path (rule 16)'))
        if c.fork:
            because = c.get('because')
            if because not in by_id or by_id[because].data != 'real' or because not in before.get(c.id, ()):
                out.append(('fail', c.id, 'a fork without a real card before it that showed the simple way '
                                          'failing ("because")'))
            if not c.get('owner'):
                if children[c.id]:
                    out.append(('fail', c.id, 'a fork that %s followed before the owner answered'
                                % ', '.join(children[c.id])))
                else:
                    out.append(('note', c.id, 'a fork waiting for the owner'))
        for f in c.figures:
            named.add(os.path.normpath(f))
            if not os.path.isfile(os.path.join(folder, f)):
                out.append(('fail', c.id, 'names a figure that is not here: %s' % f))
        if not c.figures and c.data in ('real', 'synthetic'):
            out.append(('note', c.id, 'no figure'))
        if c.kind == 'open':
            out.append(('note', c.id, 'open: no decision yet'))
    for rel in _images(folder):
        if os.path.normpath(rel) not in named:
            out.append(('fail', '', 'a loose figure, on no card: %s' % rel))
    return out


def _images(folder):
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith('.'))
        for n in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, n), folder).replace(os.sep, '/')
            if n.lower().endswith(IMAGES) and rel != FLOWCHART:
                out.append(rel)
    return out


# ---------------------------------------------------------------- drawing

EDGE = {'real': '#2e7d32', 'synthetic': '#8d8d8d', 'none': '#4a6fa5'}
FILL = {'adopt': '#e3f2e1', 'drop': '#fbe3e1', 'ask': '#fdeccf', 'open': '#ffffff', 'next': '#f4f6f8'}
BOX_W, GAP_X, GAP_Y, THUMB_H, LINE, LANE_W = 3.3, 0.45, 0.55, 1.45, 0.155, 0.25      # inches


def _wrap(text, width, lines):
    out = textwrap.wrap(' '.join((text or '').split()), width) or ['']
    return out[:lines - 1] + [textwrap.shorten(' '.join(out[lines - 1:]), width, placeholder=' …')] \
        if len(out) > lines else out


def _layout(cards):
    """(place, chains): place[slot] = (row, x of its centre, inches about 0), where a slot is ('card', id), or
    ('lane', key) for a waypoint of an arrow that skips rows; chains[(parent, child)] = the lanes it runs
    through. Each card sits one row below the lowest card it came after; in each row, slots are ordered by the
    mean x of what they come from (a layered layout with waypoints, after Sugiyama et al. 1981), so that an
    arrow skipping a row runs in a lane of its own, not behind a card."""
    by_id = {c.id: c for c in cards}
    row = {}

    def depth(cid, seen=()):
        if cid not in row:
            ps = [p for p in by_id[cid].after if p in by_id and p not in seen]
            row[cid] = 1 + max((depth(p, seen + (cid,)) for p in ps), default=-1)
        return row[cid]

    for c in cards:
        depth(c.id)
    slots = {}
    for c in cards:
        slots.setdefault(row[c.id], []).append(('card', c.id))
    chains, up = {}, {}
    for c in cards:
        ups = []
        for p in c.after:
            if p not in by_id or p == c.id or row[c.id] <= row[p]:
                continue
            prev = ('card', p)
            keys = []
            for r in range(row[p] + 1, row[c.id]):
                k = ('lane', '%s>%s@%d' % (p, c.id, r))
                slots.setdefault(r, []).append(k)
                up[k] = [prev]
                keys.append(k)
                prev = k
            chains[(p, c.id)] = keys
            ups.append(prev)
        up[('card', c.id)] = ups
    place = {}
    for r in sorted(slots):
        def mean_x(k):
            xs = [place[u][1] for u in up.get(k, []) if u in place]
            return sum(xs) / len(xs) if xs else 0.0
        order = sorted(slots[r], key=lambda k: (mean_x(k), k[0] == 'lane', _sort_key(k[1])))
        widths = [BOX_W if k[0] == 'card' else LANE_W for k in order]
        total = sum(widths) + GAP_X * (len(order) - 1)
        x = -total / 2.0
        for k, w in zip(order, widths):
            place[k] = (r, x + w / 2.0)
            x += w + GAP_X
    return place, chains


def _card_lines(c, problems):
    head = textwrap.shorten('%s · %s · data: %s · %s' % (c.id, c.get('date') or '?', c.data or '?',
                                                         c.get('who') or '?'), 64, placeholder=' …')
    return (head, _wrap(c.get('question'), 46, 3), _wrap('found: ' + (c.get('found') or '—'), 52, 3),
            _wrap('→ ' + (c.get('decision') or 'open'), 52, 2),
            [line for m in problems for line in _wrap('! ' + m, 52, 2)])


def render_png(cards, folder, problems, title, out=None):
    """Draw the trail: a box per card (its question, its first figure, what was found and the decision), an
    arrow from each card to those that came after it. Returns the file written."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

    out = out or os.path.join(folder, FLOWCHART)
    place, chains = _layout(cards)
    per = {c.id: [m for lvl, cid, m in problems if cid == c.id and lvl == 'fail'] for c in cards}
    height = {}
    for c in cards:
        head, q, found, dec, probs = _card_lines(c, per[c.id])
        n = 1 + len(q) + len(found) + len(dec) + len(probs)
        has_image = bool(c.figures) and _first_image(c, folder) is not None
        height[c.id] = n * LINE + 0.35 + (THUMB_H + 0.1 if has_image else 0)
    rows = sorted({r for r, _ in place.values()})
    row_h = {r: max([height[k[1]] for k, (rr, _) in place.items() if rr == r and k[0] == 'card'] or [0.3])
             for r in rows}
    xs = [x for _, x in place.values()]
    W = max(max(xs) - min(xs) + BOX_W + 2 * GAP_X, 7.5)
    shift = W / 2.0 - (max(xs) + min(xs)) / 2.0
    y0, y = {}, 0.9
    for r in rows:
        y0[r] = y
        y += row_h[r] + GAP_Y
    total_h = y + 0.2
    fig = Figure(figsize=(W, total_h), dpi=90)
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(total_h, 0)
    ax.axis('off')
    ax.text(0.2, 0.32, title, fontsize=12, fontweight='bold', va='center')
    ax.text(0.2, 0.62, 'border: green real data, grey dashed synthetic, blue reading · fill: green adopted, red '
                       'dropped, orange asks the owner, white open · red lines: failed checks · orange arrows '
                       'leave a fork', fontsize=7, color='#555555', va='center')
    box = {}
    for c in cards:
        r, xc = place[('card', c.id)]
        box[c.id] = (shift + xc - BOX_W / 2.0, y0[r], BOX_W, height[c.id])
    fork = {c.id: c.fork for c in cards}
    order = {}
    for k, (r, xc) in place.items():
        order.setdefault(r, []).append((xc, k))
    rank = {k: i - (len(v) - 1) / 2.0 for v in order.values() for i, (_, k) in enumerate(sorted(v))}

    def gap_below(r, k):
        """The height of the gap under row r where the arrows from slot k run across, a little apart."""
        return y0[r] + row_h[r] + GAP_Y / 2.0 + max(-0.2, min(0.2, 0.17 * rank[k]))

    for c in cards:          # arrows under the boxes: down, across in the gap below the row, down; skipping rows
        x, y, w, h = box[c.id]                        # through their lanes
        for p in c.after:
            if (p, c.id) not in chains:
                continue
            px, py, pw, ph = box[p]
            rp = place[('card', p)][0]
            xa, ya = px + pw / 2, gap_below(rp, ('card', p))
            pts = [(xa, py + ph), (xa, ya)]
            for k in chains[(p, c.id)]:
                r, xc = place[k]
                xl = shift + xc
                pts += [(xl, ya)]
                ya = gap_below(r, k)
                pts += [(xl, ya)]
            pts += [(x + w / 2, ya), (x + w / 2, y)]
            colour = '#e08a00' if fork.get(p) else '#777777'
            ax.plot([q[0] for q in pts[:-1]], [q[1] for q in pts[:-1]], color=colour, lw=1.2, zorder=1,
                    solid_joinstyle='round')
            ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle='-|>', mutation_scale=12, color=colour,
                                         lw=1.2, zorder=1, shrinkA=0, shrinkB=0))
    for c in cards:
        x, y, w, h = box[c.id]
        edge = EDGE.get(c.data, '#4a6fa5')
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.08',
                                    fc=FILL.get(c.kind, '#f4f6f8'), ec='#c62828' if per[c.id] else edge,
                                    lw=2.2 if per[c.id] else 1.6, ls='--' if c.data == 'synthetic' else '-',
                                    zorder=2))
        head, q, found, dec, probs = _card_lines(c, per[c.id])
        ty = y + 0.2
        ax.text(x + 0.1, ty, head, fontsize=6.8, color='#555555', va='center', zorder=3)
        if c.fork:
            ax.text(x + w - 0.1, ty, 'FORK', fontsize=7, color='#e08a00', fontweight='bold', ha='right',
                    va='center', zorder=3)
        ty += LINE
        for line in q:
            ax.text(x + 0.1, ty, line, fontsize=8, fontweight='bold', va='center', zorder=3)
            ty += LINE
        img = _first_image(c, folder)
        if img is not None:
            ih, iw = img.shape[:2]
            tw, th = w - 0.2, THUMB_H
            s = min(tw / iw, th / ih)
            dw, dh = iw * s, ih * s
            left = x + (w - dw) / 2.0
            ax.imshow(img, extent=(left, left + dw, ty + 0.05 + dh, ty + 0.05), zorder=3, aspect='auto',
                      interpolation='antialiased')
            ty += THUMB_H + 0.1
        for line in found:
            ax.text(x + 0.1, ty, line, fontsize=7.2, va='center', zorder=3)
            ty += LINE
        for line in dec:
            ax.text(x + 0.1, ty, line, fontsize=7.4, fontweight='bold', color='#333333', va='center', zorder=3)
            ty += LINE
        for line in probs:
            ax.text(x + 0.1, ty, line, fontsize=7, color='#c62828', va='center', zorder=3)
            ty += LINE
        if c.backfilled:
            ax.text(x + w - 0.1, y + h - 0.12, 'backfilled', fontsize=6.5, color='#777777', style='italic',
                    ha='right', va='center', zorder=3)
    ax.set_xlim(0, W)
    ax.set_ylim(total_h, 0)
    fig.savefig(out, dpi=90, facecolor='white')
    return out


def _first_image(card, folder):
    import matplotlib.image as mpimg
    for f in card.figures:
        p = os.path.join(folder, f)
        if f.lower().endswith(IMAGES) and os.path.isfile(p):
            try:
                return mpimg.imread(p)
            except Exception:                       # a figure matplotlib cannot read is drawn without it
                return None
    return None


def render_markdown(cards, problems, title):
    """README.md: the flowchart, the checks, then every card with its figures and text."""
    fails = [p for p in problems if p[0] == 'fail']
    notes = [p for p in problems if p[0] == 'note']
    lines = ['# %s' % title, '',
             '<!-- Drawn by python -m lss_toolbox.trail from the cards in this folder: edit the cards, '
             'not this file. -->', '', '![The trail as a flowchart](%s)' % FLOWCHART, '']
    if fails or notes:
        lines.append('**Checks:** %d failed, %d to note.' % (len(fails), len(notes)))
        lines.append('')
        lines += ['- %s%s: %s' % (lvl, ' ' + cid if cid else '', m) for lvl, cid, m in fails + notes]
    else:
        lines.append('**Checks:** all passed.')
    for c in cards:
        lines += ['', '## %s · %s' % (c.id, c.get('question')), '']
        meta = [c.get('date'), c.get('who'), 'data: %s' % (c.data or '?')]
        if c.get('why synthetic'):
            meta[-1] += ' (why: %s)' % c.get('why synthetic')
        if c.after:
            meta.append('after ' + ', '.join(c.after))
        if c.backfilled:
            meta.append('backfilled from ' + c.get('source'))
        lines.append('*%s*' % ' · '.join(m for m in meta if m))
        lines.append('')
        for key, label in (('baby step', 'Smallest real check'), ('found', 'Found'), ('decision', 'Decision')):
            if c.get(key):
                lines.append('- **%s:** %s' % (label, c.get(key)))
        if c.fork:
            lines.append('- **Fork:** because %s; the owner: %s' % (c.get('because') or '?',
                                                                    c.get('owner') or 'not yet asked'))
        for f in c.figures:
            lines += ['', '![%s](%s)' % (os.path.basename(f), f)]
        if c.body:
            lines += ['', c.body]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m lss_toolbox.trail',
                                 description='Check a trail of step cards and draw it (AGENTS.md rule 17).')
    ap.add_argument('folder', help='the trail folder: sNN-<topic>.md cards and their figures')
    ap.add_argument('--title', help="the flowchart's title (default: the folder above the trail, and 'trail')")
    ap.add_argument('--check', action='store_true', help='check only; write nothing')
    a = ap.parse_args(argv)
    folder = os.path.abspath(a.folder)
    cards = read_trail(folder)
    if not cards:
        print('no cards in %s (sNN-<topic>.md files with a question)' % a.folder)
        return 1
    problems = check(cards, folder)
    for lvl, cid, m in problems:
        print('%-4s %-5s %s' % (lvl, cid, m))
    fails = sum(1 for p in problems if p[0] == 'fail')
    print('%d cards; %d failed checks, %d notes' % (len(cards), fails, len(problems) - fails))
    if not a.check:
        parent = os.path.basename(os.path.dirname(folder)) if os.path.basename(folder) == 'trail' else \
            os.path.basename(folder)
        title = a.title or '%s: the trail' % parent
        render_png(cards, folder, problems, title)
        with open(os.path.join(folder, README), 'w', encoding='utf-8', newline='\n') as f:
            f.write(render_markdown(cards, problems, title))
        print('drew %s and %s' % (os.path.join(a.folder, FLOWCHART), os.path.join(a.folder, README)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
