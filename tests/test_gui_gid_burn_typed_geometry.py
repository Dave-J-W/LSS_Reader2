"""The GID tab's burn measurement reads the typed direct-beam position (SPEC box unticked). An empty or half-typed
field raised ValueError in gidBurnKeywords (found by the sweep's random walk, 2026-12-02, through the GID tab's
automatic band); now the SPEC values are used and the user is told, as the frame display does."""
import pytest

pytestmark = pytest.mark.gui


@pytest.mark.parametrize('typed', ['', '12', 'a,b', '200, 100'])
def test_gid_burn_keywords_with_a_typed_direct_beam(loaded, qapp, recorder, typed):
    w = loaded
    w.ui.pilSpecCheckBox.setChecked(False)
    w.ui.pilDBPosLineEdit.setText(typed)
    recorder.messages.clear()
    kw = w.gidBurnKeywords(1, [], None)
    if typed == '200, 100':
        assert kw['db_pos'] == (200.0, 100.0)
    elif typed == '12':
        assert kw['db_pos'] == (12.0, 12.0)                 # one number: x and y, as the frame display reads it
    else:
        assert 'db_pos' not in kw                            # the SPEC values
        assert any('direct-beam position is not a number' in m for m in recorder.messages)
    assert recorder.exceptions == []
