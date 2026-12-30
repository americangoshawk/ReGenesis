"""The Properties panel: settings and totals for the selected node."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QMessageBox, QPushButton, QRadioButton, QScrollArea, QStackedWidget, QTabBar,
                               QVBoxLayout, QWidget)

from regenesis.core.database import Locality
from regenesis.core.databases import plants_file
from regenesis.core.filters import ANY_DEPTH, SOIL_MOISTURE, SOIL_TYPE, SUN, WATER_DEPTHS
from regenesis.core.geometry import Polygon
from regenesis.core.macro import SPACING_RANGE
from regenesis.core.plants import MONTHS
from regenesis.core.project import DESIGN_TYPES, FEET_PER_METER, Design, Project, Region
from regenesis.core.summary import Summary, summarize
from regenesis.ui.fields import Choice, DetailedChoice, Multiplier, NumberField, set_look
from regenesis.ui.database_details import DatabaseDetails
from regenesis.ui.plans import Plans
from regenesis.ui.workspace import Workspace

CM_PER_FOOT = 30.48
NO_LIMIT = "no limit"
DIRECTIONS = ("north", "northeast", "east", "southeast", "south", "southwest", "west", "northwest")
NORTH_TIP = """Where north is on the canvas, in degrees clockwise from the top:
0 is toward the top, 90 the right side, 180 the bottom and 270 the left side.
Leave it blank to show no arrow. It does not turn anything you have drawn.

To find it, face the way the top of your drawing faces and read the heading
on a phone's compass. The angle is 360 minus that heading."""


def top_faces(north: float | None) -> str:
    """Which way the top of the canvas faces, as a check on the North Angle."""
    if north is None:
        return "Not set, so no arrow is shown"
    heading = -north % 360
    about = "" if heading % 45 == 0 else "about "
    return f"Top of drawing faces {about}{DIRECTIONS[round(heading / 45) % 8]}"


def height_label(feet: float | None) -> str:
    if feet is None:
        return NO_LIMIT
    return (f"{feet:g}'" if feet >= 1 else f'{feet * 12:g}"') + f"/{feet * CM_PER_FOOT:.0f}cm"


HEIGHTS = [(h, height_label(h)) for h in (.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0)]
# Each property's label, short label (where there is an Inherit box), choices and tooltip
PROPERTIES = {
    "soil_type": ("Soil Type", "Soil Type", [(v, v) for v in SOIL_TYPE], "Best fit to your soil type."),
    "spacing": ("Spacing", "Spacing", None, "How much room each plant gets, as a multiple of its mature spread. "
                "Lower values plant more closely; higher values leave more space."),
    "soil_moisture": ("Soil Moisture", "Moisture", [(v, v) for v in SOIL_MOISTURE], "Choose your typical soil moisture."),
    "sun": ("Sun", "Sun", [(v, v) for v in SUN], "Select sun exposure."),
    "min_height_ft": ("Min Height", "Min Ht.", HEIGHTS, "Select minimum plant height."),
    "max_height_ft": ("Max Height", "Max Ht.", [*HEIGHTS, (None, NO_LIMIT)], "Select maximum plant height.")}
DEPTH_SPANS = {"Shoreline": ("0–6 in", "0–15 cm"), "Shallow": ("6–18 in", "15–45 cm"), "Deep": ("over 18 in", "over 45 cm")}
DEPTH_TIP = """For water designs: how deep the water is where these plants will grow.
Any depth offers every water plant. Few of them can grow in water
deeper than 3 or 4 feet (about 1 meter).
To plant a pond's edge, draw a smaller water design inside the pond's shape.
The outer design then gets only the ring around it."""
REGION_ORDER = ("soil_type", "spacing", "soil_moisture", "sun", "min_height_ft", "max_height_ft")
DESIGN_ORDER = ("soil_type", "soil_moisture", "sun", "min_height_ft", "max_height_ft", "spacing")


def _label(text: str, name: str = "fieldLabel") -> QLabel:
    label = QLabel(text, objectName=name)
    label.setIndent(0)      # line up with the fields
    return label


def _line() -> QFrame:
    line = QFrame(objectName="separator")
    line.setFixedHeight(1)
    return line


