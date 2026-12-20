# Path builds a file location; pandas reads and filters the CSV table.
from pathlib import Path

import pandas as pd


# These are the location names to search for. Each non-empty line is one name.
# The search ignores capitalization and extra spaces, but matches whole names.
LOCATION_NAMES = """
99 Favor Taste
Abel Tasman National Park
Allegany State Park
Allegheny National Forest
Antelope Island State Park
Assateague Island/Wild Pony Island
Banff National Park
Bear Mountain State Park
Beaverdam Falls
Black Canyon of the Gunnison National Park
Blue Lagoon
Blue Mountain Resort
Bruce Peninsula National Park
Bryce Canyon National Park
Buttermilk Falls State Park
Caddo Lake State Park
Canaima National Park
Canyonlands National Park
Cape Breton Highlands National Park
Capitol Reef National Park
Castle Hot Springs
Cedars of Lebanon State Park
Cherry Springs State Park
Chiricahua National Monument
Chugach National Forest
Chutters
Columbia River Gorge National Scenic Area
Crater Lake National Park
Cumberland Mountain State Park
Death Valley National Park
Delaware State Park
Delaware Water Gap
Delta Lake State Park
Denali National Park and Preserve
Deschutes National Forest
Evangola State Park
Fall Creek Falls State Park
False Cape State Park
Fiery Gizzard State Park
Glacier National Park
Glen Canyon National Recreation Area National Park
Goblin Valley State Park
Golden Hill State Park
Grand Teton National Park
Grasslands National Park
Grayson Highlands State Park
Great Sand Dunes National Park and Preserve
Great Smoky Mountains National Park
Green Lakes State Park
Gunlock State Park
Haleakalā National Park
Hapuna Beach
Hot Springs National Park
Howe Caverns
Jasper National Park Of Canada
Jedediah Smith Redwoods State Park
Johnson's Shut-Ins State Park
Joshua Tree National Park
Katahdin Woods and Waters National Monument
Kenai Fjords National Park
Kootenay National Park
Lake Balaton
Lake McClure
Lake McSwain
Lake Tahoe
Lake Tulloch
Letchworth State Park
Lillie's Victorian Establishment
Lost Dutchman State Park
McArthur-Burney Falls Memorial State Park
Mesa Verde National Park
Modesto Reservoir
Mono Lake
Mount Aspiring National Park
Mount Baker–Snoqualmie National Forest
Mount Rainier National Park
Mount Revelstoke National Park
Mount Shasta - Root Chakra
Nā Pali Coast State Wilderness Park
Nahanni National Park Reserve
Narachanski National Park
Natural Bridge State Park
New River Gorge National Park & Preserve
Nonnas of the World
North Cascades National Park
Ohiopyle State Park
Okanogan-Wenatchee National Forest
Olympic National Park
Panama Rocks Scenic Park
ParTee Shack
Peanut Island
Phong Nha - Ke Bang National Park
Pictured Rocks National Lakeshore
PingPod
Plitvice Lakes National Park
point
Presque Isle State Park
Prince Tea House
Puppy Sphere
Raymond B. Winter State Park
Raystown Lake
Redwood National and State Parks
Rock City State Forest
Rockaway Beach
Rockwood Conservation Area
Rocky Mountain National Park
Ruth B. Kirby Gilchrist Blue Springs State Park
Samuel H. Boardman State Scenic Corridor
Sawtooth National Forest
Sequoia National Park
Sharks Pool Club
Shenandoah National Park
Silver Falls State Park
Silver Lake State Park
Siuslaw National Forest
Smith Rock State Park
Stony Brook State Park
Sugarloaf Mountain
Taconic State Park
Taughannock Falls State Park
The Hangout
Tobyhanna State Park
Tongass National Forest
Torres del Paine National Park
Triglav National Park
Turlock Lake
Valley of Fire State Park
Wallowa Mountains
Watersprite Lake
Watkins Glen State Park
Wawayanda State Park
White Mountain National Forest
White River National Forest
White Sands National Park
Willamette National Forest
Woodward Reservoir
Yarlung Zangbo Grand Canyon
Yellowstone National Park
Yoho National Park Of Canada
Yosemite National Park
Zion National Park
""".splitlines()


def find_pins_by_location_name(
    pins: pd.DataFrame, location_names: list[str]
) -> pd.DataFrame:
    """Return rows whose location_name matches one of the requested names."""

    # Keep only rows with a full location-name match.
    return pins.loc[pins["location_name"].isin(location_names)]


def main() -> None:
    # Build the path to the combined pins CSV, starting from this script's folder.
    csv_path = Path(__file__).resolve().parent / "data" / "cleaned" / "all_pins.csv"

    # Read the CSV into a pandas table, then filter it using the requested names.
    pins = pd.read_csv(csv_path, encoding="utf-8-sig")
    matching_pins = find_pins_by_location_name(pins, LOCATION_NAMES)

    # Sort by name so rows with the same location_name appear together.
    matching_pins = matching_pins.sort_values(
        "location_name", key=lambda names: names.str.casefold(), kind="stable"
    )

    # Save the matching rows as a new CSV without changing all_pins.csv.
    output_folder = Path(__file__).resolve().parent / "data" / "tests" /"testing for duplicates"
    output_folder.mkdir(parents=True, exist_ok=True)
    output_path = output_folder / "matching_pins.csv"
    matching_pins.to_csv(output_path, index=False, encoding="utf-8-sig")

    # Confirm the output file location and number of rows saved.
    print(f"Saved {len(matching_pins)} matching pins to {output_path}")


# Run the filter and save the CSV when this file is executed.
if __name__ == "__main__":
    main()
