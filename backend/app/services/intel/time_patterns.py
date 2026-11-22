"""Time-pattern analysis service (§12.4).

Computes:
1. Per-person note histograms by month and weekday (peak month, peak weekday when notes >= 8).
2. Synchronous activity detection between persons (Jaccard >= 0.5, shared days >= 3, active days >= 4).
"""

from collections import Counter, defaultdict
from datetime import date
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.constants import (
    SYNC_ACTIVITY_JACCARD_THRESHOLD,
    SYNC_ACTIVITY_MIN_DAYS,
    SYNC_ACTIVITY_MIN_SHARED,
    TIME_PATTERN_MIN_NOTES,
)
from app.graph.store import GraphStore
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.schemas.intel import (
    PersonTimePattern,
    SyncActivityPair,
    TimePatternsResponse,
)
from app.services.intel.helpers import build_person_info

MONTH_NAMES: dict[int, tuple[str, str]] = {
    1: ("January", "জানুয়ারি"),
    2: ("February", "ফেব্রুয়ারি"),
    3: ("March", "মার্চ"),
    4: ("April", "এপ্রিল"),
    5: ("May", "মে"),
    6: ("June", "জুন"),
    7: ("July", "জুলাই"),
    8: ("August", "আগস্ট"),
    9: ("September", "সেপ্টেম্বর"),
    10: ("October", "অক্টোবর"),
    11: ("November", "নভেম্বর"),
    12: ("December", "ডিসেম্বর"),
}

WEEKDAY_NAMES: dict[int, tuple[str, str]] = {
    0: ("Monday", "সোমবার"),
    1: ("Tuesday", "মঙ্গলবার"),
    2: ("Wednesday", "বুধবার"),
    3: ("Thursday", "বৃহস্পতিবার"),
    4: ("Friday", "শুক্রবার"),
    5: ("Saturday", "শনিবার"),
    6: ("Sunday", "রবিবার"),
}


def compute_person_time_pattern(
    person_id: uuid.UUID,
    db: Session,
    person: Person | None = None,
) -> PersonTimePattern:
    """Compute note histogram by month and weekday for a specific person (§12.4)."""
    if not person:
        person = db.query(Person).filter(Person.id == person_id).first()

    name = person.full_name if person else "Unknown Person"

    notes = (
        db.query(Note.created_at)
        .filter(Note.person_id == person_id, Note.deleted_at.is_(None))
        .all()
    )

    total_notes = len(notes)
    month_counts: dict[int, int] = defaultdict(int)
    weekday_counts: dict[int, int] = defaultdict(int)

    for (created_at,) in notes:
        if created_at:
            month_counts[created_at.month] += 1
            weekday_counts[created_at.weekday()] += 1

    has_data = total_notes >= TIME_PATTERN_MIN_NOTES

    peak_month = None
    peak_month_en = None
    peak_month_bn = None
    if has_data and month_counts:
        # Highest frequency month
        peak_month = max(month_counts.keys(), key=lambda m: (month_counts[m], -m))
        peak_month_en, peak_month_bn = MONTH_NAMES.get(peak_month, (None, None))

    peak_weekday = None
    peak_weekday_en = None
    peak_weekday_bn = None
    if has_data and weekday_counts:
        # Highest frequency weekday
        peak_weekday = max(weekday_counts.keys(), key=lambda w: (weekday_counts[w], -w))
        peak_weekday_en, peak_weekday_bn = WEEKDAY_NAMES.get(peak_weekday, (None, None))

    return PersonTimePattern(
        person_id=person_id,
        person_name=name,
        total_notes=total_notes,
        peak_month=peak_month,
        peak_month_name=peak_month_en,
        peak_month_name_bn=peak_month_bn,
        peak_weekday=peak_weekday,
        peak_weekday_name=peak_weekday_en,
        peak_weekday_name_bn=peak_weekday_bn,
        notes_by_month=dict(month_counts),
        notes_by_weekday=dict(weekday_counts),
        has_sufficient_data=has_data,
    )


