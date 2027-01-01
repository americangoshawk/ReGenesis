# ReGenesis Specification
Last updated: December 2026

# How to Use This Document
- **This document decides how the app behaves.** The HTML mockups in `mockups/` (start with `index.html`) decide how it looks and how its parts are arranged.
- **If the two conflict, or something is missing or unclear, open an issue on GitHub.** The answer is then written here.
- **Only current rules belong here.** Reasons and rejected ideas do not.
- **Appendix-4 is the acceptance test.** Its five walkthroughs give exact inputs and expected results.
- **Post-MVP** marks features that are not in the first version.

# ReGenesis Description for Users
ReGenesis is a design application for creating ecologically beneficial landscapes, meadows, and other plantings. Wildlife populations are in steep decline due to industrial farming practices and continued urban development. To reverse this trend, we need habitat restoration—not just in agricultural areas, but on residential, commercial, and public properties. ReGenesis helps you plan and execute wildlife planting projects that make a real difference.
Native plants are emphasized because wildlife species co-evolved with specific plants over millennia. Native plants support significantly more insects, birds, and other wildlife than non-native ornamentals. Even a small flower bed or a few potted plants can provide pollen and nectar for many insect species, which in turn become food for birds and other animals, creating a functional food web.
ReGenesis is free, open-source software that runs on macOS, Windows, and Linux. Create a project containing one or more design areas with your selected plants. Optionally organize plants using regions that reflect your property's microclimates. Specify your location along with soil and sunlight conditions to find appropriate species. Apply filters to refine your plant list, then visualize blooming times and flower colors to create beautiful, functional habitat throughout the growing season.
(This user-facing description provides context for the technical specifications that follow)

# Abbreviations and Terms Used in This Specification

## ReGenesis Terms
App — Refers to the ReGenesis application.
Project — Top-level container for designs and regions, stored as a file.
Design — Can hold a collection of plants.
Plant Filter — One of the steps in creation of a final Plant List.
Plant List — List of plants that gets augmented by several processes.
Region — Optionally used to hold collections of Designs or other Regions.

## Software Development Abbreviations
API — Application Programming Interface.
AI — Artificial Intelligence.
CLI — Command Line Interface.
JSON — JavaScript Object Notation.
LMB — Selecting the left mouse button.
MVC — Model-View-Controller (architectural pattern).
MVP — Minimum Viable Product.
OS — Operating System.
PDF — Portable Document Format.
RMB — Selecting the right mouse button.
UI — User Interface.

## Other Abbreviations
macOS — Mac Operating System (formerly OS X/OSX).
US — United States.
Win — Windows (informal abbreviation for Microsoft Windows).

# Written High-Level Description
ReGenesis is a cross-platform native plant landscape design application built with Python and PySide6, targeting macOS, Windows, and Linux. The application helps users create ecologically beneficial plantings by providing tools for plant selection, spatial organization, and seasonal visualization. The first version of ReGenesis will be referred to as the Minimum Viable Product (MVP) version.
Architecture Overview: The application follows Model-View-Controller (MVC) separation with three core database components: a global plant characteristics database, a native range database by county, and a county reference (all JSON).
Data Model Hierarchy: Projects serve as the top-level container. Within projects, users organize plantings using an optional hierarchical Region structure. Regions can contain other Regions or Designs. Designs are the "leaf" parts of a node tree — they cannot have nodes below them.
Plant Selection Workflow: The application implements a multi-stage filtering pipeline. Starting from the global database, plants are filtered by geographic proximity. Designs maintain plant lists that flow through: (1) base list from project location and settings, (2) filter-based refinement, and (3) final plant list with per-plant enable/disable state.
Visualization System: Provides temporal visualization of bloom progression through animation. Users can view seasonal changes (frame-per-month rendering) for individual Designs, Regions, or entire Projects.
External Tooling: Scripts in `databases/build/` build a plant database from open sources, as JSON files.

## Key Technical Considerations
Command interpretation logic isolated from UI for testability and potential CLI support.
Model-View separation enabling future alternative interfaces.
Caching strategy for responsive UI with large plant databases.
Image management system supporting multiple photos per plant species.
Region property inheritance mechanism for efficient configuration management.
Cross-platform file path handling and graphics rendering (reason for PySide6 over Tkinter).

# UI Glossary
Living reference for consistent terminology across all ReGenesis specifications.
Panel — A top-level, dockable container within the main application window. Panels can be resized, collapsed, or rearranged.
Widget — A discrete, interactive UI control embedded within a panel or dialog. Examples: buttons, dropdowns, sliders, checkboxes, text fields, spin boxes.
Dialog — A modal or modeless pop-up window that appears on top of the main window to collect user input or display information.
Toolbar — A horizontal or vertical strip of icon-buttons or widgets providing quick access to frequently used actions.
Canvas — The central, interactive drawing/rendering area where the landscape design is visually composed.
Tree View — A hierarchical, expandable/collapsible list widget for nested structures (e.g., Project — Regions — Designs).
Filter Bar — A dedicated strip of filter widgets used to narrow a displayed list or dataset.
Status Bar — A narrow strip at the bottom of the main window. Everything is at the right-hand end, so that it is noticed in a wide window (decided 2026-12-26): first the name of the plant under the mouse or a hint about what the mouse would do there, then the size and area of the selected shape (also while it is being changed), the cursor coordinates and the snap distance.
Property Inspector — A panel or sub-panel for viewing/editing attributes of a selected object.
Context Menu — A right-click pop-up menu offering actions relevant to the item or area under the cursor.
Splitter — A draggable divider between adjacent panels that allows the user to resize panel dimensions.

