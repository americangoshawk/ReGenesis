# ReGenesis
A free desktop app for designing native plantings for wildlife.

Draw your yard, say where it is and how much sun and moisture each bed gets, and ReGenesis lists the native plants that suit it.
Choose some, and it works out how many of each fit and places them. Then watch the bed bloom, month by month.

![A project with two planting beds in the ReGenesis window](docs/edit.png)

![The Bloom Movie, showing which plants bloom in July](docs/movie.png)

## Is it ready?
Not yet for everyone. This is an early version, and so far it has been used only on a Mac.

- **There is no installer.** You need Python, and a few lines typed in a terminal: see below.
- **There is no plant database here yet.** Without one the app opens, but cannot list plants. A starter database for the whole
  United States, made from open sources, is being prepared.
- **There is no user manual.** Most buttons explain themselves when you point at them.

## What it does
- **Plants native to your county,** or also to the counties around it, filtered by sun, moisture, soil and height
- **Beds of any shape,** with lawns, paths, buildings and water around them
- **Plant counts and placement** from each plant's size, with the spacing you choose
- **Short commands** for finer control, such as `exclude genus=Solidago`, `weight little bluestem 2x` or `count columbine 5`
- **A bloom movie** of colors and flower shapes from spring to fall, to find the months when nothing blooms
- **Your own plants:** add missing ones and correct others, one at a time or from a spreadsheet
- **Plant lists** as PDF or CSV, to take to a nursery

The numbers are advice, not a promise. Real beds have their own ideas.

## Run it
You need [Python](https://www.python.org/downloads/) 3.11 or later. In a terminal, in this folder:

**Mac or Linux**
```
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m regenesis
```

**Windows** (not tried yet)
```
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python -m regenesis
```

## Help
- **Found a problem?** Open an issue here, or choose Help > Report a Bug in the app.
- **Know your local plants?** Corrections and ideas from native plant gardeners are very welcome, as issues.
- **Can you try it on Windows or Linux?** Please say what happened, good or bad.

A project file has the location you gave it and the folder of your plant database, which can include your name. Look at that before
posting one.

## For developers
```
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                                              # tests; those that need plant data are skipped
.venv/bin/pyinstaller --noconfirm packaging/regenesis.spec    # makes dist/ReGenesis.app on a Mac
```

- `SPEC.md` says what the app does, in detail. `mockups/index.html` shows how it was meant to look.
- `regenesis/core` has the calculations and never uses the screen. `regenesis/ui` has the windows.
- `databases/build` has the scripts that make a plant database from open sources: USDA PLANTS, Kew's World Checklist of Vascular
  Plants, and the U.S. Census Bureau.

ReGenesis was designed by Michael Degerstrom and programmed with the help of Claude, an AI assistant.

## License
Copyright (C) 2026 Michael Degerstrom

ReGenesis is free software: you can use it, share it and change it under the terms of the GNU General Public License,
version 3 (`LICENSE`). If you share a changed version, you must share its source code under the same license.
It comes with no warranty.

- The packaged app contains software by others, such as Qt and Python: see `THIRD-PARTY-LICENSES.txt`.
- Plant data has its own terms, set by its sources. The app shows them in About ReGenesis and in Database Details.
