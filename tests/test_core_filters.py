import pytest

from regenesis.core.filters import Conditions, reasons_unsuitable, suits
from regenesis.core.plants import Plant


def plant(**values):
    settings = dict(sun=frozenset({"full sun", "part shade"}), soil_moisture=frozenset({"Dry"}),
                    height_min_ft=1.0, height_max_ft=2.0)
    return Plant("X-1", "Exampla alta", ("Tall Example",), "Exampla alta", **(settings | values))


def test_settings_that_are_not_set_do_not_filter():
    assert suits(plant(), Conditions())


@pytest.mark.parametrize("wanted, reasons", [
    (Conditions(sun="part shade"), []),
    (Conditions(sun="shade"), ["needs full sun or part shade"]),
    (Conditions(soil_moisture="Wet"), ["needs Dry soil"]),
    (Conditions(sun="shade", soil_moisture="Wet"), ["needs full sun or part shade", "needs Dry soil"]),
])
def test_sun_and_moisture(wanted, reasons):
    assert reasons_unsuitable(plant(), wanted) == reasons


def test_height_examples_from_the_spec():
    two_to_six = Conditions(min_height_ft=2, max_height_ft=6)
    assert suits(plant(), two_to_six)                                     # 1-2 ft touches at 2
    assert reasons_unsuitable(plant(height_max_ft=23 / 12), two_to_six) == ["too short"]
    assert reasons_unsuitable(plant(height_min_ft=7.0, height_max_ft=8.0), two_to_six) == ["too tall"]
    assert suits(plant(height_max_ft=25.0), Conditions(min_height_ft=2))  # no limit


def test_unknown_soil_type_always_passes():
    assert suits(plant(), Conditions(soil_type="clay"))
    assert not suits(plant(soil_type=frozenset({"sandy"})), Conditions(soil_type="clay"))


def test_misspelled_setting_is_refused():
    with pytest.raises(ValueError, match="Full Sun"):
        Conditions(sun="Full Sun")
