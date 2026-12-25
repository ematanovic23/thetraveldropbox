# clean_v2.py plan

How `clean_v2.py` will pull everything out of the `description` column.
The data is frozen, so every rule here only has to work for the rows that exist today.
Odd one-off rows get fixed in the source (My Maps / KML), not with special rules in code.

## Status

| Step | What | Status |
|---|---|---|
| 1 | Load CSVs, mark visited, add duplicate IDs | Done |
| 2 | Blank form per row, write fields to columns | Done (form is empty until steps 3–9 fill it) |
| 3 | Remove images, extract websites | Done |
| 4 | Cut the description into sections | Done |
| 5 | Blog | Done |
| 6 | Sort sections by label | Next |
| 7 | Attraction with activities glued on (no `<br>`) | To do |
| 8 | Unlabelled sections: activities or description | To do |
| 9 | Tidy values | To do |
| 10 | Save | Done (saves `all_pins_v2.csv` and `all_lines_v2.csv` to `data/cleaned/`) |

## Before starting: source fixes still needed

The last run of `clean.py` shows these are still wrong in the source:

- **Green Lakes State Park**: `ATTRACTION: Green Lake` is still at the end of the description. Move it into the first `ATTRACTION:` line.
- **North Cascades National Park (campsite pin)**: `attraction: diablo lake cabins campsites, cabins, and lodging`. Add `<br>` after "diablo lake cabins".

---

## Step 3: Remove images, extract websites

These can appear anywhere in a description, so they come out first, before anything is split up.

### Images (deleted, not kept)
- **Pattern:** `<img src="https://mymaps.usercontent.google.com/hostedimage/..." height="200" width="auto" />`
- **Rule:** delete every `<img ...>` tag. There is no `images` column.
- **Rows:** 3 pins, 5 tags (Ponquogue Beach, Niawanda Park, Epply Island).
- Images are removed before websites so their `src` URLs are never mistaken for websites.

### Websites
- **Rule:** find every `https://` URL (not only the first). The URL ends at a space, `<`, `>` or a quote, and trailing `.` `,` `;` are dropped.
  - If the text right before the URL on the same line ends with `:`, that text is the **label**. Save `label: url`.
  - Otherwise save just the URL. A URL with no label means "the pin's own website".
  - Remove both the label and the URL from the scratch copy.
- **Expected results:**

| Pin | websites |
|---|---|
| Ohiopyle State Park | `white water rafting: https://www.rafting.com/pennsylvania/youghiogheny-river/` |
| Crystal River | two entries: the farms link and the parks link, each with its label |
| Woof Wellness, Puppy Sphere, Dow Jones Bar, NY Goat Yoga, Kona Town Surf Adventure, SENSAS London, Jungfrau, Slovak Paradise, Grindelwald Terminal | just the URL |

- **Check:** no description should still contain `https://`, and no description should end with a dangling label like `white water rafting:`.

---

## Step 4: Cut into sections

- **Rule:**
  1. If `WINTER:`, `SUMMER:`, `ATTRACTION:`, `ATTRACTIONS:`, `EVENT:` or `EVENTS:` has only a space in front of it (no `<br>`), put a `<br>` in front of it.
  2. Split on `<br>`. Trim each piece and throw away empty pieces.
- **Example:** Jasper National Park
  `ATTRACTIONS: Maligne canyon biking, ... tennis WINTER: cross country skiing, ...`
  becomes two sections:
  1. `ATTRACTIONS: Maligne canyon biking, ... tennis`
  2. `WINTER: cross country skiing, ...`
---

## Step 5: Blog

Done before labels and activities, because blog paragraphs contain commas and words like "hiking" that would otherwise be mistaken for activities.

### Find where the blog starts
Go through the sections in order. The blog starts at the first section that begins with:

| Form | Example |
|---|---|
| Full date + ` - ` | `July 18, 2026 -`, `FEBRUARY 20, 2023 -`, `Sep 6, 2026 -` |
| Date range + ` - ` | `September 12 to 13, 2026 -`, `July 21 to 25, 2026 -` |
| Season or month + year + ` - ` | `Summer 2026 -`, `May 2026 -` |
| Short date | `11/22/25` |
| Rating | `5/5`, `3/5` (the rating itself is deleted) |

