"""The job "card" of tests.yml (`.github/scripts/card_line.py`; AGENTS.md rule 17, owner 2026-12-16: "I want more
breadcrumbs and the cards are the main one"). A pull request that changes the fit code or the fit studies, or adds
a row to OUTPUT_DECISIONS, COMPARISONS or UNCERTAINTY, names its step cards in a "card:" line, or says why it has
none. The required check "quick" waits on the job."""
import importlib.util
import os

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location('card_line', os.path.join(ROOT, '.github', 'scripts', 'card_line.py'))
card_line = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(card_line)

FIT = {'filename': 'lss_core/fitcore/fluorescence.py', 'patch': '@@ -1 +1 @@\n-a = 1\n+a = 2'}
STUDY = {'filename': 'fitstudies/scatter_ladder.py', 'patch': '+x = 1'}
ROW = '@@ -10,2 +10,3 @@\n | Old row | 0.10 |\n+| The pile-up correction\'s error | 0.10 \u2192 0.12 \u00b5s |\n'


def ledger(name, patch):
    return {'filename': 'docs/' + name, 'patch': patch}


def test_a_change_to_the_fit_code_or_a_study_needs_a_card_line():
    for f in (FIT, STUDY):
        ok, message = card_line.verdict([f], ['A description with no such line.', 'Fix the fit\n\nIts reasons.'])
        assert not ok
        assert f['filename'] in message and '"card: s72"' in message and 'card: none' in message
        assert 'rerun' in message


def test_the_line_may_be_in_the_description_or_a_commit_in_any_markup():
    for text in ('card: s72',
                 'Intro.\n\n- **card:** [s72](https://github.com/x/y/blob/main/trail/s72-escape.md), s73\n',
                 '`card: s74`',
                 '> Card: S70',
                 '**card**: s71, the L lines between the edges',
                 'private: 2 passed on 4fb796dc\r\ncard: s73\r\n'):
        ok, message = card_line.verdict([FIT], [text])
        assert ok, text
        assert message.startswith('The pull request names its step cards: card: ')
    ok, _ = card_line.verdict([FIT], ['', 'Fit: the scatter\'s columns\n\ncard: s73\n'])      # a commit's message
    assert ok


def test_card_none_needs_a_reason_of_a_few_words():
    assert card_line.verdict([FIT], ['card: none \u2014 a rename, no number moves'])[0]
    assert card_line.verdict([FIT], ['card: none - nothing worked out on data'])[0]
    for text in ('card: none', 'card: none.', 'card: none: n/a', 'card: none \u2014 refactor'):
        assert not card_line.verdict([FIT], [text])[0], text


def test_a_card_named_inside_a_sentence_is_not_the_line():
    assert not card_line.verdict([FIT], ['The card: s72 shows it.', 'See card s72 in the private repository.'])[0]
    assert not card_line.verdict([FIT], ['card: the one in the private repository'])[0]


def test_a_ledger_calls_for_the_line_only_when_a_row_is_added_or_changed():
    for name in ('OUTPUT_DECISIONS.md', 'COMPARISONS.md', 'UNCERTAINTY.md'):
        assert card_line.triggers([ledger(name, ROW)]) == [('docs/' + name, 'a row added or changed')]
        assert card_line.triggers([ledger(name, None)]), 'a diff too large for its patch counts as a row'
        assert card_line.triggers([ledger(name, '@@ -1 +1 @@\n-Old prose.\n+New prose.\n')]) == []
        assert card_line.triggers([ledger(name, '@@ -1 +1,2 @@\n+|---|---|\n+| :-- | --: |\n')]) == []
        assert card_line.triggers([ledger(name, '@@ -3 +3 @@\n-| a row |\n')]) == [], 'a removed row alone'
    assert card_line.verdict([ledger('OUTPUT_DECISIONS.md', ROW)], ['card: s70'])[0]


def test_other_changes_need_no_card_line():
    files = [{'filename': n, 'patch': '+| x |'} for n in
             ('docs/notes/2026-12-16-why-gidder-wrote-cards-late.md', 'mainwindow.py', 'tests/test_fitcore.py',
              'lss_core/pileup.py', 'docs/MANUAL_NOTES.md', 'AGENTS.md')]
    ok, message = card_line.verdict(files, [''])
    assert ok and message.startswith('No card line needed')


def test_the_paths_it_watches_exist():
    """A moved ledger or fit folder would switch the check off without a word: keep these in step."""
    for path in card_line.CODE + card_line.LEDGERS:
        assert os.path.exists(os.path.join(ROOT, path)), path


def test_the_required_check_waits_on_the_card_job():
    with open(os.path.join(ROOT, '.github', 'workflows', 'tests.yml'), encoding='utf-8') as f:
        jobs = yaml.safe_load(f)['jobs']
    card = jobs['card']
    assert "github.event_name == 'pull_request'" in card['if']
    assert card['permissions'] == {'contents': 'read', 'pull-requests': 'read'}
    run = ' '.join(step.get('run', '') for step in card['steps'])
    assert '.github/scripts/card_line.py' in run
    quick = jobs['quick']
    # the tier and documentation jobs since the owner's ruling of 2026-12-27 (tests/test_change_tier.py)
    assert set(quick['needs']) == {'changes', 'shard', 'docs', 'card'}
    check = ' '.join(step.get('run', '') for step in quick['steps'])
    assert 'needs.card.result' in check and 'skipped' in check and 'needs.shard.result' in check
