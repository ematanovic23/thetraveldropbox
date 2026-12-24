from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd

# Used for duplicate pins to determine how close two pins must be to be considered duplicates
NYC_SOURCE_NAME = "new york city"
NYC_DUPLICATE_DISTANCE_METERS = 1_000
OTHER_DUPLICATE_DISTANCE_METERS = 25_000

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


# Step 1: load the data and apply the row-level cleaning steps.
pins, lines = load_data()
for data in (pins, lines):
    mark_period_locations_visited(data)
    add_duplicate_pin_ids(data)
