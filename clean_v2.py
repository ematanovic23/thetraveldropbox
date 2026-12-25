import re
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd

# Used for duplicate pins to determine how close two pins must be to be considered duplicates
NYC_SOURCE_NAME = "new york city"
NYC_DUPLICATE_DISTANCE_METERS = 1_000
OTHER_DUPLICATE_DISTANCE_METERS = 25_000

# The fields every description is split into, in the column order they are saved.
# description holds whatever text is left after every other field is taken out.
DESCRIPTION_FIELDS = (
    "websites",
    "attractions",
    "events",
    "activities",
    "winter_activities",
    "summer_activities",
    "rating",
    "blog",
    "description",
)
# How the pieces of one field are joined into a single CSV cell.
# Text fields keep their paragraph breaks; list fields use a separator.
FIELD_SEPARATORS = {"blog": "<br>", "description": "<br>"}
LIST_SEPARATOR = " | "
# Characters that end a URL, and punctuation trimmed from the end of one.
URL_END_CHARACTERS = "<>\"'"
URL_TRAILING_PUNCTUATION = ".,;#"
# Step 4 makes sure every label starts its own section by putting a <br> in front of it.
# This finds the space in front of WINTER:, SUMMER:, ATTRACTION(S): or EVENT(S):
# (any capitalisation) so it can be replaced with <br>.
SPACE_BEFORE_LABEL = re.compile(
    r"\s+(?=(?:winter|summer|attractions?|events?):)", re.IGNORECASE
)

# Tell Python where to find the CSV files so the next lines can open them.
data_folder = Path(__file__).resolve().parent / "data" / "combined"


def load_data():
    """Load the combined pins and lines CSV files."""
    # The utf-8-sig encoding handles the optional byte-order mark at the start of these CSV files.
    pins = pd.read_csv(data_folder / "all_pins.csv", encoding="utf-8-sig")
    lines = pd.read_csv(data_folder / "all_lines.csv", encoding="utf-8-sig")
    return pins, lines


def mark_period_locations_visited(data: pd.DataFrame):
    """Mark names starting with a period as visited and remove that period."""
    visited = data.pop("visited") if "visited" in data.columns else False
    data.insert(data.columns.get_loc("description"), "visited", visited)

    starts_with_period = data["location_name"].str.startswith(".", na=False)
    data.loc[starts_with_period, "visited"] = True
    data.loc[starts_with_period, "location_name"] = data.loc[
        starts_with_period, "location_name"
    ].str[1:]


def add_duplicate_pin_ids(data: pd.DataFrame):
    """Group same-name pins within the distance allowed for their source."""
    duplicate_ids = pd.Series(pd.NA, index=data.index, dtype="Int64")
    next_duplicate_id = 1

    def distance_meters(latitude1, longitude1, latitude2, longitude2):
        latitude1, longitude1 = radians(latitude1), radians(longitude1)
        latitude2, longitude2 = radians(latitude2), radians(longitude2)
        latitude_difference = latitude2 - latitude1
        longitude_difference = longitude2 - longitude1
        haversine = (
            sin(latitude_difference / 2) ** 2
            + cos(latitude1)
            * cos(latitude2)
            * sin(longitude_difference / 2) ** 2
        )
        # Convert the great-circle distance to meters.
        return 2 * 6_371_000 * asin(sqrt(min(1, haversine)))

    # First group pins by location and source names, then compare coordinates.
    for (_, source_name), indexes in data.groupby(
        ["location_name", "source_name"], sort=False
    ).groups.items():
        max_distance = (
            NYC_DUPLICATE_DISTANCE_METERS
            if str(source_name).casefold() == NYC_SOURCE_NAME
            else OTHER_DUPLICATE_DISTANCE_METERS
        )
        locations = data.loc[indexes].index.to_list()

        # Compare each pin to one representative in its name/source group.
        while locations:
            representative = locations.pop(0)
            nearby_indexes = [
                index
                for index in locations
                if distance_meters(
                    data.at[representative, "latitude"],
                    data.at[representative, "longitude"],
                    data.at[index, "latitude"],
                    data.at[index, "longitude"],
                )
                <= max_distance
            ]
            if nearby_indexes:
                # Assign this pin and all nearby pins to one duplicate group.
                group_indexes = [representative] + nearby_indexes
                duplicate_ids.loc[group_indexes] = next_duplicate_id
                next_duplicate_id += 1
                nearby_set = set(nearby_indexes)
                locations = [
                    index for index in locations if index not in nearby_set
                ]

    # Put the ID after borough_num, replacing it if it already exists.
    if "duplicate_id" in data.columns:
        data.drop(columns=["duplicate_id"], inplace=True)
    data.insert(
        data.columns.get_loc("borough_num") + 1,
        "duplicate_id",
        duplicate_ids,
    )