That section **and everything after it** is blog.

Visited pins (name started with `.`) with no date: the blog starts at the first section with first-person words (I, I'm, I've, my, me, we, our) and runs to the end.

### Storage (decided)
- One `blog` column. Paragraphs are joined with `<br>`. The date stays at the start of the blog text.
- A rating at the start (`5/5`) is deleted. The text after it stays in `blog`.

| Pin | blog |
|---|---|
| Hudson Highlands State Park | `June 24, 2026 - The bull hill full loop...` |
| Iroquois National Wildlife Refuge | `July 21 to 25, 2026 - ...<br>I would, of course, ...` |
| The Ice at Canalside | `11/22/25<br>This ice skating rink...` |
| The Spruce Juice | `if your craving an acai bowl<br>The cafe itself...` |
| Buddakan | `I went here for a date...` (no date, visited, first person) |

---

## Step 6: Sort sections by label

Look at how each remaining section starts (ignore capitalisation):

| Starts with | Goes to |
|---|---|
| `attraction:` / `attractions:` | `attractions` |
| `sunrise overlooks:` | `attractions` |
| `event:` / `events:` | `events` |
| `winter:` | `winter_activities` |
| `summer:` | `summer_activities` |
| `things to do:` | `activities` (plus the lines under it) |
| `features:`, `some tips:`, `attention:`, `food:` | `description` (keep the label and text) |

- Always **add** to a field, never overwrite (a second attraction line joins the first).
- Remove the label itself from the saved value.
- Labels with nothing after them (`FEATURES:<br>...`, `THINGS TO DO:<br>...`) take the following lines.
- Exception: keep `FEATURES:`, `SOME TIPS:`, `ATTENTION:`, and `FOOD:` sections, including their labels, in `description`.

**Rows with the rare labels:** Shenandoah (Sunrise Overlooks), Bukit Cinta (THINGS TO DO), Cuba (things to do), Delaware State Park campsite (FEATURES), Buffalo River (SOME TIPS), Big Island Divers (ATTENTION), Aurora and Blu Bar and Grill in Bermuda (FOOD).

---

## Step 7: Attraction with activities glued on

About 25 attraction lines have the activity list right after them with no `<br>`:
`attraction: Mesa Arch hiking, climbing, biking, ...`

- **Rule:** inside an attraction value, find the first `hiking` or `biking` that is a whole word and **not inside parentheses**. Cut there: before = attraction, from there on = activities.
- **Examples:**

| Pin | attractions | activities |
|---|---|---|
| Canyonlands | Mesa Arch | hiking, climbing, biking, ... |
| Jasper | Maligne canyon | biking, canoeing/kayaking/paddling, ... |
| Glacier | ... bike sun road (biking) | not cut there, because `(biking)` is in parentheses |

---

## Step 8: Unlabelled sections

Anything still left without a label:

- **Has commas and no full stop** → `activities`
  e.g. `hiking, swimming, biking, fishing`, `campsites, cabins, lodging`
- **Anything else** → `description`
  e.g. `pink lake`, `known for insane boulders`, `lower gorge area is where locals go...`

---

## Step 9: Tidy values

- Split attractions and activities on commas, but **not** commas inside parentheses
  (`Firefall (in the winter, February)` stays one item).
- Drop trailing commas (`stargazing, swimming,`).
- Drop empty items.
- When saving, list fields are joined with ` | `; `description` and `blog` keep `<br>` between paragraphs.

---

## Open decisions

| Question | Options |
|---|---|
| List separator | ` \| ` (current) or `, ` |

## How to check each step

After each step is added, run `clean_v2.py` and open `data/cleaned/all_pins_v2.csv`:
- Look at the column the step fills: does every value belong there?
- Look at `description`: is anything left that should have been taken out?
- If one row is wrong, fixing it in the source is usually quicker than adding a rule.
