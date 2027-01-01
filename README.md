# ReGenesis
A free desktop app for designing native plantings for wildlife.

Draw your yard, say where it is and how much sun and moisture each bed gets, and ReGenesis lists the native plants that suit it.
Choose some, and it works out how many of each fit and places them. Then watch the bed bloom, month by month.

![A project with two planting beds in the ReGenesis window](docs/edit.png)

![The Bloom Movie, showing which plants bloom in July](docs/movie.png)

## Is it ready?
Not yet for everyone. This is an early version, and so far it has been used only on a Mac.

- **There is a test version for newer Macs.** On Windows, Linux and Macs with an Intel chip,
  you need Python and a few lines typed in a terminal.
- **The plant data is a start.** It has 1,544 native plants of the United States, but many are missing, and some details are rough:
  see [Plant data](#plant-data).

## What it does
- **Plants native to your county,** or also to the counties around it, filtered by sun, moisture, soil and height
- **Beds of any shape,** with lawns, paths, buildings and water around them
- **Plant counts and placement** from each plant's size, with the spacing you choose
- **Short commands** for finer control, such as `exclude genus=Solidago`, `weight little bluestem 2x` or `count columbine 5`
- **A bloom movie** of colors and flower shapes from spring to fall, to find the months when nothing blooms
- **Your own plants:** add missing ones and correct others, one at a time or from a spreadsheet
- **Plant lists** as PDF or CSV, to take to a nursery

The numbers are advice, not a promise. Real beds have their own ideas.

## Download for Mac
For a Mac with an Apple chip (M1 or later) and macOS 14.4 or later. To check yours, choose Apple menu > About This Mac.

1. Open the [Releases](https://github.com/americangoshawk/ReGenesis/releases) page and, under Assets, click the file that ends in
   `mac-apple-silicon.zip`.
2. Double-click the ZIP, and drag ReGenesis to your Applications folder.
3. Open ReGenesis. Your Mac will say that it was not opened, because ReGenesis is not registered with Apple. Click **Done**.
4. Open **System Settings > Privacy & Security**, scroll down, and click **Open Anyway**. You only do this once for each version.

The plants are included, and ReGenesis works without the internet. If you'd rather not skip Apple's check, run it with Python instead.

## Run it with Python
This should work on any Mac with macOS 14 or later, and on Windows and Linux. On Windows it passes its tests, but nobody has
used it there yet. On Linux it has not been tried at all.

1. **Install [Python](https://www.python.org/downloads/)** 3.11 or later.
2. **Download ReGenesis:** click the green **Code** button at the top of this page, then **Download ZIP**. Unzip it, and put the
   folder `ReGenesis-main` where you want to keep it.
3. **Open a terminal in that folder.**
   - **Mac:** open the Terminal app, type `cd` and a space, drag the folder into the window, and press Return.
   - **Windows:** right-click the folder and choose **Open in Terminal**.
4. **Copy these lines into the terminal,** and press Return. The second one downloads what ReGenesis needs, so it takes a while.

**Mac or Linux**
```
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/python -m regenesis
```

**Windows**
```
py -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python -m regenesis
```

ReGenesis opens. The next time, you need only step 3 and the last line of step 4.

## Learn it
The [manual](MANUAL.md) starts with a first garden that takes about 15 minutes. In the app, choose Help > ReGenesis Help for the same
manual as a PDF.

**Prefer to ask an AI?** Give it `MANUAL.md` and ask your question, or ask it to write plant commands for you. Check plant advice with
a local source, because an AI can be wrong.

## Plant data
The starter database in `databases` covers all 50 states by county, and is made only from sources that may be shared:

| Source | Gives | Terms |
|---|---|---|
| [USDA PLANTS Database](https://plants.usda.gov) | Sun, moisture, height, flower color, common names, counties | Free for any use |
| [PhenoVision](https://doi.org/10.5281/zenodo.15306421), by Phenobase | Months of bloom, counted from flowers found in the photos of iNaturalist | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [World Checklist of Vascular Plants](https://doi.org/10.34885/rvc3-4d77), Royal Botanic Gardens, Kew | Accepted names, families, native states | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| [U.S. Census Bureau](https://www.census.gov/geographies/mapping-files.html) | Counties and their outlines | Public domain |

ReGenesis selected, combined and counted these data. `databases/sources.json` has the full citations. Good to know:

- **Months of bloom are for the whole country,** so they can be longer than in your garden. Where too few flowers were seen, they are
  empty.
- **Flower colors and heights can be rough.** The best-known plants were checked, and 126 colors and 132 heights corrected, mostly from
  Wikipedia. Others may still be off.
- **You can correct any plant,** or add your own, in the app.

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
.venv/bin/pyinstaller --noconfirm packaging/regenesis.spec    # makes dist/ReGenesis.app on a Mac, without plant data
```

- `SPEC.md` says what the app does, in detail. `mockups/index.html` shows how it was meant to look.
- `regenesis/core` has the calculations and never uses the screen. `regenesis/ui` has the windows.
- `databases/build` has the scripts that make the starter database.

ReGenesis was designed by Michael Degerstrom and programmed with the help of Claude, an AI assistant.

## License
ReGenesis is copyright (C) 2026 Michael Degerstrom. You don't need to ask permission to use it: it is free software, and the
license below says what you may do.

You can use it, share it and change it under the terms of the GNU General Public License, version 3 (`LICENSE`). If you share a
changed version, you must share its source code under the same license.
It comes with no warranty.

- The packaged app contains software by others, such as Qt and Python: see `THIRD-PARTY-LICENSES.txt`.
- Plant data has its own terms, set by its sources: see [Plant data](#plant-data). The app shows them too, in About ReGenesis and in
  Database Details.