def compute_time_patterns(
    db: Session,
    store: GraphStore,
    person_id: uuid.UUID | None = None,
) -> TimePatternsResponse:
    """Compute time patterns and synchronous activity pairs (§12.4)."""
    # 1. Person time patterns
    person_patterns: list[PersonTimePattern] = []

    if person_id:
        p = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
        if p:
            person_patterns.append(compute_person_time_pattern(person_id, db, person=p))
    else:
        # Get persons with notes
        # Find persons with at least TIME_PATTERN_MIN_NOTES notes
        candidate_ids = (
            db.query(Note.person_id)
            .filter(Note.deleted_at.is_(None))
            .group_by(Note.person_id)
            .having(Note.person_id.is_not(None))
            .all()
        )
        persons_map = {
            p.id: p
            for p in db.query(Person)
            .filter(
                Person.id.in_([c[0] for c in candidate_ids]),
                Person.deleted_at.is_(None),
            )
            .all()
        }

        for (cand_id,) in candidate_ids:
            if cand_id in persons_map:
                pattern = compute_person_time_pattern(cand_id, db, person=persons_map[cand_id])
                if pattern.has_sufficient_data:
                    person_patterns.append(pattern)

        person_patterns.sort(key=lambda pt: pt.total_notes, reverse=True)

    # 2. Synchronous Activity Detection
    # Bucket notes by calendar day per person:
    # (note target and mentioned persons count as active that day)
    notes_rows = (
        db.query(Note.id, Note.person_id, Note.created_at)
        .filter(Note.deleted_at.is_(None))
        .all()
    )

    note_dates: dict[uuid.UUID, str] = {}
    active_days: dict[uuid.UUID, set[str]] = defaultdict(set)

    for nid, pid, created_at in notes_rows:
        if created_at and pid:
            d_str = created_at.date().isoformat()
            note_dates[nid] = d_str
            active_days[pid].add(d_str)

    # Mentioned persons
    mentions_rows = (
        db.query(NoteMention.note_id, NoteMention.person_id)
        .join(Note, NoteMention.note_id == Note.id)
        .filter(Note.deleted_at.is_(None))
        .all()
    )

    for nid, pid in mentions_rows:
        if nid in note_dates and pid:
            active_days[pid].add(note_dates[nid])

    # Filter persons with active days >= SYNC_ACTIVITY_MIN_DAYS
    active_persons = {
        pid: days
        for pid, days in active_days.items()
        if len(days) >= SYNC_ACTIVITY_MIN_DAYS
    }

    # Query persons details for alert info
    all_needed_pids = set(active_persons.keys())
    db_persons: dict[str, Person] = {}
    if all_needed_pids:
        rows = db.query(Person).filter(Person.id.in_(all_needed_pids)).all()
        db_persons = {str(p.id): p for p in rows}

    sync_pairs: list[SyncActivityPair] = []

    active_pids_list = sorted(active_persons.keys())
    n_active = len(active_pids_list)

    for i in range(n_active):
        p_a = active_pids_list[i]
        # If filtering by person_id, at least one of the pair must match person_id
        if person_id and p_a != person_id:
            # We will handle when p_a == person_id, or check against person_id
            pass

        days_a = active_persons[p_a]

        for j in range(i + 1, n_active):
            p_b = active_pids_list[j]

            if person_id and (p_a != person_id and p_b != person_id):
                continue

            days_b = active_persons[p_b]

            shared = days_a.intersection(days_b)
            shared_count = len(shared)
            if shared_count < SYNC_ACTIVITY_MIN_SHARED:
                continue

            union = days_a.union(days_b)
            jaccard = round(len(shared) / len(union), 4)

            if jaccard >= SYNC_ACTIVITY_JACCARD_THRESHOLD:
                # Score = jaccard * min(shared, 10) / 10
                score = round(jaccard * min(shared_count, 10) / 10.0, 4)

                pair = SyncActivityPair(
                    person_a=build_person_info(str(p_a), store, db_persons),
                    person_b=build_person_info(str(p_b), store, db_persons),
                    days_a_count=len(days_a),
                    days_b_count=len(days_b),
                    shared_days_count=shared_count,
                    jaccard=jaccard,
                    score=score,
                    shared_dates=sorted(list(shared)),
                )
                sync_pairs.append(pair)

    sync_pairs.sort(key=lambda sp: (sp.score, sp.shared_days_count), reverse=True)

    return TimePatternsResponse(
        person_patterns=person_patterns,
        sync_activity_pairs=sync_pairs,
    )
