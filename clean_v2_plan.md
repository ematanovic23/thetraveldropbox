# clean_v2.py plan

How `clean_v2.py` will pull everything out of the `description` column.
The data is frozen, so every rule here only has to work for the rows that exist today.
Odd one-off rows get fixed in the source (My Maps / KML), not with special rules in code.

## Status

| Step | What | Status |
|---|---|---|
| 1 | Load CSVs, mark visited, add duplicate IDs | Done |
| 2 | Blank form per row, write fields to columns | Done |
| 3 | Remove images, extract websites | Done |
| 4 | Cut the description into sections | Done |
| 5 | Blog | Done |
| 6 | Sort sections by label | Done |
| 7 | Attraction with activities glued on (no `<br>`) | Done |
| 8 | Unlabelled sections: activities or notes | Next |
| 9 | Tidy values | To do |
| 10 | Delete `description`, rename `notes` to `description` | To do (once `description` is empty) |
| 11 | Save | Done (saves `all_pins_v2.csv` and `all_lines_v2.csv` to `data/cleaned/`) |

## Columns

Added after `visited`, in this order:

| Column | What goes in it | Joined with |
|---|---|---|
| `websites` | URLs, as `label: url` when the URL has a label | ` \| ` |
| `attractions` | `ATTRACTION(S):` and `Sunrise Overlooks:` text | ` \| ` |
| `events` | `EVENT(S):` text | ` \| ` |
| `activities` | Activity lists, `THINGS TO DO:`, `SUMMER:`, activities cut off attraction lines | ` \| ` |
| `winter_activities` | `WINTER:` lists (activities you can only do in winter) | ` \| ` |
| `notes` | `FEATURES:`, `SOME TIPS:`, `ATTENTION:`, `FOOD:` sections, with their label | `<br>` |
| `blog` | Blog text from the first date onwards | `<br>` |
| `description` | Anything no step claimed (used to spot leftovers) | `<br>` |

There is no `images`, `rating` or `summer_activities` column.

`description` is temporary: once it is empty, it gets deleted and `notes` is renamed to `description` (step 10).

## Before starting: source fixes still needed

The last run of `clean.py` showed these were still wrong in the source:

- **Green Lakes State Park**: `ATTRACTION: Green Lake` is at the end of the description. (Step 6 now adds it to `attractions` anyway, so this is optional.)
- **North Cascades National Park (campsite pin)**: `attraction: diablo lake cabins campsites, cabins, and lodging`. Add `<br>` after "diablo lake cabins".

---

## Step 1: Load and row-level steps

- Load `data/combined/all_pins.csv` and `data/combined/all_lines.csv`.
- Names starting with `.` are marked `visited = True` and the period is removed.
- Same-name pins from the same source that are close together get the same `duplicate_id` (1 km apart in New York City, 25 km elsewhere).
- Same logic as `clean.py`.

---

## Step 2: Blank form per row

- Each description is read into a blank form: one empty list per column above.
- The original description is never changed. Each step works on a scratch copy and takes its piece out.
- When all steps are done, the form's lists are joined and written to the columns.
- Rows with no description keep every column empty.

---

## Step 3: Remove images, extract websites

These can appear anywhere in a description, so they come out first, before anything is split up.

### Images (deleted, not kept)
- **Pattern:** `<img src="https://mymaps.usercontent.google.com/hostedimage/..." height="200" width="auto" />`
- **Rule:** delete every `<img ...>` tag. There is no `images` column.
- **Rows:** 3 pins, 5 tags (Ponquogue Beach, Niawanda Park, Epply Island).
- Images are removed before websites so their `src` URLs are never mistaken for websites.

### Websites
- **Rule:** find every `https://` URL (not only the first). The URL ends at a space, `<`, `>` or a quote, and trailing `.` `,` `;` `#` are dropped.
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

Done before labels and activities, because blog paragraphs contain commas and words like "hiking" that would otherwise be mistaken for activities. It also means `THINGS TO DO:` and the notes labels can never swallow blog lines.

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

