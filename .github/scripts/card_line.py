"""Rule 17 (owner, 2026-12-16: "I want more breadcrumbs and the cards are the main one"): a pull request that
changes the fit code or the fit studies, or adds a row to OUTPUT_DECISIONS, COMPARISONS or UNCERTAINTY, names its
step cards in a line of its own, "card: s72" (several: "card: s72, s73"), or says why it has none,
"card: none - <why, in a few words>". The line may be in the pull request's description or in one of its commits.

Used by the job "card" of .github/workflows/tests.yml, which the required check "quick" waits on:

    python3 .github/scripts/card_line.py <owner/repo> <pull request number>     # GITHUB_TOKEN in the environment

It reads the pull request as it is now, so after its description is edited, rerunning the run's failed jobs is
enough: the four parts of the quick suite don't run again. Standard library only. Tested by tests/test_card_line.py.
"""
import json
import os
import re
import sys
import urllib.request

CODE = ('lss_core/fitcore/', 'fitstudies/')
LEDGERS = ('docs/OUTPUT_DECISIONS.md', 'docs/COMPARISONS.md', 'docs/UNCERTAINTY.md')
# a line of its own, perhaps in a list, a quote, bold or code: "card: s72", "- **card:** [s72](...), s73"
LINE = re.compile(r'^[ \t>*_`-]*card[*_`]*:[*_`]*[ \t]*(?P<rest>.*)$', re.I | re.M)
CARD = re.compile(r'\bs\d+\b', re.I)
NONE = re.compile(r'^[*_`]*none\b(?P<why>.*)$', re.I)
SEPARATOR = re.compile(r'^\|[\s|:-]*$')
WORDS_OF_A_REASON = 3


def adds_row(patch):
    """True when a ledger's diff adds or changes a table row. GitHub leaves out the patch of a large diff
    (None): that counts as a row."""
    if patch is None:
        return True
    for line in patch.splitlines():
        if line.startswith('+') and not line.startswith('+++'):
            text = line[1:].strip()
            if text.startswith('|') and not SEPARATOR.match(text):
                return True
    return False


def triggers(files):
    """[(path, why)] for the changed files that call for a card line; files as the pull request's files API gives
    them ({'filename', 'patch', ...})."""
    out = []
    for f in files:
        name = f.get('filename', '')
        if name.startswith(CODE):
            out.append((name, 'the fit code or a fit study'))
        elif name in LEDGERS and adds_row(f.get('patch')):
            out.append((name, 'a row added or changed'))
    return out


def card_line(texts):
    """The first good card line in texts (the description, then each commit's message), or None."""
    for text in texts:
        for m in LINE.finditer(text or ''):
            rest = m.group('rest').strip()
            none = NONE.match(rest)
            if none:
                if len(re.findall(r'\w+', none.group('why'))) >= WORDS_OF_A_REASON:
                    return 'card: ' + rest
            elif CARD.search(rest):
                return 'card: ' + rest
    return None


def verdict(files, texts):
    """(ok, message) for a pull request's changed files and its texts."""
    why = triggers(files)
    if not why:
        return True, 'No card line needed: the fit code, the fit studies and the ledgers\' rows are unchanged.'
    line = card_line(texts)
    if line:
        return True, 'The pull request names its step cards: %s' % line
    listed = '\n'.join('  %s: %s' % (name, reason) for name, reason in why[:20])
    more = '\n  ... and %d more' % (len(why) - 20) if len(why) > 20 else ''
    return False, (
        'This pull request changes the fit code, a fit study or a ledger\'s rows (AGENTS.md rule 17):\n%s%s\n'
        'Name its step cards in a line of its own, in the description or a commit: "card: s72" (several: '
        '"card: s72, s73"). A change with nothing worked out on data says why: "card: none - <why, in a few '
        'words>". Then rerun this run\'s failed jobs; the four parts of the quick suite don\'t run again.'
        % (listed, more))


def _get(path, token):
    headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
               'User-Agent': 'lss-reader2-card-line'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request('https://api.github.com' + path, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def _pages(path, token):
    out, page = [], 1
    while True:
        batch = _get('%s?per_page=100&page=%d' % (path, page), token)
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def main(argv):
    repo, number = argv[1], int(argv[2])
    token = os.environ.get('GITHUB_TOKEN', '')
    base = '/repos/%s/pulls/%d' % (repo, number)
    pr = _get(base, token)
    files = _pages(base + '/files', token)
    commits = _pages(base + '/commits', token)
    ok, message = verdict(files, [pr.get('body') or ''] + [c['commit']['message'] for c in commits])
    print(message)
    if not ok:
        print('::error title=No card line (AGENTS.md rule 17)::Name the step cards in a line "card: s72", or '
              '"card: none - <why>", in the description or a commit, then rerun the failed jobs.')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
