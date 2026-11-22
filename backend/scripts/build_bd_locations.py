import json
import urllib.request
from pathlib import Path

from app.utils.bn_text import search_key

DIVISIONS_URL = (
    "https://raw.githubusercontent.com/nuhil/bangladesh-geocode/master/divisions/divisions.json"
)
DISTRICTS_URL = (
    "https://raw.githubusercontent.com/nuhil/bangladesh-geocode/master/districts/districts.json"
)
UPAZILAS_URL = (
    "https://raw.githubusercontent.com/nuhil/bangladesh-geocode/master/upazilas/upazilas.json"
)

CUSTOM_ALIASES = {
    # Divisions & Major Districts
    "Chattogram": ["Chittagong", "চিটাগাং", "চট্টগ্রাম", "সিটাগং", "Chattagram"],
    "Cumilla": ["Comilla", "কুমিল্লা", "কোমিল্লা"],
    "Barishal": ["Barisal", "বরিশাল", "বরিসাল"],
    "Bogura": ["Bogra", "বগুড়া", "বগুরা"],
    "Jashore": ["Jessore", "যশোর", "জশোর"],
    "Cox's Bazar": ["Coxs Bazar", "Coxsbazar", "কক্সবাজার", "কক্স বাজার"],
    "Dhaka": ["Dacca", "ঢাকা"],
    "Mymensingh": ["ময়মনসিংহ", "মোমেনশাহী"],
    "Narayanganj": ["নারায়ণগঞ্জ", "নারায়নগঞ্জ"],
    "Sylhet": ["সিলেট", "শ্রীহট্ট"],
    "Rajshahi": ["রাজশাহী", "রাজসাহী"],
    "Khulna": ["খুলনা"],
    "Rangpur": ["রংপুর"],
    "Brahmanbaria": ["ব্রাহ্মণবাড়িয়া", "বি-বাড়িয়া", "B-Baria", "ব্রাহ্মনবাড়িয়া"],
    "Sunamganj": ["সুনামগঞ্জ"],
    "Habiganj": ["হবিগঞ্জ"],
    "Moulvibazar": ["মৌলভীবাজার", "মৌলভাবাজার"],
    "Chapainawabganj": ["চাঁপাইনবাবগঞ্জ", "নবাবগঞ্জ"],
    "Sirajganj": ["সিরাজগঞ্জ"],
    "Pabna": ["পাবনা"],
    "Tangail": ["টাঙ্গাইল"],
    "Gazipur": ["গাজীপুর", "গাজিপুর"],
    "Narsingdi": ["নরসিংদী", "নরসিংদি"],
    "Manikganj": ["মানিকগঞ্জ"],
    "Munshiganj": ["মুন্সীগঞ্জ", "মুন্সিগঞ্জ"],
    "Faridpur": ["ফরিদপুর"],
    "Kishoreganj": ["কিশোরগঞ্জ", "কিসোরগঞ্জ"],
}


def fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = resp.read().decode("utf-8")
        parsed = json.loads(data)
        if isinstance(parsed, list):
            for item in parsed:
                if isinstance(item, dict) and item.get("type") == "table" and "data" in item:
                    return item["data"]
        elif isinstance(parsed, dict):
            for k in ("data", "divisions", "districts", "upazilas"):
                if k in parsed and isinstance(parsed[k], list):
                    return parsed[k]
        return parsed


def build_locations():
    print("Fetching geocode dataset from GitHub nuhil/bangladesh-geocode...")
    divs_raw = fetch_json(DIVISIONS_URL)
    dists_raw = fetch_json(DISTRICTS_URL)
    upz_raw = fetch_json(UPAZILAS_URL)

    # Wrap in root key if raw structure is {"table": [...]}
    if isinstance(divs_raw, dict) and "data" in divs_raw:
        divs_raw = divs_raw["data"]
    if isinstance(dists_raw, dict) and "data" in dists_raw:
        dists_raw = dists_raw["data"]
    if isinstance(upz_raw, dict) and "data" in upz_raw:
        upz_raw = upz_raw["data"]

    locations = []
    # ID tracking: Divisions 1..10, Districts 101..164, Upazilas 1001..
    div_id_map = {}  # original_id -> new_id
    dist_id_map = {}

    # 1. Divisions
    for i, div in enumerate(divs_raw, start=1):
        orig_id = str(div.get("id", i))
        name_en = div.get("name", "").strip()
        name_bn = div.get("bn_name", "").strip()
        aliases = list(set([name_en, name_bn] + CUSTOM_ALIASES.get(name_en, [])))
        search_str = " ".join([name_bn, name_en] + aliases)
        st = search_key(search_str)

        div_id_map[orig_id] = i
        locations.append(
            {
                "id": i,
                "level": "division",
                "parent_id": None,
                "name_bn": name_bn,
                "name_en": name_en,
                "aliases": aliases,
                "search_text": st,
            }
        )

    # 2. Districts
    for j, dist in enumerate(dists_raw, start=101):
        orig_id = str(dist.get("id", j))
        name_en = dist.get("name", "").strip()
        name_bn = dist.get("bn_name", "").strip()
        div_orig = str(dist.get("division_id", ""))
        parent_id = div_id_map.get(div_orig)

        aliases = list(set([name_en, name_bn] + CUSTOM_ALIASES.get(name_en, [])))
        search_str = " ".join([name_bn, name_en] + aliases)
        st = search_key(search_str)

        dist_id_map[orig_id] = j
        locations.append(
            {
                "id": j,
                "level": "district",
                "parent_id": parent_id,
                "name_bn": name_bn,
                "name_en": name_en,
                "aliases": aliases,
                "search_text": st,
            }
        )

    # 3. Upazilas
    for k, upz in enumerate(upz_raw, start=1001):
        name_en = upz.get("name", "").strip()
        name_bn = upz.get("bn_name", "").strip()
        dist_orig = str(upz.get("district_id", ""))
        parent_id = dist_id_map.get(dist_orig)

        aliases = list(set([name_en, name_bn] + CUSTOM_ALIASES.get(name_en, [])))
        search_str = " ".join([name_bn, name_en] + aliases)
        st = search_key(search_str)

        locations.append(
            {
                "id": k,
                "level": "upazila",
                "parent_id": parent_id,
                "name_bn": name_bn,
                "name_en": name_en,
                "aliases": aliases,
                "search_text": st,
            }
        )

    print(f"Generated {len(locations)} locations:")
    div_count = sum(1 for loc in locations if loc["level"] == "division")
    dist_count = sum(1 for loc in locations if loc["level"] == "district")
    upz_count = sum(1 for loc in locations if loc["level"] == "upazila")
    print(f"  Divisions: {div_count}")
    print(f"  Districts: {dist_count}")
    print(f"  Upazilas: {upz_count}")

    output_path = Path(__file__).resolve().parent.parent / "app" / "seeds" / "bd_locations.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(locations, f, ensure_ascii=False, indent=2)

    print(f"Wrote {len(locations)} location records to {output_path}")


if __name__ == "__main__":
    build_locations()
