import re
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd

# Used for duplicate pins to determine how close two pins must be to be considered duplicates
NYC_SOURCE_NAME = "new york city"
NYC_DUPLICATE_DISTANCE_METERS = 1_000
OTHER_DUPLICATE_DISTANCE_METERS = 25_000
# Used when no <br> is present; these activity labels stay in the description.
ACTIVITY_KEYWORDS = ("hiking", "biking", "winter:")

# Tell Python where to find the CSV files so the next lines can open them.
data_folder = Path(__file__).resolve().parent / "data" / "combined"

# Load every row from each combined CSV into its own pandas DataFrame.
# The utf-8-sig encoding handles the optional byte-order mark at the start of these CSV files.
pins = pd.read_csv(data_folder / "all_pins.csv", encoding="utf-8-sig")
lines = pd.read_csv(data_folder / "all_lines.csv", encoding="utf-8-sig")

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

def extracting_description(data: pd.DataFrame, include_blog: bool = False):
    """Clean descriptions and optionally extract blogs for pins."""
    remove_description_images(data)
    # Image removal can leave extra whitespace or adjacent <br> tags behind.
    # Normalize those before extracting websites, events, or attractions.
    normalize_descriptions(data)
    extract_website(data)
    extract_events(data)
    extract_attraction(data)
    if include_blog:
        extract_blog(data)


def remove_description_images(data: pd.DataFrame):
    """Remove HTML image tags from descriptions."""
    description_column = data.columns.get_loc("description")

    # Process each description; skip missing values.
    for row_position, description in enumerate(data["description"].tolist()):
        if not isinstance(description, str):
            continue

        while True:
            # Find the next image tag; stop when there are no more.
            image_start = description.find("<img")
            if image_start == -1:
                break

            # Find the closing > and remove the complete image tag.
            image_end = description.find(">", image_start)
            description = description[:image_start] + description[image_end + 1 :]

        # Trim extra whitespace and line breaks from both ends of the description.
        data.iat[row_position, description_column] = description.strip()


def normalize_descriptions(data: pd.DataFrame):
    """Normalize whitespace and <br> tags before extraction."""
    description_column = data.columns.get_loc("description")

    # Normalize each text description and leave missing values unchanged.
    for row_position, description in enumerate(data["description"].tolist()):
        if not isinstance(description, str):
            continue

        data.iat[row_position, description_column] = _normalize_description_text(
            description
        )


def _normalize_description_text(description: str):
    """Clean spacing around text and <br> separators."""
    # Normalize whitespace within each section without removing the <br> separators.
    description = "<br>".join(
        " ".join(section.split()) for section in description.split("<br>")
    )

    # Collapse repeated breaks and remove breaks left at either end.
    while "<br><br>" in description:
        description = description.replace("<br><br>", "<br>")
    while description.startswith("<br>"):
        description = description[len("<br>") :]
    while description.endswith("<br>"):
        description = description[: -len("<br>")]

    return description.strip()


def extract_website(data: pd.DataFrame):
    """Move one https URL from description into the website column."""
    # Create the output column only when it is missing.
    if "website" not in data.columns:
        data.insert(data.columns.get_loc("visited") + 1, "website", pd.NA)

    description_column = data.columns.get_loc("description")
    website_column = data.columns.get_loc("website")

    # Process each text description; leave missing values unchanged.
    for row_position, description in enumerate(data["description"].tolist()):
        if not isinstance(description, str):
            continue

        # Find the URL even when it appears in the middle of the description.
        website_start = description.find("https://")
        if website_start == -1:
            continue

        # The URL ends at whitespace, an HTML tag, or a quote.
        website_end = website_start + len("https://")
        while (
            website_end < len(description)
            and not description[website_end].isspace()
            and description[website_end] not in "<>\"'"
        ):
            website_end += 1

        # Remove punctuation that belongs to the surrounding text.
        website = description[website_start:website_end].rstrip(".,;")
        description = (
            description[:website_start]
            + description[website_start + len(website) :]
        )

        # Store the URL separately and put the cleaned text back into description.
        data.iat[row_position, website_column] = website
        data.iat[row_position, description_column] = _normalize_description_text(
            description
        )


def extract_events(data: pd.DataFrame):
    """Move a leading event label and its text into the events column."""
    _extract_events_and_attractions_field(
        data, "event:", "events:", "events", "visited", ACTIVITY_KEYWORDS
    )


def extract_attraction(data: pd.DataFrame):
    """Move a leading attraction label and its text into the attractions column."""
    _extract_events_and_attractions_field(
        data,
        "attraction:",
        "attractions:",
        "attractions",
        "visited",
        ACTIVITY_KEYWORDS,
    )


