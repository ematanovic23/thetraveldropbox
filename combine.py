import csv
import shutil
from pathlib import Path


# This folder contains one pins CSV and one lines CSV for each location.
folder = Path("data/parse files")
output_folder = Path("data/combined")
output_folder.mkdir(parents=True, exist_ok=True)

# Preferred column order for the combined files. Any other columns are kept
# and placed at the end so no data is lost.
BASE_ORDER = [
    "source_name",
    "countries_name",
    "country_num",
    "region_name",
    "state/province_num",
    "borough_num",
    "location_name",
]
PINS_ORDER = BASE_ORDER + [
    "activity_num",
    "category_name",
    "latitude",
    "longitude",
    "description",
]
LINES_ORDER = BASE_ORDER + ["coordinates", "description"]


def stack_csv_files(pattern, output_path, field_order=()):
    # Finds matching files using glob. puts them in a consistent order using sorted
    files = sorted(folder.glob(pattern), key=lambda path: path.name.casefold())

    if not files:
        print(f"No files matched {pattern!r} in {folder}")
        return

    # Collect every column name before writing. The union handles files that
    # contain slightly different columns without losing any data.
    fieldnames = []
    for file_path in files:
        with file_path.open("r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            for name in reader.fieldnames or []:
                if name not in fieldnames:
                    fieldnames.append(name)

    # Put the columns in the requested order; leave any other columns
    # at the end so they are not lost if a CSV has additional fields.
    fieldnames = [name for name in field_order if name in fieldnames] + [
        name for name in fieldnames if name not in field_order
    ]

    # Write one combined CSV and add the column names only once at the top.
    with output_path.open("w", newline="", encoding="utf-8-sig") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()

        # Read each file in sorted order and append all of its rows to the output.
        for file_path in files:
            with file_path.open("r", newline="", encoding="utf-8-sig") as file:
                writer.writerows(csv.DictReader(file))


# *_pins.csv matches every pins file in the folder.
stack_csv_files("*_pins.csv", output_folder / "all_pins.csv", PINS_ORDER)
# *_lines.csv matches every lines file in the folder.
stack_csv_files("*_lines.csv", output_folder / "all_lines.csv", LINES_ORDER)

# Copy the New York City symbol meanings with their original filename.
shutil.copy2(
    folder / "New York City_symbols_meaning.csv",
    output_folder / "New York City_symbols_meaning.csv",
)

# Copy the United States symbol meanings under the shared countries filename.
shutil.copy2(
    folder / "United States_symbols_meaning.csv",
    output_folder / "countries_symbols_meaning.csv",
)
