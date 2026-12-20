import xml.etree.ElementTree as ET
import re 
import pandas as pd
from pathlib import Path

# Create the folder that will hold all parsed CSV files.
output_folder = Path("data") / "parse files"
output_folder.mkdir(parents=True, exist_ok=True)

# Function to parse a KML file and extract relevant data into CSV files
def parse_kml_file(kml_file):
    tree = ET.parse(kml_file) # taking the kml file and making it into data that python can read and manipulate which is an ElementTree

    # This following code is to fix unique circumstances within the KML files that require different handling for the data to be parsed correctly
    source_name = Path(kml_file).stem.casefold() # takes the name of the kml file. .stem removes the file extension and .casefold() makes it lowercase for consistency
    include_region_name = source_name in {"united states", "canada"}
    include_category_name = source_name == "new york city"
    number_field = (
        "state/province_num" if include_region_name
        else "borough_num" if source_name == "new york city"
        else "country_num"
    )

    # print(tree.getroot().tag) # a test to make sure the kml file is being read correctly. It should print out {http://www.opengis.net/kml/2.2}kml which is the root tag of the kml file or in other words xmlns namespace
    
    kml_ns = {'kml': 'http://www.opengis.net/kml/2.2'} # the namespace for every section starts with http://www.opengis.net/kml/2.2 so this shortens the code and makes it easier to read)
    folders = tree.findall('.//kml:Folder', kml_ns) # Find all Folder elements so we can loop through them

    # list of dictionaries for each placemark
    symbols_meaning_folder = []
    pins_folder = []
    lines_folder = []

    # Place all the placemarks in a list
    for folder in folders:
        folder_name = folder.find('kml:name', kml_ns).text # getting the name of the folder to put in the dictionaries for each placemark
        
        # The following code is to fix unique circumstances within the KML files that require different handling for the data to be parsed correctly
        countries_field = (
            {"countries_name": source_name} if source_name in {"united states", "canada"}
            else {"countries_name": "United States"} if source_name == "new york city"
            else {"countries_name": folder_name}
        )
        region_field = {"region_name": folder_name} if include_region_name else {}
        category_field = {"category_name": folder_name} if include_category_name else {}
        
        placemarks = folder.findall('kml:Placemark', kml_ns) # getting all the placemarks in the folder to loop through them and get their data

        # Seperating the SYMBOLS MEANING folder from the rest of the folders for future SQL use
        if folder_name in {"SYMBOLS MEANING", "SYMBOL MEANINGS"}:
            #looping through each placemark in the SYMBOLS MEANING folder and getting the name, activity number, and description to put it to the symbols_meaning_folder list
            for placemark in placemarks:
                activity_name = placemark.find('kml:name', kml_ns).text.strip()
                activity_num = placemark.find('kml:styleUrl', kml_ns).text.split("-")[1]
                description = re.sub(r'\s+', ' ', placemark.findtext('kml:description', default='', namespaces=kml_ns)).strip()
                row = {"activity": activity_name,
                        "activity_num": activity_num,
                        "description": description}
                symbols_meaning_folder.append(row)
                # print(f"activity: {name}, activity_num: {activity_num}, description: {description}") # a test to make sure the data is being read correctly

            continue

        # For the rest of the folders, we will parse the placemarks and store them in the appropriate list (pins_folder or lines_folder)
        # Pins and lines both have color_num in <styleUrl>, but their positions are swapped (lines: #line-color-width-..., pins: #icon-activity-color-...)
        for placemark in placemarks:
            # gathering variables that are common to both pins and lines placemarks
            location_name = placemark.find('kml:name', kml_ns).text.strip()
            # getting rid of the filler placemarks used to represent regions that do not have any real location attached
            if location_name in {"color", "point"}:
                continue

            description = re.sub(r'\s+', ' ', placemark.findtext('kml:description', default='', namespaces=kml_ns)).strip()
            
            # if statement to check if the placemark is a line or else a pin. If it is a line, we will get the coordinates and store them in the lines_folder list. If it is a pin, we will get the latitude and longitude and store them in the pins_folder list.
            if placemark.find('kml:Point', kml_ns) is None:
                color_num = placemark.find('kml:styleUrl', kml_ns).text.split("-")[1]
                coordinates = re.sub(r'0\s+', ' ', placemark.find('.//kml:LineString/kml:coordinates', kml_ns).text).strip()
                row = {"source_name": source_name,
                       **countries_field,
                        **region_field,
                        "location_name": location_name,
                        number_field: color_num,
                        "coordinates": coordinates,
                        "description": description}
                lines_folder.append(row)

                #print(f"location_name: {location_name}, activity_num: {activity_num}, color_num: {color_num}, coordinates: {coordinates}, description: {description}") # a test to make sure the data is being read correctly
            else:
                activity_num = placemark.find('kml:styleUrl', kml_ns).text.split("-")[1]
                color_num = placemark.find('kml:styleUrl', kml_ns).text.split("-")[2]
                latitude = float(placemark.find('kml:Point/kml:coordinates', kml_ns).text.split(",")[1])
                # do not need strip() because float() already strips the whitespace
                longitude = float(placemark.find('kml:Point/kml:coordinates', kml_ns).text.split(",")[0])
                row = {"source_name": source_name,
                       **countries_field,
                        **region_field,
                        **category_field,
                        "location_name": location_name,
                        "activity_num": activity_num,
                        number_field: color_num,
                        "latitude": latitude,
                        "longitude": longitude,
                        "description": description}
                pins_folder.append(row)
                
                #print(f"location_name: {location_name}, activity_num: {activity_num}, color_num: {color_num}, latitude: {latitude}, longitude: {longitude}, description: {description}") # a test to make sure the data is being read correctly

    # a test to make sure the data is being read correctly. prints out the amount of placemarks in each folder
    print(f"Number of symbols in {source_name}: {pd.DataFrame(symbols_meaning_folder).shape[0]}")
    print(f"Number of pins in {source_name}: {pd.DataFrame(pins_folder).shape[0]}")
    print(f"Number of lines in {source_name}: {pd.DataFrame(lines_folder).shape[0]}")

    # Saving the data to csv files for future use
    doc_name = Path(kml_file).stem
    if symbols_meaning_folder:
        pd.DataFrame(symbols_meaning_folder).to_csv(output_folder / f"{doc_name}_symbols_meaning.csv", index=False, encoding="utf-8-sig")
    if pins_folder:
        pd.DataFrame(pins_folder).to_csv(output_folder / f"{doc_name}_pins.csv", index=False, encoding="utf-8-sig")
    if lines_folder:
        pd.DataFrame(lines_folder).to_csv(output_folder / f"{doc_name}_lines.csv", index=False, encoding="utf-8-sig")

    return len(pins_folder), len(lines_folder)


# looping over all kml files to create csv files using the parse_kml_file function and getting the overall amount of pins and lines to check against the combine.py file
total_pins = 0
total_lines = 0

for kml_file in Path("data/kml map files").glob("*.kml"):
    pin_count, line_count = parse_kml_file(kml_file)
    total_pins += pin_count
    total_lines += line_count

print(f"Total pins: {total_pins}")
print(f"Total lines: {total_lines}")