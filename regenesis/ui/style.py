"""Colors and widget styles, taken from mockups/."""

import re

ACCENT = "#0066cc"
PANEL = "#f5f5f5"
HEADING = "#e8e8e8"
DIVIDER = "#d8d8d8"
GRIP = "#b0b0b0"
TEXT = "#333333"
MUTED = "#767676"
WARNING = "#b00020"
CANVAS = "#fbfbfa"
GRID = "#cccccc"
GRID_MIDDLE = "#d9d9d9"
GRID_FINE = "#e8e8e8"
ORIGIN = "#cc3300"
LEFT_OUT = "#a0a0a0"        # nodes not included in the project

# Bloom colors, from SPEC, "Bloom Movie"
SHADES = {"White": "#F3F0EA", "Cream": "#EEE0A6", "Yellow": "#E8B92F", "Orange": "#E8792B", "Red": "#B5403A",
          "Pink": "#DC7BA6", "Purple": "#8F5CB8", "Blue": "#5877CF", "Green": "#B4C24A"}
NO_BLOOM_COLOR = "#B8A072"      # mostly grasses and sedges
NO_BLOOM_MONTH = "#dddddd"


def plant_color(project, plant) -> str:
    """The color a plant is shown in: the one chosen for it in this project, or else its bloom color."""
    return next((project.colors[p] for p in (plant.plant_id, *plant.other_ids) if p in project.colors), None) or SHADES.get(plant.bloom_color, NO_BLOOM_COLOR)


_scale = 1.0        # of all text except on the canvas


def set_scale(scale: float) -> None:
    global _scale
    _scale = scale


def scaled(pixels: int) -> int:
    """A text size or line height, at the font size the user chose."""
    return round(pixels * _scale)


def stylesheet() -> str:
    return re.sub(r"(font-size|min-height|height): (\d+)px", lambda m: f"{m[1]}: {scaled(int(m[2]))}px", _STYLES)