Visited pins (name started with `.`) with no date: the blog starts at the first section with first-person words (I, I'm, I've, I'd, my, me, we, our) and runs to the end.

### Storage (decided)
- Every pin has one blog entry (Watkins Glen was merged in the source), so there is no entry splitting.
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

Look at how each remaining section starts (ignore capitalisation). Code: `sort_labeled_sections`, using `SECTION_LABEL` and `LABEL_FIELDS`.

| Starts with | Goes to | Label kept? |
|---|---|---|
| `attraction:` / `attractions:` | `attractions` | No |
| `sunrise overlooks:` | `attractions` | No |
| `event:` / `events:` | `events` | No |
| `winter:` | `winter_activities` | No |
| `summer:` | `activities` (summer activities are regular activities) | No |
| `things to do:` | `activities` | No |
| `features:`, `some tips:`, `attention:`, `food:` | `notes` | Yes (e.g. `FEATURES: ...`) |

- Always **add** to a field, never overwrite (Green Lakes' second attraction line joins the first).
- `THINGS TO DO:`, `FEATURES:`, `SOME TIPS:`, `ATTENTION:` and `FOOD:` also take the lines under them, until the next label (`MULTI_LINE_LABELS`).
- The label's own colon is not part of the `LABEL_FIELDS` keys: `SECTION_LABEL` separates the label from the colon first.

**Expected results for the rare labels:**

| Pin | Result |
|---|---|
| Shenandoah | `attractions` gets the falls list and the Sunrise Overlooks list |
| Bukit Cinta | `activities` gets its three lines (Catch the Sunrise..., Ride a scooter..., Buy a drink...) |
| Cuba | `activities` gets `free diving` |
| Hunter Mountain Resort | `winter_activities` gets the WINTER list, `activities` gets the SUMMER list |
| Delaware State Park (campsite) | `notes` gets `FEATURES:` and every line under it |
| Buffalo River | `notes` gets `SOME TIPS:` and every line under it; `hiking, swimming` is left for step 8 |
| Big Island Divers | `notes` gets `ATTENTION: ...` |
| Aurora, Blu Bar and Grill (Bermuda) | `notes` gets `FOOD: scallops` / `FOOD: spiny lobster (sushi style)` |

---

## Step 7: Attraction with activities glued on

About 25 attraction lines have the activity list right after them with no `<br>`:
`attraction: Mesa Arch hiking, climbing, biking, ...`

- **Rule:** inside each attraction line, find the first `hiking` or `biking` that is a whole word and **not inside parentheses**. Cut there: before = `attractions`, from there on = `activities`. Lines with no match stay as they are.
- **Code:** `sort_attractions_into_fields` (goes through every attraction line) and `split_attraction_text` (cuts one line), using `GLUED_ACTIVITY_START`.
- **Examples:**

| Pin | attractions | activities |
|---|---|---|
| Canyonlands | Mesa Arch | hiking, climbing, biking, ... |
| Jasper | Maligne canyon | biking, canoeing/kayaking/paddling, ... |
| Bruce Peninsula | The Grotto, cypress lake | biking/kayaking/paddling, fat biking, ... |
| Glacier | ... bike sun road (biking) | not cut there, because `(biking)` is in parentheses |

- Glacier is the only attraction with `hiking`/`biking` inside parentheses.

---

## Step 8: Unlabelled sections

Anything still left without a label:

- **Has commas and no full stop** → `activities`
  e.g. `hiking, swimming, biking, fishing`, `campsites, cabins, lodging`
- **Anything else** → `notes` or `description` (see open decisions)
  e.g. `pink lake`, `known for insane boulders`, `lower gorge area is where locals go...`

---

## Step 9: Tidy values

- Split attractions and activities on commas, but **not** commas inside parentheses
  (`Firefall (in the winter, February)` stays one item).
- Drop trailing commas (`stargazing, swimming,`).
- Drop empty items.
- When saving, list fields are joined with ` | `; `notes`, `blog` and `description` keep `<br>` between paragraphs.

---

## Step 10: Final columns

- When every step is done, `description` should be empty: everything has been moved to a column.
- Then delete `description` and rename `notes` to `description`.
- This happens before saving, so the CSV gets the final columns.

---

## Step 11: Save

- Pins are saved to `data/cleaned/all_pins_v2.csv` and lines to `data/cleaned/all_lines_v2.csv`.
- The `_v2` names mean `clean.py`'s output (`all_pins.csv`, `all_lines.csv`) is never overwritten.
- `run_all.py` only runs `clean.py`, so run `clean_v2.py` on its own for now.

---

## Open decisions

| Question | Options |
|---|---|
| Step 8 leftover text (`pink lake`, ...) | Send to `notes` so `description` ends up empty (needed for step 10), or to `description` |
| Glacier `(biking)` | Keep the parentheses check in step 7, or remove `(biking)` in My Maps and drop the check |
| List separator | ` \| ` (current) or `, ` |

## How to check each step

After each step is added, run `clean_v2.py` and open `data/cleaned/all_pins_v2.csv`:
- Look at the column the step fills: does every value belong there?
- Look at `description`: is anything left that should have been taken out?
- If one row is wrong, fixing it in the source is usually quicker than adding a rule.
