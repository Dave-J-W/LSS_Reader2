"""The legend place combos of SpecPlot, Reflectivity and Line/Area Cuts (#480): their places, in order, are
matplotlib's legend codes 1..10, as the drawing passes index + 1 to ``legend(loc=...)``. The third said 'lower right'
and drew 'lower left' (code 3); the MCA combo was fixed in #475."""
import pytest
from matplotlib.legend import Legend

pytestmark = pytest.mark.gui


@pytest.mark.parametrize('name', ['spLegendLocComboBox', 'refLegendLocComboBox', 'cutLegendLocComboBox'])
def test_the_legend_places_are_matplotlibs(window, recorder, name):
    box = getattr(window.ui, name)
    names = {code: place for place, code in Legend.codes.items()}
    assert box.count() == 10
    assert [box.itemText(i) for i in range(box.count())] == [names[i + 1] for i in range(box.count())]
    assert box.itemText(2) == 'lower left'
    assert recorder.exceptions == []
