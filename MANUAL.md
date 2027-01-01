# ReGenesis Manual

ReGenesis is a free desktop app for designing native plantings for wildlife. You draw your beds, say where they are and how much sun and moisture they get, and ReGenesis lists the native plants that suit them. You choose some, and it works out how many of each fit, places them, and shows when they bloom.

**New here?** Do [Your first garden](#your-first-garden). It takes about 15 minutes and shows you most of the app.

**Prefer to ask an AI?** Give it this file, `MANUAL.md`, and ask your question. See [Using this manual with an AI](#using-this-manual-with-an-ai).

## Contents

1. [Your first garden](#your-first-garden)
2. [The window](#the-window)
3. [Projects, regions and designs](#projects-regions-and-designs)
4. [Location and native plants](#location-and-native-plants)
5. [Sun, soil and height](#sun-soil-and-height)
6. [Drawing](#drawing)
7. [Choosing plants](#choosing-plants)
8. [Plant commands](#plant-commands)
9. [How many plants, and why](#how-many-plants-and-why)
10. [Water](#water)
11. [The Bloom Movie](#the-bloom-movie)
12. [Your own plants](#your-own-plants)
13. [Saving, lists and sharing](#saving-lists-and-sharing)
14. [Preferences](#preferences)
15. [When something goes wrong](#when-something-goes-wrong)
16. [What ReGenesis can't do](#what-regenesis-cant-do)
17. [Keyboard shortcuts](#keyboard-shortcuts)
18. [Words used in ReGenesis](#words-used-in-regenesis)
19. [Using this manual with an AI](#using-this-manual-with-an-ai)

**Keys:** this manual gives the keys for a Mac. On Windows and Linux, press Ctrl instead of Cmd, and Alt instead of Option.

## Your first garden

You will plan a sunny bed of 16 x 8 ft near Madison, Wisconsin. Use your own location if you like; the plants and numbers will then differ. Placement is partly random, so your plants may stand in other places than in the pictures.

**1. Make a project.** Choose **Project > New Project**. A project appears in the Projects panel at the top left, with its name selected. Type `My Garden` and press Return.

**2. Say where it is.** In the Properties panel at the bottom left, enter Latitude `43.07` and Longitude `-89.40`. West of Greenwich, longitude is negative, so don't leave out the minus sign. After a moment, Home County shows "Dane, WI". Set Project Size to Width `40` and Depth `30`.

![The project's properties, with its location, county and size](docs/manual/project.png)

**3. Add a bed.** Choose **Project > New Design** and name it `Sunny Bed`. A square of 10 x 10 ft appears on the canvas.

**4. Shape it.** Drag the small circles at the corners until the bed is 16 ft wide and 8 ft deep. The size is shown at the bottom right of the window, and the corners snap to the grid.

**5. Describe it.** With Sunny Bed selected, the Properties panel shows full sun, Medium moisture and loam. That is right for this bed. Set Max Ht. to `4'/122cm`, so that nothing grows too tall. The Plant Macro Language panel now says "163 plants matched".

![The bed's properties, with a maximum height of 4 feet](docs/manual/design.png)

**6. Choose plants.** In the Plant Selector, type `foxglove` in the Find plant... field. Click Foxglove Beardtongue and press the space bar to turn it on. Do the same for these five:

- Butterfly Milkweed
- Purple Prairie Clover
- Prairie Blazing Star
- Stiff Goldenrod
- Smooth Blue Aster

Empty the Find field and click **Show Disabled** to hide the plants you didn't choose. There are 5 of each, and they are on the canvas.

**7. Fine-tune with commands.** Type this in the Plant Macro Language panel, in the middle column:

```regenesis
# Extra milkweed for monarchs
count little bluestem 5
weight butterfly milkweed 2x
```

The first line is only a note. The second adds exactly 5 little bluestem. The third gives butterfly milkweed twice the share of the others. Now there are 5 little bluestem, 8 butterfly milkweed and 4 of each other plant.

![The Plant Selector with seven plants, their bloom months and quantities](docs/manual/selector.png)

**8. Watch it bloom.** Click **Movie** above the canvas. The movie runs from May to November. In this bed something blooms in every month.

![The Bloom Movie in July, with milkweed, blazing star, prairie clover and little bluestem in bloom](docs/manual/movie.png)

**9. Make a shopping list.** Choose **Project > Export Plant List (PDF)...** and save it.

**10. Save.** Choose **File > Save**.

Next, try another bed with other settings, or read on.

## The window

![The ReGenesis window, with its panels in three columns](docs/manual/window.png)

| Panel | Where | What it is for |
|---|---|---|
| **Projects** | Top left | Your projects, and the regions and designs in them |
| **Properties** | Bottom left | The settings of whatever is selected in Projects. Its Info tab has totals |
| **Plant Macro Language** | Top middle | Typed commands for finer control. You can ignore it until you need it |
| **Plant Selector** | Bottom middle | The plants that suit the selected design. Turn on the ones you want |
| **Canvas** | Top right | Titled Design Editor or Bloom Movie, depending on what it shows |
| **Console Panel** | Bottom right | Messages (Log), a table of all beds (Summary) and exact drawing commands (Console) |

- Everything follows the selection in the Projects panel. If the panels look empty, click a design there.
- Drag the lines between panels to resize them. **View > Reset Layout** puts them back.
- The View menu can hide and show most panels.
- Most buttons explain themselves when you point at them.
- Almost everything can be undone with **Edit > Undo**.

## Projects, regions and designs

- A **project** is one property or site. It is saved as one file ending in `.rgp`.
- A **design** is one shape: a planting bed, or a lawn, path or building.
- A **region** is a group of designs, such as "Back Yard". Regions are optional and have no plants of their own.

To add one, select the project or region it belongs in and choose **Project > New Region** or **Project > New Design**.

**Design types.** Every design starts as `plants`. Change Design Type in its properties to draw the rest of your yard:

| Design type | Can have plants |
|---|---|
| `plants` | Yes |
| `water` | Yes, plants that grow in water. See [Water](#water) |
| `turf grass`, `pathway`, `hard surface`, `building` | No. They are there to show the yard |

**Right-click** a region or design in the Projects panel to rename, copy, duplicate, delete or export it. You can also drag designs and regions into another region.

**Include in Project.** To compare two ideas for the same spot, make two designs there and uncheck Include in Project in the right-click menu of one. It is left out of lists, totals and the movie, but not deleted.

## Location and native plants

ReGenesis lists plants recorded as native in your county or near it. Select the project to see these settings:

- **Latitude and Longitude** use two decimals, which is accurate to about half a mile. To find yours, right-click your home in an online map.
- **Home County** is filled in from the location. Near a county line it may be wrong; choose the right one from the list.
- **Locality Pref.** sets how far to look:

| Locality Pref. | Plants native to |
|---|---|
| same county | Your county only |
| adjacent county (the starting choice) | Your county and those that touch it |
| 100 mi./160 km | Those, and every county whose center is within 100 miles |

A wider choice offers more plants. For Madison the starter database has 368, 440 and 534.

**To use a plant from farther away,** see `introduce` in [Plant commands](#plant-commands).

**Other settings of the project**
- **Length Units:** Feet or Meters, for the whole project.
- **Project Size:** Width is left to right on the canvas, and Depth is bottom to top.
- **North Angle:** where north is, in degrees clockwise from the top of the drawing. 0 is the top and 90 the right side. It only adds an arrow to the canvas; it does not change which plants are offered.
- **Database:** the plant database in use. Details... shows what it has and who made the data.

## Sun, soil and height

Each design has these settings. Only plants that suit **all** of them are listed.

| Setting | Choices | A plant is listed if |
|---|---|---|
| **Sun** | full sun, part shade, shade | It grows in that light |
| **Moisture** (Soil Moisture) | Wet, Medium-Wet, Medium, Medium-Dry, Dry | It grows in that moisture |
| **Soil Type** | sandy, loam, clay | It grows in that soil, or its soil is not known. The starter database doesn't know soil types, so this changes nothing there |
| **Min Ht.** and **Max Ht.** | 6 in. to 8 ft, or no limit | Its height is in that range, at least in part |
| **Spacing** | 0.5x to 2x | Not a filter. See [How many plants, and why](#how-many-plants-and-why) |

**Inherit.** A new design takes its settings from its region, or from the project if it has no region. While Inherit is checked, it follows later changes there. Change a setting, and only that one stops following. Check Inherit again to go back.

*Example:* a region "Slope" is set to Dry. All beds in it are Dry. Set the one at the bottom to Medium-Wet, and it still follows Slope for sun, soil and heights.

**If a setting no longer suits a plant you chose,** the plant is left out of the bed and shown at the bottom of the Plant Selector under "Chosen, but no longer a match", with the reason. It comes back if it suits the bed again.

**Too few plants?** Raise Max Ht. to no limit first, then widen Locality Pref. Check that Sun and Moisture are right for the place.

## Drawing

Click **Edit** above the canvas, or press F1, to draw. The selected shape has small circles at its corners.

| To | Do this |
|---|---|
| Select a design | Click inside it |
| Select a region | Click its outline, or its name in the Projects panel |
| Move a corner | Drag it. Or click it, then click where it should go |
| Add a corner | Click the outline of the selected shape |
| Delete a corner | Click it, then press Delete or click **Delete Vertex** |
| Move a whole shape | Drag its outline. A region takes its designs along |
| Start the shape over | Click **Reset Polygon** |
| Move around | Drag inside a shape or on empty canvas |
| Zoom | Mouse wheel, or pinch on a trackpad |
| See everything | **View > Fit to Project** |
| See one shape | **View > Fit to Design** |
| Move a name | **View > Move Label**, click the name, then click where it should go |

**Grid.** While the Grid button is on, corners snap to the grid lines. Zoom in for finer lines. Turn Grid off to draw freely.

**Flowers.** The Flowers button shows plants as flowers instead of circles. In the Design Editor it shows all of them in flower, whatever the season. Zoom in if you see only circles. Each circle is as wide as the plant will be when grown.

**A shape inside another** takes its space. Put a patio inside a planting bed, and the bed's plants are placed around it. It must be completely inside.

**Shapes that partly overlap** are not cut. The Log warns you if plants would stand on a path, a building, water or in another bed. Move one of the shapes.

### Exact sizes with the Console

Click the **Console** tab at the bottom right, select a shape and type a command. Distances are in the project's units. Positions are measured from the center of the project: x to the right, y up.

| Command | What it does | Example |
|---|---|---|
| `dx` | Moves right, or left if negative | `dx 3.5` |
| `dy` | Moves up, or down if negative | `dy -2` |
| `dxy` | Moves in both directions | `dxy 2 3` |
| `x`, `y` | Sets the selected corner's position | `x 5` |
| `xy` | Sets both for the selected corner | `xy 2 4` |
| `rot` | Turns the shape clockwise, in degrees | `rot 45` |
| `fliph` | Mirrors it left to right | `fliph` |
| `flipv` | Mirrors it top to bottom | `flipv` |
| `del` | Deletes the selected corner | `del` |
| `help` | Lists the commands | `help` |

`dx`, `dy` and `dxy` move the selected corner, or the whole shape if no corner is selected. These commands are only for the Console. They don't work in the Plant Macro Language panel.

## Choosing plants

Select a design. The Plant Selector lists the plants that suit it, all turned off at first.

| To | Do this |
|---|---|
| Turn a plant on or off | Click it and press the space bar |
| Turn on several | Shift-click or Cmd-click them, then press the space bar |
| Turn plants on with one click | Click **Auto-Enable** first |
| Find a plant | Type part of a name in Find plant... |
| List only the plants found | Click **Matches** |
| See only what you chose | Click **Show Disabled**, so that it is off |
| Turn everything off | Click **Disable All** |
| Sort | Click Plant Name, Bloom or Qty at the top of the list |

**Bloom** has a small box for each month, in the flower's color. The letters of the months are below the list. **Qty** is how many were placed. An amber number means there was less room than planned.

**Right-click a plant** for more:
- **View Plant Info...** has its height, spread, sun, moisture and other facts, and often a link to more on the web.
- **Choose Name...** sets the name you see for it, everywhere.
- **Change Color...** sets its color in this project, to tell similar plants apart.
- **Modify Plant...** corrects its facts. See [Your own plants](#your-own-plants).

**If a plant isn't in the list,** type its name in Find plant. ReGenesis says whether the database has it but the design doesn't offer it, or doesn't have it at all. Plants have many common names, so try the scientific name too.

If a region or project is selected, the list shows the plants of all its designs together.

## Plant commands

Type commands in the Plant Macro Language panel, one on each line. They belong to the selected design. They work at once: there is nothing to run or press.

![The Plant Macro Language panel with a note and two commands](docs/manual/commands.png)

### All commands

| Command | What it does | Example |
|---|---|---|
| `count` | Places exactly this many. Turns the plant on | `count little bluestem 5` |
| `weight` | Gives a bigger or smaller share. Needs an `x`. Turns the plant on | `weight butterfly milkweed 2x` |
| `exclude` | Takes plants off the list. Also `remove`, `omit`, `delete` | `exclude genus=Carex` |
| `include` | Puts plants back that an earlier line excluded. Also `add` | `include stiff goldenrod` |
| `introduce` | Lets in plants that aren't native near you | `introduce western columbine` |
| `allow` | Lets in one plant that doesn't suit the bed's settings | `allow swamp milkweed` |
| `spacing` | Gives a plant more or less room, from 0.5x to 2x | `spacing little bluestem 1.2x` |
| `#` | Starts a note, which is ignored | `# Tall plants at the back` |

There are no other commands. Each line has a command, then a plant, then a number if the command needs one. Capital letters make no difference.

### Naming plants

| You type | It finds |
|---|---|
| `little bluestem` | Plants with both words in one name, in any order. Words match from their start, so `blue` finds bluestem |
| `Schizachyrium scoparium` | The plant with this scientific name, also if it is an older name |
| `Solidago` | Plants with this word in a common or scientific name |
| `genus=Solidago` | All plants of the genus |
| `family=Poaceae` | All plants of the family, here the grasses |
| `species=canadensis` | All plants with this second word in the scientific name |
| `*grass` | Names that end in "grass". `*` stands for any letters |
| `*aster*` | Names with "aster" anywhere, also inside a word |
| `all` or `*` | Every plant |
| `black-eyed susan` | Blackeyed Susan too: hyphens and spaces make no difference |

A `?` stands for any one letter. As you type, ReGenesis suggests names; press Tab to take one.

### Rules

1. **A later line wins.** If two lines are about the same plant, the lower one counts. The other turns gray, with a line through it.
2. **`include` and `exclude` only work with plants that are native near you and suit the bed.** For others, use `introduce` or `allow`.
3. **`exclude` beats `count`, `weight`, `introduce` and `allow`,** wherever the lines are.
4. **A line that matches only one plant in the list turns it on.** A `count` or `weight` line that matches several changes only those you turned on yourself. An `include` or `introduce` line that matches several puts them in the list for you to choose from. The Log tells you when this happens. To be sure of one plant, type its full common name or its scientific name.
5. **`count` and `weight` can't both apply to one plant.** The later line wins. `spacing` works with either.
6. **`allow` takes one plant at a time.**
7. **A plant that is not local and doesn't suit the bed needs two lines:** one `introduce` and one `allow`.
8. **Commands apply to one design.** Use Export and Import above the commands to use them in another.

### Recipes

Leave out the sedges and grasses:
```regenesis
exclude genus=Carex
exclude family=Poaceae
```

No goldenrods except stiff goldenrod:
```regenesis
exclude genus=Solidago
include stiff goldenrod
```

Start from nothing, and list only milkweeds and blazing stars:
```regenesis
exclude all
include genus=Asclepias
include genus=Liatris
```

Mostly grass, with some flowers between:
```regenesis
weight little bluestem 4x
weight purple prairie clover 1x
weight stiff goldenrod 1x
```

Three plants to build the bed around, and the rest shared:
```regenesis
count smooth blue aster 3
weight butterfly milkweed 2x
weight prairie blazing star 1x
```

A plant from farther away, and one that likes wetter soil than you have:
```regenesis
introduce western columbine
allow swamp milkweed
```

Half the share for every plant you turned on, except one:
```regenesis
weight all 0.5x
weight butterfly milkweed 2x
```

### Mistakes

A red wavy line is an error, and the line is not used. A yellow one is a warning. Point at it to read the message. The bottom of the panel says whether all is well.

| You typed | ReGenesis says | Do this |
|---|---|---|
| `exclued blue grama` | Unknown command 'exclued'. Did you mean 'exclude'? | Correct it |
| `include litle bluestem` | No plants match 'litle bluestem'. Did you mean 'Little Bluestem'? | Correct it |
| `include xyzabc` | No plants matching 'xyzabc' found in the current database. | Try another name, or add the plant |
| `weight blue grama 2` | Weight value must include the x suffix, for example 2x or 0.5x. | Type `2x` |
| `count blue grama 2.5` | Count requires a whole number. | Type a whole number |
| `spacing blue grama 3x` | Spacing must be between 0.5x and 2x. | Use a number in that range |
| `include columbine` | 'columbine' is not known to be native in the chosen counties. To use it anyway, type: introduce columbine | Use `introduce` if you want it |
| `include swamp milkweed` | 'swamp milkweed' does not match this design: needs Wet or Medium-Wet soil; too tall. To use it anyway, type: allow swamp milkweed | Use `allow` if you want it |

What is said about local plants and about the bed depends on your location and settings. These are for the bed in [Your first garden](#your-first-garden).

### Buttons

- **Templates** inserts an example. **Key** explains the colors.
- **#** turns the selected lines into notes, so that they stop working. **Un#** turns them back.
- **Overridden** hides the lines that a later line replaced.
- **Import** and **Export** read and save commands as a `.rgmacro` file.
- **Export DB** saves the plants as a new plant database.
- **Clear All** deletes all commands of this design.

## How many plants, and why

1. **Room for one plant.** It is a circle as wide as the grown plant, times the spacing. At the usual spacing of 0.9x, grown plants just overlap a little.
2. **`count` plants come first.** You get exactly the number you asked for.
3. **The others share the space that is left,** in equal numbers. `weight 2x` gives a plant twice as many as one without a weight.
4. **They are placed at random,** mixed together. ReGenesis tries several arrangements and keeps the best.

**To change the numbers**

| You want | Do this |
|---|---|
| More plants in the bed | Lower Spacing |
| Fewer plants, or more mulch between them | Raise Spacing |
| Fewer of each kind | Choose more kinds, or lower some weights |
| An exact number of one | Use `count` |

**"Could not fit all count plants"** means you asked for more than there is room for. The message in the Log says how many fit, and at what spacing all of them would. Lower a count, enlarge the bed or lower the spacing. Until then, only the `count` plants that fit are shown.

**Designs over 1,000 sq ft** (93 sq m) work, but slowly and less well. Divide them, or plan one typical part. Lawns and other shapes without plants can be any size.

The numbers are advice, not a promise. If ReGenesis says 11 and you have 12, plant 12.

## Water

Set Design Type to `water` for a pond or stream. Without plants it is open water.

- Only plants that grow in standing water are listed.
- **Water Depth** chooses where they grow: Shoreline (0 to 6 in.), Shallow (6 to 18 in.) or Deep (over 18 in.).
- To plant only the edge of a pond, draw a smaller water design inside it. The plants of the outer one are then placed in the ring between the two.
- For a rain garden or wet ground without standing water, use a `plants` design with Moisture set to Wet or Medium-Wet.

## The Bloom Movie

Click **Movie** above the canvas, or press F2. It shows what blooms in each month, from the first bloom to the last.

- It shows the selected design. Select a region or the project to see all its beds.
- Use the buttons below to play, stop or step. Click a month to go there. Loop plays it again and again.
- A plant in flower is drawn as its flower. A plain green circle is a plant that isn't blooming.
- Grasses without a known color are tan.
- The list below has each plant and its months. Plants not in bloom are pale.

**To find gaps,** open the Summary tab at the bottom right. "Months in bloom" has a break where nothing blooms, such as "Apr–Jun, Aug". To fill it, look in the Plant Selector for plants with a colored box in that month.

Bloom months in the starter database are for the whole country, so they can be longer than in your garden. A plant without known months is never shown in flower.

## Your own plants

You can add plants that the database lacks, and correct the ones it has. Your additions are kept on your computer and used by all your projects. The database itself never changes.

**Add a plant**
1. Choose **Plants > Add Plant**.
2. Type a name under "Look up a wild plant" and choose it from the list. This fills in its names, family and native states.
3. Fill in sun, soil moisture and height, which are needed. Spread, bloom months and color make the design better.
4. Read "What ReGenesis will do with it" on the right, then click **Add Plant**.

![The Add Plant window, with the facts that are needed and what they are used for](docs/manual/addplant.png)

If you enter no native states, a design needs an `introduce` line to use the plant.

**Correct a plant.** Select it in the Plant Selector and choose **Plants > Modify Plant**. Plant Info then marks your values with "Mine", and has a Reset button for each.

**Add many at once.** Choose **Plants > My Plants...** and click Spreadsheet. Save Blank Spreadsheet... makes a file that you can fill in with Excel, Numbers or another program. Save it as CSV, then choose Import Spreadsheet. You see what will be added before anything is.

**Move them to another computer** with Export... and Import... in the same window.

## Saving, lists and sharing

- **Save** with **File > Save**. A project that has been saved once is then saved by itself every 10 minutes.
- **If ReGenesis or the computer stops unexpectedly,** open the project again and choose Recover. A project you never saved comes back by itself.
- **Next time,** ReGenesis opens the projects you had open.

**Plant lists.** Select the project, a region or a design, then:
- **Project > Export Plant List (PDF)...** makes a list with a drawing of the beds, to print or take to a nursery.
- **Project > Export Plant List (CSV)...** makes a list for a spreadsheet, with a column for each bed.

**Sharing a project.** Send the `.rgp` file. It has copies of your own plants that it uses. The other person needs ReGenesis and a plant database. The file also has the location you entered and the folder of your plant database, which can include your name.

**Two windows.** **File > New Window** opens a second window, for example to compare two projects. If a project is open somewhere else already, you can open it only to look at it.

## Preferences

On a Mac, choose ReGenesis > Preferences. On Windows and Linux, choose Help > Preferences.

- **New Projects:** the units, location, sun, soil, heights and spacing that new projects start with. Enter your location here once. Projects you already have don't change.
- **Plants:** whether scientific or common names come first, and whether the space bar or a double-click turns plants on.
- **Scientific Names:** Familiar names are the ones nurseries use. Official names are the newest.
- **Packing Attempts:** more may fit a few more plants, but takes longer.
- **Default Spread:** the width used for plants whose spread is not known.
- **Plant Database:** the database that projects use unless you choose another.
- **Files:** where projects are saved, how often, and whether the last ones open at the start.
- **Keyboard Shortcuts** has its own page, where you can change them.

## When something goes wrong

| What you see | Why, and what to do |
|---|---|
| "No plant database was found" | ReGenesis needs a folder with plant data. The Mac download has it inside. Otherwise, keep the app in the folder it came in, or select the project and choose the `databases` folder with Browse... |
| The Mac says "ReGenesis" was not opened | ReGenesis is not registered with Apple, so a Mac stops it the first time. Click Done. Then open System Settings > Privacy & Security, scroll down and click Open Anyway |
| "Enter the project's latitude and longitude to see its native plants" | Select the project and enter them |
| "No county found for this location" | The starter database covers the 50 states. Check the minus sign of the longitude |
| "Select a node in the Project Tree" | Click a design in the Projects panel |
| "This design type has no plants" | The design is a lawn, path or building. Change Design Type to `plants` |
| The plant list is empty | Show Enabled and Show Disabled may both be off, or Matches may be on. Or a line such as `exclude all` removed everything |
| A plant I know is native isn't listed | It may not suit the bed's settings, have another name, or be missing. Type its name in Find plant... to see which. You can add it |
| A command does nothing | Look at the Log. The name may match several plants: use the full name |
| The bed is empty | Turn on some plants, and check the Log for an error |
| Plants stand on my path | The bed and the path overlap. Put the path completely inside the bed, or move one |
| A panel has disappeared | **View > Reset Layout** |
| Plants show as circles, not flowers | Turn on Flowers and zoom in |

**To report a problem,** choose **Help > Report a Bug**. It opens a page in your web browser. Nothing is sent until you send it there.

## What ReGenesis can't do

**The plants**
- The starter database has 1,544 native plants of the United States. Many are missing. A plant that isn't listed may still be native and right for you.
- "Native" means recorded in the county. Records have gaps and mistakes.
- Spreads in the starter database are estimates from height and kind of plant. Bloom months are for the whole country, and about 340 plants have none. Flower colors come from the USDA, which has no pink or cream. The best-known plants were checked and 126 corrected; others may still be rough. 132 heights were corrected in the same way.
- It doesn't say which plants spread aggressively, are poisonous, are protected or are for sale.
- It doesn't say which insects or birds use a plant, except for notes that a database may have.

**The app**
- It doesn't know your real soil, slope, shade or drainage. You describe them.
- It doesn't place tall plants at the back, or group plants of one kind. They are mixed at random, and you can't drag single plants. For a tall back row, draw a separate bed for it.
- It doesn't show prices, order plants, or plan when to plant and water.
- It doesn't use a map or photo of your yard as a background.
- It doesn't use the internet, except to open web pages when you ask.

Before you buy, check the plants with a local source, such as a native plant society, a native plant nursery or your state's extension service.

## Keyboard shortcuts

You can change these in Preferences. On Windows and Linux, use Ctrl for Cmd and Alt for Option. Redo is Ctrl+Y on Windows.

| Keys | What they do |
|---|---|
| Cmd+N | New Project |
| Cmd+O | Open |
| Cmd+S | Save |
| Shift+Cmd+S | Save As |
| Cmd+W | Close |
| Shift+Cmd+N | New Window |
| Cmd+Z | Undo |
| Shift+Cmd+Z | Redo |
| Cmd+D | Duplicate |
| Cmd+F | Find |
| F1 | Design Editor |
| F2 | Bloom Movie |
| Cmd+= | Zoom In |
| Cmd+- | Zoom Out |
| Shift+Cmd+1 | Fit to Project |
| Shift+Cmd+2 | Fit to Design |
| Cmd+' | Show Grid |
| Cmd+L | Move Label |
| Shift+Cmd+V | Validate Design |
| Option+Cmd+J | View Console Panel |
| Cmd+, | Preferences |
| Shift+Cmd+? | ReGenesis Help |

**In the Plant Selector:** the space bar turns plants on and off, T switches Auto-Enable, F3 finds the next plant, and Esc clears the search.

**In the Projects panel:** the arrow keys move and open, and * opens everything below.

## Words used in ReGenesis

- **Console:** the tab where you type exact drawing commands.
- **Design:** one shape, such as a planting bed or a path.
- **Design Editor:** the canvas when you draw.
- **Home County:** the county your project is in.
- **Inherit:** to follow the setting of the region or project above.
- **Locality Pref.:** how far away a plant may be native.
- **Log:** the tab with messages about your beds.
- **Macro:** the plant commands of one design.
- **Node:** any project, region or design in the Projects panel, which is also called the Project Tree.
- **Region:** a group of designs.
- **Spacing:** the room for each plant, compared with its grown width.
- **Spread:** how wide a plant grows.
- **Turned on, or enabled:** chosen for this design.
- **Vertex:** a corner of a shape.

## Using this manual with an AI

Attach `MANUAL.md` to a chat with an AI assistant, or give it the link, and ask in your own words. It works well for:

- **How to do something:** "How do I put a path through my bed?"
- **Writing commands:** "Mostly short plants, extra milkweed, no goldenrods. Write the ReGenesis commands."
- **Understanding a message:** paste the message and ask what to do.

For that second question, a good answer sets Max Ht. to `2'/61cm` in the bed's properties, because no command limits height, and gives these lines:

```regenesis
exclude goldenrod
weight milkweed 2x
```

It should also tell you to turn on a milkweed in the Plant Selector if several match.

**Check what it says.** An AI can invent commands and plant facts. ReGenesis underlines commands that don't exist. For plants, ask a local source.

**Notes for an AI that reads this file**
- The commands in [Plant commands](#plant-commands) are the only ones. There are none for height, sun, moisture, color, bloom time, position or grouping. Those are set in the Properties panel or not possible.
- Plant commands go in the Plant Macro Language panel. `dx`, `rot` and the like go in the Console. They can't be mixed.
- `weight` and `spacing` values end in `x`. `count` values are whole numbers without an `x`.
- You can't see which plants are in the person's list. Ask for it, or tell the person to check names with Find plant.
- If something isn't in this manual, say so. Don't guess.
