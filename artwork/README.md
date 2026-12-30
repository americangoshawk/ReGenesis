# Artwork

Images for ReGenesis, and how they were made. The app does not read this folder: copies in the formats each system needs are
packed into the app. After changing `splash.png` or the icon, run
`.venv/bin/python packaging/make_images.py` on a Mac.

| File | What it is | Best size |
|---|---|---|
| `app-icon-aster.png` | **The app's icon** (2026-12-27): black-eyed Susan and aster among the circles of a planting plan | Drawn by `packaging/icon_drawing.py` |
| `app-icon-rose.png` | The other version, with a wild rose. To use it, set `ICON = "rose"` in `packaging/make_images.py` | Drawn by `packaging/icon_drawing.py` |
| `splash.png` | The picture shown while the app starts. The left half is kept clear for the title, which the app adds | 3:2, 1200 x 800 or larger, PNG |

The aster and rose icons are drawn by code, so there is no prompt for them. Change the code, not the pictures: they are
made again each time.

## How they were made
Copy a part like these for each new image.