def extract_blog(data: pd.DataFrame):
    """Move visited blog text into the blog column."""
    if "blog" not in data.columns:
        data.insert(data.columns.get_loc("website") + 1, "blog", pd.NA)

    description_column = data.columns.get_loc("description")
    blog_column = data.columns.get_loc("blog")
    visited_rows = data["visited"].eq(True).fillna(False).tolist()

    # A /5 rating, short date, or no <br> identifies the full description as a blog.
    for row_position, is_visited in enumerate(visited_rows):
        if not is_visited:
            continue

        description = data.iat[row_position, description_column]
        description_text = description.strip()

        # A short date such as 11/6/25 marks the entire description as a blog.
        has_short_date = (
            re.search(r"\b\d{1,2}/\d{1,2}/\d{2}\b", description_text) is not None
        )

        # None means the whole description should be moved into the blog column.
        blog_start = None

        # When a break exists without a rating or short date, use a full year
        # to find where the blog section begins.
        if (
            "<br>" in description_text
            and "/5" not in description_text
            and not has_short_date
        ):
            # A full year is the marker for locating the start of the blog section.
            year_match = re.search(r"\b20\d{2}\b", description_text)
            if year_match is None:
                continue

            # Find the closest <br> before the year; earlier text stays a description.
            break_position = description_text.rfind("<br>", 0, year_match.start())
            if break_position == -1:
                continue
            blog_start = break_position

        # Without a split point, the rating, short date, or missing <br>
        # identifies the complete description as the blog.
        if blog_start is None:
            blog = description_text
            remaining_description = ""
        else:
            # Remove the separator from the blog and retain text before it.
            blog = description_text[blog_start + len("<br>") :].strip()
            remaining_description = description_text[:blog_start].strip()

        # Move the selected blog text and leave any earlier description in place.
        data.iat[row_position, blog_column] = blog
        data.iat[row_position, description_column] = remaining_description


def _extract_events_and_attractions_field(
    data: pd.DataFrame,
    singular_prefix: str,
    plural_prefix: str,
    output_column: str,
    insert_after_column: str,
    activity_keywords: tuple,
):
    """Extract to <br>, or to an activity keyword when no <br> exists."""
    if output_column not in data.columns:
        insert_position = data.columns.get_loc(insert_after_column) + 1
        data.insert(insert_position, output_column, pd.NA)

    description_column = data.columns.get_loc("description")
    output_column_position = data.columns.get_loc(output_column)

    for row_position, description in enumerate(data["description"].tolist()):
        if not isinstance(description, str):
            continue

        casefold_description = description.casefold()
        if casefold_description.startswith(plural_prefix):
            prefix_length = len(plural_prefix)
        elif casefold_description.startswith(singular_prefix):
            prefix_length = len(singular_prefix)
        else:
            continue

        # Use the matched prefix length to exclude the label from the extracted value.
        # Find <br> directly; remove the tag when splitting the description.
        html_break_position = casefold_description.find("<br>", prefix_length)
        if html_break_position != -1:
            split_position = html_break_position
            delimiter_length = len("<br>")
        else:
            # If there is no <br>, stop before the first standalone activity keyword.
            split_position = -1
            for position in range(prefix_length, len(description)):
                preceding_character = description[position - 1] if position else ""
                # Ignore keyword matches that are part of a larger word.
                if preceding_character.isalnum() or preceding_character == "_":
                    continue

                
                for keyword in activity_keywords:
                    # Check whether this text matches the activity keyword, ignoring capitalization.
                    if (
                        description[position : position + len(keyword)].casefold()
                        != keyword
                    ):
                        continue

                    following_position = position + len(keyword)
                    # Check the word's ending too; winter: already includes its delimiter.
                    if keyword.endswith(":") or following_position == len(description):
                        split_position = position
                        break
                    following_character = description[following_position]
                    if not (
                        following_character.isalnum()
                        or following_character == "_"
                    ):
                        split_position = position
                        break

                if split_position != -1:
                    break

            if split_position == -1:
                split_position = len(description)
            delimiter_length = 0

        # Remove <br> from the description, but keep an activity keyword there.
        extracted_text = description[prefix_length:split_position].strip()
        remaining_description = description[
            split_position + delimiter_length :
        ].strip()
        data.iat[row_position, output_column_position] = extracted_text
        data.iat[row_position, description_column] = remaining_description

# Apply this cleaning step to both datasets.
mark_period_locations_visited(pins)
mark_period_locations_visited(lines)
add_duplicate_pin_ids(pins)
add_duplicate_pin_ids(lines)
extracting_description(pins, include_blog=True)
extracting_description(lines)

# Save cleaned copies separately so the original CSV files stay unchanged.
cleaned_folder = data_folder.parent / "cleaned"
cleaned_folder.mkdir(parents=True, exist_ok=True)
pins.to_csv(cleaned_folder / "all_pins.csv", index=False, encoding="utf-8-sig")
lines.to_csv(cleaned_folder / "all_lines.csv", index=False, encoding="utf-8-sig")
