import subprocess
import sys
from pathlib import Path


project_folder = Path(__file__).resolve().parent

# Parse first so the CSV files are ready for combining.
for script in ("parse.py", "combine.py", "clean_v2.py"):
    subprocess.run(
        [sys.executable, str(project_folder / script)],
        cwd=project_folder,
        check=True,
    )