# Widget Keys
These keys give concise definitions of UI elements.
TT — Tooltip indicator. Cyan circle (16x16px) with white "?" character. Positioned immediately right of associated widget with 4-8px spacing. Hover delay 300-500ms. Dark background (#333333) with white text.
CB — Combo box (QComboBox). Dropdown selector with predefined options. Shows current selection with down-arrow indicator.
CK — Checkbox (QCheckBox). Toggle control with label text to the right. Checked/unchecked states.
TB — Text box (QLineEdit). Single-line text entry field. May be read-only or editable as specified.
PB — Push button (QPushButton). Clickable action button with text label.
CS — Color swatch (QLabel 24x24px). Displays current color with 1px border (#999999). Clicking opens QColorDialog.
GB — Group box (QGroupBox). Bordered section container with bold header label.
RL — Read-only label (QLabel). Non-editable informational or computed text.
SP — Splitter (QSplitter). Draggable divider between adjacent panels.

# Theme, Consistency, and General UI Standards
The application is built with Python and PySide6, which provides the widget toolkit for all UI elements.
Tooltips: Tooltips shall be applied to all interactive widgets throughout the application, including: CB (combo boxes), CK (checkboxes), TB (text boxes), PB (push buttons), CS (color swatches), GB (group boxes), and SP (splitters). Tooltip indicators (TT) are shown in mockups to identify widgets that carry tooltips. Hover delay is 300-500ms. Tooltip text uses a dark background (#333333) with white text.
Use common widgets consistently throughout the application. Refer to the Widget Keys section for standard widget type definitions.

# ReGenesis File Types
ReGenesis uses two application-specific file types. Both use the rg prefix as a key on the ReGenesis name.

## Project File
Extension: .rgp. Stores all data for a single ReGenesis project, as JSON. Lengths are stored in feet whatever units are shown. Each design stores a random seed, so its plants stay in the same places when the project is reopened; a copy gets a new seed and so its own arrangement. The file has a format version: a file from a newer version of the app is refused with a message to update. Saving writes a temporary file first, so a failed save never damages the existing file (added 2026-12-25). Plants are stored by plant_id, so a renamed plant never breaks a saved project. The .rgp extension may also be associated with RealPlayer graphic files, but this usage is obscure and not considered a meaningful conflict.

## Macro File
Extension: .rgmacro. Stores a saved Plant Macro Language macro as plain UTF-8 text, one command per line. The longer extension is intentional — .rgm was rejected because it is used by RealPlayer Graphics Module files and some legacy video ROM formats.

# Project Lock Files

## Overview
ReGenesis uses lock files to protect project files from concurrent access. A lock file is created when a project is opened and removed when it is closed. Lock files are essential given ReGenesis's support for File — New Window, potential multi-user scenarios on shared network drives, and crash recovery needs.

## Lock File Naming
The lock file is created alongside the project file using the same name with a .lock suffix appended. For example: Smith.rgp becomes Smith.rgp.lock; Southeast.rgp becomes Southeast.rgp.lock.

## Scenarios Requiring Lock Protection
Multi-window (same user) — User opens Smith.rgp in Window 1, then opens Smith.rgp again via File — New Window.
Multi-user — Two users attempt to open the same project file from a shared network drive simultaneously.
Crash recovery — ReGenesis crashes with Smith.rgp open. The lock file remains on disk as a stale lock.

## Lock File Contents
The lock file is a JSON file containing the following fields: pid (process ID of the ReGenesis instance, used for stale lock detection on the same machine); user (login name of the user who opened the project); hostname (machine hostname, used to distinguish local vs. remote locks); timestamp (ISO 8601 datetime when the lock was created, fallback staleness indicator); window_id (unique identifier for the specific ReGenesis window holding the lock); regenesis_version (app version that created the lock, for diagnostic use).

## On Opening a Project
If no lock file exists, create one and proceed to load the project.
If a lock file exists and the lock is stale: present a recovery dialog. Title: "Project was not closed properly." Buttons: Recover | Open Anyway | Cancel. Recover brings back unsaved changes from the recovery copy (see Recovery Copies) as one undoable step; Open Anyway deletes that copy and opens the project as last saved. If there is no copy, nothing was lost and the project opens without asking, unless the lock came from another computer; then only Open Anyway and Cancel are offered (2026-12-26).
If a lock file exists and the lock is active: present an access dialog. Title: "Project is already open." Buttons: Open Read-Only | Cancel.

## Stale Lock Detection
Primary (Unix/macOS/Linux): Send signal 0 to the stored PID. If the process does not exist, the lock is stale. If it started after the lock was made, the number belongs to another program and the lock is also stale (2026-12-26).
Fallback — different hostname: Use the timestamp; if the lock is older than 24 hours it is considered stale.
Windows: OpenProcess, GetExitCodeProcess and GetProcessTimes do the same, including when the program started (tested on Windows 2026-12-31).
Where a lock file cannot be written, such as in a read-only folder, the project opens without one.

## Recovery Copies
Added 2026-12-26. Every 20 seconds each window copies projects with unsaved changes to ~/.regenesis/recovery/. A copy is deleted when its project is saved or closed. After a crash, a project that was never saved comes back when the app starts; for others the recovery dialog above appears when they are opened.

## Read-Only Mode
If the user chooses Open Read-Only: the project opens with all editing disabled. A persistent banner is displayed: "READ-ONLY: This project is open elsewhere. To make changes, save it under another name with File > Save As." A file that is open elsewhere cannot be replaced with Save As. The user may still view the project, generate reports, and export data. Save As... remains available.

## MVP Implementation Priority
Lock file creation and removal, stale lock detection, and the Open Read-Only option are included in MVP.
Deferred to post-MVP: "Switch to That Window" (brings the window holding the lock to the front) and "Notify When Available" (alerts the waiting user when the lock is released).

# Project Save/Close/Quit
Clean: The in-memory state matches what's saved on disk. Dirty: The in-memory state has been modified since the last save.

## Closing a Single Project
If the project has unsaved changes, show dialog: "Do you want to save the changes made to '[ProjectName]'?" Buttons: Save (default/highlighted) — saves then closes; Don't Save — closes without saving, loses changes; Cancel — aborts close, returns to project.
If the project has no unsaved changes, it closes immediately without prompt.

## Quitting ReGenesis
Iterate through each project with unsaved changes. For each dirty project, show the same save dialog. If the user clicks Cancel on any project, abort the entire quit operation. Only quit once all projects are resolved.

## Windows and Reopening Projects
Decided 2026-12-26. New Window opens an empty window in the same app. Windows share preferences, plant names and the clipboard for regions and designs; each has its own projects, selection and undo. Quit closes every window. When the app starts, it reopens the projects that were open in each window, unless Preferences > Files > "When ReGenesis Starts" is set to "Start empty". Projects that are missing or open elsewhere are skipped, with a note in the status bar. The list is in ~/.regenesis/session.json.

Double-clicking a project (added 2026-12-28). On a Mac, double-clicking a .rgp file in Finder, or dropping it on the Dock icon, opens it in ReGenesis. If the app is not running, it starts, reopens last time's projects as usual, and then opens and selects this one. If the app is running, the project opens in the window used last. If a window has it open already, that window comes to the front with the project selected. If a question or a file dialog is open, the project waits until that is closed. The app tells macOS that it owns the type org.regenesis.project (.rgp). On Windows and Linux the installers will set this up.

## Reason for Supporting Independent Sessions
Template/Starting Point Pattern: Session 1 holds a proven design as reference; Session 2 holds a new project based on that approach.
Before/After Comparison: Session 1 holds the current design version; Session 2 holds an experimental variation.
Multi-Site Projects: Session 1 holds the north property design; Session 2 holds the south property design.
Teaching/Presentation: Session 1 holds an example project (read-only for demo); Session 2 holds the student's workspace.
Data Entry from Reference: Session 1 holds a scanned plan or photos; Session 2 holds ReGenesis for data entry.

# Copy/Cut/Paste/Drag-Drop
Basic support for text in text fields, macro language, and text entry widgets and project tree names.
Higher level support includes nodes on the project tree: copy/paste, cut, cut and paste nodes with auto-renaming, and drag/drop to new locations. Support for canvas objects is discussed elsewhere.

# Undo/Redo

## Overview
ReGenesis implements a comprehensive undo/redo system. Each edit produces a new version of the project that shares its unchanged parts with the old one, and undo returns to the earlier version (decided 2026-12-25, instead of the Command pattern, because no edit needs its own undo code). Single undo/redo stack per Project (global across all panels). Typing in the macro editor without a pause is one undo step. An edit that changes nothing adds no step. Unlimited action history (alternative: 100-500 action cap if memory constraints arise). History is not persisted when saving project files.

## Modified State Tracking
Dirty Flag: Undo/redo operations update the project's "modified" state. Save Point: When the user saves, the current position in the undo stack is marked. Undoing back to the save point clears the modified flag.

## Undoable Actions

### Project Tree Operations
Add Design, Add Region, Delete Design, Delete Region, Rename Design/Region, Move Design/Region to different parent, Reorder items within parent, Cut, Paste, Duplicate, Include in Project, Clear Plants and Macros.

### Properties Panel Operations
Change project location, change native radius threshold, change Design soil type/sunlight/moisture/size, modify property inheritance settings.

### Plant Filters / Plant Selector Operations
Add/remove/modify filter criterion, reset filters, add/remove plant from Design, enable/disable individual plant.

### Canvas/Design Editor Operations
Create/delete boundary polygon, move/add/remove boundary vertices, resize or move entire boundary.

## Non-Undoable Actions
View operations (zoom, pan, fit), selection operations, navigation (expand/collapse tree nodes), and application state (window position, panel layout, preferences) do not create undo history entries.

## User Interface
The Edit menu displays dynamic labels indicating what will be undone/redone, for example: "Undo Add Plant (Cmd+Z)" and "Redo Change Soil Type (Shift+Cmd+Z)". When no action is available, "Can't Undo" and "Can't Redo" are shown grayed out with no shortcut.
Undo: Cmd+Z (macOS) / Ctrl+Z (Windows/Linux). Redo: Shift+Cmd+Z (macOS) / Ctrl+Y or Ctrl+Shift+Z (Windows/Linux).

# Properties Panel When Project Node is Selected

## Two-Tab Layout
The Properties panel uses a QTabWidget with two tabs: "Properties" and "Info." The active tab is preserved when switching between nodes of the same type. When switching between node types, the tab resets to "Properties."

## Properties Tab
New project starting values (decided 2026-12-25): Locality Pref. adjacent county; size 60 x 40 ft (18 x 12 m); latitude and longitude from Preferences. New nodes are named "Untitled Project," "Region 1" and "Design 1," numbered to stay unique, with the name selected so the user can type over it.
Dynamic heading: "Project: [name]." Widgets, top to bottom:
Latitude / Longitude: Two numeric TB on a single row, latitude on the left and longitude on the right, each restricted to 2 decimal places (~1.1 km precision). TT: "Lat./Long. are restricted to 2 decimal places for security."
Home County: CB showing the county in which the project is located, used as the basis for locality-based plant filtering. When the user enters or changes the lat/long values, the app finds the county whose boundary contains the point and selects it, after a 500ms debounce delay. The list shows that county first, followed by its adjacent counties in alphabetical order, so the user can correct the choice near a border (decided 2026-12-25). Each entry displays the county name and state abbreviation, e.g. "Olmsted, MN". If the point is in no county (for example, just offshore), the county with the nearest boundary is used. If the location is outside the area the database covers, the field shows "No county found for this location." TT: "Select the county your project is located in. Used to determine which plants are considered local."
Length Units: Radio button pair (Feet / Meters). TT: "Sets length units used throughout the project."
Project Size (2026-12-27; was "Length / Width"): Two TBs. Width is the size from left to right on the canvas, and Depth from bottom to top. TT for Width: "The project's size from left to right on the canvas." TT for Depth: "The project's size from bottom to top on the canvas. It is not called Height because in ReGenesis that means how tall plants grow."
North Angle (2026-12-27): TB, blank by default. Where north is on the canvas, in degrees clockwise from the top: 0 is toward the top, 90 the right side, 180 the bottom and 270 the left side. Any angle can be entered, because beds often follow a road or sidewalk; negative numbers are changed to 0-360 (-45 becomes 315). RL below it says which way the top of the drawing faces, to the nearest of eight directions, e.g. "Top of drawing faces about northwest." The angle is only a label: it does not turn the design or affect plants. The TT explains the angles and how to find one with a phone's compass (360 minus the heading read while facing the way the top of the drawing faces).
Locality Units: Radio button pair (Miles / Km). Controls the unit used when displaying distances in reports and distance-related UI labels. Does not affect plant filtering calculations. TT: "Sets the distance unit used in reports and labels."
Locality Pref.: CB with options: same county, adjacent county, 100 mi./160 km. TT: "Selects allowable distance to include plants from property location."
Defaults for this project (decided 2026-12-25): a group heading over the five shared properties (Soil Moisture, Soil Type, Sun, Min Height, Max Height) and Spacing, with the same options as in the Region panel but no Inherit checkboxes. They start as copies of the Preferences values. Regions and designs directly under the project inherit from them, so a change here reaches every node that inherits.
Finding the database (decided 2026-12-25): the app looks for a folder named "databases" beside it or in the folders above it. If there is none, the first folder the user chooses becomes the default for all projects. The app we build for ourselves has no plant data inside. A copy for download has the starter database inside, because a Mac may run a downloaded app from a temporary place, where it could not find a folder beside it; the build refuses databases that may not be shared (2026-12-31).
Browse (Database): PB that opens QFileDialog to choose a folder, not a file: a plant database is a folder. It opens where the current database folder can be seen and picked. TT: "Choose the folder that holds the plant database."
Details (Database): PB that opens a popup with the database's folder, numbers of plants, families, plants with a known range, states and counties covered, its data credits, and a list of the plants without a known range (2026-12-26). TT: "Show database details."
Use default: CK, checked by default. When checked, uses the database defined in Preferences. TT: "Select to use default database (as defined in preferences)."
Database name: RL displaying the folder name of the active database and its number of plants. No tooltip.

## Info Tab
All fields are RL. Values update automatically. Sections: Structure (Regions, Designs), Plants (Total species, Total quantity), Bloom Coverage (Earliest bloom, Latest bloom, Months covered as "N of M"), Height Range (Shortest, Tallest). Deferred: Final field selection deferred pending scoping of the plant quantity system.

# Properties Panel When Region is Selected

## Two-Tab Layout
The Properties panel uses a QTabWidget with dynamic heading: "Region: [name]." This panel has two tabs: "Properties" and "Info." The Properties tab contains all editable region property fields. The Info tab provides read-only summary statistics aggregated across descendant designs.

## Properties Tab
Inherit (one checkbox per property; decided 2026-12-25, replacing the single "Inherit properties from parent" switch): Each property below has its own Inherit CK, checked by default. While checked, the field shows the parent's value in gray and follows any later change to it. Changing the value unchecks the box for that property only; checking it again restores the parent's value at once. Undoable. TT: "Use the value from [parent name]."
Soil Moisture: CB. Options: Wet, Medium-Wet, Medium, Medium-Dry, Dry. TT: "Choose your typical soil moisture."
Soil Type: CB. Options: sandy, loam, clay. TT: "Best fit to your soil type."
Sun: CB. Options: full sun, part shade, shade. TT: "Select sun exposure."
Min Height: CB. Options: 6"/15cm, 1'/30cm, 2'/61cm, 3'/91cm, 4'/122cm, 5'/152cm, 6'/183cm, 8'/244cm. TT: "Select minimum plant height."
Max Height: CB. Same options as Min Height, plus "no limit". TT: "Select maximum plant height." If Min Height is above Max Height, a red note says so; it is not blocked (decided 2026-12-25).
Spacing: numeric spin box, 0.5x-2.0x in steps of 0.05. Has its own Inherit checkbox like the other properties. TT: "How much room each plant gets, as a multiple of its mature spread. Lower values plant more closely; higher values leave more space."

## Info Tab
All fields are RL. Aggregates across descendant designs only. Sections: Structure (Sub-regions, Designs), Plants (Total species, Total quantity), Bloom Coverage, Height Range.

# Properties Panel When Design is Selected

## Two-Tab Layout
The Properties panel uses a QTabWidget with dynamic heading: "Design: [name]." This panel has two tabs: Properties and Info. The Properties tab contains all editable design property fields. The Info tab provides read-only summary statistics for this design. This panel differs little from the Properties panel when a Region is selected. Specific differences are: "Design" instead of "Region" for the dynamic heading, and the Info tab lacks a Structure heading listing region and design counts.

## Properties Tab
Inherit (one checkbox per property; decided 2026-12-25, replacing the single "Inherit properties from parent" switch): Each property below has its own Inherit CK, checked by default. While checked, the field shows the parent's value in gray and follows any later change to it. Changing the value unchecks the box for that property only; checking it again restores the parent's value at once. Undoable. TT: "Use the value from [parent name]."
Design Type: CB. Options: plants, water, turf grass, pathway, hard surface, building. Water (added 2026-12-27) is one type for ponds, streams and the like; the name and shape say which. Both plants and water can hold plants (2026-12-28). TT: "Plants can be placed in 'plants' and 'water'; other types are used to better visualize region(s)." Belongs to designs only: it has no Inherit checkbox and always starts as plants (decided 2026-12-25).
Designs without plants (decided 2026-12-25): when Design Type is anything but plants or water, the properties below are hidden, and the Plant Macro Language and Plant Selector panels show "This design type has no plants." Plants and macros already entered are kept and return if the type is changed back to plants.
Water designs (decided 2026-12-28): they take plants as a planting bed does, with the same macros, Plant Selector, Bloom Movie, lists and totals. Only plants that grow in standing water are offered. A water design without plants chosen is simply open water, of any size, and gets no warning.
Soil Moisture: CB. Options: Wet, Medium-Wet, Medium, Medium-Dry, Dry. TT: "Choose your typical soil moisture." In a water design it shows "Water", grayed out and without an Inherit checkbox; "Water" is not offered anywhere else (2026-12-28).
Soil Type: CB. Options: sandy, loam, clay. TT: "Best fit to your soil type."
Sun: CB. Options: full sun, part shade, shade. TT: "Select sun exposure."
Min Height: CB. Options: 6"/15cm, 1'/30cm, 2'/61cm, 3'/91cm, 4'/122cm, 5'/152cm, 6'/183cm, 8'/244cm. TT: "Select minimum plant height."
Max Height: CB. Same options as Min Height, plus "no limit". TT: "Select maximum plant height." If Min Height is above Max Height, a red note says so; it is not blocked (decided 2026-12-25).
Spacing: numeric spin box, 0.5x-2.0x in steps of 0.05. Has its own Inherit checkbox like the other properties. TT: "How much room each plant gets, as a multiple of its mature spread. Lower values plant more closely; higher values leave more space."
Water Depth (decided 2026-12-28): CB, to the right of Spacing. How deep the water is where the plants will grow. Options: Any depth (the starting value), Shoreline, 0–6 in (0–15 cm); Shallow, 6–18 in (15–45 cm); Deep, over 18 in (over 45 cm). The closed box shows only the zone's name. No Inherit checkbox: it belongs to one design. For other design types it shows a dash and is grayed out. To plant a pond's edge, the user draws a smaller water design inside the pond's shape; the outer one then gets only the ring (see "A shape inside another" in Stage 6).

## Info Tab
Sections: Plants (Species selected, Total quantity), Bloom Coverage, Height Range, and Boundary (Area, without the designs that lie inside it; Perimeter — displays "No boundary defined" in italic if no polygon is defined). Scope: Design Info shows only this design's own data; no Structure section.

# Plant Selector Panel

## Identification
User documentation name: Plant Selector. Specification name: Plant panel. Occupies the top cell of column 2, sharing a vertical splitter with the Filters panel below it.

## Overview
The Plant panel is the primary interface through which the user browses, evaluates, and selects native plants for inclusion in a design. In Design Node mode the panel is fully interactive. In Region/Project Node mode the panel displays a read-only aggregation of plants from all descendant design nodes, with selection controls disabled and the Filters panel inactive.

## Panel Structure
Four vertically stacked sub-areas from top to bottom: the Toolbar, the Column Header row, the Plant List, and the Month Label strip.

## Toolbar
A QToolBar spanning the full width of the panel, organized into two horizontal rows. Row 1 contains plant list management controls and the Mode Indicator. Row 2 contains find/search controls and column visibility checkboxes. Tooltip strings for all toolbar buttons are defined in the companion "Plant Selector Panel — Toolbar Specification" section.

### Mode Indicator
Non-interactive label at the right end of Row 1. Line 1: "Node: type" (Design, Region, or Project). Line 2: node name. Light green background and border. Displays "No selection" when no node is selected. Updates automatically when Project Tree selection changes.

### Column Visibility Checkboxes
"Bloom" toggles the Bloom Indicators column; "Qty" toggles the Quantity column. Both default to checked. Available in both panel modes.

## Column Header Row
Each header is a clickable sort control: single click sorts ascending (up arrow); clicking again sorts descending (down arrow). Active sort column receives a subtle blue tint and colored bottom border. Column widths are user-adjustable by dragging the divider between header cells (QHeaderView).

## Plant List
A scrollable, read-only list of plant entries. The user may select and copy text using standard OS copy behavior. Paste into the Plant List is not permitted.

### Row States
Enabled rows: dark italic scientific name, dark gray common name, full-color bloom indicator boxes, numeric quantity.
Disabled rows: medium gray text, heavily desaturated low-opacity bloom boxes, dash in quantity cell.
Focused row: most recently clicked row; OS-standard blue selection highlight. Only one row focused at a time.

## Plant Name Column
Leftmost, widest column. Scientific name (italic) with the common name (normal, smaller) on a second line below it, as in the main window mockup (2026-12-26). Display format controlled by Preferences. Clipped with ellipsis when too narrow.

## Bloom Indicators Column
One small colored rectangle per month, from the earliest bloom_start to the latest bloom_end among the plants in the list, the same rule as the Bloom Movie timeline (decided 2026-12-25). Bloom months use the plant's bloom_color_main shade. Months with no bloom show a neutral gray box. Disabled rows render at reduced opacity and saturation. Month labels appear in a fixed strip immediately below the Plant List.

## Quantity Column
Rightmost column. Computed plant specimens for the current context. In Design Node mode: allocation for that design. In Region/Project Node mode: sum across descendant designs. Disabled rows show a dash. Right-aligned. In a design, a plant with less room than its target shows its number in amber, with a tooltip such as "There was room for 12 of the 15 planned."

## Column Sort Behavior
Plant Name: alphabetically by the first name token displayed per Preferences. Bloom Indicators: by dominant bloom color using HSL hue order (ascending: reds, pinks, purples, blues, whites, yellows, oranges). Quantity: numerically; disabled rows (dash) sort to bottom in ascending order.

## Panel Modes

### Design Node Mode
Mode Indicator shows "Node: Design." Full plant population displayed. Selection controls enabled. Filters panel active.

### Region Node Mode
Mode Indicator shows "Node: Region." Aggregated plant list from all descendant designs. Selection controls disabled. Filters panel inactive.

### Project Node Mode
Equivalent to Region Node mode; aggregation spans all designs in the entire project.

### Empty/No-Selection States
No node selected: "Select a node in the Project Tree." Region/project with no descendant designs: "No designs found in this node type." These states suppress column headers and month label strip.

## Row Interaction
Single left-click: sets focused row. Shift+click extends selection. Cmd/Ctrl+click toggles individual rows. Double left-click or right-click: focuses row and opens context menu anchored to the top-left corner of the clicked row.

## Context Menu
Items: "Enable" or "Disable" for the selected plants (added 2026-12-26), "Change Color..." and "Reset Color" (see Choosing a Color for a Plant), "View Plant Info...", which opens the Plant Info popup for the focused plant, "Choose Name...", which sets the name shown for that plant (see Choosing a Name for One Plant), and "Modify Plant..." (see My Plants; added 2026-12-28). Additional items anticipated in future specification iterations.

## Implementation Notes
Implemented using QTableWidget or QTreeWidget with QHeaderView. Vertical scrollbar always shown (Qt::ScrollBarAlwaysOn). Horizontal scrollbar as needed. Bloom indicator boxes rendered via QStyledItemDelegate. Row focus uses QAbstractItemView selection model.

# Plant Selector Panel — Toolbar Specification

## Identification
This section specifies the toolbar of the Plant Selector panel. Documented separately due to its volume of detail.

## Overview
QToolBar organized into two horizontal rows. Row 1: plant list management controls and Mode Indicator. Row 2: find/search controls and column visibility checkboxes. All buttons implemented as QToolButton.

## Button Visual Conventions
Toggle buttons: OFF state (light background, normal text); ON state (darkened background, colored border, inset shadow). Action buttons return to default appearance immediately after activation.

## Toolbar Row 1

### Button 1 — Removed
The Refresh button was removed 2026-12-25; the list updates automatically (see Stage 5). The other button numbers are unchanged.

### Button 2 — Auto-Enable Mode (Toggle)
Default OFF. When OFF (Extended Selection mode): single-click focuses, Shift+click extends, Cmd/Ctrl+click toggles individual rows, Spacebar toggles enabled/disabled state of selected rows; if any of them is disabled, all are enabled. When ON: each click immediately toggles that plant's state; multi-row selection not operative.

### Button 3 — Show Enabled (Toggle)
Default ON. When ON, enabled plants are included in the visible list. Combined with Button 4: both ON = all plants; B3 ON + B4 OFF = enabled only; B3 OFF + B4 ON = disabled only; both OFF = empty list.

### Button 4 — Show Disabled (Toggle)
Default ON (changed 2026-12-25, because plants start disabled and the list would otherwise open empty). When ON, disabled plants are included in the visible list.

### Button 5 — Enable All (Action)
Sets all plants in the current design's population to enabled, regardless of current state. Operates on the full population, not only visible rows.

### Button 6 — Disable All (Action)
Sets all plants to disabled, regardless of current state. Operates on the full population.

### Mode Indicator
Non-interactive label pushed flush right by a flexible spacer. Two lines: "Node: type" and node name. Light green background and border. Displays "No selection" when no node is selected.

## Toolbar Row 2

### Widget 8 — Find Field (QLineEdit)
Search icon on left interior edge, placeholder text "Find plant...." Expands to fill available horizontal space. Entering non-whitespace activates find mode: list filtered or highlighted for case-insensitive matches against the displayed name format. Clearing exits find mode.

### Widget 9 — Find Next (Action)
Active only during find mode. Advances focus to next matching plant, wrapping from bottom to top. Keyboard shortcut: F3. Grayed when find mode is inactive.

### Widget 10 — Show Only Matches (Toggle)
Active only during find mode. Default OFF. When ON, filters list to show only matching rows. Typical workflow: search, Show Only Matches, Cmd+A, Spacebar to bulk-toggle. Resets to OFF when find mode exits.

### Widget 11 — Clear Search (Action)
Clears Find field, exits find mode. Keyboard shortcut: Escape. Grayed when find mode is inactive.

### Column Visibility Checkboxes
"Bloom" and "Qty" checkboxes at the right end of Row 2. Both default to checked. Plant Name column expands to fill reclaimed width when either is unchecked. Available in both panel modes.

## Plant Enabled and Disabled States
Enabled: full-color text and bloom indicator boxes at full opacity. Disabled: gray text (~60% brightness), bloom boxes at 45% opacity and 40% color saturation. The enabled/disabled flag is per-design. Toggle button states (Buttons 2, 3, 4, 10) are preserved independently per design node.

## Button Tooltips
Row 1: Button 2 Auto-Enable Mode — "Toggle Selection Mode (T)"; Button 3 Show Enabled — "Show Enabled Plants"; Button 4 Show Disabled — "Show Disabled Plants"; Button 5 Enable All — "Enable All"; Button 6 Disable All — "Disable All".
Row 2: Widget 8 Find field — placeholder text "Find plant..." serves as the prompt; no separate tooltip required. Widget 9 Find Next — "Find Next (F3)"; Widget 10 Show Only Matches — "Show Only Matches"; Widget 11 Clear Search — "Clear Search (Esc)".

## Keyboard Shortcuts Summary
T — Toggle Auto-Enable Mode. Spacebar — Toggle enabled/disabled state of selected rows (or clicked row in Auto-Enable mode). Cmd+A — Select all currently visible rows. Cmd+C — Copy selected row text to clipboard (paste not permitted). F3 — Find Next. Escape — Clear Search.

## State Table Reference
The State Table defining exact text colors, background colors, and opacity values for all row state combinations is defined in a companion specification document.

# Plant Selection Pipeline

## Overview
ReGenesis assembles a plant list for a given design through a multi-stage pipeline. Each stage narrows or modifies the candidate plant pool; the output of each stage serves as the input to the next.

## Stage 1: Database Selection
The pipeline begins with selection of a plant database associated at the project level. No filtering has occurred; every plant record in the selected database is a candidate.

## Stage 2: Location and Locality Filtering
Project-level properties (latitude/longitude, Home County, and Locality Pref.) are used to identify the set of counties whose native plants are candidates for inclusion.
Home county determination: The app tests the project lat/long against county boundaries and selects the county that contains it; the user can override this with any adjacent county (decided 2026-12-25). Boundaries come from a simplified U.S. Census county boundary file shipped with the app (`county_boundaries.json`, 1:5,000,000 scale, public domain). A point just offshore takes the nearest county within 3 miles; anywhere else outside every county, no home county is selected and the user is told that the location is outside the area covered. Coordinates are accurate to about 1 km, so the override is still needed for locations very close to a border.
Locality Pref. — same county: The candidate county set contains only the home county.
Locality Pref. — adjacent county: The candidate county set contains the home county plus all counties listed in its adjacent array in jurisdictions.json. No distance calculation is required for this option.
Locality Pref. — 100 mi/160 km: The candidate county set contains the home county, all of its adjacent counties, and every county whose centroid is within that distance of the project lat/long (great-circle distance). Including the adjacent counties means a wider setting never offers fewer plants than a narrower one (decided 2026-12-25). Settings of 200 and 300 miles are post-MVP (Open Item 27).
Once the candidate county set is determined, the app looks up the plants native to at least one of those counties. This takes about 0.02 seconds, so the lists are not saved to disk (decided 2026-12-25). The result becomes the input to Stage 3. An `introduce` line in a design's macro can let in plants from elsewhere (see Stage 4).

## Stage 3: Design Property Filtering
Design-level properties are evaluated against each plant remaining after Stage 2. A plant is removed from the candidate list if it fails any of the active filter criteria. Filtering applies only to properties that have been explicitly set on the design node (or inherited from a parent region); unset properties do not filter.
Sun exposure: The plant's sun list must contain at least one value matching the design's Sun setting.
Soil moisture: The plant's soil_moisture list must contain at least one value matching the design's Soil Moisture setting. Not used for water designs.
Water (2026-12-28): a water design offers only plants with water_depths, and if a Water Depth is chosen, only those whose list contains it. Many of them also suit a bed with Wet soil.
Soil type: The plant's soil_type list must contain at least one value matching the design's Soil Type setting. Plants with no soil_type data always pass (decided 2026-12-25; currently that is every plant, until a data source is found).
Height: The plant's height range (height_min_ft to height_max_ft) must overlap the design's height range (Min Height to Max Height). A Max Height of "no limit" removes the upper bound. Overlap is defined as: plant_max >= design_min AND plant_min <= design_max. Example: a plant with range 1-2' against a design setting of 2-6' is accepted (ranges touch at 2'). A plant with range 1'0"-1'11" against the same setting is rejected (no overlap).

## Stage 4: Macro Language Processing
First, `introduce` commands let in plants that failed the location filter of Stage 2, and `allow` commands let in plants that failed the filters of Stage 3. A plant that failed both needs both (2026-12-28). Then two sequential sub-pipelines: Sub-pipeline 1: include and exclude commands processed top-to-bottom, producing a resolved plant list. Sub-pipeline 2: count and weight commands applied to the resolved list. Later commands take precedence. Count and weight are mutually exclusive per plant; spacing can be combined with either. A detailed specification of Stage 4 command syntax, precedence rules, and visual feedback is provided in the companion Macro Language documents.

## Stage 5: Plant Selector Presentation
The candidate pool is presented in the Plant Selector Panel. The user manually enables or disables individual plants, providing final editorial control before quantities are committed.
Starting state (decided 2026-12-25): every plant starts disabled. An `include`, `introduce`, `allow`, `count` or `weight` line that matches exactly one plant in the resolved list enables that plant, unless the user has disabled it by hand. A line that matches several plants applies only to those already enabled, and the Log tab says so, for example: "'golden alexanders' matches 2 plants; it applies only to those you have enabled."
Updating (decided 2026-12-25): the plant list and quantities update automatically shortly after any change to properties, macros, plant choices or the polygon. The user's choices are always kept. An enabled plant that stops matching is left out of the counts but remembered, and returns if it matches again. Until then it appears at the bottom of the Plant Selector under the heading "Chosen, but no longer a match," in gray, with the reason (for example, "needs full sun" or "excluded by line 1"). It can be disabled there. The Log tab gets one line per change, for example: "Dry Bank: 1 chosen plant no longer matches."

## Stage 6: Final Count Calculation

**Overview (added 2026-07-25), two steps:**
1. **Spacing first.** Apply the spacing multiplier to every plant's spread, cascading from an app-wide default through region and design to a per-species macro override. This gives each plant's spaced footprint, which all later steps use.
2. **Area → weight conversion, then packing.** Using the design's available area, reserve area for every `count` plant first, then share what is left among the `weight` plants to get target quantities per species (detail below). Those targets then feed the placement algorithm, which is specified in the step-by-step walkthrough below — it decides how those targets are actually realized as positions on the canvas, intermixed rather than segregated by species.

**Spacing (decided 2026-12-25).** One setting, `spacing`, controls the minimum distance between plants.
- `spacing` multiplies a plant's spread to give the room it is allotted. At 1.0x mature circles just touch; above 1.0x leaves gaps; below 1.0x lets mature circles overlap. **Default 0.9x.** Range 0.5x-2.0x.
- Cascade, each level overriding the one before: Preferences (copied into the project at creation), region, design, then species via the `spacing` macro verb.
- Two plants must be at least `r1 x spacing1 + r2 x spacing2` apart, where `r` is half the unmodified spread, so species with different spacings can be mixed.
- The canvas always draws circles at mature size (unmodified spread), so crowding shows as visible overlap. Circles have the plant's Bloom Movie color, and the status bar names the plant under the mouse (2026-12-26).
- A bed that is only moved keeps its arrangement of plants (2026-12-26).
- `density`, `packing` and `overlap` are not accepted as synonyms, because "density 1.5x" suggests more plants while `spacing 1.5x` gives fewer.

**`count` plants come first (decided 2026-12-25).** `count N` means exactly N plants: the user has N of them and wants them all in this design. Placing fewer is never an acceptable result. If N can fit, the app must find room for them; failing to is a bug in the app. They are placed before anything else, and if they cannot all be placed the user gets an error and decides what to change. `weight` plants share the area that remains, by count: equal weight means equal plant count, not equal area (2026-07-22 decision).

`lambda = (plantable_area - sum(count_i x footprint_i over count plants)) / sum(weight_i x footprint_i over weight plants)`, and each `weight` plant's target is `floor(lambda x weight_i)`. No iteration is needed.

The formula alone is an **idealized target**: it assumes zero wasted space and does not check that the plants fit the polygon. The walkthrough below addresses both, through the plantable-area factor (Step 4) and placement (Steps 6-9).

### Step-by-Step: From Design to Final Plant Counts
Added 2026-12-25. This is the single ordered walkthrough of every factor that affects how many of each plant a design gets. Each species ends with two numbers: a **target** (Steps 1-5) and a **placed** count (Steps 6-9). The placed count is the final count.

**Inputs:** the design polygon; the enabled species from Stage 5; each species' `weight` or `count` (default `weight 1x`); spacing.

1. **Collect the species.** Use only plants that survived Stages 2-4 and are enabled in the Plant Selector. Only designs of type `plants` and `water` are processed. If there are no species or no polygon, stop with no counts.
2. **Measure the bed.** Compute the polygon's area (shoelace formula).
3. **Find each plant's spaced footprint.** `footprint = pi x (spread x spacing / 2)^2`. Spread is the midpoint of `spread_min_ft` and `spread_max_ft`, or the Default Spread (1.0 ft) if missing. Spacing is resolved through the cascade above (default 0.9x). Larger spacing means fewer plants.
4. **Find the plantable area.** `plantable_area = polygon_area x 0.55`. The rest allows for gaps between circles, which no packing can fill. The factor is the same at every spacing, because spacing is already in the footprint.
5. **Set targets.** Each `count N` plant's target is N. The `weight` plants share the remaining plantable area using `lambda` above, rounded down. Any enabled `weight` species that comes out at 0 or below gets a target of 1.
6. **Place the `count` plants.** Each layout attempt starts with an empty bed:
   - Pick the unfinished `count` species with the largest spaced diameter, and try random points for it. If species are equal in size, pick the one with the most plants left to place. Large plants go first because small ones can fill the gaps between them, but not the reverse.
   - Accept a point if its distance to every placed plant is at least `r1 x spacing1 + r2 x spacing2` and its distance to the bed edge is at least `r x spacing`. Below 1.0x, mature plants may therefore extend slightly past the edge.
   - After 3,000 consecutive failed tries for a species, set it aside. When every unfinished species is stuck, nudge (Step 8) and try again, up to M times.
   - If `count` plants are still unplaced, **squeeze:** put every missing one in anyway, wherever there is most room, then push overlapping plants apart and in from the edge, over and over, until every plant obeys the rules above. If that stalls, move one of the most crowded plants somewhere roomier and continue.
   - If squeezing fails too, abandon this layout and start the next one.
7. **Place the `weight` plants** around them using the same rules, nudging up to M times when stuck. `count` plants can move but are never removed.
8. **Nudge.** Make 20 passes over every placed plant, `count` and `weight` alike. Each plant is offered a random move of up to 0.4 x its radius in x and in y, kept only if the new position obeys the Step 6 spacing and boundary rules. This shuffles small gaps together into usable ones.
9. **Repeat and keep the best.** Make up to N layouts with different random seeds. Keep the one with the smallest total unplaced area; break ties by largest planted area. Stop as soon as a layout meets every target. N = 10 layouts, M = 10 nudge rounds per placement phase; N is "Packing attempts" in Preferences.
10. **Report.**
    - **Error** if no layout could place every `count` plant. Name the species and numbers, and say what would fix it. The app tries the design's spacing in steps of 0.05 down to 0.5x and names the widest that works (plants with their own `spacing` line keep it). Example: "Could not fit all count plants: Compass Plant, 11 of 14 placed. All of them would fit at spacing 0.85x. You can also lower a count, enlarge the bed, or remove a count plant." If none works: "Closer spacing alone is not enough. Lower a count, enlarge the bed, or remove a count plant." Show the best partial layout of the `count` plants, with no `weight` plants, until the user resolves it. Because placement is random, the error means "not found in N attempts," not proof that it is impossible. It should come up only when the plants need nearly all the room there is, or more. In tests, `count` plants fit at up to 98% of the largest size known to be possible for 10 to 50 equal circles in a square.
    - **Otherwise,** the final count is the number placed. A `weight` species that falls short of its target is shown as target vs. placed, as information rather than an error.

**Worked example** (100 sq ft bed, spacing 0.9x, so plantable area = 55 sq ft):

| Species | Command | Spread | Spaced footprint | Target |
|---|---|---|---|---|
| A | `weight 1x` | 1.5 ft | 1.43 sq ft | 8 |
| B | `weight 2x` | 1.25 ft | 0.99 sq ft | 17 |
| C | `count 5` | 2.5 ft | 3.98 sq ft | 5 |
| D | `weight 1x` | 1.0 ft (default spread) | 0.64 sq ft | 8 |

C reserves 19.88 sq ft, leaving 35.12. `lambda = 35.12 / 4.06 = 8.66`, giving A 8, B 17, D 8. All 38 plants were placed in every trial.

**Speed (measured in the app 2026-12-25):** about 0.1 seconds for a 1,000 sq ft bed of 863 plants. A bed that cannot meet its targets takes longer, because every layout is tried: usually under 10 seconds, and up to about 17 seconds for more than 1,000 `count` plants of one species in 1,000 sq ft. Run placement off the UI thread and cancel it when the design changes. The code skips parts of the bed where a plant certainly cannot go, which changes the speed but not the rules above.

**Supported design size (decided 2026-12-25): up to 1,000 sq ft (about 93 sq m) per design,** roughly 1,000 plants at 1 sq ft each. ReGenesis is not meant for large meadows. Placement quality and speed are tested and tuned only up to this size. The limit applies to each design, not to a whole project, and only to designs with plants (open water can be any size). Larger designs are not blocked, but the Log tab shows a warning: "This design is larger than 1,000 sq ft. Plant placement may be slow or incomplete. Consider dividing it into smaller designs, or designing a smaller sample area."

**A shape inside another takes its space (decided 2026-12-28).** If a design lies completely inside another, the space is the inner one's, whatever the two types are: a patio in a planting bed, deep water in a pond's shoreline, a flower bed in a lawn. Edges may touch.
- The outer design's plants, area and counts cover only what is left, for example a ring. Its plants keep the usual distance from the inner shape's edge.
- It works in any number of layers. The inner design does not need plants.
- Designs left out of the project take no space, except within a region that is itself left out.
- Moving or reshaping the inner design rearranges the outer one's plants. Moving the outer design does not bring the inner one along; putting both in a region does.
- If the inner design crosses the outer one's edge, or both have the same shape, the rule does not apply and the next paragraph does.

**Partly overlapping shapes are the user's responsibility (decided 2026-12-25; warning added 2026-12-27).** Apart from the rule above, Stage 6 fills the whole outline of a design. Keeping planting beds off walks, driveways, buildings and other beds is up to the user. ReGenesis does not remove the overlapping area, but the Log and Summary tabs warn when a bed with plants chosen shares 1 sq ft or more with another such bed ("Left Bed overlaps Right Bed by about 12 sq ft. Both have plants there.") or with open water, a building, a pathway or a hard surface ("... Plants are still placed there."). There is no warning for turf grass, which beds normally lie on, for beds without plants chosen, or for designs not included in the project, which may be alternatives.

**Guiding principle (decided 2026-07-24): the computed count and canvas placement are advisory guidance, not a physical guarantee.** Real gardeners don't plant exactly what's shown — they start from ReGenesis's suggested species and quantities, physically place plants with their own judgment on spacing, and fudge the result to fit what they have on hand (if ReGenesis says 11 will fit and the gardener has 12, they'll make 12 work). Plants also die, get eaten, or get trampled after planting — nothing about a real planting stays fixed anyway. This means the placement algorithm should prioritize being **fast and reasonably good** over chasing perfect combinatorial optimality (e.g. the hex-lattice phase-resonance work in `mockups/hex_packing_explorer.html` is interesting but explicitly not worth over-investing in for this reason — see that file's own notes). It also means spacing below 1.0x is a legitimate, useful choice rather than a compromise to be minimized: real plants touching or slightly overlapping at maturity is normal garden density, not a flaw in the algorithm.

# Stage 4 Macro Language Processing — Detail Specification

## Command Syntax
Each active line consists of a verb followed by a noun. Lines beginning with # are comments and ignored. Filter verbs: include (synonym: add), exclude (synonyms: remove, omit, delete), introduce, allow. Quantity verbs: weight, count, spacing. Verb matching is case-insensitive.
Nouns identify plants through: plain common or scientific name, genus-only reference, genus/species pair, qualified reference (genus=, species=, family=), or wildcard pattern (* or ?). Noun matching is case-insensitive.

## The Two Sub-Pipelines
Stage 4 processes commands in two sequential passes. Before them, introduce and allow commands let in plants that the location or the design's settings rule out, wherever in the macro they are (2026-12-28). Pass 1 applies include/exclude commands top-to-bottom to produce a resolved plant list. Pass 2 applies count/weight commands to that resolved list. Because the passes are independent, include/exclude commands never directly conflict with count/weight commands.

## Precedence: Latter Commands Trump Earlier Commands
Within each sub-pipeline, a command on a later line takes precedence over any earlier command governing the same plant. Example: exclude genus=solidago on line 1, then include Solidago rigida on line 5 — result is all goldenrods excluded except stiff goldenrod.

## Visual Feedback: Superseded Commands
Superseded lines are displayed in dimmed gray text in the Macro Language Panel editor, updating in real time. Full dimming applies only to commands entirely overridden for all matching plants; partial override annotation is deferred.

## Errors and Warnings
Red wavy underline (error): Unrecognized verbs, unrecognized qualifier names, numeric nouns, weight values missing x suffix, weight values <= 0, non-integer count values, verbs with no noun, close-match noun suggestions.
Yellow wavy underline (warning): Count or weight referencing a plant not in the resolved list; noun matching no plant in the current database with no close match.
Dimmed gray with strikethrough: Valid command that is superseded by a later command.

# Plant Macro Language Panel — Summary
The Plant Macro Language Panel is a text editor widget organized into four vertical zones: toolbar, find bar, editor area, and status bar.

## Title Bar
"Plant Macro Language" in small caps, consistent with other ReGenesis panel title bars.

## Toolbar
Single compact row of buttons from left to right: Undo, Redo; Comment (#) and Uncomment (# with strikethrough); Validate (blue tint); Templates dropdown (pre-built command examples organized by verb type: Exclude, Include, Weight, Count); Import Macro and Export Macro (.rgmacro files); Show/Hide Overridden toggle; Key toggle (syntax reference panel); Clear All; Export Database (green, far right).

## Find Bar
Text input, Previous/Next match buttons, match counter (current/total), Clear button. All matches highlighted in light blue; current active match in slightly darker blue.

## Editor Area
Main text editing surface with line number gutter. Syntax color coding: include/add verbs in blue, exclude synonyms in dark red, weight in teal, count in purple, plant nouns in brown, qualifier prefixes in dark teal, wildcard patterns in dark purple, comment lines in green italic. Weight and count values rendered in bold. Overridden lines shown in gray with strikethrough. Active cursor line highlighted in pale blue wash.

## Key Popup
Triggered by the Key toolbar button. Animates upward from the bottom of the editor area, displaying a two-column reference grid covering all token color meanings, overridden line appearance, error/warning underline colors, and find highlight colors.

## Status Bar
Three sections: (left) cursor position as line and column; (center) resolved plant count in green, updating in real time; (right) validation state with color-coded dot (green = clean, yellow = warnings, red = errors).

# Plant Macro Language Panel — Widget Specification

## Overview
Purpose-built editor with syntax highlighting, inline diagnostics, and toolbar operations specific to macro authoring. For macro language grammar, command precedence rules, and pipeline semantics, refer to the Plant Macro Language Detail Specification and the Plant Selection Pipeline documents.

## Panel Title Bar
"Plant Macro Language." Style: Small caps, 11pt.

## Toolbar

### Undo
Ctrl+Z. Typing is part of the project's one undo history, and a pause of 1 second starts a new step (2026-12-26). This button undoes the last step only if it was a macro edit; Edit > Undo undoes any step.

### Redo
Ctrl+Shift+Z. Reapplies the last undone edit.

### Comment
# (green, bold). Ctrl+/. Inserts "# " at the start of each selected line (or current line if no selection).

### Uncomment
# with strikethrough. Ctrl+Shift+/. Removes leading "#" from each selected line.

### Validate
Light blue background. Ctrl+Shift+V. Runs full parse, reports errors and warnings, displays resolved plant count. Does not modify the macro or execute design changes.

### Templates
Opens a dropdown menu of pre-built command examples. Sections: Exclude (exclude *, exclude *milkweed, exclude Monarda fistulosa), Include (include genus=Liatris, include family=Liliaceae), Introduce (introduce wild petunia), Allow (allow swamp milkweed), Weight (weight little bluestem 2.5x, weight * 0.5x), Count (count prairie blazing star 5), Spacing (spacing little bluestem 1.2x). The examples must find plants in both the starter and our main database (2026-12-31). Selecting an item inserts the command on the cursor's line if that is empty, or on a new line below it (2026-12-26).

### Import Macro
Ctrl+Shift+O. Opens file dialog to select a .rgmacro file. Contents inserted at cursor position or replace current selection, on lines of their own.

### Export Macro
No shortcut, because Ctrl+Shift+S is Save As (2026-12-26). Opens save dialog to write macro contents to a .rgmacro file. Exports selection if active, as whole lines; otherwise exports full macro.

### Show/Hide Overridden
Default label: Show/Overridden. Active label: Hide/Overridden. Active visual: amber background. Toggles visibility of macro lines superseded by a later command.

### Key
Active visual: blue background. Toggles the Key popup panel.

### Clear All
Deletes all text after confirmation dialog: "Clear all macro commands?" It can be undone like any other edit (2026-12-26).

### Export Database
Light green background and border, right-anchored. Exports the resolved plant list (from include/exclude sub-pipeline) as a new standalone plant database. A database is a folder, so it makes a new folder with those plants, their ranges, and the county files (2026-12-26). It can be chosen with Browse... like any other. An existing folder is never replaced.

## Find Bar
Find Input: Monospace 11pt, placeholder "Find...." Incremental search with light blue highlights. Previous Match (Shift+F3), Next Match (F3), Match Counter ("Match n of m" / "No matches"), Clear Search (Esc). Current active match uses medium blue to avoid conflict with diagnostic underlines.

## Editor Area
Line Number Gutter: 42px minimum, Monospace 11.5pt, 1px right border separator.
Editor Text Area: QPlainTextEdit with QSyntaxHighlighter. Monospace 12pt, 20px line height. Vertical scrollbar always visible; horizontal as needed. Active line: pale blue wash. Bottommost visible line clipped ~50% to indicate more content below.

### Syntax Color Coding
Include verbs (include, add): Blue, medium weight. Exclude verbs (exclude, remove, omit, delete): Dark red, medium weight. Introduce verb: Blue, medium weight. Weight verb: Teal, medium weight. Count verb: Purple, medium weight. Plant nouns: Brown. Qualifier prefixes (genus=, species=, family=): Dark teal. Wildcard patterns (* and ?): Dark purple. Weight values (e.g. 2x, 0.5x): Teal bold. Count values (positive integers): Purple bold. Comment lines (lines beginning with #): Green italic. Overridden lines: All tokens in gray with strikethrough.

### Inline Diagnostic Underlines
Applied by QSyntaxHighlighter. Tooltip after 500ms hover delay.
Red wavy (error): Unrecognized verb with close match — "Unknown command 'exclued'. Did you mean 'exclude'?"; Unrecognized verb with no close match — "Unknown command 'xlceed'. Valid commands: include, add, exclude, remove, omit, delete, introduce, allow, weight, count, spacing"; Unrecognized qualifier — "Unknown qualifier 'color'. Valid qualifiers: genus, species, family"; Numeric noun — "Expected a plant name, got a number."; Noun with only punctuation — "Noun field does not appear to contain a plant name."; Weight missing x suffix — "Weight value must include the x suffix, for example 2x or 0.5x."; Weight zero or negative — "Weight value must be greater than zero."; Count not a positive integer — "Count requires a whole number."; Verb with no noun — "Command requires a plant name."; Close-match noun — "No plants match 'monordax fistulosa'. Did you mean 'Monarda fistulosa'?"
Yellow wavy (warning): Count or weight referencing plant not in resolved list — "No plants matching 'Nymphaea odorata' in the resolved plant list."; Noun not matching any plant with no close match — "No plants matching 'xyzabc' found in the current database."

### Overridden Line Display
A line is overridden when a later command in the same sub-pipeline governs the same plant. Overridden lines: gray with strikethrough on all tokens. Recomputed on every edit.

## Key Popup
Trigger: Key toolbar button. Animation: slides upward from bottom edge of editor (~200ms). Dismiss: press Key button again. Two-column reference grid covering all token color meanings, overridden line appearance, error/warning underline colors, and find highlight colors.

## Status Bar
Left: cursor position ("Line n, Col n"). Center: resolved plant count in green ("n plants matched"), updating in real time. Right: validation state with color-coded dot (green = Valid, yellow = warnings, red = errors).

# Plant Macro Language: Verb Search and Matching
Verbs use a simple synonym system with typo detection. Verb matching is case-insensitive.
Include Group: include (primary), add (synonym). Returns plants removed by an earlier exclude to the resolved list. A line that matches exactly one plant also enables it, like `count` and `weight` (see Stage 5). `include` cannot override the location, sun, soil or height filters; a plant that fails one stays out, and the line gets a warning with the reason (decided 2026-12-25). The warning also gives the way around it: "'Wild Petunia' is not known to be native in the chosen counties. To use it anyway, type: introduce Wild Petunia". For a line that matches one plant that does not suit the design, it is `allow`; if both apply, it says to type two lines.
Introduce Group: introduce (no synonyms; decided 2026-12-27). Lets in plants that are not known to be native in the chosen counties, for this design only. People have good reasons to grow plants from elsewhere, so the app helps without judging. A line that matches exactly one plant also enables it; one that matches several adds them to the Plant Selector for the user to choose from. It sets aside only the location filter: for the design's settings there is `allow`. `exclude` still removes an introduced plant, whichever line comes first. For a plant that is local already it works like `include`, except that it does not undo an `exclude`. The Log has an info line, not counted as a problem: "'Wild Petunia' is introduced here. It is not known to be native in the chosen counties." Only plants in the database can be introduced.
Allow Group: allow (no synonyms; decided 2026-12-28). Lets in one plant that does not suit the design's sun, moisture, soil type, water depth or height, for this design only, and enables it. For deliberate contrary plantings, such as wild ginger in full sun, and for users who know better than the database. It is separate from `introduce` because "it's not from here" and "the conditions look wrong" are different decisions; a plant to which both apply needs both lines. It takes one plant at a time, so that `allow all` cannot switch off a design's settings: a line that matches several plants is an error that names them. `exclude` still removes an allowed plant. The Log has a neutral info line, not counted as a problem: "'wild ginger' is allowed here. The database says it needs shade."
Exclude Group: exclude (primary), remove, omit, delete (synonyms). Removes matching plants.
Weight Group: weight (no synonyms). Assigns relative multiplier on plant **count** (decided 2026-07-22 — default semantic is count-based, not area-based; see Stage 6). Default 1x.
Count Group: count (no synonyms). Assigns an **exact** integer quantity (decided 2026-12-25). Count plants are placed before weight plants; if they cannot all be placed, an error is raised for the user to resolve (see Stage 6). Does not override `exclude`: a count line for an excluded plant has no effect and gets a warning (decided 2026-12-25).
Spacing Group: spacing (no synonyms). Sets a species' spacing multiplier, overriding the app, region and design values (decided 2026-12-25). Example: spacing Monarda fistulosa 1.5x. Requires the x suffix; range 0.5x-2.0x. Processed in Pass 2; does not imply inclusion. See Stage 6.

## Typo Detection
Levenshtein edit distance <= 2 from a known verb: suggestion offered. Distance > 2: full list of valid commands shown. Examples: "exclued" — distance 2 from exclude — suggestion offered; "xlceed" — no suggestion, full list shown.

# Plant Macro Language — Noun (Plant) Search and Matching Specification

## Overview
The macro language supports flexible plant matching through multiple search modes, intelligent normalization, and token-based matching to handle complex common names and scientific nomenclature.

## Search Modes
Mode 1: Qualified Search. Specifier contains qualifier= prefix. Searches only the specified field. Supported qualifiers: genus=, species=, family=. Exact prefix match, case-insensitive. `genus=` and `species=` check both the shown name and the WCVP accepted name, so `exclude genus=Solidago` also removes *Oligoneuron rigidum* (accepted name *Solidago rigida*). They do not check older synonyms, because that would match too much (decided 2026-12-25).
Mode 2: Hybrid Search. No qualifier and no wildcards. Tries structured scientific name match (genus+species in order) first, against the shown name, the accepted name and all stored synonyms, then token-based match across all fields.
Mode 3: Wildcard Search. Specifier contains * or ?. Wildcard pattern matching across genus, species, and common names. * = zero or more characters; ? = exactly one character.

## Normalization
All text is normalized before matching: convert to lowercase and remove everything but letters. Spaces and hyphens separate words, and apostrophes do not, so "jacobs ladder", "jacob ladder" and "Jacob's ladder" all match, as do "black eyed" and "blackeyed". If nothing matches the words as typed, two neighboring words are also tried as one, so "black-eyed susan" finds "Blackeyed Susan" and "cardinal flower" finds "Cardinalflower"; the Find field of the Plant Selector does the same (2026-12-31). Wildcard patterns are compared with the whole name with its spaces removed, so `*blueflag` matches Southern Blue Flag.

## Token-Based Matching
For common names and unqualified scientific name searches: all user tokens must match the start of a word in the same name of a plant (decided 2026-12-25; matching inside words was dropped because "aster" also matched "Rattlesnake Master"). For a match anywhere in a name, use a wildcard, e.g. `*aster*`. Order-independent. Example: "flag blue" matches Southern Blue Flag. Plurals work when the word as typed matches nothing: "goldenrods", "daisies" and "grasses" find the same plants as the singular (decided 2026-12-25). Names are checked one at a time, so "wild mint" does not match wild bergamot, whose other names include Horsemint and Mint-leaf Bee-balm.
Older scientific names (`synonyms`) are left out of this matching, and out of wildcard searches. They match only as a full two-word name: `exclude aster` does not remove showy goldenrod, but `Aster speciosus` still finds it (decided 2026-12-25). The shown name, the WCVP accepted name and all common names match on single words as usual.

## Special Keywords
all, or a lone * (2026-12-31) — Matches all plants in the database. Example: exclude all produces an empty list.

## Auto-completion and Suggestions
Show suggestions after 2+ characters typed. Format: "Genus species (Common Name 1, Common Name 2)." Arrow keys navigate; Tab accepts the chosen or first suggestion; Enter accepts only one chosen with the arrow keys, and otherwise starts a new line, so that finishing a line never changes it; Esc dismisses. Accepting inserts the common name that was being typed, or the scientific name if that common name fits several plants. Plants in the design's list come first (2026-12-26).

# Plant Macro Language: Diagnostic Behavior
Real-time inline diagnostics recomputed on every edit with a 300ms debounce delay. Errors: red wavy underlines. Warnings: yellow wavy underlines. Tooltip after 500ms hover delay.

## Error Classification
Class 1: Unknown Verb (Close Match) — Red wavy on verb. Levenshtein distance <= 2. "Unknown command 'exclued'. Did you mean 'exclude'?"
Class 2: Unknown Verb (No Close Match) — Red wavy on verb. "Unknown command 'xlceed'. Valid commands: include, add, exclude, remove, omit, delete, introduce, allow, weight, count, spacing"
Class 3: Verb With No Noun — Red wavy on verb. "Command requires a plant name."
Class 4: Numeric Noun — Red wavy. "Expected a plant name, got a number."
Class 5: Unknown Qualifier — Red wavy. "Unknown qualifier 'color'. Valid qualifiers: genus, species, family"
Class 6: Noun Containing Only Punctuation — Red wavy. "Noun field does not appear to contain a plant name."
Class 7: Close-Match Noun — Red wavy. "No plants match 'monordax fistulosa'. Did you mean 'Monarda fistulosa'?" Each word may be off by 2 letters, or by 1 if it has 3 to 5 letters. If only part of a name was typed, only that part is suggested: 'goldnrod' suggests 'Goldenrod'.
Class 8: Noun Matches Nothing, No Suggestion — Yellow wavy. "No plants matching 'xyzabc' found in the current database."
Class 9: Count Not a Positive Integer — Red wavy. "Count requires a whole number."
Class 10: Weight or Spacing Missing x Suffix — Red wavy. "Weight value must include the x suffix, for example 2x or 0.5x." (For spacing, "Spacing value must...")
Class 11: Weight Zero or Negative — Red wavy. "Weight value must be greater than zero."
Class 12: Include/Introduce/Allow/Count/Weight/Spacing Referencing Plant Not in Resolved List — Yellow wavy. Gives the reason: "'rose milkweed' is excluded by line 8." or "'wild blue phlox' does not match this design: needs part shade or shade. To use it anyway, type: allow wild blue phlox" If a line's plants fail for different reasons: "'aster' matches 2 plants, but none of them are in this design's list." If location is the only reason, the message says how to use `introduce`. A superseded line gets no warning.
Class 13: Spacing Out of Range — Red wavy. "Spacing must be between 0.5x and 2x."
Class 14: Allow Matching Several Plants (2026-12-28) — Red wavy on noun. "allow works on one plant at a time, but 'blue flag' matches 2: Northern Blue Flag (Iris versicolor), Southern Blue Flag (Iris virginica var. shrevei)." Up to three are named, then "and 5 more".

## Implementation Notes
Use QSyntaxHighlighter for wavy underlines and token color coding. Use QToolTip::showText() for hover diagnostic messages. Revalidate on every keystroke with 300ms debounce.

# Console Panel
Note: full specification of tab contents is still partly deferred; the tab structure itself is confirmed (2026-07-21). No "Info Panel" framing/label — the panel itself is named the Console Panel, and it contains three tabs: Console, Log, Summary. Users can drag tabs to any position along the tab bar; all tabs pack to the left side.

## Console Tab
Interactive, shell-like command entry — not a passive log. This is the tab described in the Console Panel Canvas Commands section: the user types commands (dx, dy, dxy, x, y, xy, rot, fliph, flipv) to manipulate the active node's polygon/vertex precisely, and may support other typed functions beyond canvas geometry in the future. Traditional "console" naming is intentional here (cf. a system console, a JS console, a Python REPL) — it's the tab you type into, as distinct from the passive Log tab. The up and down arrows go through earlier commands, and Esc empties the line. The commands work only in the Design Editor (2026-12-26).

## Log Tab
Passive, read-only. Displays info, warning, and error messages for every design in the open project. Each has the time it came up and disappears when it no longer applies; clicking one selects its design (2026-12-26). The count on the tab covers errors and warnings only. If one comes up while another tab is open, the Log tab turns amber (warning) or red (error) until it is opened (2026-12-27). Auto-scrolls to latest message. Color-coded by message type (info/warning/error).

## Summary Tab
A table of every planting bed and water design in the project (2026-12-26). Areas leave out designs that lie inside (2026-12-28). Clicking a row selects that bed.
- **Columns:** bed, area, species, plants, months in bloom, problems. Months are shown as ranges, such as "Apr–Jun, Aug", so a gap is easy to see. Ferns and other plants without flowers don't count as in bloom, here or in the Info tabs. "..." means plants are still being placed.
- **Problems:** a few words, such as "Not all plants fit", "Over 1,000 sq ft", "2 no longer match", "Overlaps Front Walk" or "No plants chosen" (not for water). The tooltip has the full text from the Log.
- **Total:** the last row. A species in several beds counts once. Beds left out of the project are gray and not in the total.

## Design Notes
Auto-collapse when no issues: Panel collapses to just tabs when the Log tab has no errors or warnings; canvas gets more space.
Auto-expand when issues appear: Panel expands automatically when a new error is raised in the Log tab.
Tab badges: Show issue counts even when collapsed (e.g., Log (3)).
Open question, not yet resolved: how auto-collapse interacts with the Console tab being actively used (e.g. mid-typed command, or with keyboard focus) — collapsing the whole panel away while the user is typing into Console would be disruptive, but no exemption rule is specified yet. Built so far (2026-12-26): a new error opens the Log tab, unless the user is typing in the Console; then only the number on the tab changes.

## Potential Classes
CommandInterpreter — For-MVP. Interprets/parses each line in the Plant Macro Language panel; feeds results into the Plant Selection panel.
SimpleKeywordInterpreter — For-MVP. Assists CommandInterpreter in matching simple keywords.
EnhancedInterpreter — Likely post-MVP. More sophisticated parsing including bloom time, color, height filters.
AIInterpreter — Future revisions. Uses AI engine to interpret macro commands.

## Soil Type Support
For-MVP: Keep simple; limit to soil-grown (no aquatic) plants. The choices of sun, moisture and soil are those that native plant nurseries commonly use.
Post-MVP: Support niche soil conditions via the region macro language rather than complex settings windows. The macro language can supersede any preferences settings.

## Future Versions
Add vertical structures (houses, fences, buildings, trees, shrubs, hills) and compute insolation (sunlight contour) maps from structure heights, roof footprints, overhangs, and latitude.
Understand building eave overhangs and roof gutters; overlay soil moisture zones optionally over regions.
Mapping to 5 lat./long. digits (~1 meter) with option to password-encrypt project files for security.
Support family in macro commands (e.g., exclude Asteraceae).
Add "Location Precision" to "Data & Privacy" in App Preferences. Combo box selecting 2-5 digits of precision.

# Open-Source Mapping Options for PySide6
Folium (recommended): Python library generating interactive Leaflet.js maps. Embed in Qt using QWebEngineView.
PyQtlet: Direct Leaflet integration for Qt/PySide6. More native feel.
QGIS libraries: Most powerful but heavier dependency.
Recommendation: Folium + OpenStreetMap/ESRI satellite tiles — lightweight, easy to integrate, completely open-source.

# Folder Structure

## Repository
- `regenesis/core/`: plant data, counties, filters, macros, quantities, projects. Never imports PySide6.
- `regenesis/ui/`: windows, panels, canvas, dialogs.
- `tests/`, `packaging/`, `artwork/`, `mockups/`.
- `databases/build/`: scripts that build a plant database from open sources.
- `databases/` (not in Git): plant_properties.json, plant_locations/, jurisdictions.json, county_boundaries.json (simplified U.S. Census boundaries) and sources.json.

## User-Local (never on GitHub)
~/.regenesis/ contains: settings.json, plant_names.json (names the user chose, by plant ID), my_plants.json (plants the user added or changed; see My Plants), recent_projects.json, session.json (projects open last time), recovery/ (copies of unsaved work), growers/ (post-MVP) with growers.json and inventory/[grower_id].json.

## recent_projects.json
Stores the most recently opened ReGenesis projects. Each entry records the project file path and the timestamp of last open. The maximum number of entries retained is controlled by recent_projects_max in settings.json (default: 10). Each entry contains a path field (e.g. "~/Documents/MyGarden.rgp") and a last_opened field (e.g. "2026-03-15T09:23:00").

# Menu Bar
Menu Bar Layout: ReGenesis — File — Project — Plants (added 2026-12-28) — Edit — View — Window — Help.
Note: An Arrange menu may be added in a future revision to manage Canvas objects. To be evaluated during Canvas specification.

## ReGenesis Menu
About ReGenesis (version, license and data credits; see License and Data Credits); Preferences... (Cmd+,); Services (standard macOS passthrough); Hide ReGenesis (Cmd+H); Hide Others (Shift+Cmd+H); Show All; Quit ReGenesis (Cmd+Q).
Implementation note: Use QAction with MenuRole assignments (PreferencesRole for Preferences, AboutRole for About ReGenesis, QuitRole for Quit) to ensure correct placement in the macOS application menu.

## File Menu
New Window (Shift+Cmd+N); Open... (Cmd+O); Close (Cmd+W); Save (Cmd+S); Save As... (Shift+Cmd+S); Rename...; Open Recent submenu with recent project entries and Clear Recent.

## Project Menu
New Project (Cmd+N); New Region; New Design; Project Settings... (Cmd+:); Export Plant List (CSV)...; Export Plant List (PDF)...; Project Info...; Validate Design (Shift+Cmd+V).

Project Settings... goes to the project's Properties tab and Project Info... to its Info tab (2026-12-26).

## Plants Menu
Added 2026-12-28. Add Plant...; Modify Plant...; My Plants...; View Plant Info...; Choose Name.... Modify Plant, View Plant Info and Choose Name act on the plant selected in the Plant Selector, and are disabled if there is none. See "My Plants".

## Edit Menu
Undo (Cmd+Z); Redo (Shift+Cmd+Z); Cut (Cmd+X); Copy (Cmd+C); Paste (Cmd+V); Duplicate (Cmd+D); Delete (Cmd+Delete); Select All (Cmd+A); Deselect All (Shift+Cmd+A); Find submenu with Find... (Cmd+F), Find Next (Cmd+G), Find Previous (Shift+Cmd+G).

## View Menu
Design Editor (F1); Bloom Movie (F2) (both added 2026-12-26); Zoom In (Cmd+=); Zoom Out (Cmd+-); Fit to Project (Shift+Cmd+1); Fit to Design (Shift+Cmd+2); Show Grid (Cmd+', toggled); Show Origin (toggled); Show Flowers (toggled; added 2026-12-27); Move Label (Cmd+L); Show Project Tree (Shift+Cmd+P, toggled); Show Properties (Shift+Cmd+I, toggled); Show Plant Filters (Shift+Cmd+F, toggled); Show Plant Selector (Shift+Cmd+L, toggled); Toggle Column 1 (Opt+Cmd+1, toggled); Toggle Column 2 (Opt+Cmd+2, toggled); View Console Panel (Opt+Cmd+J, toggled); Reset Layout.
Column assignments: Column 1 = Project Tree and Properties. Column 2 = Plant Filter and Plant Selector. Column 3 (Canvas and Info) is always visible in MVP.

## Window Menu
Minimize (Cmd+M); Zoom; individual window entries; Bring All to Front.

## Help Menu
Search (Cmd+?); ReGenesis Help (Shift+Cmd+?, opens the manual, a PDF that is part of the app; see User Manual); Report a Bug (opens a new GitHub issue in the web browser; the user submits it there).

## Windows/Linux Key Equivalents
All Cmd references map to Ctrl on Windows and Linux. Option maps to Alt. See Appendix-1 for full cross-platform modifier key table.

# Settings and Properties
Two levels of settings: Preferences and Project Settings. Preferences can be superseded by Project Settings local to a project. Preferences are stored in ~/.regenesis/settings.json. Project Settings are stored within the project file (.rgp).

# Preferences Dialog

## Keyboard Shortcuts Page
Decided 2026-12-26. A page in Preferences that lists every menu command with its shortcut. The user clicks a command and presses the keys to use. If another command has those keys, the app names it and asks before changing anything. A command can be left without a shortcut. Keys that are needed for typing, and those that panels use themselves (F3, Shift+F3, Ctrl+/ and Ctrl+Shift+/), are refused. Changes take effect with OK or Apply. One shortcut, or all of them, can be set back to the standard keys. Choices are stored in settings.json.
The operating system can take keys before the app sees them; for example, macOS can use Cmd+1 to switch desktops. The page says so, and suggests other keys if nothing arrives.

## Dialog Structure
Modal dialog accessed via ReGenesis — Preferences... (macOS) or Edit — Preferences (Windows/Linux). The menu item and the window are both called Preferences on every system (2026-12-26). Two pages: General and Keyboard Shortcuts (2026-12-26). Content organized into GB sections with vertical scrolling. Standard OK / Cancel / Apply buttons at bottom-right.

## Display & Interface
Font Size: CB: Small, Medium, Default, Large, Extra Large. Default: Default. TT: "Adjust text size throughout the application interface. Does not affect design canvas elements."
Measurement Units: CB: Imperial, Metric. Default: Imperial (changed from Metric 2026-12-26). New projects use the units in the user's preferences file, or feet if none are there. TT: "Units for distances and areas."
Grid Spacing (the Minimum Grid): CB: 1, 2, 5, 10, 20, in the units of the project. Default: 5. TT: "Distance between the main grid lines, in the units of the project."
Date Format: CB: MM/DD/YYYY, DD/MM/YYYY. Default: based on system locale. TT: "Format for dates in exported plant lists."

## Boundary Appearance
Project Boundary: CS (default dark blue #0D47A1) + PB "Change..." + width CB (1-5 px, default 4 px). TT: "Color and thickness for project perimeter boundaries. Selected at full intensity; unselected at 40% opacity."
Region Boundary: CS (default forest green #2E7D32) + PB "Change..." + width CB (1-5 px, default 3 px). TT: "Color and thickness for region boundaries."
Design Boundary: CS (default medium gray #757575) + PB "Change..." + width CB (1-5 px, default 2 px). TT: "Color and thickness for individual design boundaries."

## Location & Privacy
Latitude / Longitude: Two TB (numeric, 2 decimal places). TT: "Lat./Long. are restricted to 2 decimal places for security."
Both or neither must be filled in. New projects start with them. The tooltip also says that two decimals are about 1.1 km, in place of a separate Location Precision line (2026-12-26).
Locality Units note: The Locality Units setting in Project Properties (Miles / Km) is a display preference only. It controls the unit shown in reports and distance-related labels. Plant filtering calculations use the unit system implied by the selected Locality Pref. option, which already displays both units (e.g. "100 mi./160 km"). No Preferences entry is required for this field.

## Default Design Properties
Provides default values for the five shared region/design property fields. When a project is created, these values and Default Spacing are copied into the project file, and nodes directly under the project inherit from that copy (decided 2026-12-25). Changing the defaults here affects only projects created afterward.
Soil Moisture: CB: Wet, Medium-Wet, Medium, Medium-Dry, Dry. Default: Medium.
Soil Type: CB: sandy, loam, clay. Default: loam.
Sun: CB: full sun, part shade, shade. Default: full sun.
Min Height: CB: 6"/15cm through 8'/244cm. Default: 6"/15cm.
Max Height: CB: same options, plus "no limit". Default: no limit.

## Plant Data Fallbacks
Decided 2026-07-24. Distinct from Default Design Properties above — this patches a gap in the plant database itself (missing data), not a starting value for newly created nodes.
Default Spread (when missing from database): TB (numeric, project length units). Default: 1.0 ft / ~0.3m. TT: "Used for Stage 6 quantity calculations when a plant's spread_min_ft/spread_max_ft is missing from the database (mostly grasses/sedges — see Known Gaps in the Database Architecture section). A single flat default for MVP; per-plant-type defaults (forb vs. grass vs. shrub) are a possible post-MVP refinement, not required now."

## Plant Preferences
Plant Name Display: CB: Scientific, Common, Scientific/Common, Common/Scientific. Default: Scientific/Common. TT: "Controls how plant names appear throughout ReGenesis."
Scientific Names: CB: Familiar (used by nurseries), Official (WCVP). Default: Familiar. TT: "Some plants have been renamed. Familiar names are the ones used by native plant nurseries."
Names I chose: list of every plant the user has chosen a name for, each with a Reset button. Shows "None yet." when empty.

### Choosing a Name for One Plant
Decided 2026-12-25; mockup: `mockups/plant_names_mockup.html`. Most users care about the names of only a few plants, so names can be set one plant at a time.
- **Where:** right-click a plant in the Plant Selector and choose "Choose Name...", or use the same button in the Plant Info popup.
- **Choices:** any of the plant's common names, or one the user types; and any of its scientific names. The familiar and official names are listed first, with older names behind a "Show older names" button.
- **Effect:** the choice overrides the general settings for that plant only. It applies in every project and everywhere a plant name is shown, including the Bloom Movie, messages and exports. Exported lists also include the official scientific name.
- **Finding plants:** the Find field and the macro language match all of a plant's names, whichever is shown. An older scientific name must be typed in full, both words (see Token-Based Matching).
- **Taking names along:** Preferences has Export Names... and Import Names... under Names I Chose. The file is JSON; the app's own plant_names.json can be imported too. If the file and the user have different names for a plant, the app asks whose to use. Imported names take effect with OK or Apply (2026-12-26).
- **Storage:** saved on the user's computer in `~/.regenesis/plant_names.json`, by plant ID. The names are used with every database the user opens, now and later: each plant is found by its ID (confirmed 2026-12-26). It is not stored in the project, so other people see the names they prefer. A typed name therefore works in macros only on that computer; auto-completion inserts the familiar scientific name so that shared macros work for everyone.

### Choosing a Color for a Plant
Decided 2026-12-26. Two plants in a design can have the same bloom color, and the user may want to tell them apart.
- **Where:** right-click one or more plants in the Plant Selector and choose "Change Color...". The system's color window opens at the plant's present color. "Reset Color" goes back to the color from the database.
- **Effect:** the color replaces the plant's bloom color in the Plant Selector, on the canvas and in the Bloom Movie, in every design of the project. A grass without a bloom color can be given one too. Sorting by bloom still uses the color in the database.
- **Storage:** in the project file, so other people who open the project see the same colors. It can be undone.

### My Plants
Built 2026-12-28. Users can add plants the database lacks and correct plants it has. The database's own files never change.

- **Where they are kept:** `~/.regenesis/my_plants.json`, apart from the database. They belong to the user and are used by all projects, with whichever database is chosen. ReGenesis joins them with the database in memory. If the file cannot be read, it is kept under another name and the user is told at the start.
- **Whose value counts:** for each fact, the user's value. An empty field never hides the database's value. Changes find their plant by its ID, or else by scientific name.
- **Add Plant:** every database field can be entered. Required: a name (common, scientific or both), sun, soil moisture and height. A list of 15,684 species native to the United States (USDA and Kew; `regenesis/data/wild_plants.json`, made by `databases/build/build_wild_plants.py`) fills in the names, family, native states and USDA web page. A panel beside the fields says what ReGenesis will do with the entries and what is still needed. A plant that is in the database already cannot be added again.
- **Native range:** entered as states. The plant counts as native in all of their counties. Without states, a design needs `introduce`. If a database later has the plant with counties, those are used.
- **Modify Plant:** the same window, filled in. Only the values that differ from the database are kept. Reset All takes them back. The scientific name cannot be changed; Choose Name does that.
- **An added plant starts turned off** in every design, unless a macro line asks for it.
- **My Plants window:** lists what was added and changed, with Add Plant, Edit, Remove (which takes back changes to a plant of the database), Import and Export. Export makes one file, to keep safe, move to another computer or share. Import asks which values to use where both have a plant.
- **Spreadsheet (built 2026-12-28):** the Spreadsheet button in My Plants adds many plants at once. "Save Blank Spreadsheet..." makes a CSV file with a column for each field, in the project's units, and two rows beginning with # that explain it (skipped when read). "Import Spreadsheet..." (or Import with a .csv file) opens a preview; nothing is added until the user clicks Add.
  - Same fields and checks as Add Plant. A scientific name in the list of wild plants fills in the family, native states, web page and usual flower shape; what the user entered counts more.
  - The preview groups the rows: needs something (with what, and the row number; not added), the database may have it (under an older scientific name, or the same common name), name may be misspelled, different from what the user added before, ready to add, in the database already, and in My Plants already. Only "ready" rows start ticked. The first and the last two groups cannot be ticked.
  - Importing a corrected sheet again updates plants added before, if ticked. An empty cell never removes a value.
  - Check Again reads the file again after the user corrects it.
  - Reads CSV with commas, semicolons or tabs, decimal commas, and heights in ft, in, m or cm as the heading says. Unknown columns are named and not used. At most 5,000 rows. Excel and Numbers files must be saved as CSV first.
- **Find with no match:** the Plant Selector says whether the database has the plant but the design does not offer it, or does not have it at all; then it offers Add Plant.
- **Sharing a project:** the .rgp file has a copy of the user's plants and changes that its designs use. Someone else who opens it sees the same design; the copies apply only to that project. For the user's own projects the values in my_plants.json count, not the copy.
- **Log:** when a project is opened and its user's plants have changed since it was last saved, the Log says which plant and what changed, until the project is saved. It is a warning if it can change the design (sun, moisture, soil, height, spread, range, water depth), or else information.
- **Export DB** asks whether to save the matched plants or all plants. Both include the user's plants and changes.

### Plant Info Window
Specified 2026-12-26. Opened with "View Plant Info..." in the Plant Selector's context menu or the Plants menu. Since 2026-12-28 it also has a Modify Plant... button, and marks each value the user changed: "Mine. Database: ..." with the database's value and a Reset button.
- **Top:** the plant's bloom shape in its color, the common and scientific names in use, and the family.
- **Lines, left out when not known:** whether it is native to the project's home county; how many are planned in the selected node; bloom time and color; height; spread; sun; soil moisture; water depth; soil type; life cycle; hardiness zones; wildlife and garden notes; seeds per ounce; germination code; official name; other names; older scientific names. The text can be copied.
- **Buttons:** Choose Name..., More on the Web (opens the page the database gives for the plant, such as its USDA PLANTS page, in the web browser; left out if there is none) and Close.

### Exported Plant Lists
Contents decided 2026-12-26.
- **Scope:** the selected project or region with its included designs, or the selected design itself, included or not. Unavailable for a design that has no plants, such as a building.
- **Plants:** one row per plant with a place, sorted and named as in the Plant Selector. A plant that is on but got no place is left out.
- **Both formats:** quantity, common name, scientific name, official name, bloom months and color, height, spread, sun and moisture. Sizes are in the project's units. A spread that is not in the database is left blank.
- **CSV only:** a column for each design that has plants. Designs with the same name also show their region. Lowest and highest sizes have their own columns, because spreadsheet programs turn "2-4" into a date. A name that starts with =, +, - or @ gets an apostrophe in front, so that it isn't taken for a formula.
- **PDF only:** the project's name, the selected node, the date, the number of species and plants, and a drawing of the beds with their plants. Each plant in the table has a dot in the color it has in the drawing. Sizes are always in feet, or centimeters in a metric project, so that they can be compared (2026-12-31). Letter or A4 paper, landscape, by the computer's region.
- **Not everything fits:** if not all count plants fit in a design, the app names the design and asks before exporting a shorter list.

### How Plants Are Turned On
Added 2026-12-26. It applies when Auto-Enable is off.
Turn Plants On With: CB: Space bar, Double-click. Default: Space bar.
- **Space bar:** a click selects a plant, the space bar turns the selected plants on or off, and a double-click opens the context menu.
- **Double-click:** a double-click turns that plant on or off. The space bar still works. The context menu is opened with the right mouse button, and applies to the selected plants.

## Plant Placement
Default Spacing: numeric spin box, 0.5x-2.0x in steps of 0.05. Default: 0.9x. TT: "Starting spacing for new projects. 1.0x means mature plants just touch; lower values plant more closely." Copied into each project when it is created, as described under Default Design Properties.
Packing Attempts: CB: 1, 5, 10, 20, 30, 50 (any number from 1 to 50 in the file). Default: 10. TT: "How many plant layouts to try before keeping the best one. Higher values may fit more plants but take longer." (Decided 2026-12-25; this is N in Stage 6. The number of nudge rounds, M = 10, is not user-adjustable.)

## File Management
Default Save Location: TB (read-only, displays path) + PB "Browse....". Default: platform documents directory. TT: "Default directory for new project files."
Auto-save Interval: CB: Disabled, 1 min, 2 min, 5 min, 10 min, 15 min. Default: 10 minutes. TT: "Automatically save project changes at regular intervals." It saves to the project's own file, so a new project must be saved once first. It waits while the user is moving something or typing a name (2026-12-26).
Max Recent Projects: CB: 5, 10, 15, 20, 30. Default: 10. TT: "Maximum number of recently opened projects to remember in the Open Recent list."

When ReGenesis Starts: CB: Reopen last projects, Start empty. Default: Reopen last projects (2026-12-26).
Splash Page: CB: Show, Don't show. Default: Show (2026-12-27).

## App Icon
A black-eyed Susan and an aster among the circles of a planting plan, seen from above, on blue (2026-12-27). It is drawn by `packaging/icon_drawing.py`. At 32 px and below the two smallest circles are left out. A second version has a wild rose instead of the aster.

## Splash Page
Shown while the app starts (2026-12-27): the picture from `artwork/splash.png` at 720 x 480, with the name, "Design native plantings for wildlife", "Loading plants..." and the version number drawn by the app. It closes and the main window opens when the app is ready, but not before 1.5 seconds. A click closes it as soon as the app is ready. Questions about recovering projects come after it.

## Plant Database
Default Database: read-only name + PB "Browse...", which chooses the folder used by projects that have "Use default" checked. An unusable folder is refused with a message (added 2026-12-26).

## Updates
Built with the first release (step 11), when there is something to check for.
Check for updates on startup: CK. Default: checked. TT: "Automatically check for new ReGenesis versions when the application starts."

# ReGenesis Database Architecture
A guide for developers and regional contributors. Last updated: March 2026.

## Overview
ReGenesis uses three global databases to match native plants to user locations. The databases are plain JSON files in the databases/ folder on the developer's machine. They are not in this repository; it has the scripts that build a database from open sources. A fourth database — local growers and their inventory — is intentionally kept off GitHub and lives on the user's machine.

## Data Credits
Decided 2026-12-29. **Rule: no data from an outside source ships, in the app or in a plant database, until its credit is in place and its terms allow it.** A credit has the source's name, what came from it, its terms, a link, and the citation it asks for.

- **Data that is part of the app:** listed in `regenesis/core/credits.py`. A test fails if a file in `regenesis/data` is not listed there. Now: the list of wild plants, from USDA PLANTS (not copyrighted) and Kew's World Checklist of Vascular Plants (CC BY 4.0, which requires credit, a link to the license and a note that the data was changed).
- **Plant databases:** each folder can have a `sources.json` with its credits: `{"sources": [{"name", "gives", "terms", "link", "citation"}]}`; only name is required. The scripts that build a database write it. Without it, the sources named in the plants' data_sources are shown.
- **Where they are shown:** About ReGenesis lists the credits of the app's data and of the database in use. Database Details lists those of that database. Links open in the web browser.
- **Export DB** writes the credits into the new database, so they stay with the data.
- A credit is not permission: a database whose sources have not agreed to it is not to be shared.

## User Manual
decided 2026-12-31. `MANUAL.md` is the only manual, for people and for AI assistants alike; it replaces the planned `user_kb/`. People can read it on GitHub or give it to an AI.

- **Words carry everything.** Pictures (`docs/manual/`) only help. Each section stands on its own and uses the exact names of buttons and menus.
- **The PDF** that Help > ReGenesis Help opens, `regenesis/data/manual.pdf`, is made from it with `packaging/make_manual.py`, which needs only Qt. Run it after every change.
- **`tests/test_manual.py` keeps it true:** its commands, messages, menus, shortcuts, links and the numbers of "Your first garden" are checked against the app and the starter database, and the PDF must be up to date.
- It uses the starter database and a garden in Madison, Wisconsin.

## License
decided 2026-12-29: **ReGenesis is under the GNU General Public License, version 3.** Anyone may use, share and change it, and whoever shares a changed version must share its source code on the same terms.

- **Files:** `LICENSE` has the official text. `THIRD-PARTY-LICENSES.txt` has the licenses of the software packed into the app (Qt and Qt for Python under the LGPL version 3, Python, PyInstaller, and what is inside them) and where to get its source. Both are in the packaged app.
- **When PySide6 or Python changes version,** run `packaging/third_party_licenses.py` again. A test fails if the file names another version of PySide6.
- **About ReGenesis** shows the copyright, the license, that there is no warranty, and a link to the source code on GitHub (2026-12-31). Its buttons **License** and **Other Software** show the two files.
- **Plant data is not covered by this license.** It has the terms of its sources; see Data Credits.
- **OpenSSL is left out of the packaged app.** ReGenesis does not use it, and the license of the version that comes with our Python conflicts with the GPL.
- **New software in the app** needs a license that fits GPL version 3, and an entry in `THIRD-PARTY-LICENSES.txt`.

## Mac Download
Agreed 2026-12-31: a free download for people without Python, not registered with Apple, so a Mac blocks it until the user clicks Open Anyway. Register ($99 a year) only if enough people use it.

- **Make it from the public copy:** `REGENESIS_PACK=databases .venv/bin/pyinstaller --noconfirm packaging/regenesis.spec`, then zip it with `ditto -c -k --norsrc --noextattr --keepParent dist/ReGenesis.app <file>`.
- **Name:** `ReGenesis-<version>-mac-apple-silicon.zip`. It is offered as a release on GitHub, not kept in the repository.
- **Needs** an Apple chip and macOS 14.4, the oldest that this version of Qt supports.

## Windows Build
Since 2026-12-31 GitHub Actions tests ReGenesis on Windows and makes `ReGenesis.exe`, with the starter database inside (`.github/workflows/windows.yml`). It runs for every upload to the branch `windows`, or when started by hand. `packaging/report.py` puts the results on the page of the run, and `packaging/take_pictures.py` takes pictures of the app there. Nothing is released by itself: first someone must try it on a real Windows computer, and `THIRD-PARTY-LICENSES.txt` must cover the parts that only Windows has. Python's own license for Windows, which is packed in too, covers them. On Windows and Linux ReGenesis uses Qt's Fusion style, because the check marks of the Windows 11 style are hard to see.

## Open Starter Database
A plant database for the 50 states, made only from sources that may be shared, for people who have no other (built 2026-12-28, better bloom months 2026-12-29). It has 1,544 native plants. `databases/build/build_open_database.py` makes it.

- **USDA PLANTS:** growing info, common names and county records. Its service gives shade tolerance the wrong way round, so the script turns it back, and stops if USDA corrects it.
- **Months of bloom** come from PhenoVision (CC BY 4.0): flowers that a computer found in dated photos from iNaturalist, in and near the United States. A plant is in bloom in its best month and in the months next to it with at least a fifth as many observations. With fewer than 10 observations the months stay empty. USDA's own bloom seasons are not used, because many are wrong.
- **One range for the whole country,** so a plant that blooms early in the south and late in the north has a longer range than in any one place. The counts are kept by area, so months by region are possible later.
- **Kew's World Checklist** gives the accepted names, families and native states, and the U.S. Census Bureau the counties.
- **Corrections:** USDA has no pink or cream flowers and one height for each plant, and some are far off. `flower_colors.json` (126 plants, 2026-12-31) and `plant_heights.json` (132 plants, 2027-01-01), beside the script, have corrected values, each with its source. The script stops if one names a plant that is not in the database. Spread is estimated from the corrected height.

## The Three Global Databases

### plant_properties.json
One entry per species, worldwide. Keyed by normalized scientific name slug (e.g., monarda_fistulosa). Everything outside this file refers to a plant by its plant_id, not by its slug or name. Required fields: plant_id, scientific_name, common_names, plant_type, life_cycle, origin.
Identity and taxonomy: plant_id (permanent ID such as RG-00332; never changed or reused), scientific_name (the familiar name, as used by nurseries; see Synonym Resolution), accepted_name (WCVP accepted name), accepted_genus (its first word, used by `genus=`), common_names (list of common names), search_names (stripped for fuzzy matching, no dashes or apostrophes), synonyms (list of alternate scientific names), genus (auto-derived from scientific name slug, first token capitalized, e.g. "rudbeckia_hirta" yields "Rudbeckia"), family (taxonomic family from WCVP during build, e.g. "Asteraceae"), plant_type (forb, grass, sedge, rush, tree, shrub, vine, fern, aquatic), life_cycle (annual, biennial, perennial, short-lived perennial).
Morphology and growth: height_min_ft and height_max_ft (the same if a source gives a single value), spread_min_ft and spread_max_ft (from a source, or estimated), growth_habit (clumping, spreading, rhizomatous, stoloniferous), layer (canopy, understory, shrub, tall forb, low forb, groundcover).
Growing conditions: sun (list: full sun, part shade, shade), soil_moisture (list: Wet, Medium-Wet, Medium, Medium-Dry, Dry; these are the only allowed values, so the words of other sources must be mapped to them), water_depths (list: Shoreline, Shallow, Deep; the depths of standing water in which it normally grows, empty for land plants), habitat (free text), wetland_indicator (GP/MW/NCNE codes).
Bloom: bloom_start and bloom_end (month names), bloom_color (list), bloom_color_main (the single color shown in the Bloom Movie; null when there is none), bloom_form_base (inflorescence architecture used by F2 Bloom Movie, one of: composite, umbel, spike, panicle, solitary, pea, grass, none; assigned by genus or family during build, defaults to "solitary" if genus not found), bloom_form_variant (petal or floret shape detail within the base form, assigned by genus lookup, defaults to "rounded_5" if genus not found).
Provenance and wildlife: origin (native, non-native), wildlife_advantages (list), web_page (a page about the plant, used by More on the Web; without it the app uses any field whose name ends in _url; added 2026-12-28).
Seed data: seeds_per_oz, seeds_per_packet, germination_code, usda_zones. The app itself names no nursery: only the credits of a database do.
Metadata: data_sources (dict tracking which fields came from which source and when), schema_version (increment when schema changes).

### plant_locations/ (one file per state/province)
Native range data, keyed by plant_id. File naming: [STATE_ABBR]_locations.json. Files grow independently: a contributor adding Oregon only needs to create OR_locations.json. Each entry contains: scientific_name, native_jurisdictions (list of jurisdiction keys, e.g. "MN_Aitkin"), source, and last_updated.

### jurisdictions.json
All administrative divisions worldwide. Covers US counties, Louisiana parishes, Alaska boroughs, Canadian regional districts, Mexican municipios, and equivalents elsewhere. Each entry contains: name, state_province, country, division_type, centroid_lat, centroid_lng, and adjacent (list of neighboring jurisdiction keys). A city with the same name as a county keeps "city" in its key (for example, "MO_St. Louis city" and "MO_St. Louis"). Division type options: county, parish, borough, census_area, regional_district, municipio.

## Bloom Form Lookup Table
Each genus or family has a two-field bloom form, used to assign bloom_form_base and bloom_form_variant in plant_properties.json.

### Base Form Values
composite — Radial ray florets surrounding a central disc (Asteraceae). Examples: Rudbeckia, Echinacea, Helianthus.
umbel — Flat-topped cluster of florets on stalks from a common point (Apiaceae). Examples: Zizia, Angelica, Osmorhiza.
spike — Flowers arranged along a vertical stalk. Examples: Liatris, Lobelia, Veronicastrum.
panicle — Branching, diffuse cluster. Examples: Solidago, Senna, Thalictrum.
solitary — Single flower per stem, radially symmetric. Examples: Trillium, Geranium, Anemone.
pea — Bilaterally symmetric banner-wing-keel form (Fabaceae). Examples: Baptisia, Lupinus, Lathyrus.
grass — Non-showy florets in feathery or bristled heads (Poaceae, Cyperaceae, Juncaceae). Examples: Andropogon, Carex, Juncus. Also used for wind-pollinated trees and shrubs with catkins.
none — No flowers: ferns, clubmosses, horsetails and conifers. Never shown in bloom (added 2026-12-25).

### Variant Values
composite: ray (distinct ray florets, standard daisy), reflexed (rays swept back, exposing cone), discoid (disc only, no rays).
umbel: tight (dense flat-topped clusters), open (widely spaced florets), round (globe-shaped head of slender florets, e.g. Monarda, Allium, Asclepias; added 2026-12-25).
spike: dense (tightly packed, no gaps), bilateral (bilaterally symmetric individual flowers), regular (radially symmetric individual flowers).
panicle: loose (open airy branching), flat (flat-topped or corymb-like).
solitary: rounded_3 (three rounded petals, monocot), rounded_4 (four rounded petals), rounded_5 (five rounded petals), pointed_5 (five pointed petals), pointed_6 (six pointed petals, e.g. Lilium), irregular (two-sided single flower, e.g. Viola), cup (bowl- or bell-shaped), tubular (trumpet seen from above). rounded_4, pointed_6 and irregular were added 2026-12-25.
pea: standard (classic banner-wing-keel), clustered (multiple pea flowers in dense raceme).
grass: feathery (long fine radiating bristles), bristled (short stiff awns, compact), nodding (drooping seed heads).
none: none.

### Shape Drawing Rules
The reference drawings for all 24 base/variant combinations are the `DRAW` functions in `mockups/bloom_shapes_detail.html`; the PySide6 renderer should port them (their curves map directly to `QPainterPath`). Rules (2026-12-25):
- Every shape is drawn in a unit circle centered on the plant, then scaled to the size it is shown at.
- The plant's `bloom_color` tints the petals; lighter and darker shades are derived from it. Stems, leaves and flower centers have fixed colors. Grass forms with no `bloom_color` use a neutral tan.
- Each shape uses its most recognizable view: from above for daisies, umbels and most single flowers; from the side for spikes, panicles, reflexed composites, cups, pea flowers and grasses.
- `none` draws nothing.

### Example Entries
Rudbeckia: base=composite, variant=ray. Echinacea: base=composite, variant=reflexed. Eupatorium: base=composite, variant=discoid. Zizia: base=umbel, variant=tight. Liatris: base=spike, variant=dense. Lobelia: base=spike, variant=bilateral. Monarda: base=umbel, variant=round. Solidago: base=panicle, variant=loose. Geranium: base=solitary, variant=rounded_5. Trillium: base=solitary, variant=rounded_3. Baptisia: base=pea, variant=standard. Andropogon: base=grass, variant=feathery. Carex: base=grass, variant=bristled.

## Database Versioning
Schema versioning (app version): Breaking schema changes are tied to the ReGenesis app version. The schema_version field in plant_properties.json is incremented whenever the schema changes.

## Synonym Resolution
Decided 2026-12-25: WCVP is the master reference for which plant is which. Each plant has a permanent plant_id, so names can change between WCVP releases without affecting projects. By default plants are shown by their familiar name, which is what gardeners meet when buying seed; users can change this in general or for one plant (see Plant Preferences). Each plant also stores accepted_name (from WCVP, Plants of the World Online) and synonyms (other known scientific names). The macro language searches these as described under Search Modes. Matching plants to county data also goes through the accepted name.
Common names: the first name in common_names is shown by default. A name that is another plant's main name is left off; a name shared by two plants is kept for both, so it finds both.

## Local Growers Database
Stored at ~/.regenesis/growers/ — never committed to GitHub. Contains growers.json (registry of local native plant nurseries) and inventory/[grower_id].json (per-grower plant availability, user-maintained). Intentionally local because inventory changes frequently and grower relevance is geographic.

# ReGenesis Main Window Layout Specification

## Overview
The main application window consists of a menu bar and six panels arranged in a 3-column x 2-row grid. All columns and rows are resizable via draggable splitters. Panel positions are fixed to their home column.
(1) Menu Bar: Platform-dependent. On macOS the menu bar is the system menu bar. On Windows and Linux it is attached to the top of the application window.
(2) Project Tree: Top cell of column 1. Displays the hierarchical structure of projects, regions, and design nodes.
(3) Properties Panel: Bottom cell of column 1. Shares a vertical splitter with (2). Displays and edits attributes of the currently selected node.
(4) Plant Macro Language Panel (spec name: Filter panel): Top cell of column 2. Text editor for macro commands. Placed above Plant Selector to reflect natural top-down workflow.
(5) Plant Selector Panel (spec name: Plant panel): Bottom cell of column 2. Shares a vertical splitter with (4). Lists plants available for the active design after all pipeline stages.
(6) Design Editor/Viewer (spec name: the Canvas): Top cell of column 3. Primary visual workspace. Supports zoom, pan, and direct manipulation of design elements.
(7) Console Panel: Bottom cell of column 3. Shares a vertical splitter with (6). Organized into three tabs: Console, Log, Summary — see the Console Panel section for tab definitions.

## Splitter Behavior
Horizontal splitters between columns allow adjustment of column widths. Vertical splitters within each column allow adjustment of height ratios. All splitter positions persist across sessions as application preferences.

## Column Visibility
Individual panels can be shown or hidden via the View menu. When both panels in a column are hidden, the column collapses entirely. Column 3 (Canvas) is always visible and cannot be hidden.

# ReGenesis User Workflow Flow Chart Textual Description

## Purpose
This flow chart describes the primary user workflow for creating a native plant landscape design in ReGenesis. It represents the happy path for a typical session and is intentionally simplified.

## Flow Description
Application Entry: The user opens ReGenesis and creates a new project or loads an existing .rgp file. Project properties (geographic location, database selection, locality distance threshold) must be set before design work begins.
Structure Setup: User adds designs and optionally regions to the project tree, applying properties (soil type, moisture, sun exposure, height range) at each level.
Per-Design Iteration: User selects a design node applies macro language filters enables/disables plants in Plant Selector visualizes design. Loops back to any earlier step if result is unsatisfactory.
Completion: When all designs are satisfactory, the session ends.

## What This Flow Chart Does Not Show
Save operations (user may save at any point)
Returning to project properties after beginning design work
Switching between designs non-sequentially
Multi-window workflows
Undo/redo operations
Export actions (CSV, PDF plant lists)
Session recovery or lock file interactions

# Project Tree Panel

## Overview
The Project Tree panel displays the hierarchical structure of all open projects using a QTreeWidget. It occupies the top cell of Column 1. Fixed heading: Projects in bold.

## Node Types and Icons
Project node Top-level container. Can contain regions and designs. May not be nested inside other projects.
Region node Organizational container. Can contain other regions or designs. Cannot contain plant selections directly.
Design node Leaf node holding a plant selection list and macro commands. Cannot have children.
Icons (2026-12-27): project, blue folder; region, tan folder. A design's icon shows its type: plants, a sprout; turf grass, blades of grass; pathway, a winding path; hard surface, pavers; building, a house; water, blue ripples. They are drawn in `regenesis/ui/icons.py`.

## Expand and Collapse Behavior
Right Arrow: Expands selected node; if already expanded, moves to first child.
Left Arrow: Collapses selected node; if already collapsed, moves to parent.
Asterisk (*): Expands selected node and all descendants recursively.
Up/Down Arrow: Moves selection to previous/next visible node.

## Selection Behavior
Selecting a project or region node: updates Properties panel and Plant Selector.
Selecting a design node: updates Properties panel, loads macro commands into Plant Filters, and refreshes the plant list in Plant Selector.
If a region or project node is selected: the Plant Selector shows the combined, read-only list from its included designs, and Plant Filters is inactive (decided 2026-12-25).

## Project Tree Context Menus
Revised and approved 2026-12-25; mockup: `mockups/context_menus_mockup.html`. There is one menu per node type, each with a non-clickable heading showing the node type and name, plus a menu for the empty area of the tree. Right-clicking a node selects it first, so the menu always acts on the highlighted node.

### Project Node Context Menu
Project: Smith Residence (heading, non-clickable)
---
New Design
New Region
---
Paste Cmd+V
---
Rename...
---
Expand All *
Collapse All
---
Export Plant List...
---
Close Project

### Region Node Context Menu
Region: Back Yard (heading, non-clickable)
---
New Design
New Region
---
Cut Cmd+X
Copy Cmd+C
Paste Cmd+V
Duplicate Cmd+D
---
Rename...
Delete Cmd+Delete
---
Include in Project (checkmark)
---
Expand All *
Collapse All
---
Export Plant List...

### Design Node Context Menu
Design: Bee Garden (heading, non-clickable)
---
Cut Cmd+X
Copy Cmd+C
Paste Cmd+V
Duplicate Cmd+D
---
Rename...
Delete Cmd+Delete
Clear Plants and Macros...
---
Include in Project (checkmark)
---
Export Plant List...

### Empty Tree Area Context Menu
New Project Cmd+N
Open... Cmd+O

## Context Menu Behavior Notes
New Design / New Region: Regions are optional, so a design can be a direct child of a project node or sit inside a region.
Include in Project (region and design nodes): A checkmark item, checked by default. An unchecked node is left out of plant lists, totals, exports and the Bloom Movie. It stays in the tree and on the canvas, dimmed, and can still be edited. A node counts as included only if it and every region above it are checked. Unchecking a region does not change the settings of the nodes inside it, so checking it again restores them exactly. Saved in the project file. The Info tab of an unchecked node has a note saying it is left out; an unchecked region shows 0 plants, while an unchecked design still shows its own numbers (decided 2026-12-25).
Paste: Enabled only when the clipboard holds a design or region. Pasting onto a project or region puts the copy inside it. Pasting onto a design, or onto the same node that was copied, puts the copy just below it. Pasted nodes are renamed if needed to stay unique.
Drag and drop: Designs and regions can be dragged onto project or region nodes. Nothing can be dropped onto a design, and a region cannot be dropped into itself or its descendants. A moved or pasted node keeps its own values and takes its inherited values from the new parent, which can change its plants. No prompt is shown, because the move can be undone (decided 2026-12-25).
Duplicate: Creates a copy immediately below the original. Appends a space and integer starting with 2, incrementing until unique. On the canvas, a duplicated or pasted region or design is shifted 2 ft right and 2 ft down (0.5 m in metric projects) so it does not hide the original; everything inside a region moves together (decided 2026-12-25).
Clear Plants and Macros (design nodes only): Removes all plant selections and macro language content from the design. Always asks for confirmation first.
Delete: Deletes the node and all descendants. Asks for confirmation only if the node contains other nodes, and shows how many will also be removed.
Undo: Every command here that changes the project tree or a design can be undone.
Close Project: Behaves identically to File Close for the selected project. If the project has unsaved changes, prompts Do you want to save the changes made to [ProjectName]? with Save / Dont Save / Cancel buttons. If the project is clean, closes immediately without prompt. Projects cannot be cut, copied, duplicated, deleted or excluded.
Expand All / Collapse All: Keyboard shortcut for Expand All is asterisk (*), shown at the far right of the menu item. Available on project and region nodes only. Disabled when the node has no children.
Export Plant List: Available on all three node types. Scoped to the selected node and its included descendants. Asks for the format (CSV or PDF), then the destination. The two Export items in the Project menu do the same without asking for the format. See Exported Plant Lists.
Show in Finder / Copy File Path: Deferred. Can be added post-MVP for project nodes.

# Canvas Panel

## Overview
The Canvas panel occupies the top cell of column 3 in the main application window. It serves two distinct functions: the Design Editor and the Bloom Movie. Only one function is active at a time, controlled by a toolbar toggle. Zoom, pan, grid, and origin indicator capabilities are common to both functions.

## Function Terminology
Design Editor (F1) The canvas mode in which the user creates and edits the spatial boundaries of region and design nodes.
Bloom Movie (F2) The canvas mode that displays an animated movie of flower bloom times and colors across the projects growing season. See the Bloom Movie section.

## Canvas Selection State and Session Persistence

### Canvas Display When No Node Is Selected
When no node is selected in the Project Tree, the Design Editor retains the display context of the most recently selected node. This last-selected context persists behavior is consistent with standard document-based application conventions and avoids disorienting the user with an unexpected blank canvas when tree focus is lost.
On fresh application launch, before any node has been selected in the current session, the canvas defaults to project-node context, displaying all designs across all regions simultaneously. This ensures the canvas is never blank at startup.

### Session State Persistence
The application saves and restores UI session state as part of the project file. This allows the user to reopen a project and resume exactly where they left off at the time of the last save.
Session state is stored in a ui_state block within the project JSON file. The following properties are saved:
1. The tag or unique ID of the selected Project Tree node at the time of save.
2. The canvas zoom level at the time of save.
3. The canvas pan position (x, y offset) at the time of save.
4. Whether the grid and the origin are shown (added 2026-12-26), and whether plants are shown as flowers, separately for the Design Editor and the Bloom Movie (2026-12-27). They, the zoom and the position are kept separately for each project.
Session state is written on every project save. It is not written on application quit unless the user explicitly saves before quitting. Consequently, if the user selects a node and then quits without saving, the session will restore to the state captured at the last save, not the state at quit time. This is the standard contract for document-based applications and requires no special handling or user notification.

### Session State Restore: Edge Case
If the node recorded in ui_state has been deleted or renamed since the last save, the restore logic falls back gracefully to the project node. Defaulting to the first child node below the project node is explicitly rejected, as node ordering may shift as nodes are added or reordered, making such a reference appear arbitrary to the user. The project node is the only semantically meaningful fallback.

## Common Canvas Capabilities
The following capabilities apply to both the Design Editor and the Bloom Movie.

### Coordinate System
All polygon points are expressed relative to the origin. The x-axis is horizontal (positive to the right) and the y-axis is vertical (positive upward). A point at (-1, -1) is one unit to the left of and one unit below the origin. The first value of a point is the x coordinate and the second is the y coordinate.

### Origin Indicator
The origin is displayed as a + (plus) symbol rendered at a fixed screen size regardless of the current zoom level, so it remains consistently visible as the user zooms in or out. The origin indicator can be toggled on or off via the View menu or a Canvas toolbar button.

### North Arrow
If the project has a North Angle, an arrow marked N is shown in the top right corner of the canvas in both the Design Editor and the Bloom Movie, at a fixed screen size. There is no arrow while the North Angle is blank. The mouse works through it. North does not have to be at the top (2026-12-27).

### Grid
An optional grid can be displayed over the Canvas. The grid is toggled on and off via the Show/Hide Grid button in the Canvas toolbar or via View Show Grid (Cmd+). The grid is rendered behind all polygon boundaries.
Units: Grid spacing is expressed in the same length units as the project (feet or meters), set by the Length Units property in the Project Properties panel. A single unit system applies throughout a project; mixing feet and meters within one project is not permitted.
Default spacing: The default grid spacing is 5 units, configurable in Preferences (Minimum Grid setting). The configured spacing defines the major grid interval.
Visual appearance: Major grid lines are rendered at the configured spacing in light gray (#CCCCCC), 1px width, as full crossing horizontal and vertical lines. Minor subdivision lines appear at one-fifth the major spacing once they would be at least 8 px apart, rendered in a lighter gray. Zooming in further adds 1 ft and then 0.5 ft lines, or 1 m, 0.5 m and 0.1 m, each once there is room; 0.5 ft and 0.1 m are the finest (2026-12-27). When the user zooms out, major grid lines coarsen by doubling the displayed spacing whenever they would be less than 12 px apart, preventing the grid from becoming an unreadable dense field at low zoom levels.
Grid origin: The grid is anchored to the coordinate origin (0, 0). Grid lines always pass through the origin, ensuring that the origin indicator and grid are mutually consistent.
Snap-to-grid: Snap-to-grid is the only vertex placement mode available in the Design Editor. When the grid is visible, all vertex placement and movement operations snap to the nearest intersection of the lines on screen, so zooming in gives finer placement: 5 ft lines, then 1 ft, then 0.5 ft. The edges of the project count as grid lines at every zoom, so that a vertex can reach them even if the project's width or depth is an odd number (2026-12-27). When the grid is hidden, snapping is inactive and vertices may be placed at arbitrary coordinates. The Show/Hide Grid toolbar button therefore serves dual purpose as both a display toggle and a snap on/off control. Precise placement without snapping is available at any time via the console commands (x, y, xy, dx, dy, dxy), which accept exact numeric values and bypass snap.
Implementation note: QGraphicsScene/QGraphicsView does not provide native snap-to-grid. Snapping is implemented by overriding mouse event handlers and rounding incoming coordinates to the nearest grid increment using a helper: snap(val, grid) = round(val / grid) * grid, applied to both x and y before any vertex placement or move operation.

### Zoom and Pan
The Canvas supports the following zoom and pan operations:
1. Zoom In Cmd+= (zooms about mouse position when mouse is inside the Canvas)
2. Zoom Out Cmd+- (zooms about mouse position when mouse is inside the Canvas)
3. Fit to Project Shift+Cmd+1 (zooms and centers to show the entire project boundary with padding)
4. Fit to Selection Shift+Cmd+2 (zooms and centers to show the boundary of the currently selected node). Both had no Shift until 2026-12-26; macOS can use Cmd+1 and Cmd+2 to switch desktops.
5. Pan click and drag anywhere except on a boundary line or a vertex, or two fingers on a trackpad
6. Mouse wheel, trackpad pinch, or Cmd with two fingers: zoom about the mouse position
Zoom and pan operations are not undoable.

### Implementation Framework
The Canvas is implemented using PySide6s QGraphicsScene and QGraphicsView framework. This framework provides zoom, pan, item selection, and drag-and-drop behavior largely out of the box, and also supports rotation and mirroring with minimal additional code.

# Design Editor (F1)
The Design Editor allows the user to create and edit the spatial boundaries of region and design nodes on the canvas. It is the primary tool for laying out the physical structure of a planting project.

## Boundary Display
The Design Editor displays boundaries for all nodes in the project simultaneously. Drawing order from bottom to top is: project, regions, then designs by type: turf grass, hard surface, pathway, building, then plants and water together (decided 2026-12-25; water added 2026-12-27). Node tree order, depth-first, decides only between regions, between designs of the same type, and between plants and water. A design completely inside another is always drawn above it, whatever the types, and the outer one's fill leaves its space open (2026-12-28). The active polygon is drawn above all others while it is being edited, except for designs inside it.
Boundaries are drawn on top of one another. The selected nodes boundary is highlighted to distinguish it from all others, which are rendered at reduced opacity or with a subordinated visual treatment.

## Boundary Colors and Line Width
Each boundary type has a default color and line width defined in Preferences. These match the values already specified in the Preferences Dialog:
1. Project boundary default dark blue (#0D47A1), 4px
2. Region boundary default forest green (#2E7D32), 3px
3. Design boundary default medium gray (#757575), 2px
Line widths are specified in pixels, chosen to be clearly visible without obscuring significant polygon area. A color picker per individual node for boundary color overrides is deferred to a future specification iteration.

## Polygon Fill Colors
Each design polygon is filled with a semi-transparent color determined by its Design Type property. Regions have an outline and no fill (decided 2026-12-25). Fill colors are fixed by the application for MVP; per-node fill color overrides are deferred to a post-MVP specification iteration.
Fill is rendered at 40% opacity (alpha ~100/255) using a QBrush with alpha channel applied to the QGraphicsItem. This allows overlapping polygons to remain visible through one another. The 40% value is a starting point; the actual value may be tuned during implementation based on visual results.
Fill colors by Design Type:
1. plants dark green (#2E7D32)
2. turf grass light green (#A5D6A7)
3. pathway tan (#D7CCA0)
4. hard surface gray (#BDBDBD)
5. building muted white (#F5F0E8)
6. water blue (#64B5F6)
The project boundary rectangle has no fill; it is rendered as an outline only.

## Project Boundary
The project boundary is a rectangle centered about the origin. Its size is determined by the project's Width (left to right) and Depth (bottom to top) properties as set in the Properties panel. The project boundary cannot be edited directly on the canvas. To change its size the user must modify the Width and Depth properties in the Properties panel. The project boundary is always displayed and cannot be hidden.

## Region and Design Boundaries
Region and design nodes have general polygon boundaries. Each polygon consists of three or more vertices. All polygon vertex coordinates are stored relative to the origin.

### Default Polygon Shape
Decided 2026-12-25. When a node is first created, or when its polygon is reset:
- A region starts as the project rectangle, 1 ft (1 m) smaller on every side so that both outlines can be seen (changed 2026-12-26).
- A design starts as a 10 x 10 ft square (3 x 3 m in metric projects) in the middle of its parent, shifted slightly if another design is already there. If the parent is too small, the square is reduced to fit.

### Labels
Decided 2026-12-26. Every project, region and design shows its name on the canvas. There is no on/off switch, because the user can move a label anywhere, including outside the project outline.
- Move Label (View menu, Cmd+L) moves the label of the active node. The first click picks the label up, the second click puts it down, and Esc cancels and puts it back. Dragging the label works too. If the first click is not on the label, the label jumps to the mouse.
- A label is not snapped to the grid. It moves along when its shape is moved, duplicated or carried by its region, but stays put when a vertex moves. Moving a label is undoable and is saved in the project file.
- Starting places, until the user moves a label: a region's name sits on its outline, along the top edge. A planting bed's name is just below the bed, or above if there is no room, so that it never covers plants. Any other design's name is inside its shape, as near the middle as possible without lying on another shape, and reads upward if the shape is narrow. A project's name appears only after the user has placed it with Move Label.
- A label that has not been moved is left out while it would cover another or does not fit, and appears when the mouse points at its shape. The active node's label and labels the user has placed always show.

### Reset Polygon
A Reset Polygon button is available in the Canvas toolbar. Clicking it resets the active nodes polygon to the default shape described above, and its label to the usual place. The reset is undoable via the standard undo system.

## Polygon Editing
The user edits polygons by manipulating vertex handles directly on the canvas. Each vertex is represented by a small circle rendered at the vertex location.
Selecting the active node: Clicking a polygon boundary line selects that polygons corresponding node in the Project Tree, making it the active node. Clicking inside a design also selects it (decided 2026-12-26); where designs overlap, the one normally drawn on top is chosen. Clicking inside a region selects nothing, and dragging inside any shape pans. Only one node can be active at a time.
Edit mode and visual treatment: A polygon is in edit mode when its corresponding node is the active node that is, the node is selected in the Project Tree. Edit mode persists until a different node is selected. While in edit mode, the active polygon renders at the highest Z-order (on top of all other polygons except designs inside it, 2026-12-28) and its boundary line is rendered at reduced opacity (approximately 60%) to visually distinguish it from inactive polygons, which render at full opacity. Vertex handles are visible only on the active polygon.
Moving a vertex: The user clicks a vertex handle to select it. The selected vertex is visually distinguished (e.g. filled circle vs. open circle). The user then moves the cursor to the desired new location and clicks to drop the vertex at that position. Dragging the vertex works too, and Esc puts it back (decided 2026-12-26). This is an undoable action.
Deleting a vertex: A Delete Vertex button is available in the Canvas toolbar. When a vertex is selected, clicking Delete Vertex removes it from the polygon. A vertex cannot be deleted if the polygon currently has exactly three vertices. The button is grayed out when the active polygon has three vertices or when no vertex is selected. Vertex deletion is undoable. The Delete key (or Backspace) does the same while the canvas has the focus, and so does `del` in the Console (2026-12-27).
Dragging a polygon: The user can drag an entire polygon by clicking anywhere on its boundary line (not on a vertex) and dragging. All vertices move by the same offset, and the vertex nearest to the mouse snaps to the grid. Moving a region takes everything inside it along; moving one of its vertices does not (decided 2026-12-26). This is undoable and is the quickest way to move a new shape into position.
Adding a vertex: The user inserts a new vertex by clicking on an existing polygon edge at the desired location. Edge clicks are only active when the polygon is in edit mode (i.e., its node is the active node). The new vertex is inserted at the click point, snapped to the grid, and immediately enters a selected state, ready to be moved. Vertex insertion is undoable.

## Polygon Transforms MVP Scope
For MVP, polygon transforms include vertex move, whole-polygon drag, rotation, and horizontal/vertical mirror. Rotation and mirror are implemented via the rot, fliph, and flipv console commands. The QGraphicsScene/QGraphicsView framework supports these transforms natively, making them low-cost additions to the console command set.

## Canvas Toolbar Design Editor Controls
In addition to common zoom and pan controls, the Design Editor toolbar contains:
1. Edit and Movie switch between the Design Editor and the Bloom Movie (named F1 and F2 until 2026-12-29). Their tooltips show their keys, F1 and F2 unless the user changed them. Flowers comes next, then a vertical divider: these three choose what the canvas shows and work in both views, while the buttons after the divider are for editing. The panel's title tells which view is open; the F1/F2 label in its corner was removed.
2. Show/Hide Grid button is a toggle. When ON, the grid is visible and snap-to-grid is active. When OFF, the grid is hidden and snap is inactive. The button state is preserved per session as part of ui_state in the project file.
3. Show/Hide Origin toggles origin indicator display
   Flowers (2026-12-27) shows plants as flower symbols (ON) or circles (OFF). The Design Editor and the Bloom Movie each remember their own setting: OFF in the first and ON in the second to begin with. In the Design Editor, ON shows every plant in flower, whatever the season. Symbols less than 16 px wide on screen are drawn as circles in both, as are plants without flowers.
4. Reset Polygon resets active node polygon to its default shape
5. Delete Vertex deletes the currently selected vertex; grayed out when polygon has 3 vertices or no vertex is selected

# Bloom Movie
Called Bloom Viewer until 2026-12-29. Opened with the Movie button, or F2.
The Bloom Movie plays an animated movie of when and in what color each plant blooms across the growing season. Specified 2026-12-25; the working reference is `mockups/bloom_viewer_f2.html`.

## What Is Shown
Scope: the plants of the selected node. A design shows its own plants; a region or project shows all designs beneath it. Boundaries stay visible at reduced opacity. The grid and origin are hidden (2026-12-26).
Positions: plants appear where the Stage 6 placement algorithm put them, at mature size. The Bloom Movie never changes the placement. Shapes cannot be edited there; dragging pans, clicking inside a design selects it, and pointing at a plant names it (2026-12-26). Changes made in the other panels show at once.
In bloom: a plant is in bloom in every month from `bloom_start` through `bloom_end`. Its bloom is drawn over a faint green foliage circle.
Not in bloom: a muted green circle at the plant's mature size, meaning "here, but not flowering."
No flowers: plants with the `none` bloom form always show the foliage circle.

## Dots and Shapes
A blooming plant is drawn as its bloom shape (see Bloom Form Lookup Table) when its circle is at least 16 px wide on screen, and as a plain dot in its bloom color when smaller. This is decided per plant and updates automatically with zoom. With the Flowers button off, every blooming plant is a solid circle in its bloom color at any zoom, and the legend shows colors only (2026-12-27).

## Color
Each plant shows one color, `bloom_color_main`, even if its `bloom_color` list has several. The nine database color names map to fixed shades:
White #F3F0EA, Cream #EEE0A6, Yellow #E8B92F, Orange #E8792B, Red #B5403A, Pink #DC7BA6, Purple #8F5CB8, Blue #5877CF, Green #B4C24A.
Plants with no main color, mostly grasses and sedges, use a neutral tan, #B8A072. A color the user chose for a plant replaces these (see Choosing a Color for a Plant). Dots have a darker outline so that White and Cream stay visible.

## Timeline and Playback
Frames: one per month for MVP. Quarter-month frames (about one week) are post-MVP.
Range: from the earliest `bloom_start` to the latest `bloom_end` among the selected node's plants. It changes with the plant list, not with zoom.
Controls: first, previous, play/pause, next, last, a clickable month timeline, and Loop (on by default). The current month is shown at the top of the canvas.
Speed: 300, 600 or 900 ms per frame. Default 600.
Playback starts when the viewer opens, unless the operating system's reduced-motion setting is on. Using a step control or clicking a month pauses it. With Loop off, playback stops at the last month, and Play restarts from the first.
Legend: lists each species with its shape, color and bloom months. Species not in bloom in the current month are dimmed. They are in order of first bloom, and the legend scrolls if there are many (2026-12-26).
Empty state: if the node has no plants, show "No plants to display" and disable the controls. While plants are still being placed it says "Placing plants...", and if none of them flower, "None of these plants have flowers" (2026-12-26).

# Console Panel Canvas Commands
The Console Panel contains a Console tab (see the Console Panel section). The Console is a shell-like interface where the user can enter text commands to perform canvas operations precisely. It is particularly useful when the grid spacing prevents placing a vertex exactly where desired, or when exact coordinate values are needed.
Commands operate on the active nodes polygon and, where applicable, on the currently selected vertex. Unrecognized or malformed commands are echoed back to the console with an error message. All console commands that modify geometry are undoable. Lengths are in the project's units, and positions are measured from the origin. Capital letters make no difference. On a region, dx, dy, dxy, rot, fliph and flipv take everything inside it along, as dragging does (2026-12-26). `help` lists the commands.

## dx Move polygon or vertex in x direction
Syntax: dx <val>
Example: dx 3.5
If a vertex is selected, moves that vertex by <val> units in the x direction. If no vertex is selected, moves the entire active polygon by <val> units in the x direction. Negative values move left.

## dy Move polygon or vertex in y direction
Syntax: dy <val>
Example: dy -2
Analogous to dx but operates on the y direction. Negative values move down.

## dxy Move polygon or vertex in both x and y
Syntax: dxy <xval> <yval> or dxy <xval>,<yval>
Example: dxy 2 3
Example: dxy 2,3
Moves the selected vertex (or entire polygon if no vertex is selected) by <xval> units in x and <yval> units in y simultaneously. The separator between values may be whitespace or a comma. Both values are always treated as relative offsets; mixed relative/absolute moves are not supported.

## x Set vertex x coordinate (absolute)
Syntax: x <val>
Example: x 5
Sets the x coordinate of the currently selected vertex to <val>. Requires a vertex to be selected; if no vertex is selected the command is rejected with an error message.

## y Set vertex y coordinate (absolute)
Syntax: y <val>
Example: y -1.5
Sets the y coordinate of the currently selected vertex to <val>. Requires a vertex to be selected.

## xy Set vertex x and y coordinates (absolute)
Syntax: xy <xval> <yval> or xy <xval>,<yval>
Example: xy 2 4
Example: xy 2,4
Sets both the x and y coordinates of the currently selected vertex to <xval> and <yval> respectively. Requires a vertex to be selected. The separator between values may be whitespace or a comma.

## del Delete vertex
Syntax: del
Deletes the selected vertex (added 2026-12-27). An error if no vertex is selected or the shape has only three. This command is undoable.

## rot Rotate polygon
Syntax: rot <degrees>
Example: rot 90
Rotates the active polygon by <degrees> clockwise about its centroid. Positive values rotate clockwise; negative values rotate counter-clockwise. Fractional degree values are accepted. If a vertex is selected, rotation still applies to the entire polygon. This command is undoable.

## fliph Mirror polygon horizontally
Syntax: fliph
Mirrors the active polygon left-to-right about its vertical center axis (i.e., reflects all vertex x coordinates). No argument. This command is undoable.

## flipv Mirror polygon vertically
Syntax: flipv
Mirrors the active polygon top-to-bottom about its horizontal center axis (i.e., reflects all vertex y coordinates). No argument. This command is undoable.

## Console Error Messages
Unrecognized command: Unknown command: <input>. Type help for a list of commands.
Command requires vertex selection: No vertex selected. Click a vertex handle on the canvas first.
Invalid numeric argument: Invalid argument: expected a number.

## Post-MVP: Node Selection via Tags
A future release will add a console command for selecting the active node by a user-defined tag. Tags are short labels assigned to nodes (e.g. by for a design called Backyard). Numeric hierarchy paths are not supported because node numbering shifts as nodes are added or reordered, making such references fragile.
Syntax (post-MVP): sel <tag>
Example: sel by

# Open Items
Items keep their original numbers, so resolved ones are missing. New items start at 28.

4. **[Post-MVP]** Color picker per node for individual boundary color overrides deferred to a future specification iteration.
5. **[Post-MVP]** Console sel command for node selection by tag deferred to post-MVP.
16. **[Done 2026-12-31]** The user manual. It also serves AI assistants, so the separate `user_kb/` is dropped. See User Manual.
26. **[Post-MVP]** Plant preference filters: Deer resistant, Rabbit resistant, Only natives, Exclude invasives. Removed from Preferences for MVP on 2026-12-25. Deer and rabbit resistance need a data source, since the plant database has none. Only natives and Exclude invasives matter only if non-native plants are ever offered; the MVP lists natives only.
27. **[Post-MVP]** Locality settings of 200 mi/320 km and 300 mi/480 km. Deferred 2026-12-25 because the database covers only Minnesota and Wisconsin plants, so wider distances add little. Revisit when more states are added.
28. **[Done 2026-12-28]** Add Plant and Modify Plant. See "My Plants".
29. **[Post-MVP]** Database management: the next big effort after the first release (2026-12-28). Users' own corrections moved to 28. The spreadsheet import was built 2026-12-28 (see "My Plants"). What remains: adding data from nurseries that agree, and sharing lists of plants. Plan it together with wider locality (27).

# Appendix-1: macOS to Windows/Linux Key Mapping

## Modifier Keys
| macOS | Windows/Linux |
|---|---|
| Command (Cmd) | Ctrl |
| Option (Opt) | Alt |
| Control (Ctrl) | Ctrl (rare on macOS) |
| Shift | Shift |

## Common Application Shortcuts
| Action | macOS | Windows/Linux |
|---|---|---|
| New | Cmd+N | Ctrl+N |
| Open | Cmd+O | Ctrl+O |
| Save | Cmd+S | Ctrl+S |
| Save As | Cmd+Shift+S | Ctrl+Shift+S |
| Close window | Cmd+W | Ctrl+W (or Alt+F4) |
| Quit app | Cmd+Q | Alt+F4 |
| Undo | Cmd+Z | Ctrl+Z |
| Redo | Cmd+Shift+Z | Ctrl+Y |
| Cut | Cmd+X | Ctrl+X |
| Copy | Cmd+C | Ctrl+C |
| Paste | Cmd+V | Ctrl+V |
| Select All | Cmd+A | Ctrl+A |
| Find | Cmd+F | Ctrl+F |
| Preferences | Cmd+, (comma) | (varies) |
| Minimize | Cmd+M | Win+Down |

## Special Characters
| Character | macOS | Windows |
|---|---|---|
| Em dash | Opt+Shift+Hyphen | Alt+0151 (numpad) |
| En dash | Opt+Hyphen | Alt+0150 (numpad) |
| Ellipsis | Opt+; (semicolon) | Alt+0133 (numpad) |

## PySide6 / Qt Notes for ReGenesis
Qt uses QKeySequence with platform-aware standard keys. Where possible, use standard key sequences rather than hardcoded modifier+key combinations:
QKeySequence::New -> Cmd+N / Ctrl+N
QKeySequence::Open -> Cmd+O / Ctrl+O
QKeySequence::Save -> Cmd+S / Ctrl+S
QKeySequence::Undo -> Cmd+Z / Ctrl+Z
QKeySequence::Redo -> Cmd+Shift+Z / Ctrl+Y
QKeySequence::Quit -> Cmd+Q / (platform-dependent)
For shortcuts without a Qt standard equivalent, define separate bindings per platform using QSysInfo::productType() or sys.platform.

# Appendix-2: HTML Mockup Style Guide
This appendix documents the visual conventions used in all ReGenesis HTML mockups. Mockups are HTML files that show what this document describes. They are in `mockups/`.

## Purpose and Scope
HTML mockups serve as the primary visual design reference for ReGenesis UI components. They are not pixel-perfect prototypes but are close enough to the intended macOS appearance to make layout and widget decisions concrete. Each mockup is a self-contained HTML file with all styles inline.

## General Page Layout
Background: #e8e8e8 (light gray, simulates macOS desktop)
Page padding: 40px top/bottom, 36px left/right
Title: 15px, font-weight 600, letter-spacing -0.2px
Subtitle: 11px, color #888, describes panel arrangement
Font stack: -apple-system, BlinkMacSystemFont, SF Pro Text, Helvetica Neue, sans-serif
Multiple panels displayed side by side in a flex row with 28px gap
Column label above each panel: 10px, font-weight 700, color #999, uppercase, letter-spacing 0.8px

## Panel Appearance
Panel background: #f5f5f5
Panel border: 1px solid #c8c8c8, border-radius 6px
Panel box-shadow: 0 2px 8px rgba(0,0,0,0.10)
Panel width: 268px (standard); wider for panels with more content as needed
Panel heading bar: background #e8e8e8, border-bottom 1px solid #c8c8c8, padding 7px 12px, font-size 12px, font-weight 600, color #333

## Tab Bar
Tab bar background: #dedede, border-bottom 1px solid #c0c0c0
Tab: flex 1, text-align center, padding 6px 0, font-size 11.5px, font-weight 500, color #777
Active tab: color #0066cc, border-bottom 2px solid #0066cc, background #f5f5f5, font-weight 600
Convention: for Properties panels, Properties tab is shown active in the left panel mockup; Info tab is shown active in the right panel mockup

## Properties Body
Padding: 10px 12px 14px
Field group margin-bottom: 9px
Field label (fl class): font-size 10.5px, font-weight 600, color #555, margin-bottom 3px
Separator line: height 1px, background #d8d8d8, margin 9px 0
Two-column row (row2): flex row with 6px gap, each column flex 1; sub-labels in 9.5px #888 above each input

## Input Controls
Text inputs and selects: font-size 11.5px, border 1px solid #bbb, border-radius 3px, padding 3px 6px, background #fff, width 100%
Read-only inputs: background #efefef, color #777, border-color #d0d0d0
Radio rows: flex row, 14px gap, font-size 11.5px
Checkbox rows: flex row, 5px gap, font-size 11.5px
Buttons: border 1px solid #bbb, border-radius 3px, padding 3px 10px, font-size 11px, background linear-gradient(to bottom, #fafafa, #f0f0f0)
Inherit (one per property): small checkbox labeled "Inherit" at the right end of the field label row; inherited values are shown in gray

## Info Tab Body
Section heading: font-size 10px, font-weight 700, color #888, uppercase, letter-spacing 0.4px, border-bottom 1px solid #ddd, margin-top 10px (0 for first)
Info row: flex row, justify-content space-between, padding 3px 0, font-size 11.5px
Label: color #666; Value: font-weight 500, color #1a1a1a
Sample data should be realistic and representative (e.g. actual county names, plausible plant counts)

## Context Menu Appearance
Background: rgba(240,240,240,0.96) with backdrop-filter blur(20px)
Border: 1px solid rgba(0,0,0,0.18), border-radius 8px
Box shadow: 0 0 0 0.5px rgba(0,0,0,0.12), 0 8px 32px rgba(0,0,0,0.22), 0 2px 8px rgba(0,0,0,0.12)
Min-width: 256px, font-size 13px, padding 5px 0
Menu heading: font-size 11px, font-weight 600, color #888, padding 4px 14px
Separator: height 1px, background rgba(0,0,0,0.12), margin 4px 0
Menu item: padding 4px 14px, border-radius 4px, margin 0 4px, min-height 22px
Hover state: background #0066cc, color #fff
Keyboard shortcut: font-size 12px, color #999, margin-left 24px, pushed right via justify-content space-between

## Change Badges
New/changed items marked with a small inline badge: background #0066cc, color #fff, font-size 8.5px, font-weight 700, padding 1px 5px, border-radius 3px, margin-left 5px, vertical-align middle
Removed items or destructive changes: background #cc3300
Changed/renamed items: background #cc7700

## Change Notes Section
Appears below the panel row, max-width 760px, margin-top 36px
Heading: font-size 13px, font-weight 700, color #444, uppercase, letter-spacing 0.5px
Each note: font-size 12px, line-height 1.55, color #444. Bold label followed by explanatory text.
Notes summarize only what changed from the prior version of the mockup

## File Naming and Storage
`mockups/` has all mockup HTML files
Naming convention: [component]_[node_type].html, e.g. properties_project_node.html, context_menus.html, canvas_panel.html
Each file is self-contained (no external dependencies) and opens directly in any browser
When a mockup is revised, the old file is overwritten; version history is not maintained

## Layout Conventions by Panel Type
Properties panels: Two panels side by side. Left panel shows Properties tab active. Right panel shows Info tab active. Both panels show the same node heading.
Context menus: Three menus side by side, one per node type (Project, Region, Design), with a column label above each. Change legend below the menus row.
Canvas panels: Single wide panel or annotated diagram as appropriate to the content being shown.
Toolbar mockups: Full-width horizontal strip showing all buttons in order, with labels below each button icon.

# Appendix-3: Macro & Console Command Reference
Added 2026-07-24 as a single consolidated lookup point — these commands are individually defined in their respective sections (Plant Macro Language, Console Panel Canvas Commands), but weren't previously collected in one place. Two separate command systems, not one: Plant Macro Language commands are saved as part of a Design's macro content (`.rgmacro`); Console commands are typed live into the Console tab to edit canvas geometry and are not saved as macros.

## Plant Macro Language — grouped by function

| Verb | Synonyms | Category | Status | Effect |
|---|---|---|---|---|
| `include` | `add` | Filter | Solidified | Returns excluded plants to the resolved list, and enables the plant if exactly one matches. Cannot override the location, sun, soil or height filters. |
| `exclude` | `remove`, `omit`, `delete` | Filter | Solidified | Removes matching plants from the resolved list |
| `introduce` | — | Filter | Solidified | Lets in plants not known to be native in the chosen counties. Enables the plant if exactly one matches. Sun, soil, water and height still apply, and `exclude` still removes it (2026-12-27). |
| `allow` | — | Filter | Solidified | Lets in and enables one plant that does not suit the design's sun, moisture, soil type, water depth or height. Location still applies, and `exclude` still removes it (2026-12-28). |
| `weight` | — | Quantity | Solidified | Relative multiplier on plant **count** (count-based, decided 2026-07-22 — not area-based). No ceiling; scales freely up or down with the design's available area. |
| `count` | — | Quantity | Solidified | **Exact** integer quantity (decided 2026-12-25). Placed before `weight` plants; raises an error if the full number cannot be placed. Does not override `exclude`. |
| `spacing` | — | Quantity | Solidified | Multiplier on a plant's spread that sets how much room it gets (0.5x-2.0x, default 0.9x; 1.0x = mature circles touch). Overrides app, region and design spacing. Larger spacing gives fewer plants. |

## Console Panel Canvas Commands — grouped by function
Operate on the active node's polygon and, where applicable, the currently selected vertex. All geometry-modifying commands are undoable.

| Command | Syntax | Category | Status | Effect |
|---|---|---|---|---|
| `dx` | `dx <val>` | Move | Solidified | Move selected vertex (or whole polygon if none selected) by `<val>` in x, relative |
| `dy` | `dy <val>` | Move | Solidified | Same, y direction |
| `dxy` | `dxy <x> <y>` or `dxy <x>,<y>` | Move | Solidified | Move both axes at once, relative |
| `x` | `x <val>` | Set Position | Solidified | Set selected vertex's x coordinate, absolute (requires a selected vertex) |
| `y` | `y <val>` | Set Position | Solidified | Set selected vertex's y coordinate, absolute |
| `xy` | `xy <x> <y>` or `xy <x>,<y>` | Set Position | Solidified | Set both coordinates, absolute |
| `del` | `del` | Edit | Solidified | Delete the selected vertex (added 2026-12-27) |
| `rot` | `rot <degrees>` | Transform | Solidified | Rotate active polygon about its centroid, clockwise positive |
| `fliph` | `fliph` | Transform | Solidified | Mirror polygon horizontally |
| `flipv` | `flipv` | Transform | Solidified | Mirror polygon vertically |
| `sel` | `sel <tag>` | Selection | **Post-MVP, under consideration** | Select the active node by a user-assigned tag, instead of a numeric hierarchy path |

# Appendix-4: Scenario Walkthroughs
Five users, each followed from start to finish. The steps show what the finished app should do, so they also serve as its acceptance tests. Lists and plant counts come from the 544-plant database and county files of 2026-12-25, and will change if that data changes. Placement is random, but the quantities shown were met in every test run unless noted. That database is not public, so the tests that use it are skipped elsewhere.

## Example 1: Simple Yard
**The user:** a homeowner near Rochester, Minnesota, wants a sunny front bed and a part-shade back bed.

**About the numbers:** plant counts were computed on 2026-12-25 from a 544-plant database that is not public, with county data for Olmsted and its six adjacent counties. A plant counts as native if it is documented as native in the county, including rare plants and native plants that are seen as weeds (such as common milkweed). Quantities come from the Stage 6 algorithm; both beds met every target in 30 of 30 runs.

### Part 1: Set up the project
| Step | The user | The app |
|---|---|---|
| 1 | Chooses Project > New Project | Adds a project to the tree, selects it, and copies in the default properties and spacing from Preferences |
| 2 | Names it "Smith Residence" | Updates the tree and the Properties heading |
| 3 | Enters 44.02, -92.47 | After half a second, selects Olmsted, MN as the Home County. The list also offers its neighbors: Dodge, Fillmore, Goodhue, Mower, Wabasha and Winona |
| 4 | Sets Locality Pref. to adjacent county | Candidate plants: 435. With same county it would be 294 |
| 5 | Sets the size to 80 x 60 ft | Redraws the project rectangle on the canvas |

### Part 2: Add the region and designs
| Step | The user | The app |
|---|---|---|
| 6 | Right-clicks the project, chooses New Region, names it "Yard" | Adds the region, selects it and draws its boundary |
| 7 | Checks its properties: Medium moisture, loam, full sun, 6 in. to no limit | Shows the values inherited from the project; nothing to change |
| 8 | Right-clicks Yard, chooses New Design, names it "Front Bed" | Adds the design inside Yard, selects it and draws a starting shape |
| 9 | Drags the corners to make a 24 x 6 ft bed | Shows the area on the Info tab: 144 sq ft |
| 10 | Sets Max Height to 4' | Unchecks Inherit for Max Height only and updates the plant list |

### Part 3: Choose plants for the front bed
| Filter | Plants left |
|---|---|
| Native to the seven counties | 435 |
| Full sun | 357 |
| Medium moisture | 221 |
| 6 in. to 4 ft tall | 170 |

| Step | The user | The app |
|---|---|---|
| 11 | Looks through the Plant Selector | Lists 170 plants |
| 12 | Types `exclude genus=Carex` | Removes 20 sedges, leaving 150 |
| 13 | Types `count little bluestem 5` and `weight prairie smoke 2x` | Turns both plants on |
| 14 | Clicks on butterfly weed, black-eyed Susan, button blazing star, sky blue aster and purple prairie clover | Turns them on, each at the default `weight 1x` |
| 15 | Watches the result | Places 55 plants and shows the quantities below |

| Front Bed plant | Command | Quantity |
|---|---|---|
| Little bluestem | `count 5` | 5 |
| Prairie smoke | `weight 2x` | 15 |
| Butterfly weed | default | 7 |
| Black-eyed Susan | default | 7 |
| Button blazing star | default | 7 |
| Sky blue aster | default | 7 |
| Purple prairie clover | default | 7 |

### Part 4: The back bed
| Step | The user | The app |
|---|---|---|
| 16 | Adds a second design, "Back Bed," and shapes it into an L | Shows 180 sq ft |
| 17 | Sets Sun to part shade | Lists 251 plants |
| 18 | Types `count sweet joe pye weed 3`, `weight wild blue phlox 2x` and `weight pennsylvania sedge 2x`, then clicks on columbine, wild geranium, Jacob's ladder and zig zag goldenrod | Places 125 plants: 3, 31 and 31 for the typed lines, and 15 of each of the other four |

### Part 5: Review and finish
| Step | The user | The app |
|---|---|---|
| 19 | Selects Yard | Shows the combined list: 14 species, 180 plants |
| 20 | Clicks Movie | Plays the bloom animation from April to October, with something in bloom every month |
| 21 | Right-clicks the project and chooses Export Plant List | Asks for CSV or PDF and a location, then saves the list |
| 22 | Presses Cmd+S | Asks where to save the first time, then saves the .rgp file |

## Example 2: Inherited and Overridden Properties
**The user:** the same homeowner adds a dry, sunny back slope with a low wet spot at the bottom where a downspout drains. Same project, location and adjacent-county setting as Example 1. Both beds met every target in 30 of 30 runs.

### Part 1: A region with its own setting
| Step | The user | The app |
|---|---|---|
| 1 | Adds a region named "Slope" | Inherits everything from the project: Medium moisture, loam, full sun, 6 in. to no limit, spacing 0.9x |
| 2 | Sets Soil Moisture to Dry | Only moisture now differs from the project |

### Part 2: One design inherits, one overrides
| Step | The user | The app |
|---|---|---|
| 3 | Adds a design named "Dry Bank" and shapes it to 15 x 8 ft | Inherits Dry from Slope. Lists 138 plants |
| 4 | Types `count little bluestem 4`, `weight june grass 2x`, `weight prairie smoke 2x` and `weight button blazing star 2x`, then clicks on butterfly weed and purple prairie clover | Places 52 plants: 4 little bluestem; 12 each of June grass, prairie smoke and button blazing star; 6 each of the other two |
| 5 | Adds a design named "Rain Garden," keeping the starting 10 x 10 ft square, and drags it to the bottom of the slope | Also starts as Dry, with the same 138 plants |
| 6 | Sets its Soil Moisture to Medium-Wet | Lists 223 plants. Sun, soil, heights and spacing still come from Slope |
| 7 | Types `count rose milkweed 3`, then clicks on southern blue flag, great blue lobelia, prairie blazing star, sneezeweed and golden alexanders | Places 33 plants: 3 rose milkweed and 6 of each of the others |

The two lists share only 36 plants, which shows that each design is filtered by its own values and not by the region's.

### Part 3: The region changes later
A neighbor's tree grows, and the slope is now in part shade.

| Step | The user | The app |
|---|---|---|
| 8 | Selects Slope and sets Sun to part shade | Updates both designs, because neither one overrides Sun. Dry Bank now lists 113 plants, and Rain Garden a different 224 |
| 9 | Looks at Dry Bank | June grass needs full sun, so it is left out. The other five are placed again, 48 plants in all: 4, 7, 7, 15 and 15. The June grass line gets a yellow underline |
| 10 | Presses Undo | Slope returns to full sun, June grass comes back, and Dry Bank has 52 plants again |

### Part 4: Changing the structure
| Step | The user | The app |
|---|---|---|
| 11 | Drags Dry Bank from Slope to Yard | It now inherits Medium moisture from Yard, and its plant list updates |
| 12 | Presses Undo, selects Rain Garden and checks Inherit for Soil Moisture | It returns to Dry at once. None of its six plants tolerates Dry soil, so the bed is empty until the setting is changed back; the choices are remembered |

## Example 3: Border and Large Counties
**The users:** one homeowner in La Crescent, Minnesota, across the Mississippi from La Crosse, Wisconsin; and two in St. Louis County, Minnesota, which is more than 100 miles from north to south.

**About the numbers:** the 100-mile setting uses the county centers in `jurisdictions.json`, and plant counts use county data.

### Part 1: Near a state line (La Crescent)
| Step | The user | The app |
|---|---|---|
| 1 | Creates a project and enters 43.83, -91.30 | Selects Houston, MN, the county that contains the point, although the center of La Crosse, WI is closer. The list then offers its neighbors in alphabetical order: Allamakee, IA; Fillmore, MN; La Crosse, WI; Vernon, WI; Winneshiek, IA; Winona, MN |
| 2 | Leaves Locality Pref. at adjacent county | Uses Houston and its six neighbors. Candidate plants: 451 |
| 3 | Tries La Crosse, WI as the Home County instead | Candidate plants: 442. The two lists differ by 17 plants |

### Part 2: A large county (Duluth and Ely)
| Step | The user | The app |
|---|---|---|
| 4 | In Duluth, enters 46.79, -92.10 | Selects St. Louis, MN, although its center is 57.9 miles away and four other county centers are closer |
| 5 | On the western edge of Duluth, enters 46.70, -92.22 | Also selects St. Louis, MN |
| 6 | In Duluth, chooses 100 mi | Uses 20 counties: every county whose center is within 100 miles, plus the home county and all its neighbors. Koochiching is included only because it is a neighbor. Candidate plants: 412 |
| 7 | On another project in Ely, 47.90, -91.87, also chooses 100 mi | Uses 9 counties. Candidate plants: 352. The Duluth and Ely lists differ by 60 plants, although both are in the same county |

### Part 3: Which distance to choose
| Location | Same county | Adjacent county | 100 mi |
|---|---|---|---|
| Rochester | 294 | 435 | 470 |
| La Crescent | 379 | 451 | 467 |
| Duluth | 289 | 339 | 412 |
| Ely | 289 | 339 | 352 |

## Example 4: Lawn, Driveway, House and Planting Bed
**The user:** a homeowner near Rochester draws the whole front yard, then plans two beds along the front of the house, one on each side of the walk. Same location and adjacent-county setting as Example 1.

**About the numbers:** quantities come from the Stage 6 algorithm. Each bed met every target in 30 of 30 runs.

### Part 1: Draw the yard
| Step | The user | The app |
|---|---|---|
| 1 | Creates a project of 100 x 80 ft and adds a region named "Front Yard" | The region starts 1 ft inside the project rectangle, 98 x 78 ft |
| 2 | Adds a design named "House," sets Design Type to building, and shapes it to 40 x 28 ft | Fills it muted white. The plant panels say "This design type has no plants" |
| 3 | Adds "Driveway" (hard surface, 12 x 40 ft) and "Front Walk" (pathway, 4 ft wide) | Fills them gray and tan |
| 4 | Adds "Lawn" (turf grass), covering most of the yard | Fills it light green. It is about 3,000 sq ft, but there is no size warning, because the limit applies only to planting beds. It is drawn beneath the house, driveway and walk, even though it was added last |

Each of these is a design, not a region. Regions only organize.

### Part 2: Add the planting beds
The front walk runs from the driveway to the door, through the middle of the space in front of the house. The user draws one bed on each side of it.

| Step | The user | The app |
|---|---|---|
| 5 | Adds "Left Bed" and shapes it to 18 x 6 ft, stopping at the edge of the walk | Shows 108 sq ft |
| 6 | Sets Sun to part shade and Max Height to 3' | Lists 172 plants |
| 7 | Types `weight wild blue phlox 2x` and `weight pennsylvania sedge 2x`, then clicks on columbine, wild geranium, Jacob's ladder and zig zag goldenrod | Places 96 plants: 24 each of wild blue phlox and Pennsylvania sedge, and 12 of each of the other four |
| 8 | Right-clicks Left Bed and chooses Duplicate | Adds "Left Bed 2" with the same shape, properties, plants and macros |
| 9 | Drags the copy to the other side of the walk and renames it "Right Bed" | Shows another 96 plants, in its own arrangement |

### Part 3: Review
| Step | The user | The app |
|---|---|---|
| 10 | Selects Front Yard | Shows the combined list: 6 species, 192 plants. The house, driveway, walk and lawn add nothing |
| 11 | Clicks Movie | Plays the bloom animation in both beds, with the other shapes still visible for context |
| 12 | Changes Lawn from turf grass to plants, to try a prairie | The plant panels become active, and the 1,000 sq ft warning appears in the Log |
| 13 | Presses Undo | Lawn is turf grass again |

## Example 5: Heavy Use of the Macro Language
**The user:** an experienced native-plant gardener near Rochester plans a 14 x 12 ft pollinator bed almost entirely with macro commands. Full sun, Medium moisture, no height limit, same location settings as Example 1.

**About the numbers:** names were matched against the 544-plant database, and quantities come from the Stage 6 algorithm, 30 runs each (3 for the case that cannot fit).

### Part 1: Exclude a genus, keep one species
| Step | The user types | The app |
|---|---|---|
| 1 | *(nothing yet)* | Shows 168 sq ft and 217 matching plants, all off |
| 2 | `exclude genus=Solidago` | Removes all five goldenrods, leaving 212. Two of them, stiff goldenrod and Riddell's goldenrod, are shown as *Oligoneuron*, but `genus=` also checks the accepted name |
| 3 | `include Solidago rigida` | Brings back stiff goldenrod (shown as *Oligoneuron rigidum*) and turns it on, leaving 213 |

### Part 2: Anchor plants and favorites
| Line | The user types | The app |
|---|---|---|
| 3 | `count compass plant 2` | Turns it on: exactly 2 |
| 4 | `count rose milkweed 3` | Turns it on: exactly 3 |
| 5 | `weight little bluestem 3x` | Turns it on |
| 6 | `weight prairie blazing star 2x` | Turns it on |
| 7 | `weight golden alexanders 2x` | Matches two plants, *Zizia aurea* and *Zizia aptera*, neither turned on, so nothing changes. The Log explains why |
| 7 | *(changes it to)* `weight Zizia aurea 2x` | Turns on one plant |

| Plant | Command | Quantity |
|---|---|---|
| Compass plant | `count 2` | 2 |
| Rose milkweed | `count 3` | 3 |
| Little bluestem | `weight 3x` | 11 |
| Prairie blazing star | `weight 2x` | 7 |
| Golden alexanders | `weight 2x` | 7 |
| Stiff goldenrod | default `1x` | 3 |

That is 33 plants, and every target was met in 30 of 30 runs. The weights work as intended: 11 to 7 to 7 to 3 is close to 3 : 2 : 2 : 1, after rounding down.

### Part 3: Changes and mistakes
| Step | The user types | The app |
|---|---|---|
| 5 | Adds `count little bluestem 5` at the end | The later line wins. The `weight little bluestem` line turns gray with strikethrough. New quantities: 2, 3, 5, 15, 15 and 7, for 47 plants |
| 6 | Changes compass plant to `count 12` | Places all 12, with all 3 rose milkweeds and 5 little bluestems. The bed is now very full, so each `weight` plant has a target of only 1 |
| 7 | Changes it to `count 20` | Shows an error, because 20 cannot fit: "Could not fit all count plants: Compass Plant, 11 of 20 placed. All of them would fit at spacing 0.75x. You can also lower a count, enlarge the bed, or remove a count plant." The numbers can vary from run to run. It shows the best partial layout until the user makes one of those changes |
| 8 | Changes it back to 2, then adds `exclude aster` | Removes the 13 asters, leaving 200. Rattlesnake master stays, because words match only from their start. Goldenrods once named *Aster* also stay, because older names match only in full |
| 9 | Removes that line and adds `exclude Asclepias` | Removes all eight milkweeds, leaving 205. Rose milkweed is excluded even though line 4 says `count rose milkweed 3`; that line gets a yellow warning |