_STYLES = f"""
QMainWindow, QSplitter {{ background: {DIVIDER}; }}
QToolTip {{ background: #333333; color: white; border: 0; padding: 4px 6px; }}

#panel {{ background: {PANEL}; }}
#panelHeading {{ background: {HEADING}; border-bottom: 1px solid #c8c8c8; }}
#panelHeading QLabel {{ color: {TEXT}; font-size: 12px; font-weight: 600; }}
#hint {{ color: {MUTED}; font-size: 12px; }}

#toolbar {{ background: #ececec; border-bottom: 1px solid #d5d5d5; }}
#toolbar QPushButton {{ background: #fafafa; color: #555555; border: 1px solid #cccccc; border-radius: 3px;
                        font-size: 11px; padding: 2px 7px; }}
#toolbar QPushButton:checked {{ background: #cfe6ff; border-color: #7fb8ee; color: #0057a8; }}
#toolbar QPushButton:pressed {{ background: #dddddd; }}
#toolbar QPushButton:disabled {{ color: #a8a8a8; background: #f2f2f2; border-color: #dddddd; }}
#toolbar QLineEdit {{ background: white; color: #222222; border: 1px solid #bbbbbb; border-radius: 3px; font-size: 12px;
                      padding: 1px 4px; selection-background-color: {ACCENT}; selection-color: white; }}
#toolbar QLineEdit:focus {{ border-color: {ACCENT}; }}
#toolbar QCheckBox {{ color: #555555; font-size: 11px; spacing: 3px; min-width: 46px; }}
#toolbar #comment {{ color: #2e7d32; font-weight: 700; }}
#toolbar #uncomment {{ color: #2e7d32; font-weight: 700; }}
#toolbar #validate {{ background: #e3effc; border-color: #a9cdf0; }}
#toolbar #overridden:checked {{ background: #ffe3ab; border-color: #e0ae4a; color: #7a5200; }}
#macro {{ background: white; color: #222222; selection-background-color: #b5d5ff; selection-color: #222222; }}
#macroStatus {{ background: #ececec; border-top: 1px solid #d5d5d5; }}
#macroStatus QLabel {{ color: #666666; font-size: 10px; }}
#macroStatus #matched {{ color: #1f7a1f; font-weight: 600; }}
#offers {{ background: white; border: 1px solid #a8a8a8; font-size: 11px; color: #222222; outline: 0; }}
#offers::item {{ padding: 2px 4px; }}
#offers::item:selected, #offers::item:hover {{ background: #d9ecff; color: #222222; }}
#key {{ background: #fbfbfb; border-top: 1px solid #c8c8c8; }}
#key QLabel {{ font-size: 11px; color: #555555; }}
#consoleTabs, #consoleBar {{ background: #ececec; }}
#consoleTabs::tab {{ background: #ececec; color: #666666; font-size: 11px; padding: 5px 12px 4px 12px; border: 0;
                     border-bottom: 2px solid transparent; }}
#consoleTabs::tab:selected {{ color: {ACCENT}; font-weight: 600; border-bottom: 2px solid {ACCENT}; }}
/* The Log is the tab in the middle */
#consoleTabs[alert="warning"]::tab:middle {{ background: #ffe2a8; color: #7a4d00; font-weight: 600; }}
#consoleTabs[alert="error"]::tab:middle {{ background: #f9cdd2; color: {WARNING}; font-weight: 600; }}
#log {{ background: white; font-size: 12px; padding: 4px; outline: 0; }}
#log::item {{ padding: 3px 4px; }}
#summary {{ background: white; font-size: 12px; color: #333333; outline: 0; }}
#summary::item {{ height: 22px; padding: 0 6px; }}
#summary::item:selected {{ background: #d9ecff; color: #222222; }}
#summary QHeaderView::section {{ background: #f3f3f3; color: #555555; font-size: 11px; font-weight: 600; border: 0;
                                border-bottom: 1px solid #d5d5d5; padding: 3px 6px; }}
#console, #console QPlainTextEdit, #console QLineEdit, #console QLabel {{ background: white; border: 0; font-size: 12px; }}
#console QLabel {{ color: {ACCENT}; font-weight: 700; }}
#banner {{ background: #fff3cd; color: #6b5200; border-bottom: 1px solid #e0c96f; font-size: 12px; font-weight: 600; padding: 5px 12px; }}
#transport {{ background: #ececec; border-top: 1px solid #d5d5d5; }}
#transport QPushButton {{ background: #fafafa; border: 1px solid #bbbbbb; border-radius: 4px; font-size: 11px; color: #333333; }}
#transport QPushButton:pressed {{ background: #e2e2e2; }}
#transport QPushButton:disabled {{ color: #a8a8a8; background: #f0f0f0; }}
#transport #play {{ background: {ACCENT}; border-color: #0057b0; }}
#transport #play:disabled {{ background: #b9cfe6; border-color: #b9cfe6; }}
#transport #loop {{ padding: 5px 9px; }}
#transport #loop:checked {{ background: #dff3df; border-color: #8fcf8f; color: #1f7a1f; }}
#legendArea, #legend {{ background: {PANEL}; }}
#legendArea {{ border-top: 1px solid #e2e2e2; }}
#mode {{ background: #e3f3e3; border: 1px solid #b9dcb9; border-radius: 4px; color: #256125; font-size: 10px; padding: 1px 7px; }}
#plants {{ background: {PANEL}; }}
#plants QHeaderView {{ background: #eaeaea; }}
#plants QHeaderView::section {{ background: #eaeaea; color: #555555; font-size: 11px; font-weight: 700; border: 0;
                                border-bottom: 1px solid #d0d0d0; padding: 2px 8px 2px 10px; }}
#months {{ background: #eaeaea; border-top: 1px solid #d0d0d0; }}
QStatusBar {{ background: {HEADING}; border-top: 1px solid #c8c8c8; color: #555555; font-size: 11px; }}
QStatusBar::item {{ border: 0; }}
QStatusBar QLabel {{ color: #555555; font-size: 11px; padding: 1px 8px; }}

QTreeWidget {{ background: {PANEL}; border: 0; font-size: 12px; color: {TEXT}; padding: 6px; outline: 0; }}
QTreeWidget::item {{ height: 25px; border: 0; background: transparent; }}
QTreeWidget::item:selected {{ background: transparent; color: white; }}
QTreeWidget QLineEdit {{ background: white; color: {TEXT}; border: 1px solid {ACCENT}; border-radius: 2px;
                         padding: 0 2px; selection-background-color: {ACCENT}; selection-color: white; }}

#panelTabs {{ background: #dedede; border-bottom: 1px solid #c0c0c0; }}
#panelTabs::tab {{ color: #6a6a6a; font-size: 11px; font-weight: 500; padding: 5px 0 4px 0; border: 0;
                   border-bottom: 2px solid transparent; background: #dedede; }}
#panelTabs::tab:selected {{ color: {ACCENT}; font-weight: 600; background: {PANEL}; border-bottom: 2px solid {ACCENT}; }}
#nodeHeading {{ background: {PANEL}; color: {TEXT}; font-size: 12px; font-weight: 700; padding: 9px 12px 0 12px; }}
#scrolling, #page {{ background: {PANEL}; }}

#fieldLabel {{ color: #555555; font-size: 11px; font-weight: 600; }}
#subLabel {{ color: {MUTED}; font-size: 10px; font-weight: 500; }}
#separator {{ background: {DIVIDER}; }}
#divider {{ background: #a8a8a8; }}
#warning, #note {{ color: {WARNING}; font-size: 11px; }}
#page QLineEdit, #page QComboBox, #page QDoubleSpinBox, #readOnly {{
    background: white; color: #222222; border: 1px solid #bbbbbb; border-radius: 3px; font-size: 12px; min-height: 19px;
    selection-background-color: {ACCENT}; selection-color: white; }}
#page QLineEdit {{ padding: 0 5px; }}
#page QLineEdit:read-only {{ color: {MUTED}; background: #efefef; border-color: #d0d0d0; }}
#page QComboBox {{ padding: 0 16px 0 6px; }}
#page QDoubleSpinBox {{ padding: 0 16px 0 4px; }}
#page QDoubleSpinBox QLineEdit {{ border: 0; padding: 0; min-height: 0; background: transparent; }}
#page QLineEdit:focus, #page QComboBox:focus, #page QDoubleSpinBox:focus {{ border-color: {ACCENT}; }}
#page QComboBox::drop-down {{ border: 0; width: 16px; }}
#page QComboBox::down-arrow {{ image: none; }}
#page QDoubleSpinBox::up-button, #page QDoubleSpinBox::down-button {{ border: 0; width: 16px; background: transparent; }}
#page QDoubleSpinBox::up-arrow, #page QDoubleSpinBox::down-arrow {{ image: none; }}
#page *[inherited="true"] {{ color: #767676; background: #f0f0f0; }}
#page *[wrong="true"] {{ color: {WARNING}; border-color: {WARNING}; }}
#page QComboBox:disabled, #readOnly {{ color: {MUTED}; background: #efefef; border-color: #d0d0d0; }}
#readOnly {{ padding: 0 6px; }}
#page QComboBox QAbstractItemView {{ background: white; color: #222222; border: 1px solid #bbbbbb;
                                     selection-background-color: {ACCENT}; selection-color: white; }}
#page QRadioButton, #page QCheckBox {{ color: {TEXT}; font-size: 12px; }}
#page #inherit {{ color: #666666; font-size: 10px; spacing: 2px; }}
#page QPushButton {{ background: #fafafa; color: {TEXT}; border: 1px solid #bbbbbb; border-radius: 3px;
                     font-size: 11px; padding: 3px 10px; }}
#page QPushButton:pressed {{ background: #e4e4e4; }}
#page QPushButton:disabled {{ color: #a0a0a0; border-color: #d0d0d0; }}
#infoSection {{ color: {MUTED}; font-size: 10px; font-weight: 700; border-bottom: 1px solid #dddddd; padding-bottom: 2px; }}
#infoLabel {{ color: #666666; font-size: 12px; }}
#plantTitle {{ color: #1a1a1a; font-size: 16px; font-weight: 700; }}
#plantScientific {{ color: #444444; font-size: 13px; font-style: italic; }}
QDialog {{ background: {PANEL}; }}
#formSide {{ background: #ececec; border-left: 1px solid #d0d0d0; }}
#effects {{ color: {TEXT}; font-size: 12px; }}
#mineLabel {{ color: #0058b0; font-size: 11px; }}
#noMatch {{ background: #fff8e1; border-bottom: 1px solid #e6d9ae; }}
#noMatch QLabel {{ color: #6b5200; font-size: 11px; }}
#noMatch QPushButton {{ background: #fafafa; color: {TEXT}; border: 1px solid #bbbbbb; border-radius: 3px; font-size: 11px; padding: 2px 8px; }}
#page QPlainTextEdit {{ background: white; color: #222222; border: 1px solid #bbbbbb; border-radius: 3px; font-size: 12px; }}
#page QGroupBox {{ color: {TEXT}; font-size: 12px; font-weight: 600; }}
#page QKeySequenceEdit QLineEdit {{ min-height: 21px; }}
#shortcuts {{ border: 1px solid #c8c8c8; background: white; }}
#shortcuts::item {{ height: 22px; }}
#sheet {{ border: 1px solid #c8c8c8; background: white; }}
#sheet::item {{ padding: 3px 4px 3px 0; }}
#shortcuts::item:selected {{ background: {ACCENT}; color: white; }}
#infoValue {{ color: #1a1a1a; font-size: 12px; font-weight: 500; }}
"""
