"""Download CMS HCRIS Hospital 2552-10 fiscal-year files into data/raw."""
import urllib.request

from config import DATA_RAW, FIRST_FY_FILE, LAST_FY_FILE, HCRIS_URL


def main():
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    for year in range(FIRST_FY_FILE, LAST_FY_FILE + 1):
        dest = DATA_RAW / f"HOSP10FY{year}.ZIP"
        if dest.exists():
            continue
        print(f"Downloading {dest.name}")
        urllib.request.urlretrieve(HCRIS_URL.format(year=year), dest)


if __name__ == "__main__":
    main()