def _pair(*widgets: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(6)
    for widget in widgets:
        row.addWidget(widget, 1)
    return row


def _field(label: QWidget, field: QWidget, tip: str) -> QWidget:
    """A label above a field."""
    box = QWidget()
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(2)
    column.addWidget(label)
    column.addWidget(field)
    field.setToolTip(tip)
    field.setAccessibleName(label.text() if isinstance(label, QLabel) else label.findChild(QLabel).text())
    return box


class SharedProperties(QWidget):
    """The five shared properties and spacing, with or without Inherit boxes."""

    def __init__(self, workspace: Workspace, order: tuple[str, ...], inherits: bool, first: QWidget | None = None,
                 last: QWidget | None = None):
        super().__init__()
        self.workspace, self.inherits = workspace, inherits
        self.fields: dict[str, Choice | Multiplier] = {}
        self.boxes: dict[str, QCheckBox] = {}
        self.cells: list[QWidget] = []
        for name in order:
            full, short, options, tip = PROPERTIES[name]
            field = Choice(options) if options else Multiplier(*SPACING_RANGE)
            if options:
                field.chosen.connect(lambda value, n=name: self._set(n, value))
            else:
                field.valueChanged.connect(lambda value, n=name: self._set(n, round(value, 2)))
                field.editingFinished.connect(lambda: workspace.document and workspace.document.end_merge())
            heading = _label(short if inherits else full, "fieldLabel" if inherits else "subLabel")
            if inherits:
                box = self.boxes[name] = QCheckBox("Inherit", objectName="inherit")
                box.setAttribute(Qt.WidgetAttribute.WA_MacMiniSize)
                box.setAccessibleName(f"Inherit {full}")
                box.clicked.connect(lambda on, n=name: workspace.document.inherit(workspace.selected_id, n, on))
                row = QWidget()
                line = QHBoxLayout(row)
                line.setContentsMargins(0, 0, 0, 0)
                line.setSpacing(2)
                line.addWidget(heading)
                line.addStretch()
                line.addWidget(box)
                heading = row
            self.fields[name] = field
            self.cells.append(_field(heading, field, tip))
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(7)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        for i, cell in enumerate([w for w in (first, *self.cells, last) if w]):
            grid.addWidget(cell, i // 2, i % 2)
        self.warning = _label("Min height is more than max height.", "warning")
        self.warning.setWordWrap(True)
        grid.addWidget(self.warning, 4, 0, 1, 2)

    def _set(self, name: str, value) -> None:
        w = self.workspace
        now = w.node.defaults[name] if isinstance(w.node, Project) else w.document.project.value(w.selected_id, name)
        if value != now:
            w.document.set_property(w.selected_id, name, value)

    def refresh(self) -> None:
        w, node = self.workspace, self.workspace.node
        project = w.document.project
        values = {n: node.defaults[n] if isinstance(node, Project) else project.value(node.id, n) for n in self.fields}
        for name, field in self.fields.items():
            field.blockSignals(True)
            if name == "spacing":
                field.setValue(values[name])
            else:
                field.show_value(values[name], height_label(values[name]) if name.endswith("_ft") else "")
            field.blockSignals(False)
            if self.inherits:
                inherited = name not in node.overrides
                self.boxes[name].setChecked(inherited)
                self.boxes[name].setToolTip(f"Use the value from {project.parent(node.id).name}.")
                set_look(field, "inherited", inherited)
        low, high = values["min_height_ft"], values["max_height_ft"]
        self.warning.setVisible(high is not None and low > high)


class Page(QWidget):
    """The Properties tab for one type of node."""

    def __init__(self, workspace: Workspace):
        super().__init__()
        self.workspace = workspace
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(12, 10, 12, 14)
        self.column.setSpacing(8)
        self.build()
        self.column.addStretch()

    def add(self, *parts) -> None:
        for part in parts:
            (self.column.addWidget if isinstance(part, QWidget) else self.column.addLayout)(part)


class RegionPage(Page):
    def build(self) -> None:
        self.shared = SharedProperties(self.workspace, REGION_ORDER, inherits=True)
        self.add(self.shared)

    def refresh(self) -> None:
        self.shared.refresh()


class DesignPage(Page):
    def build(self) -> None:
        self.type = Choice([(t, t) for t in DESIGN_TYPES])
        self.type.chosen.connect(lambda t: self.workspace.document.set_design_type(self.workspace.selected_id, t))
        first = _field(_label("Design Type"), self.type,
                       "Plants can be placed in 'plants' and 'water'; other types are used to better visualize region(s).")
        self.depth = DetailedChoice()
        self.depth.chosen.connect(lambda d: self.workspace.document.set_water_depth(self.workspace.selected_id, d))
        self.depth_cell = _field(_label("Water Depth"), self.depth, DEPTH_TIP)
        self.shared = SharedProperties(self.workspace, DESIGN_ORDER, inherits=True, first=first, last=self.depth_cell)
        self.add(self.shared)

    def refresh(self) -> None:
        self.shared.refresh()
        design = self.workspace.node
        self.type.show_value(design.design_type)
        for cell in (*self.shared.cells, self.depth_cell):
            cell.setVisible(design.holds_plants)
        if not design.holds_plants:
            self.shared.warning.hide()
        water, metric = design.design_type == "water", self.workspace.document.project.metric
        moisture = self.shared.fields["soil_moisture"]      # always "Water" there, whatever is set for land
        moisture.set_options([(None, "Water")] if water else PROPERTIES["soil_moisture"][2])
        if not water:
            moisture.show_value(self.workspace.document.project.value(design.id, "soil_moisture"))
        moisture.setEnabled(not water)
        self.shared.boxes["soil_moisture"].setVisible(not water)
        if water:
            set_look(moisture, "inherited", False)
        self.depth.set_options([(None, ANY_DEPTH), *((d, f"{d}, {DEPTH_SPANS[d][metric]}") for d in WATER_DEPTHS)]
                               if water else [(None, "–")])
        self.depth.show_value(design.water_depth if water else None)
        self.depth.setEnabled(water)


class ProjectPage(Page):
    def build(self) -> None:
        def radios(tip, *labels):
            row, group = QHBoxLayout(), QButtonGroup(self)
            row.setSpacing(14)
            for i, text in enumerate(labels):
                button = QRadioButton(text)
                button.setToolTip(tip)
                group.addButton(button, i)
                row.addWidget(button)
            row.addStretch()
            return row, group

        def section(*parts):
            column = QVBoxLayout()
            column.setSpacing(3)
            for part in parts:
                (column.addWidget if isinstance(part, QWidget) else column.addLayout)(part)
            return column

        private = "Lat./Long. are restricted to 2 decimal places for security."
        self.lat, self.lng = NumberField(-90, 90, "e.g. 44.02"), NumberField(-180, 180, "e.g. -92.47")
        self.county = Choice()
        self.length_units, self.length = radios("Sets length units used throughout the project.", "Feet", "Meters")
        self.wide, self.deep = NumberField(.01, 100_000), NumberField(.01, 100_000)
        self.north, self.faces = NumberField(-360, 360, "e.g. 45"), _label("", "subLabel")
        self.faces.setWordWrap(True)
        self.distance_units, self.distance = radios("Sets the distance unit used in reports and labels.", "Miles", "Km")
        self.locality = Choice([(x, x.value) for x in Locality])
        self.shared = SharedProperties(self.workspace, REGION_ORDER, inherits=False)
        self.use_default = QCheckBox("Use default")
        self.use_default.setToolTip("Select to use default database (as defined in preferences).")
        self.database = _label("", "readOnly")
        self.browse, self.details = QPushButton("Browse..."), QPushButton("Details...")
        self.browse.setToolTip("Choose the folder that holds the plant database.")
        self.details.setToolTip("Show database details.")
        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        buttons.addWidget(self.browse)
        buttons.addWidget(self.details)
        buttons.addStretch()

        for widget in (self.use_default, self.database, self.browse, self.details):
            widget.setAttribute(Qt.WidgetAttribute.WA_LayoutUsesWidgetRect)     # line up with the rest on a Mac

        self.add(_pair(_field(_label("Latitude", "subLabel"), self.lat, private),
                       _field(_label("Longitude", "subLabel"), self.lng, private)),
                 _field(_label("Home County"), self.county, "Select the county your project is located in. "
                        "Used to determine which plants are considered local."),
                 _line(), section(_label("Length Units"), self.length_units),
                 section(_label("Project Size"), _pair(
                     _field(_label("Width", "subLabel"), self.wide, "The project's size from left to right on the canvas."),
                     _field(_label("Depth", "subLabel"), self.deep, "The project's size from bottom to top on the canvas.\n"
                            "It is not called Height because in ReGenesis that means how tall plants grow."))),
                 section(_field(_label("North Angle"), self.north, NORTH_TIP), self.faces),
                 _line(), section(_label("Locality Units"), self.distance_units),
                 _field(_label("Locality Pref."), self.locality,
                        "Selects allowable distance to include plants from property location."),
                 _line(), section(_label("Defaults for this project"), self.shared),
                 _line(), section(_label("Database"), self.use_default, self.database, buttons))

        w = self.workspace
        for field in (self.lat, self.lng):
            field.paused.connect(self._set_location)
            field.finished.connect(self._location_done)
        for field in (self.wide, self.deep):
            field.finished.connect(self._set_size)
        self.north.finished.connect(self._set_north)
        self.county.chosen.connect(lambda key: w.document.set_home_county(key))
        self.locality.chosen.connect(lambda x: w.document.set_locality(x))
        self.length.idClicked.connect(lambda i: w.document.set_units(metric=bool(i)))
        self.distance.idClicked.connect(lambda i: w.document.set_units(kilometers=bool(i)))
        self.use_default.clicked.connect(self._use_default)
        self.browse.clicked.connect(self._browse)
        self.details.clicked.connect(lambda: DatabaseDetails(w.databases.planner(w.node).db, self.window()).exec())

    def refresh(self) -> None:
        w, p = self.workspace, self.workspace.node
        for field, value in ((self.lat, p.lat), (self.lng, p.lng)):
            field.show_text(p.id, "" if value is None else f"{value:.2f}")
        unit = 1 / FEET_PER_METER if p.metric else 1
        for field, value in ((self.wide, p.width), (self.deep, p.height)):
            field.show_text((p.id, p.metric), f"{value * unit:.2f}".rstrip("0").rstrip("."))
        self.north.show_text(p.id, "" if p.north is None else f"{p.north:.2f}".rstrip("0").rstrip("."))
        self.faces.setText(top_faces(p.north))
        self.length.button(int(p.metric)).setChecked(True)
        self.distance.button(int(p.kilometers)).setChecked(True)
        self.locality.show_value(p.locality)
        self.shared.refresh()
        self.use_default.setChecked(p.database is None)
        self._show_database(p)
        self._show_county(p)

    # Location

    def _show_county(self, p: Project) -> None:
        planner, message, options = self.workspace.databases.planner(p), "", []
        if p.lat is None:
            message = "Enter the location above"
        elif planner is None:
            message = "No plant database"
        else:
            db = planner.db
            here = db.home_county(p.lat, p.lng) or db.counties.get(p.home_county)
            if here is None:
                message = "No county found for this location."
            else:
                options = [(c.key, c.label) for c in db.home_county_choices(here)]
        self.county.set_options(options or [(None, message)])
        self.county.setEnabled(bool(options))
        if options and p.home_county in dict(options):
            self.county.show_value(p.home_county)
        elif options:
            self.county.setCurrentIndex(-1)

    def _set_location(self) -> None:
        """Both numbers are needed. Until then nothing changes."""
        lat, lng, document = self.lat.value, self.lng.value, self.workspace.document
        if lat is not None and lng is not None and isinstance(self.workspace.node, Project):
            planner = self.workspace.databases.planner(document.project)
            document.set_location(lat, lng, planner and planner.db)

    def _location_done(self) -> None:
        self._set_location()
        self.workspace.document.end_merge()

    def _set_size(self) -> None:
        p = self.workspace.node
        unit = FEET_PER_METER if p.metric else 1
        # An unchanged number keeps its exact value, not the rounded one shown
        size = [old if not field.changed or field.value is None else field.value * unit
                for field, old in ((self.wide, p.width), (self.deep, p.height))]
        self.workspace.document.set_size(*size)

    def _set_north(self) -> None:
        if self.north.value is not None or not self.north.text().strip():
            self.workspace.document.set_north(self.north.value)
        self.north.reset()          # 360 shows as 0, and -45 as 315

    # Database

    def _show_database(self, p: Project) -> None:
        planner = self.workspace.databases.planner(p)
        if planner:
            text = f"{planner.db.folder.name} ({len(planner.db.plants)} plants)"
        else:
            text = "Not found. Use Browse..." if p.database is None else f"Not found: {Path(p.database).name}"
        self.database.setText(text)
        set_look(self.database, "wrong", planner is None)
        self.details.setEnabled(planner is not None)

    def _use_default(self, on: bool) -> None:
        if on:
            self._change_database(None)
        else:
            self._browse()
            self.use_default.setChecked(self.workspace.node.database is None)

    def _browse(self) -> None:
        databases, p = self.workspace.databases, self.workspace.node
        current = databases.folder(p)
        start = current.parent if current else Path.home()      # so the folder itself is there to pick
        chosen = QFileDialog.getExistingDirectory(self, "Choose a Plant Database Folder (not a file)", str(start))
        if not chosen:
            return
        if not plants_file(chosen):
            QMessageBox.warning(self, "Plant Database", f"'{Path(chosen).name}' is not a ReGenesis plant database.\n\n"
                                "Choose the folder that contains jurisdictions.json and plant_locations.")
        elif databases.default is None:
            databases.set_default(Path(chosen))     # the first one found serves every project
            self._change_database(None)
        else:
            self._change_database(None if Path(chosen) == databases.default else chosen)

    def _change_database(self, folder: str | None) -> None:
        document, databases = self.workspace.document, self.workspace.databases
        planner = databases.planner(Project(database=folder))
        document.set_database(folder, planner and planner.db)
        self.refresh()          # the default may have changed without a change to the project


PLANT_ROWS = {"Bloom Coverage": ("Earliest bloom", "Latest bloom", "Months covered"), "Height Range": ("Shortest", "Tallest")}
INFO = {Project: {"Structure": ("Regions", "Designs"), "Plants": ("Total species", "Total quantity"), **PLANT_ROWS},
        Region: {"Structure": ("Sub-regions", "Designs"), "Plants": ("Total species", "Total quantity"), **PLANT_ROWS},
        Design: {"Plants": ("Species selected", "Total quantity"), **PLANT_ROWS, "Boundary": ("Area", "Perimeter")}}


class InfoPage(QWidget):
    """The Info tab for one type of node."""

    def __init__(self, kind: type):
        super().__init__()
        self.values: dict[str, QLabel] = {}
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 10, 12, 14)
        column.setSpacing(6)
        self.note = _label("", "note")
        self.note.setWordWrap(True)
        column.addWidget(self.note)
        for i, (section, names) in enumerate(INFO[kind].items()):
            if i:
                column.addSpacing(6)
            column.addWidget(_label(section.upper(), "infoSection"))
            for name in names:
                value = self.values[name] = _label("", "infoValue")
                value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                row = QHBoxLayout()
                row.addWidget(_label(name, "infoLabel"))
                row.addStretch()
                row.addWidget(value)
                column.addLayout(row)
        column.addStretch()

    def show_structure(self, project: Project, node) -> None:
        """What is known without working out the plants."""
        if isinstance(node, Design):
            shape, area, unit = Polygon(node.corners), project.ground(node).area, 1 / FEET_PER_METER
            self._fill({"Area": f"{area * unit ** 2:,.1f} m²" if project.metric else f"{area:,.0f} sq ft",
                        "Perimeter": f"{shape.perimeter * unit:,.1f} m" if project.metric else f"{shape.perimeter:,.1f} ft"})
        else:
            inside = [n for n, above in project.walk() if node.id in (a.id for a in above)]
            regions = sum(isinstance(n, Region) for n in inside)
            self._fill({"Regions": regions, "Sub-regions": regions, "Designs": len(inside) - regions})
        left_out = not project.is_included(node.id)
        self.note.setText(("This design is left out of the project's totals." if isinstance(node, Design) else
                           "This region is left out of the project, so its plants are not counted.") if left_out else "")
        self.note.setVisible(left_out)

    def show_plants(self, s: Summary | None, metric: bool, missing: str = "–") -> None:
        """missing is shown when there is no summary."""
        def height(feet):
            return "–" if feet is None else f"{feet * CM_PER_FOOT:.0f} cm" if metric else f"{feet * 12:.0f} in."

        def month(number):
            return MONTHS[number - 1][:3] if number else "–"
        count = {"species": missing, "quantity": missing, "first": missing, "last": missing, "months": missing,
                 "short": missing, "tall": missing} if s is None else {
            "species": f"{s.species:,}", "quantity": f"{s.quantity:,}", "first": month(s.first_bloom),
            "last": month(s.last_bloom), "months": f"{s.months_covered} of {s.months}" if s.months else "–",
            "short": height(s.shortest_ft), "tall": height(s.tallest_ft)}
        self._fill({"Total species": count["species"], "Species selected": count["species"],
                    "Total quantity": count["quantity"], "Earliest bloom": count["first"], "Latest bloom": count["last"],
                    "Months covered": count["months"], "Shortest": count["short"], "Tallest": count["tall"]})

    def _fill(self, texts: dict[str, object]) -> None:
        for name, text in texts.items():
            if name in self.values:
                self.values[name].setText(str(text))


class PropertiesPanel(QWidget):
    """Shows the selected node. Each type of node has its own Properties and Info pages."""

    def __init__(self, workspace: Workspace, plans: Plans):
        super().__init__()
        self.workspace, self.plans = workspace, plans
        self._shown: tuple = (None, None)       # the node the plant numbers in the Info tab belong to
        self.tabs = QTabBar(objectName="panelTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(True)
        self.tabs.addTab("Properties")
        self.tabs.addTab("Info")
        self.heading = _label("", "nodeHeading")
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.pages = {Project: ProjectPage(workspace), Region: RegionPage(workspace), Design: DesignPage(workspace)}
        self.infos = {kind: InfoPage(kind) for kind in self.pages}
        self.hint = _label("Select a project, region or design.", "hint")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack = QStackedWidget()
        for page in (self.hint, *self.pages.values(), *self.infos.values()):
            self.stack.addWidget(self._scrolling(page))
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.tabs)
        column.addWidget(self.heading)
        column.addWidget(self.stack, 1)
        self._kind: type | None = None
        self.tabs.currentChanged.connect(self.refresh)
        workspace.selection_changed.connect(self.refresh)
        workspace.project_changed.connect(self.refresh)
        plans.changed.connect(lambda: self.tabs.currentIndex() and self.refresh())
        self.refresh()

    @staticmethod
    def _scrolling(page: QWidget) -> QScrollArea:
        area = QScrollArea(objectName="scrolling")
        area.setWidget(page)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page.setObjectName(page.objectName() or "page")
        return area

    def _show(self, page: QWidget) -> None:
        self.stack.setCurrentWidget(page.parentWidget().parentWidget())     # its scroll area

    def refresh(self, *_) -> None:
        node = self.workspace.node
        kind = type(node) if node else None
        if kind is not self._kind:
            self._kind = kind
            self.tabs.blockSignals(True)
            self.tabs.setCurrentIndex(0)
            self.tabs.blockSignals(False)
        self.tabs.setVisible(node is not None)
        self.heading.setVisible(node is not None)
        if node is None:
            self._show(self.hint)
            return
        self.heading.setText(f"{kind.__name__}: {node.name}")
        self.heading.setToolTip(node.name)
        if self.tabs.currentIndex() == 0:
            self.pages[kind].refresh()
            self.pages[kind].setEnabled(not self.workspace.document.read_only)
            self._show(self.pages[kind])
        else:
            self._refresh_info(node, self.infos[kind])
            self._show(self.infos[kind])

    def _refresh_info(self, node, page: InfoPage) -> None:
        project = self.workspace.document.project
        page.show_structure(project, node)
        planner = self.workspace.databases.planner(project)
        if planner is None or isinstance(node, Design) and not node.holds_plants:
            page.show_plants(None, project.metric)
            self._shown = (None, None)
            return
        shown = (id(self.workspace.document), node.id)
        if self._shown != shown:                # otherwise the old numbers stay until the new ones are ready
            page.show_plants(None, project.metric, "...")
            self._shown = shown
        designs = [node] if isinstance(node, Design) else project.designs(node.id)
        if self.plans.failed(designs):
            page.show_plants(None, project.metric)
        elif self.plans.ready(designs):
            page.show_plants(summarize(planner, project, node.id), project.metric)

    def show_project(self, tab: int) -> None:
        """Go to the project's properties (0) or its Info tab (1)."""
        self.workspace.select(self.workspace.document)
        self.tabs.setCurrentIndex(tab)

    def finish_typing(self) -> None:
        """Pass on anything still being typed, for example before saving."""
        node = self.workspace.node
        if node is None or self.tabs.currentIndex():
            return
        page = self.pages[type(node)]
        for field in page.findChildren(NumberField):
            field.finish()
        page.shared.fields["spacing"].interpretText()
