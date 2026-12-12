"""Step cards (lss_toolbox.trail, AGENTS.md rule 17, a trial): reading a trail, its checks, its flowchart and
README, and its tab in the Studies window."""
import os

import numpy as np
import pytest

from lss_toolbox import studies, trail


def _png(path, shape=(40, 60)):
    import matplotlib.image as mpimg
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    mpimg.imsave(str(path), np.random.default_rng(0).random(shape))


def _card(folder, name, **fields):
    folder.mkdir(parents=True, exist_ok=True)
    lines = ['---'] + ['%s: %s' % (k.replace('_', ' '), v) for k, v in fields.items()] + ['---', '', 'Musing.']
    (folder / name).write_text('\n'.join(lines) + '\n', encoding='utf-8')


def _good(folder):
    """Real first, a synthetic step with its reason, an adoption with real data on its path, a fork the owner
    answered, and one open card."""
    for n in 'abc':
        _png(folder / 'figs' / ('%s.png' % n))
    _card(folder, 's1-first-real-case.md', date='2026-12-09', who='gidder', question='Does one real scan fit?',
          baby_step='Fit one real scan and plot its residuals.', data='real   # real | synthetic | none',
          figures='figs/a.png', found='The centre moves along the scan.', decision='next')
    _card(folder, 's2-why.md', after='s1', question='Is it the count rate?', data='synthetic',
          why_synthetic='only there is the true centre known', figures='figs/b.png',
          found='A rate shift of the size seen.', decision='next')
    _card(folder, 's3-free-centre.md', after='s2', question='Free the centre along the scan?', data='real',
          figures='figs/c.png', found='The residuals are flat.', decision='adopt abc1234')
    _card(folder, 's4-grid.md', after='s3', question='A grid over every option?', data='none', fork='yes',
          because='s1', owner='no, too fancy', decision='drop')
    _card(folder, 's10-later.md', after='s3', question='What next?', data='none')
    (folder / 'README.md').write_text('# drawn before\n', encoding='utf-8')
    (folder / 'notes.md').write_text('Not a card: no header with a question.\n', encoding='utf-8')
    return folder


def test_a_trail_is_read_in_the_order_of_its_ids_with_its_fields(tmp_path):
    cards = trail.read_trail(str(_good(tmp_path / 'trail')))
    assert [c.id for c in cards] == ['s1', 's2', 's3', 's4', 's10']
    s1, s2, s3, s4, s10 = cards
    assert s1.data == 'real' and s1.get('data') == 'real'          # the template's comment is not part of it
    assert s1.get('baby step') == 'Fit one real scan and plot its residuals.' and s1.figures == ['figs/a.png']
    assert s2.after == ['s1'] and s2.get('why synthetic') == 'only there is the true centre known'
    assert [c.kind for c in cards] == ['next', 'next', 'adopt', 'drop', 'open']
    assert s4.fork and not s3.fork and s1.body == 'Musing.'


def test_a_good_trail_passes_and_lists_its_open_card(tmp_path):
    folder = _good(tmp_path / 'trail')
    problems = trail.check(trail.read_trail(str(folder)), str(folder))
    assert [p for p in problems if p[0] == 'fail'] == []
    assert problems == [('note', 's10', 'open: no decision yet')]


def test_each_check_fails_where_it_should(tmp_path):
    f = tmp_path / 'trail'
    _png(f / 'figs' / 'loose.png')
    _card(f, 's1-synthetic-first.md', question='Grid first?', data='synthetic', decision='next')
    _card(f, 's2-adopt.md', after='s1', question='Adopt it?', data='none', decision='adopt 123')
    _card(f, 's3-lost.md', after='s9', question='After what?', data='none', decision='next')
    _card(f, 's4-fork.md', after='s2', question='Build a framework?', data='none', fork='yes', decision='next')
    _card(f, 's5-after-fork.md', after='s4', question='Its first part?', data='real', figures='figs/missing.png',
          decision='next')
    _card(f, 's6-loop.md', after='s7', question='A?', data='none', decision='next')
    _card(f, 's7-loop.md', after='s6', question='B?', data='none', decision='next')
    _card(f, 's8-asks.md', after='s5', question='A benchmark?', data='none', fork='yes', because='s5',
          decision='ask owner')
    got = trail.check(trail.read_trail(str(f)), str(f))
    fails = {(cid, m.split(' (')[0].split(':')[0]) for lvl, cid, m in got if lvl == 'fail'}
    assert fails == {
        ('s1', 'synthetic before any real case on its path'),
        ('s1', 'synthetic, and does not say why real data cannot answer'),
        ('s2', 'adopted with no real card on its path'),
        ('s3', 'comes after s9, which is no card here'),
        ('s4', 'a fork without a real card before it that showed the simple way failing'),
        ('s4', 'a fork that s5 followed before the owner answered'),
        ('s5', 'names a figure that is not here'),
        ('s6', 'comes after itself'), ('s7', 'comes after itself'),
        ('', 'a loose figure, on no card')}
    assert ('note', 's8', 'a fork waiting for the owner') in got and ('note', 's5', 'no figure') not in got


