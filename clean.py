from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd

# Used for duplicate pins to determine how close two pins must be to be considered duplicates
NYC_SOURCE_NAME = "new york city"
NYC_DUPLICATE_DISTANCE_METERS = 1_000
OTHER_DUPLICATE_DISTANCE_METERS = 25_000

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

def extracting_description(data: pd.DataFrame):
    """Run the extraction steps that clean descriptions."""
    extract_events(data)


def extract_events(data: pd.DataFrame):
    """Move a leading event label and its text into the events column."""
    if "events" not in data.columns:
        data.insert(data.columns.get_loc("visited") + 1, "events", pd.NA)

    description_column = data.columns.get_loc("description")
    events_column = data.columns.get_loc("events")

    for row_position, description in enumerate(data["description"].tolist()):
        if not isinstance(description, str):
            continue

        lowered_description = description.casefold()
        if lowered_description.startswith("events:"):
            prefix_length = len("events:")
        elif lowered_description.startswith("event:"):
            prefix_length = len("event:")
        else:
            continue

        # Convert HTML line-break tags into newlines so splitlines() can recognize them.
        while True:
            # Find the next <br> tag, ignoring capitalization.
            html_break_position = description.casefold().find("<br>")
            if html_break_position == -1:
                break
            # Replace the tag with a newline.
            description = (
                description[:html_break_position]
                + "\n"
                + description[html_break_position + len("<br>") :]
            )

        description_lines = description.splitlines(keepends=True)
        event_text = description_lines[0][prefix_length:].strip()
        remaining_description = "".join(description_lines[1:]).strip()
        data.iat[row_position, events_column] = event_text
        data.iat[row_position, description_column] = remaining_description

# Apply this cleaning step to both datasets.
mark_period_locations_visited(pins)
mark_period_locations_visited(lines)
add_duplicate_pin_ids(pins)
add_duplicate_pin_ids(lines)
extracting_description(pins)
extracting_description(lines)

# Save cleaned copies separately so the original CSV files stay unchanged.
cleaned_folder = data_folder.parent / "cleaned"
cleaned_folder.mkdir(parents=True, exist_ok=True)
pins.to_csv(cleaned_folder / "all_pins.csv", index=False, encoding="utf-8-sig")
lines.to_csv(cleaned_folder / "all_lines.csv", index=False, encoding="utf-8-sig")
