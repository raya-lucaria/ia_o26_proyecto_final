"""Download the versioned COURTSIDE runtime resources."""

import shutil
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]

COMMIT = "871e310e7f4eb38123afe85ce26964003536340f"

ARCHIVE_URL = (
    "https://codeload.github.com/"
    f"Nayavvv/courtside/zip/{COMMIT}"
)

REQUIRED_FILES = [
    "data/processed/matches_clean.csv",
    "data/processed/player_matches.csv",
    "data/processed/feature_config.json",
    "models/courtside_v2_atp.joblib",
    "models/courtside_v2_wta.joblib",
]


def download_resources():

    print("COURTSIDE - Resource setup")
    print(f"Resource version: {COMMIT}")

    with tempfile.TemporaryDirectory() as tmp:

        archive_path = Path(tmp) / "courtside.zip"

        print("Downloading versioned resources...")
        urlretrieve(ARCHIVE_URL, archive_path)

        with zipfile.ZipFile(archive_path) as archive:

            prefix = archive.namelist()[0].split("/")[0]

            for relative_path in REQUIRED_FILES:

                member = f"{prefix}/{relative_path}"
                destination = ROOT / relative_path

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                with archive.open(member) as source:
                    with destination.open("wb") as target:
                        shutil.copyfileobj(source, target)

                print(f"Installed: {relative_path}")

            photo_prefix = f"{prefix}/assets/players/"

            count = 0

            for member in archive.namelist():

                if not member.startswith(photo_prefix):
                    continue

                if member.endswith("/"):
                    continue

                relative_path = member[len(prefix) + 1:]
                destination = ROOT / relative_path

                destination.parent.mkdir(
                    parents=True,
                    exist_ok=True
                )

                with archive.open(member) as source:
                    with destination.open("wb") as target:
                        shutil.copyfileobj(source, target)

                count += 1

            print(f"Player assets installed: {count}")

    for relative_path in REQUIRED_FILES:

        path = ROOT / relative_path

        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(
                f"Missing or empty resource: {relative_path}"
            )

    print("All COURTSIDE resources installed successfully.")


if __name__ == "__main__":
    download_resources()
