import argparse
import random
import time

import psycopg

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.models.location import Location
from app.utils.bn_text import search_key
from app.utils.uuid7 import uuid7

FIRST_NAMES_BN = [
    "মুহাম্মদ",
    "মো",
    "আব্দুল",
    "তানভীর",
    "আরিফ",
    "সাকিব",
    "রাকিব",
    "কামাল",
    "জামাল",
    "হাসান",
    "হোসেন",
    "মাহমুদ",
    "নাসির",
    "রেজাউল",
    "ফাতেমা",
    "আয়েশা",
    "রোকেয়া",
    "তাসনিম",
    "নুসরাত",
    "মেহজাবিন",
    "ফারহানা",
    "সানজিদা",
    "সালমা",
    "শিরিন",
    "নাসরিন",
    "ইয়াসমিন",
]

LAST_NAMES_BN = [
    "আহমেদ",
    "রহমান",
    "হোসেন",
    "খান",
    "চৌধুরী",
    "হক",
    "ইসলাম",
    "তালুকদার",
    "মিয়া",
    "শিকদার",
    "ভূঁইয়া",
    "সরকার",
    "আলী",
    "শেখ",
]

OCCUPATIONS_BN = [
    "ব্যবসায়ী",
    "শিক্ষক",
    "ডাক্তার",
    "প্রকৌশলী",
    "আইনজীবী",
    "ব্যাংকার",
    "সাংবাদিক",
    "কৃষক",
    "ছাত্র",
    "সরকারি কর্মকর্তা",
    "রাজনীতিবিদ",
    "সমাজসেবক",
    "দোকানদার",
    "গবেষক",
]

GENDERS = ["male", "male", "female", "female", "other", "unknown"]


def generate_persons_batch(count: int = 10000) -> None:
    """Generate and insert synthetic persons into database in bulk (§17.2, DoD)."""
    settings = get_settings()
    db = SessionLocal()
    try:
        # Load upazilas with parent relations
        upazilas = (
            db.query(Location.id, Location.parent_id, Location.name_bn)
            .filter(Location.level == "upazila")
            .all()
        )
        districts = {
            r[0]: (r[1], r[2])
            for r in db.query(Location.id, Location.parent_id, Location.name_bn)
            .filter(Location.level == "district")
            .all()
        }
        divisions = {
            r[0]: r[1]
            for r in db.query(Location.id, Location.name_bn)
            .filter(Location.level == "division")
            .all()
        }
    finally:
        db.close()

    if not upazilas:
        print("Error: Locations not seeded. Run 'python -m app.cli seed' first.")
        return

    print(f"Generating {count} demo persons...")
    start_time = time.time()

    random.seed(42)  # Deterministic generation
    rows = []

    for _i in range(count):
        fn = random.choice(FIRST_NAMES_BN)
        ln = random.choice(LAST_NAMES_BN)
        full_name = f"{fn} {ln}"
        surname = ln
        nickname = fn if random.random() < 0.3 else None
        gender = random.choice(GENDERS)

        # Phone numbers
        phones = []
        if random.random() < 0.85:
            num = f"+88017{random.randint(10000000, 99999999)}"
            phones.append(num)
            if random.random() < 0.15:
                num2 = f"+88018{random.randint(10000000, 99999999)}"
                phones.append(num2)

        occupation = random.choice(OCCUPATIONS_BN) if random.random() < 0.75 else None
        birth_year = random.randint(1955, 2005) if random.random() < 0.80 else None
        address_detail = (
            f"বাড়ি নং {random.randint(1, 150)}, রোড {random.randint(1, 30)}"
            if random.random() < 0.4
            else None
        )

        # Location
        upz = random.choice(upazilas)
        upz_id = upz[0]
        dist_id = upz[1]
        div_id = districts.get(dist_id, (None, None))[0] if dist_id else None

        upz_name = upz[2]
        dist_name = districts.get(dist_id, (None, None, ""))[1] if dist_id else None
        div_name = divisions.get(div_id) if div_id else None

        para_village = f"গ্রাম/পাড়া {random.randint(1, 20)}" if random.random() < 0.5 else None

        # Precompute search_text
        parts = [full_name]
        for p in (
            surname,
            nickname,
            occupation,
            address_detail,
            para_village,
            div_name,
            dist_name,
            upz_name,
        ):
            if p:
                parts.append(p)
        st = search_key(" ".join(parts))

        row_id = uuid7()
        rows.append(
            (
                str(row_id),
                full_name,
                surname,
                nickname,
                gender,
                phones,
                None,  # photo_key
                None,  # photo_thumb_key
                occupation,
                birth_year,
                address_detail,
                div_id,
                dist_id,
                upz_id,
                para_village,
                False,  # is_self
                None,  # merged_into_id
                st,
            )
        )

    gen_time = time.time() - start_time
    print(f"Data generated in {gen_time:.2f}s. Inserting into PostgreSQL...")

    insert_start = time.time()
    db_url = settings.DATABASE_URL
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            # Batch copy / insert using COPY or executemany
            # Using executemany with unnest / execute_batch or COPY
            # In psycopg 3, cur.copy is the fastest bulk mechanism
            with cur.copy(
                """
                COPY persons (
                    id, full_name, surname, nickname, gender, phones,
                    photo_key, photo_thumb_key, occupation, birth_year,
                    address_detail, division_id, district_id, upazila_id,
                    para_village, is_self, merged_into_id, search_text
                ) FROM STDIN
                """
            ) as copy:
                for row in rows:
                    copy.write_row(row)
        conn.commit()

    total_time = time.time() - start_time
    insert_time = time.time() - insert_start
    print(
        f"Successfully inserted {count} persons in {insert_time:.2f}s (Total: {total_time:.2f}s)."
    )
    assert total_time < 60.0, f"Demo seed exceeded 60s target: {total_time:.2f}s"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed demo persons dataset")
    parser.add_argument(
        "--count", type=int, default=10000, help="Number of persons to seed (default: 10000)"
    )
    args = parser.parse_args()
    generate_persons_batch(args.count)