def test_the_command_draws_the_flowchart_and_the_readme(tmp_path, capsys):
    import matplotlib.image as mpimg
    folder = _good(tmp_path / 'study' / 'trail')
    assert trail.main([str(folder)]) == 0
    png = mpimg.imread(str(folder / trail.FLOWCHART))
    assert png.shape[0] > 900 and png.shape[1] > 600          # five cards in four rows, two side by side
    text = (folder / trail.README).read_text(encoding='utf-8')
    assert text.startswith('# study: step cards\n') and '![The cards as a flowchart](flowchart.png)' in text
    assert '**Checks:** 0 failed, 1 to note.' in text and '- note s10: open: no decision yet' in text
    for q in ('Does one real scan fit?', 'Is it the count rate?', 'A grid over every option?'):
        assert '· %s' % q in text
    assert '![a.png](figs/a.png)' in text and '- **Fork:** because s1; the owner: no, too fancy' in text
    assert trail.main([str(folder)]) == 0                    # its own flowchart is no loose figure
    assert 'drew ' in capsys.readouterr().out


def test_a_backfilled_card_names_its_record_and_is_marked(tmp_path):
    folder = _good(tmp_path / 'trail')
    _card(folder, 's11-rebuilt.md', after='s3', question='What did the note say?', data='none',
          source='docs/notes/2026-12-08-x.md', decision='next')
    cards = trail.read_trail(str(folder))
    assert [c.backfilled for c in cards] == [False] * 5 + [True]
    assert trail.main([str(folder)]) == 0
    assert '· after s3 · backfilled from docs/notes/2026-12-08-x.md*' in (folder / trail.README).read_text(
        encoding='utf-8')


def test_the_command_fails_on_a_bad_trail_and_checks_without_drawing(tmp_path):
    folder = tmp_path / 'trail'
    _card(folder, 's1-x.md', question='Synthetic first?', data='synthetic', decision='adopt')
    assert trail.main([str(folder), '--check']) == 1
    assert sorted(os.listdir(str(folder))) == ['s1-x.md']
    (tmp_path / 'empty').mkdir()
    assert trail.main([str(tmp_path / 'empty')]) == 2          # no cards


def test_without_matplotlib_the_readme_carries_a_mermaid_chart(tmp_path, monkeypatch):
    folder = _good(tmp_path / 'trail')

    def no_matplotlib(*args, **kwargs):
        raise ImportError('No module named matplotlib')

    monkeypatch.setattr(trail, 'render_png', no_matplotlib)
    assert trail.main([str(folder)]) == 0
    text = (folder / trail.README).read_text(encoding='utf-8')
    assert '```mermaid\nflowchart TD\n  s1["s1: Does one real scan fit? → next"]:::real\n' in text
    assert '  s1 --> s2\n' in text and '](flowchart.png)' not in text and not (folder / trail.FLOWCHART).exists()


def test_the_cardfile_skill_carries_this_tool_and_runs_on_its_own(tmp_path):
    """The cardfile skill (.claude/skills/cardfile) ships this module as scripts/cardfile.py, byte for byte, and it
    runs with nothing of LSS_Reader2 on its path."""
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    skill = os.path.join(root, '.claude', 'skills', 'cardfile')
    with open(os.path.join(root, 'lss_toolbox', 'trail.py'), 'rb') as a, \
            open(os.path.join(skill, 'scripts', 'cardfile.py'), 'rb') as b:
        assert a.read() == b.read(), 'copy lss_toolbox/trail.py to .claude/skills/cardfile/scripts/cardfile.py'
    folder = _good(tmp_path / 'trail')
    run = subprocess.run([sys.executable, '-I', os.path.join(skill, 'scripts', 'cardfile.py'), str(folder), '--check'],
                         cwd=str(tmp_path), capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines()[-1] == '5 cards; 0 failed checks, 1 notes'
    with open(os.path.join(skill, 'SKILL.md'), encoding='utf-8') as f:
        head = f.read().split('---')[1]
    assert 'name: cardfile' in head and 'description: ' in head


def test_the_studies_window_shows_a_studys_trail(tmp_path, qapp, recorder, monkeypatch):
    from lss_toolbox import studyview
    root = tmp_path / 'LSS_Reader2-private' / 'studies'
    for name in ('with-trail', 'without-trail'):
        (root / name).mkdir(parents=True)
        (root / name / 'summary.md').write_text('---\nstatus: private\n---\n# %s\n\nText.\n' % name,
                                                encoding='utf-8')
    folder = _good(root / 'with-trail' / 'trail')
    assert trail.main([str(folder)]) == 0
    monkeypatch.setenv(studies.ENV, str(root.parent))
    w = studyview.StudiesWindow(host=studyview.Host(chosen=lambda: None, choose=lambda p: None,
                                                    notify=lambda t: None))
    rows = {r.text(0): r for r in w.study_items()}
    w.tree.setCurrentItem(rows['with-trail'])
    assert w.tabs.tabText(3) == 'Trail (5)' and w.tabs.isTabEnabled(3)
    assert 'Does one real scan fit?' in w.trailView.toPlainText() and 'Drawn by' not in w.trailView.toPlainText()
    assert 'flowchart' in w.trailView.toolTip() or 'step cards' in w.trailView.toolTip()
    w.tree.setCurrentItem(rows['without-trail'])
    assert w.tabs.tabText(3) == 'Trail' and not w.tabs.isTabEnabled(3)
    assert recorder.exceptions == []
