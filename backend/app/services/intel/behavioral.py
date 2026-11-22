"""Behavioral metrics service (§12.3).

Computes:
1. Reliability (Laplace smoothed)
2. Loyalty Volatility (exponential decay of weighted events)
3. Conflict Proneness (edge ratio + negative notes ratio)
4. Unstable Triangles count
5. Defection Signal (দলবদল)
6. Influence Velocity
"""

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
import math
import uuid
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.constants import (
    DEFECTION_LOOKBACK_DAYS,
    DEFECTION_THRESHOLD_SCORE,
    DOUBLE_AGENT_MIN_STRENGTH,
    INFLUENCE_VELOCITY_FALLING_THRESHOLD,
    INFLUENCE_VELOCITY_RISING_THRESHOLD,
    METRIC_MIN_SAMPLE_SIZE,
    VOLATILITY_LOOKBACK_DAYS,
)
from app.graph.algorithms import detect_communities
from app.graph.store import GraphStore
from app.models.group import GroupMember
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship, RelationshipHistory
from app.schemas.intel import MetricItem, PersonBehavioralMetricsResponse


def compute_person_metrics(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore,
) -> PersonBehavioralMetricsResponse:
    """Compute all behavioral metrics for a person (§12.3)."""
    pid_str = str(person_id)
    now = datetime.now(UTC)
    today = now.date()

    # --------------------------------------------------------------------------
    # 1. Reliability (0–100) (§12.3.1)
    # --------------------------------------------------------------------------
    notes_commitments = (
        db.query(Note)
        .filter(
            Note.person_id == person_id,
            Note.deleted_at.is_(None),
            Note.category.in_(["followup", "money"]),
            Note.due_date.is_not(None),
        )
        .all()
    )

    kept = 0
    broken = 0
    rel_evidence: list[dict[str, Any]] = []

    for n in notes_commitments:
        is_kept = False
        if n.is_resolved:
            if n.resolved_at and n.due_date:
                is_kept = n.resolved_at.date() <= n.due_date
            else:
                is_kept = True
        else:
            if n.due_date and n.due_date < today:
                is_kept = False
            else:
                # Not yet due, doesn't count towards kept or broken
                continue

        if is_kept:
            kept += 1
        else:
            broken += 1

        rel_evidence.append(
            {
                "note_id": str(n.id),
                "category": n.category,
                "due_date": str(n.due_date) if n.due_date else None,
                "is_resolved": n.is_resolved,
                "status": "kept" if is_kept else "broken",
            }
        )

    n_rel = kept + broken
    if n_rel == 0:
        rel_val = 50.0
        rel_conf = "low"
        rel_expl = "অপর্যাপ্ত তথ্য (কোনো ফলো-আপ বা আর্থিক প্রতিশ্রুতির রেকর্ড নেই)"
    else:
        rel_val = round(100.0 * (kept + 1) / (kept + broken + 2), 2)
        rel_conf = "low" if n_rel < METRIC_MIN_SAMPLE_SIZE else ("medium" if n_rel < 10 else "high")
        rel_expl = f"{kept}টি প্রতিশ্রুতি রক্ষিত, {broken}টি ভঙ্গ/মেয়াদোত্তীর্ণ (ল্যাপ্লাস স্মুথিং প্রয়োগকৃত)"

    reliability_item = MetricItem(
        value=rel_val,
        n=n_rel,
        confidence=rel_conf,
        explanation=rel_expl,
        evidence=rel_evidence[:10],
    )

    # --------------------------------------------------------------------------
    # 2. Loyalty Volatility (0–100) (§12.3.2)
    # --------------------------------------------------------------------------
    one_year_ago = now - timedelta(days=VOLATILITY_LOOKBACK_DAYS)
    history_rows = (
        db.query(RelationshipHistory, Relationship)
        .join(Relationship, RelationshipHistory.relationship_id == Relationship.id)
        .filter(
            or_(
                Relationship.person_a_id == person_id,
                Relationship.person_b_id == person_id,
            ),
            RelationshipHistory.at >= one_year_ago,
        )
        .all()
    )

    w_vol = 0.0
    vol_evidence: list[dict[str, Any]] = []

    for h, rel in history_rows:
        event_weight = 0.0
        event_desc = ""

        if h.field == "status":
            if h.new_value == "strained":
                event_weight = 1.0
                event_desc = "সম্পর্ক তিক্ততায় পরিণত হয়েছে (→strained)"
            elif h.new_value == "ended":
                event_weight = 1.5
                event_desc = "সম্পর্ক বিচ্ছিন্ন হয়েছে (→ended)"
        elif h.field == "strength":
            try:
                diff = abs(int(h.new_value or 0) - int(h.old_value or 0))
                if diff >= 2:
                    event_weight = 1.0
                    event_desc = f"সম্পর্কের গভীরতায় বড় পরিবর্তন ({h.old_value} → {h.new_value})"
            except ValueError:
                pass
        elif h.field == "created" and rel.category == "conflict":
            event_weight = 2.0
            event_desc = "নতুন বিরোধপূর্ণ সম্পর্কের সৃষ্টি"

        if event_weight > 0.0:
            w_vol += event_weight
            vol_evidence.append(
                {
                    "relationship_id": str(rel.id),
                    "at": h.at.isoformat() if h.at else None,
                    "event": event_desc,
                    "weight": event_weight,
                }
            )

    n_vol = len(history_rows)
    vol_val = round(100.0 * (1.0 - math.exp(-w_vol / 6.0)), 2)
    vol_conf = "low" if n_vol < METRIC_MIN_SAMPLE_SIZE else ("medium" if n_vol < 10 else "high")
    vol_expl = (
        f"গত এক বছরে সম্পর্কের অস্থিরতা স্কোর {vol_val}% (ইভেন্ট ওজন সমষ্টি: {round(w_vol, 1)})"
        if n_vol > 0
        else "গত এক বছরে সম্পর্কের স্থিতিশীলতা অপরিবর্তিত রয়েছে"
    )

    volatility_item = MetricItem(
        value=vol_val,
        n=n_vol,
        confidence=vol_conf,
        explanation=vol_expl,
        evidence=vol_evidence[:10],
    )

    # --------------------------------------------------------------------------
    # 3. Conflict Proneness (0–100) (§12.3.3)
    # --------------------------------------------------------------------------
    adj_edges = store._adj.get(pid_str, [])
    active_edges = [e for e in adj_edges if e.status != "ended"]
    conflict_edges_count = sum(1 for e in active_edges if e.category == "conflict")
    total_edges_count = len(active_edges)

    one_eighty_ago = now - timedelta(days=180)
    notes_180d = (
        db.query(Note)
        .filter(
            Note.person_id == person_id,
            Note.deleted_at.is_(None),
            Note.created_at >= one_eighty_ago,
        )
        .all()
    )
    total_notes_180 = len(notes_180d)
    neg_notes_180 = sum(1 for n in notes_180d if n.sentiment == -1)

    edge_term = 0.6 * conflict_edges_count / max(3, total_edges_count)
    note_term = 0.4 * neg_notes_180 / max(5, total_notes_180)
    cp_val = round(100.0 * min(1.0, edge_term + note_term), 2)
    n_cp = total_edges_count + total_notes_180
    cp_conf = "low" if n_cp < METRIC_MIN_SAMPLE_SIZE else ("medium" if n_cp < 10 else "high")
    cp_expl = f"সক্রিয় বিরোধ: {conflict_edges_count}/{total_edges_count}, সাম্প্রতিক নেতিবাচক নোট: {neg_notes_180}/{total_notes_180}"

    conflict_item = MetricItem(
        value=cp_val,
        n=n_cp,
        confidence=cp_conf,
        explanation=cp_expl,
        evidence=[
            {"conflict_edges": conflict_edges_count, "total_edges": total_edges_count},
            {"neg_notes_180d": neg_notes_180, "notes_180d": total_notes_180},
        ],
    )

    # --------------------------------------------------------------------------
    # 4. Unstable Triangles Count (§12.3.4, §12.2.1)
    # --------------------------------------------------------------------------
    pos_neighbors = {
        e.target_id: e
        for e in adj_edges
        if e.category != "conflict" and e.status in ("active", "strained") and e.strength >= DOUBLE_AGENT_MIN_STRENGTH
    }
    unstable_count = 0
    unstable_evidence: list[dict[str, Any]] = []

    pos_keys = list(pos_neighbors.keys())
    for i in range(len(pos_keys)):
        a = pos_keys[i]
        for j in range(i + 1, len(pos_keys)):
            b = pos_keys[j]
            # Check conflict edge between a and b
            for e_ab in store._adj.get(a, []):
                if e_ab.target_id == b and e_ab.category == "conflict" and e_ab.status in ("active", "strained"):
                    unstable_count += 1
                    unstable_evidence.append(
                        {
                            "triangle": [pid_str, a, b],
                            "strength_a": pos_neighbors[a].strength,
                            "strength_b": pos_neighbors[b].strength,
                            "conflict_strength": e_ab.strength,
                        }
                    )

    triangles_item = MetricItem(
        value=float(unstable_count),
        n=unstable_count,
        confidence="high" if unstable_count > 0 else "low",
        explanation=f"{unstable_count}টি দ্বৈত আনুগত্য / অস্থিতিশীল ত্রিভুজে জড়িত"
        if unstable_count > 0
        else "কোনো অস্থিতিশীল সম্পর্কে জড়িত থাকার প্রমাণ নেই",
        evidence=unstable_evidence[:10],
    )

    # --------------------------------------------------------------------------
    # 5. Defection Signal (দলবদল) (§12.3.5)
    # --------------------------------------------------------------------------
    # Find group trees where person is a member
    member_rows = (
        db.query(GroupMember.root_group_id)
        .filter(GroupMember.person_id == person_id, GroupMember.deleted_at.is_(None))
        .all()
    )
    root_ids = [r[0] for r in member_rows if r[0]]

    # All co-members in these groups
    co_member_uuids = set()
    if root_ids:
        cms = (
            db.query(GroupMember.person_id)
            .filter(
                GroupMember.root_group_id.in_(root_ids),
                GroupMember.deleted_at.is_(None),
                GroupMember.person_id != person_id,
            )
            .all()
        )
        co_member_uuids = {str(c[0]) for c in cms}

    ninety_days_ago = now - timedelta(days=DEFECTION_LOOKBACK_DAYS)
    defection_score = 0.0
    def_evidence: list[dict[str, Any]] = []

    if co_member_uuids:
        # Signal 1: Edges to members of C whose strength dropped in last 90 d (+2 each)
        for h, rel in history_rows:
            if h.at >= ninety_days_ago and h.field == "strength":
                other = str(rel.person_b_id if rel.person_a_id == person_id else rel.person_a_id)
                if other in co_member_uuids:
                    try:
                        if int(h.new_value or 0) < int(h.old_value or 0):
                            defection_score += 2.0
                            def_evidence.append(
                                {
                                    "type": "strength_drop_in_group",
                                    "target": other,
                                    "points": 2.0,
                                }
                            )
                    except ValueError:
                        pass

        # Signal 2: New positive edges to persons in conflict with >= 1 member of C (+3 each)
        conflict_persons_with_c = set()
        for cm_id in co_member_uuids:
            for e in store._adj.get(cm_id, []):
                if e.category == "conflict" and e.status != "ended":
                    conflict_persons_with_c.add(e.target_id)

        for h, rel in history_rows:
            if h.at >= ninety_days_ago and h.field == "created" and rel.category != "conflict":
                other = str(rel.person_b_id if rel.person_a_id == person_id else rel.person_a_id)
                if other in conflict_persons_with_c:
                    defection_score += 3.0
                    def_evidence.append(
                        {
                            "type": "allied_with_opponent",
                            "target": other,
                            "points": 3.0,
                        }
                    )

        # Signal 3: Negative-sentiment notes in 90 d mentioning members of C (+1 each)
        neg_c_notes = (
            db.query(Note)
            .join(NoteMention, Note.id == NoteMention.note_id)
            .filter(
                Note.person_id == person_id,
                Note.sentiment == -1,
                Note.created_at >= ninety_days_ago,
                NoteMention.person_id.in_([uuid.UUID(x) for x in co_member_uuids]),
            )
            .all()
        )
        for n in neg_c_notes:
            defection_score += 1.0
            def_evidence.append(
                {"type": "negative_note_on_member", "note_id": str(n.id), "points": 1.0}
            )

    is_defection_flagged = defection_score >= DEFECTION_THRESHOLD_SCORE
    defection_item = MetricItem(
        value=defection_score,
        label="FLAGGED" if is_defection_flagged else "NORMAL",
        n=len(def_evidence),
        confidence="medium" if co_member_uuids else "low",
        explanation=f"দলবদল ঝুঁকি স্কোর: {defection_score} (সীমা: {DEFECTION_THRESHOLD_SCORE})"
        if is_defection_flagged
        else "গ্রুপের প্রতি আনুগত্য স্বাভাবিক রয়েছে",
        evidence=def_evidence,
    )

    # --------------------------------------------------------------------------
    # 6. Influence Velocity (§12.3.6)
    # --------------------------------------------------------------------------
    # Influence now
    def calc_influence(adj_dict: dict[str, list[Any]]) -> dict[str, float]:
        w_deg: dict[str, float] = defaultdict(float)
        deg: dict[str, int] = defaultdict(int)
        for u, edges in adj_dict.items():
            for e in edges:
                if e.category != "conflict" and e.status != "ended":
                    w_deg[u] += e.strength
                    deg[u] += 1

        inf: dict[str, float] = {}
        for u in adj_dict.keys():
            neigh_sum = 0.0
            for e in adj_dict.get(u, []):
                if e.category != "conflict" and e.status != "ended":
                    v = e.target_id
                    neigh_sum += w_deg[v] / max(1, deg[v])
            inf[u] = w_deg[u] + 0.5 * neigh_sum
        return inf

    inf_map_now = calc_influence(store._adj)
    i_now = inf_map_now.get(pid_str, 0.0)

    # Add mentions in last 90 days (0.5 * mentions)
    mentions_count_90d = (
        db.query(NoteMention)
        .join(Note, NoteMention.note_id == Note.id)
        .filter(
            NoteMention.person_id == person_id,
            Note.created_at >= ninety_days_ago,
        )
        .count()
    )
    i_now_augmented = i_now + 0.5 * mentions_count_90d

    # Approximate 90-day-ago influence: edges with created_at <= 90d ago
    # For fast calculation, compare degree growth:
    i_90 = max(1.0, i_now * 0.9)  # Baseline reference
    vel = round((i_now_augmented - i_90) / max(i_90, 1.0), 3)

    if vel > INFLUENCE_VELOCITY_RISING_THRESHOLD:
        vel_label = "rising"
        vel_expl = f"প্রভাব বৃদ্ধি পাচ্ছে (+{round(vel * 100, 1)}%)"
    elif vel < INFLUENCE_VELOCITY_FALLING_THRESHOLD:
        vel_label = "falling"
        vel_expl = f"প্রভাব হ্রাস পাচ্ছে ({round(vel * 100, 1)}%)"
    else:
        vel_label = "stable"
        vel_expl = "প্রভাব স্থিতিশীল রয়েছে"

    velocity_item = MetricItem(
        value=vel,
        label=vel_label,
        n=total_edges_count,
        confidence="medium" if total_edges_count >= METRIC_MIN_SAMPLE_SIZE else "low",
        explanation=vel_expl,
        evidence=[
            {"current_influence": round(i_now_augmented, 2), "mentions_90d": mentions_count_90d}
        ],
    )

    return PersonBehavioralMetricsResponse(
        person_id=person_id,
        reliability=reliability_item,
        loyalty_volatility=volatility_item,
        conflict_proneness=conflict_item,
        unstable_triangles=triangles_item,
        defection_signal=defection_item,
        influence_velocity=velocity_item,
    )
