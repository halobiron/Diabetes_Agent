"""Download the public NHANES files used to adjust the lifestyle model (about 117 MB)."""

import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from models.nhanes import CYCLES, DATA_DIR, file_name, tables

BASE_URL = "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public"
XPT_HEADER = b"HEADER RECORD*******LIBRARY HEADER RECORD"


def download(url, target):
    """Fetch one file. A failed or cut-off download leaves nothing behind."""
    temporary = target.with_suffix(".part")
    try:
        with urlopen(url, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
            expected = response.headers.get("Content-Length")
        if expected and temporary.stat().st_size != int(expected):
            raise ValueError("the download was cut off")
        with temporary.open("rb") as downloaded:
            if not downloaded.read(len(XPT_HEADER)) == XPT_HEADER:
                raise ValueError("the server did not return a SAS transport file")
        temporary.replace(target)
    except Exception as exc:
        raise RuntimeError(f"Could not download {target.name} from {url}: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    wanted = [
        (f"{BASE_URL}/{cycle.first_year}/DataFiles/{name}", DATA_DIR / name)
        for cycle in CYCLES.values()
        for name in (file_name(table, cycle) for table in tables(cycle))
    ]
    missing = [(url, target) for url, target in wanted if not target.is_file()]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda item: download(*item), missing))
    print(f"{len(missing)} files downloaded, {len(wanted) - len(missing)} already in {DATA_DIR}")


if __name__ == "__main__":
    main()