def empty_record():
    """Return a blank form with an empty list for every description field."""
    return {field: [] for field in DESCRIPTION_FIELDS}


def parse_description(description):
    """Split one description into a filled-in record without changing the original."""
    record = empty_record()

    # Rows without a description keep every field empty.
    if not isinstance(description, str):
        return record

    # Work on a scratch copy; each later step takes its piece out of this copy.
    remaining_text = description

    # Step 3: images are not kept, and websites go to their own field.
    remaining_text = remove_images(remaining_text)
    remaining_text = extract_websites(remaining_text, record)

    # Step 4: cut the rest into a list of sections.
    sections = split_into_sections(remaining_text)

    # Steps 5-9 will go here: blog, labels, attractions without <br>,
    # and activities. Each one takes its sections out of the list.

    # Whatever sections are still left over become the description.
    if sections:
        record["description"].append("<br>".join(sections))

    return record


def split_into_sections(text):
    """Split text on <br>, giving every label its own section."""
    # Make sure every label has a <br> in front of it.
    text = SPACE_BEFORE_LABEL.sub("<br>", text)

    # Trim each piece and drop empty ones left by double <br> or removed pieces.
    sections = [section.strip() for section in text.split("<br>")]
    return [section for section in sections if section]


def remove_images(text):
    """Delete every <img ...> tag from the text."""
    while True:
        image_start = text.find("<img")
        if image_start == -1:
            return text

        # The tag ends at the first > after it starts.
        image_end = text.find(">", image_start)
        text = text[:image_start] + text[image_end + 1 :]


def extract_websites(text, record):
    """Move every https URL, with its label if it has one, into the record."""
    search_start = 0
    while True:
        url_start = text.find("https://", search_start)
        if url_start == -1:
            return text

        # The URL runs until a space or an HTML/quote character.
        url_end = url_start
        while (
            url_end < len(text)
            and not text[url_end].isspace()
            and text[url_end] not in URL_END_CHARACTERS
        ):
            url_end += 1
        url = text[url_start:url_end].rstrip(URL_TRAILING_PUNCTUATION)

        # A label is the text before the URL on the same line, ending in a colon.
        line_start = text.rfind("<br>", 0, url_start)
        line_start = 0 if line_start == -1 else line_start + len("<br>")
        text_before_url = text[line_start:url_start].rstrip()

        if text_before_url.endswith(":"):
            label = text_before_url[:-1].strip()
            record["websites"].append(f"{label}: {url}")
            remove_from = line_start
        else:
            # No label means the URL is the pin's own website.
            record["websites"].append(url)
            remove_from = url_start

        text = text[:remove_from] + text[url_end:]
        search_start = remove_from


def add_description_fields(data: pd.DataFrame):
    """Parse every description and write each field to its own column."""
    records = [parse_description(description) for description in data["description"]]

    # Remove columns from a previous run so they can be rebuilt in order.
    data.drop(
        columns=[field for field in DESCRIPTION_FIELDS if field in data.columns],
        inplace=True,
    )

    # Add the columns after visited, in the order listed in DESCRIPTION_FIELDS.
    insert_position = data.columns.get_loc("visited") + 1
    for field in DESCRIPTION_FIELDS:
        separator = FIELD_SEPARATORS.get(field, LIST_SEPARATOR)
        values = [
            separator.join(record[field]) if record[field] else pd.NA
            for record in records
        ]
        data.insert(insert_position, field, values)
        insert_position += 1


# Step 1: load the data and apply the row-level cleaning steps.
pins, lines = load_data()
for data in (pins, lines):
    mark_period_locations_visited(data)
    add_duplicate_pin_ids(data)

# Step 2: turn each description into a record and save its fields as columns.
for data in (pins, lines):
    add_description_fields(data)

# Save to the cleaned folder with a _v2 suffix so clean.py's output stays unchanged.
cleaned_folder = data_folder.parent / "cleaned"
cleaned_folder.mkdir(parents=True, exist_ok=True)
pins.to_csv(cleaned_folder / "all_pins_v2.csv", index=False, encoding="utf-8-sig")
lines.to_csv(cleaned_folder / "all_lines_v2.csv", index=False, encoding="utf-8-sig")
