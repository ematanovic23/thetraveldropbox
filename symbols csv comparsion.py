import csv
from pathlib import Path

folder = Path("data/parse files")
base_file = folder / "United States_symbols_meaning.csv"

# Read the base file's symbols once so the other files can be compared with them.
with base_file.open(newline="", encoding="utf-8-sig") as file:
    base = {row["activity_num"]: row for row in csv.DictReader(file)}

for file_path in folder.glob("*_symbols_meaning.csv"):
    # Skip the base file and NYC; only compare the other files with the base file.
    if file_path == base_file or file_path.name.casefold() == "new york city_symbols_meaning.csv":
        continue

    # Read this file and organize its rows by activity number for easy comparison.
    with file_path.open(newline="", encoding="utf-8-sig") as file:
        rows = {row["activity_num"]: row for row in csv.DictReader(file)}

    # Find symbols that are missing, added, or have different details.
    differences = []
    for number, row in base.items():
        if number not in rows:
            differences.append(f"MISSING: {row['activity']}")
        else:
            differences += [
                f"{column}: {row[column]!r} ---> {rows[number][column]!r}"
                for column in row
                if row[column] != rows[number][column]
            ]
    for number, row in rows.items():
        if number not in base:
            differences.append(f"ADDED: {row['activity']}")

    if differences:
        print(f"\n{file_path.name}")
        print("\n".join(f"  {difference}" for difference in differences))
    else:
        print(f"\n{file_path.name}")
        print("  NO DIFFERENCES FOUND")
