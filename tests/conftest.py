import json
import os

import pytest

# Tests open windows invisibly, so they also run where there is no screen.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def app():
    from regenesis.ui.app import App, prepare
    app = App.instance() or App([])
    prepare(app)
    return app


@pytest.fixture
def window(app, tmp_path):
    """A main window that keeps its settings in a temporary folder."""
    from regenesis.core.storage import Storage
    from regenesis.ui.main_window import MainWindow
    storage = Storage(tmp_path / "home")
    storage.write("settings", {"database": str(small_database(tmp_path / "plants"))})
    window = MainWindow(storage)
    window.show()
    window.activateWindow()
    app.processEvents()             # keyboard focus works only once the window is active
    yield window
    window.ask_to_save = lambda name: window_discard()
    window.close()


def window_discard():
    from PySide6.QtWidgets import QMessageBox
    return QMessageBox.StandardButton.Discard


def small_database(folder):
    """Three counties in a row, A to C, one degree wide from longitude -100, and three plants native to all."""
    keys = ["XX_A", "XX_B", "XX_C"]
    counties = {k: {"name": k[-1], "state_province": "XX", "centroid_lat": 45.5, "centroid_lng": i - 99.5,
                    "adjacent": [keys[j] for j in (i - 1, i + 1) if 0 <= j < 3]} for i, k in enumerate(keys)}
    outlines = {k: [[i - 100, 45, i - 99, 45, i - 99, 46, i - 100, 46]] for i, k in enumerate(keys)}
    plants = {name: {"plant_id": name, "scientific_name": f"Exampla {name}", "common_names": [name], "sun": sun,
                     "soil_moisture": ["Medium"], "height_min_ft": low, "height_max_ft": high, "spread_min_ft": 1,
                     "spread_max_ft": 1, "bloom_start": start, "bloom_end": end, "bloom_form_base": form, "bloom_form_variant": variant}
              for name, sun, low, high, start, end, form, variant in (
                  ("una", ["full sun"], 1, 2, "April", "May", "composite", "ray"), ("duo", ["full sun", "shade"], 2, 5, "August", "August", "grass", "nodding"),
                  ("tria", ["shade"], 1, 1, "June", "June", "none", "none"))}
    plants["una"]["water_depths"] = ["Shoreline"]
    natives = {name: {"native_jurisdictions": keys} for name in plants}
    (folder / "plant_locations").mkdir(parents=True)
    for file, data in (("jurisdictions", counties), ("county_boundaries", outlines), ("plant_properties", plants),
                       ("plant_locations/XX_locations", natives)):
        (folder / f"{file}.json").write_text(json.dumps(data))
    return folder
