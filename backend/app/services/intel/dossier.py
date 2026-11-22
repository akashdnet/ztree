"""Evidence-backed Dossier service (rule-based, no LLM) (§12.5).

Produces structured, 6-section intelligence dossier for a person:
1. Overview (name, location, occupation, institutions, degree, top 5 connections).
2. Relationships (counts per category, strained/ended, conflicts).
3. Behavior (reliability, volatility, conflict proneness, unstable triangles, defection, influence velocity).
4. Notes highlights (urgent/important unresolved, money summary, negative notes).
5. Alerts (double agent, unstable triangles, defection signal, stress cluster).
6. Open follow-ups (overdue, due soon).

All statements carry explicit evidence links ({kind, id, snippet, metadata}).
Cached in `dossier_cache` by SHA1(sync_seqs + neighbor edge count + algo_version).
"""

from datetime import UTC, datetime, timedelta
import hashlib
from typing import Any, Protocol
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.graph.store import GraphStore
from app.models.dossier import DossierCache
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note, NoteMention
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.intel import (
    DossierEvidence,
    DossierResponse,
    DossierSection,
    DossierStatement,
)
from app.services.intel.behavioral import compute_person_metrics
from app.services.intel.clusters import compute_stress_clusters


class DossierContext:
    """Execution context passed to dossier generators."""

    def __init__(self, db: Session, store: GraphStore, lang: str = "bn"):
        self.db = db
        self.store = store
        self.lang = lang


class DossierGenerator(Protocol):
    """Protocol for dossier generators (§12.5)."""

    version: int

    def generate(self, person_id: uuid.UUID, ctx: DossierContext) -> DossierResponse:
        ...


def compute_dossier_input_hash(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore,
    algo_version: int,
) -> str:
    """Compute deterministic SHA1 input hash from max sync sequences and graph topology (§12.5)."""
    p_seq = (
        db.execute(select(Person.sync_seq).where(Person.id == person_id)).scalar_one_or_none()
        or 0
    )

    note_seq = (
        db.execute(
            select(func.max(Note.sync_seq)).where(
                or_(
                    Note.person_id == person_id,
                    Note.id.in_(
                        select(NoteMention.note_id).where(NoteMention.person_id == person_id)
                    ),
                )
            )
        ).scalar_one_or_none()
        or 0
    )

    rel_seq = (
        db.execute(
            select(func.max(Relationship.sync_seq)).where(
                or_(
                    Relationship.person_a_id == person_id,
                    Relationship.person_b_id == person_id,
                )
            )
        ).scalar_one_or_none()
        or 0
    )

    inst_seq = (
        db.execute(
            select(func.max(PersonInstitution.sync_seq)).where(
                PersonInstitution.person_id == person_id
            )
        ).scalar_one_or_none()
        or 0
    )

    pid_str = str(person_id)
    adj_edges = store._adj.get(pid_str, [])
    neighbor_edge_sum = sum(len(store._adj.get(e.target_id, [])) for e in adj_edges)

    raw = f"{p_seq}:{note_seq}:{rel_seq}:{inst_seq}:{neighbor_edge_sum}:{len(adj_edges)}:{algo_version}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


class RuleBasedDossier:
    """Rule-based, evidence-backed dossier generator (§12.5)."""

    version: int = 1

    def generate(self, person_id: uuid.UUID, ctx: DossierContext) -> DossierResponse:
        db = ctx.db
        store = ctx.store
        pid_str = str(person_id)

        person = db.query(Person).filter(Person.id == person_id, Person.deleted_at.is_(None)).first()
        if not person:
            raise NotFoundError("Person not found", code="person_not_found")

        now = datetime.now(UTC)
        today = now.date()
        sections: list[DossierSection] = []

        # ======================================================================
        # 1. Overview Section
        # ======================================================================
        overview_statements: list[DossierStatement] = []

        # 1.1 Identity & Location
        loc_parts = [
            person.para_village,
            person.upazila_name,
            person.district_name,
            person.division_name,
            person.address_detail,
        ]
        loc_str = ", ".join(p for p in loc_parts if p) or "অনির্দিষ্ট এলাকা (Unknown Location)"
        occ_str = person.occupation or "পেশা উল্লেখ নেই (Occupation not specified)"
        overview_statements.append(
            DossierStatement(
                key="identity_location",
                text_en=f"{person.full_name} works as '{occ_str}' based in {loc_str}.",
                text_bn=f"{person.full_name}, পেশা: '{occ_str}', অবস্থান: {loc_str}।",
                evidence=[
                    DossierEvidence(
                        kind="person",
                        id=str(person.id),
                        snippet=f"{person.full_name} | {occ_str} | {loc_str}",
                        metadata={"occupation": person.occupation, "location": loc_str},
                    )
                ],
            )
        )

        # 1.2 Institutions
        inst_rows = (
            db.query(PersonInstitution, Institution)
            .join(Institution, PersonInstitution.institution_id == Institution.id)
            .filter(PersonInstitution.person_id == person_id, PersonInstitution.deleted_at.is_(None))
            .all()
        )
        if inst_rows:
            inst_snippets = []
            inst_evidence = []
            for pi, inst in inst_rows:
                desig_str = f" ({pi.designation})" if pi.designation else ""
                inst_snippets.append(f"{inst.name}{desig_str}")
                inst_evidence.append(
                    DossierEvidence(
                        kind="institution",
                        id=str(inst.id),
                        snippet=f"{inst.name}{desig_str}",
                        metadata={"designation": pi.designation, "type": inst.type},
                    )
                )
            overview_statements.append(
                DossierStatement(
                    key="institutions",
                    text_en=f"Affiliated with {len(inst_rows)} institution(s): {', '.join(inst_snippets)}.",
                    text_bn=f"{len(inst_rows)}টি প্রতিষ্ঠানের সাথে সম্পৃক্ত: {', '.join(inst_snippets)}।",
                    evidence=inst_evidence,
                )
            )
        else:
            overview_statements.append(
                DossierStatement(
                    key="institutions_none",
                    text_en="No institutional affiliations currently recorded.",
                    text_bn="বর্তমানে কোনো প্রাতিষ্ঠানিক সম্পৃক্ততার তথ্য নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="person",
                            id=str(person.id),
                            snippet="No institution records",
                        )
                    ],
                )
            )

        # 1.3 Degree and Top Connections
        adj_edges = store._adj.get(pid_str, [])
        active_edges = [e for e in adj_edges if e.status != "ended"]
        top_5_edges = sorted(active_edges, key=lambda e: e.strength, reverse=True)[:5]

        top_conn_evidence: list[DossierEvidence] = []
        top_conn_names = []
        for e in top_5_edges:
            n_node = store._nodes.get(e.target_id)
            target_name = n_node.full_name if n_node else "Unknown"
            top_conn_names.append(f"{target_name} ({e.type_code}, শক্তি {e.strength})")
            top_conn_evidence.append(
                DossierEvidence(
                    kind="relationship",
                    id=e.rel_id,
                    snippet=f"{target_name} ({e.type_code}, শক্তি {e.strength})",
                    metadata={"target_id": e.target_id, "type_code": e.type_code, "strength": e.strength},
                )
            )

        if top_conn_evidence:
            overview_statements.append(
                DossierStatement(
                    key="network_degree",
                    text_en=f"Total network degree: {len(adj_edges)} ({len(active_edges)} active). Top connections: {', '.join(top_conn_names)}.",
                    text_bn=f"মোট নেটওয়ার্ক ডিগ্রি: {len(adj_edges)} ({len(active_edges)}টি সক্রিয়)। শীর্ষ সংযোগ: {', '.join(top_conn_names)}।",
                    evidence=top_conn_evidence,
                )
            )
        else:
            overview_statements.append(
                DossierStatement(
                    key="network_degree_none",
                    text_en="No active network connections found.",
                    text_bn="কোনো সক্রিয় নেটওয়ার্ক সংযোগ নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="person",
                            id=str(person.id),
                            snippet="Zero active graph edges",
                        )
                    ],
                )
            )

        sections.append(
            DossierSection(
                key="overview",
                title_en="Overview & Identity",
                title_bn="পরিচয় ও সাধারণ বিবরণ",
                statements=overview_statements,
            )
        )

        # ======================================================================
        # 2. Relationships Section
        # ======================================================================
        rel_statements: list[DossierStatement] = []

        # Category counts
        cat_counts: dict[str, int] = {}
        strained_or_ended = []
        conflicts = []

        for e in adj_edges:
            cat_counts[e.category] = cat_counts.get(e.category, 0) + 1
            if e.status in ("strained", "ended"):
                strained_or_ended.append(e)
            if e.category == "conflict" and e.status != "ended":
                conflicts.append(e)

        cat_summary_str = ", ".join(f"{cat}: {cnt}" for cat, cnt in sorted(cat_counts.items())) or "None"
        rel_statements.append(
            DossierStatement(
                key="relationship_counts",
                text_en=f"Total relationships breakdown: {cat_summary_str}.",
                text_bn=f"সম্পর্কের ধরন বিশ্লেষণ: {cat_summary_str}।",
                evidence=[
                    DossierEvidence(
                        kind="relationship",
                        snippet=f"Total edges: {len(adj_edges)}",
                        metadata=cat_counts,
                    )
                ],
            )
        )

        # Strained or ended
        if strained_or_ended:
            strained_ev = []
            strained_names = []
            for e in strained_or_ended:
                n_node = store._nodes.get(e.target_id)
                t_name = n_node.full_name if n_node else "Unknown"
                strained_names.append(f"{t_name} ({e.status})")
                strained_ev.append(
                    DossierEvidence(
                        kind="relationship",
                        id=e.rel_id,
                        snippet=f"{t_name} ({e.type_code}) -> {e.status}",
                        metadata={"status": e.status},
                    )
                )
            rel_statements.append(
                DossierStatement(
                    key="strained_ended_relationships",
                    text_en=f"Strained or terminated relationships ({len(strained_or_ended)}): {', '.join(strained_names)}.",
                    text_bn=f"তিক্ত বা বিচ্ছিন্ন সম্পর্ক ({len(strained_or_ended)}টি): {', '.join(strained_names)}।",
                    evidence=strained_ev,
                )
            )
        else:
            rel_statements.append(
                DossierStatement(
                    key="strained_ended_none",
                    text_en="No strained or terminated relationships recorded.",
                    text_bn="কোনো তিক্ত বা বিচ্ছিন্ন সম্পর্কের রেকর্ড নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="relationship",
                            snippet="Zero strained/ended edges",
                        )
                    ],
                )
            )

        # Conflicts
        if conflicts:
            conflict_ev = []
            conflict_names = []
            for e in conflicts:
                n_node = store._nodes.get(e.target_id)
                t_name = n_node.full_name if n_node else "Unknown"
                conflict_names.append(f"{t_name} (তীব্রতা {e.strength})")
                conflict_ev.append(
                    DossierEvidence(
                        kind="relationship",
                        id=e.rel_id,
                        snippet=f"Conflict with {t_name} (strength {e.strength})",
                        metadata={"target_id": e.target_id, "strength": e.strength},
                    )
                )
            rel_statements.append(
                DossierStatement(
                    key="conflicts_active",
                    text_en=f"Active conflicts ({len(conflicts)}): {', '.join(conflict_names)}.",
                    text_bn=f"সক্রিয় বিরোধ ({len(conflicts)}টি): {', '.join(conflict_names)}।",
                    evidence=conflict_ev,
                )
            )
        else:
            rel_statements.append(
                DossierStatement(
                    key="conflicts_none",
                    text_en="No active conflicts recorded.",
                    text_bn="কোনো সক্রিয় বিরোধের রেকর্ড নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="relationship",
                            snippet="Zero active conflict edges",
                        )
                    ],
                )
            )

        sections.append(
            DossierSection(
                key="relationships",
                title_en="Relationship Dynamics",
                title_bn="সম্পর্কের গতিপ্রকৃতি",
                statements=rel_statements,
            )
        )

        # ======================================================================
        # 3. Behavioral Metrics Section (§12.3)
        # ======================================================================
        metrics = compute_person_metrics(person_id, db, store)
        beh_statements: list[DossierStatement] = []

        # 3.1 Reliability
        rel_ev = [
            DossierEvidence(kind="note", id=ev.get("note_id"), snippet=f"Due {ev.get('due_date')}: {ev.get('status')}")
            for ev in metrics.reliability.evidence
        ] or [DossierEvidence(kind="metric", id="reliability", snippet=f"n={metrics.reliability.n}")]
        if metrics.reliability.n >= 3:
            beh_statements.append(
                DossierStatement(
                    key="metric_reliability",
                    text_en=f"Reliability Score: {metrics.reliability.value}% ({metrics.reliability.confidence} confidence, {metrics.reliability.n} commitments analyzed). {metrics.reliability.explanation}",
                    text_bn=f"নির্ভরযোগ্যতা স্কোর: {metrics.reliability.value}% ({metrics.reliability.confidence} আস্থা, {metrics.reliability.n}টি প্রতিশ্রুতি পর্যালোচিত)। {metrics.reliability.explanation}",
                    evidence=rel_ev,
                )
            )
        else:
            beh_statements.append(
                DossierStatement(
                    key="metric_reliability_low_sample",
                    text_en=f"Reliability: Insufficient data (sample size: {metrics.reliability.n} < 3).",
                    text_bn=f"নির্ভরযোগ্যতা: অপর্যাপ্ত তথ্য (নমুনা সংখ্যা: {metrics.reliability.n} < ৩)।",
                    evidence=rel_ev,
                )
            )

        # 3.2 Loyalty Volatility
        vol_ev = [
            DossierEvidence(kind="relationship", id=ev.get("relationship_id"), snippet=ev.get("event"))
            for ev in metrics.loyalty_volatility.evidence
        ] or [DossierEvidence(kind="metric", id="loyalty_volatility", snippet=f"n={metrics.loyalty_volatility.n}")]
        if metrics.loyalty_volatility.n >= 3:
            beh_statements.append(
                DossierStatement(
                    key="metric_loyalty_volatility",
                    text_en=f"Loyalty Volatility: {metrics.loyalty_volatility.value}%. {metrics.loyalty_volatility.explanation}",
                    text_bn=f"আনুগত্য অস্থিরতা: {metrics.loyalty_volatility.value}%। {metrics.loyalty_volatility.explanation}",
                    evidence=vol_ev,
                )
            )
        else:
            beh_statements.append(
                DossierStatement(
                    key="metric_loyalty_volatility_low_sample",
                    text_en=f"Loyalty Volatility: Insufficient data (sample size: {metrics.loyalty_volatility.n} < 3).",
                    text_bn=f"আনুগত্য অস্থিরতা: অপর্যাপ্ত তথ্য (নমুনা সংখ্যা: {metrics.loyalty_volatility.n} < ৩)।",
                    evidence=vol_ev,
                )
            )

        # 3.3 Conflict Proneness
        cp_ev = [
            DossierEvidence(kind="metric", id="conflict_proneness", snippet=str(ev))
            for ev in metrics.conflict_proneness.evidence
        ]
        if metrics.conflict_proneness.n >= 3:
            beh_statements.append(
                DossierStatement(
                    key="metric_conflict_proneness",
                    text_en=f"Conflict Proneness: {metrics.conflict_proneness.value}%. {metrics.conflict_proneness.explanation}",
                    text_bn=f"সংঘাত প্রবণতা: {metrics.conflict_proneness.value}%। {metrics.conflict_proneness.explanation}",
                    evidence=cp_ev,
                )
            )
        else:
            beh_statements.append(
                DossierStatement(
                    key="metric_conflict_proneness_low_sample",
                    text_en=f"Conflict Proneness: Insufficient data (sample size: {metrics.conflict_proneness.n} < 3).",
                    text_bn=f"সংঘাত প্রবণতা: অপর্যাপ্ত তথ্য (নমুনা সংখ্যা: {metrics.conflict_proneness.n} < ৩)।",
                    evidence=cp_ev,
                )
            )

        # 3.4 Unstable Triangles
        tri_ev = [
            DossierEvidence(kind="alert", snippet=f"Triangle {ev.get('triangle')}")
            for ev in metrics.unstable_triangles.evidence
        ] or [DossierEvidence(kind="metric", id="unstable_triangles", snippet=f"Count: {metrics.unstable_triangles.value}")]
        beh_statements.append(
            DossierStatement(
                key="metric_unstable_triangles",
                text_en=f"Unstable Triangles: {int(metrics.unstable_triangles.value or 0)} identified. {metrics.unstable_triangles.explanation}",
                text_bn=f"অস্থিতিশীল ত্রিভুজ: {int(metrics.unstable_triangles.value or 0)}টি শনাক্ত। {metrics.unstable_triangles.explanation}",
                evidence=tri_ev,
            )
        )

        # 3.5 Defection Signal
        def_ev = [
            DossierEvidence(kind="alert", snippet=f"{ev.get('type')}: {ev.get('points')} pts")
            for ev in metrics.defection_signal.evidence
        ] or [DossierEvidence(kind="metric", id="defection_signal", snippet=f"Score: {metrics.defection_signal.value}")]
        beh_statements.append(
            DossierStatement(
                key="metric_defection_signal",
                text_en=f"Defection Status: {metrics.defection_signal.label}. {metrics.defection_signal.explanation}",
                text_bn=f"দলবদল ঝুঁকি: {metrics.defection_signal.label}। {metrics.defection_signal.explanation}",
                evidence=def_ev,
            )
        )

        # 3.6 Influence Velocity
        vel_ev = [
            DossierEvidence(kind="metric", id="influence_velocity", snippet=str(ev))
            for ev in metrics.influence_velocity.evidence
        ]
        beh_statements.append(
            DossierStatement(
                key="metric_influence_velocity",
                text_en=f"Influence Velocity: {metrics.influence_velocity.label} ({metrics.influence_velocity.value}). {metrics.influence_velocity.explanation}",
                text_bn=f"প্রভাব বেগ: {metrics.influence_velocity.label} ({metrics.influence_velocity.value})। {metrics.influence_velocity.explanation}",
                evidence=vel_ev,
            )
        )

        sections.append(
            DossierSection(
                key="behavior",
                title_en="Behavioral Analysis",
                title_bn="আচরণ ও মনস্তাত্ত্বিক বিশ্লেষণ",
                statements=beh_statements,
            )
        )

        # ======================================================================
        # 4. Notes Highlights Section
        # ======================================================================
        notes_statements: list[DossierStatement] = []

        # 4.1 Urgent / Important unresolved notes
        urgent_notes = (
            db.query(Note)
            .filter(
                Note.person_id == person_id,
                Note.deleted_at.is_(None),
                Note.is_resolved.is_(False),
                Note.priority.in_(["urgent", "important"]),
            )
            .order_by(Note.created_at.desc())
            .limit(5)
            .all()
        )
        if urgent_notes:
            unres_ev = [
                DossierEvidence(
                    kind="note",
                    id=str(n.id),
                    snippet=n.body[:100],
                    metadata={"priority": n.priority, "created_at": n.created_at.isoformat() if n.created_at else None},
                )
                for n in urgent_notes
            ]
            notes_statements.append(
                DossierStatement(
                    key="urgent_unresolved_notes",
                    text_en=f"{len(urgent_notes)} high-priority unresolved note(s) requiring attention.",
                    text_bn=f"{len(urgent_notes)}টি উচ্চ-অগ্রাধিকারমূলক অমীমাংসিত নোট নজর দাবি করছে।",
                    evidence=unres_ev,
                )
            )
        else:
            notes_statements.append(
                DossierStatement(
                    key="urgent_unresolved_none",
                    text_en="No urgent or important unresolved notes pending.",
                    text_bn="জরুরি বা গুরুত্বপূর্ণ কোনো অমীমাংসিত নোট নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="note",
                            snippet="Zero unresolved high-priority notes",
                        )
                    ],
                )
            )

        # 4.2 Money notes summary
        money_notes = (
            db.query(Note)
            .filter(
                Note.person_id == person_id,
                Note.deleted_at.is_(None),
                Note.category == "money",
                Note.amount.is_not(None),
            )
            .all()
        )
        if money_notes:
            total_rec = sum(float(n.amount or 0) for n in money_notes if n.money_direction == "receivable")
            total_pay = sum(float(n.amount or 0) for n in money_notes if n.money_direction == "payable")
            money_ev = [
                DossierEvidence(
                    kind="note",
                    id=str(n.id),
                    snippet=f"{n.money_direction or 'money'}: BDT {float(n.amount or 0):,.2f} - {n.body[:50]}",
                    metadata={"amount": float(n.amount or 0), "direction": n.money_direction},
                )
                for n in money_notes[:10]
            ]
            notes_statements.append(
                DossierStatement(
                    key="money_notes_summary",
                    text_en=f"Financial Ledger: BDT {total_rec:,.2f} receivable, BDT {total_pay:,.2f} payable across {len(money_notes)} record(s).",
                    text_bn=f"আর্থিক হিসাব: {len(money_notes)}টি লেনদেনের নথিতে মোট পাওনা {total_rec:,.2f} টাকা, দেনা {total_pay:,.2f} টাকা।",
                    evidence=money_ev,
                )
            )
        else:
            notes_statements.append(
                DossierStatement(
                    key="money_notes_none",
                    text_en="No financial transactions or debt records found.",
                    text_bn="কোনো আর্থিক লেনদেন বা দেনা-পাওনার রেকর্ড নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="note",
                            snippet="Zero money category notes",
                        )
                    ],
                )
            )

        # 4.3 Negative-sentiment notes
        neg_notes = (
            db.query(Note)
            .filter(
                Note.person_id == person_id,
                Note.deleted_at.is_(None),
                Note.sentiment == -1,
            )
            .order_by(Note.created_at.desc())
            .limit(5)
            .all()
        )
        if neg_notes:
            neg_ev = [
                DossierEvidence(
                    kind="note",
                    id=str(n.id),
                    snippet=n.body[:100],
                    metadata={"created_at": n.created_at.isoformat() if n.created_at else None},
                )
                for n in neg_notes
            ]
            notes_statements.append(
                DossierStatement(
                    key="negative_sentiment_notes",
                    text_en=f"{len(neg_notes)} negative-sentiment note(s) on file.",
                    text_bn=f"{len(neg_notes)}টি নেতিবাচক মনোভাবসম্পন্ন নোট সংরক্ষিত রয়েছে।",
                    evidence=neg_ev,
                )
            )
        else:
            notes_statements.append(
                DossierStatement(
                    key="negative_sentiment_none",
                    text_en="No negative sentiment records observed.",
                    text_bn="কোনো নেতিবাচক নোট পরিলক্ষিত হয়নি।",
                    evidence=[
                        DossierEvidence(
                            kind="note",
                            snippet="Zero negative sentiment notes",
                        )
                    ],
                )
            )

        sections.append(
            DossierSection(
                key="notes_highlights",
                title_en="Notes & Intelligence Highlights",
                title_bn="গুরুত্বপূর্ণ নোট ও গোয়েন্দা নির্যাস",
                statements=notes_statements,
            )
        )

        # ======================================================================
        # 5. Alerts Section
        # ======================================================================
        alert_statements: list[DossierStatement] = []

        # Stress cluster membership
        stress_res = compute_stress_clusters(store=store, db=db)
        in_stress = [c for c in stress_res.clusters if any(m.id == pid_str for m in c.members)]

        if in_stress:
            for c in in_stress:
                alert_statements.append(
                    DossierStatement(
                        key=f"stress_cluster_{c.key}",
                        text_en=f"Member of high-stress cluster ({c.size} members, severity {c.severity}) containing {c.urgent_unresolved_count} urgent and {c.negative_notes_count} negative items.",
                        text_bn=f"তীব্র অসন্তোষ বা বিরোধপূর্ণ ক্লাস্টারের সদস্য (সদস্য: {c.size} জন, তীব্রতা: {c.severity})। {c.urgent_unresolved_count}টি জরুরি ও {c.negative_notes_count}টি নেতিবাচক উপাদান রয়েছে।",
                        evidence=[
                            DossierEvidence(
                                kind="alert",
                                id=c.key,
                                snippet=f"Stress Cluster {c.key} (severity {c.severity})",
                                metadata={"size": c.size, "severity": c.severity},
                            )
                        ],
                    )
                )

        if metrics.defection_signal.label == "FLAGGED":
            alert_statements.append(
                DossierStatement(
                    key="alert_defection_flagged",
                    text_en=f"CRITICAL: Defection signal triggered (score {metrics.defection_signal.value}). Significant loyalty shift detected.",
                    text_bn=f"সতর্কতা: দলবদল বা পক্ষ পরিবর্তনের সুস্পষ্ট সংকেত (স্কোর {metrics.defection_signal.value})। আনুগত্যে বড় ধরনের পরিবর্তন পরিলক্ষিত।",
                    evidence=[
                        DossierEvidence(
                            kind="alert",
                            id="defection",
                            snippet=metrics.defection_signal.explanation,
                            metadata={"score": metrics.defection_signal.value},
                        )
                    ],
                )
            )

        if (metrics.unstable_triangles.value or 0) > 0:
            alert_statements.append(
                DossierStatement(
                    key="alert_unstable_triangles_active",
                    text_en=f"Double Agent / Structural Strain: Involved in {int(metrics.unstable_triangles.value or 0)} unstable triadic relationship(s).",
                    text_bn=f"দ্বৈত আনুগত্য / ত্রিভুজীয় টানাপোড়েন: {int(metrics.unstable_triangles.value or 0)}টি অস্থিতিশীল সম্পর্কে জড়িত।",
                    evidence=[
                        DossierEvidence(
                            kind="alert",
                            id="unstable_triangles",
                            snippet=metrics.unstable_triangles.explanation,
                        )
                    ],
                )
            )

        if not alert_statements:
            alert_statements.append(
                DossierStatement(
                    key="alerts_clear",
                    text_en="No active high-risk alerts detected for this person.",
                    text_bn="বর্তমানে এই ব্যক্তির বিরুদ্ধে কোনো সক্রিয় উচ্চ-ঝুঁকির সতর্কতা নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="alert",
                            id="clear",
                            snippet="Clean record: no stress cluster, defection, or double-agent flags",
                        )
                    ],
                )
            )

        sections.append(
            DossierSection(
                key="alerts",
                title_en="Threat & Risk Alerts",
                title_bn="হুমকি ও ঝুঁকি বিশ্লেষণ",
                statements=alert_statements,
            )
        )

        # ======================================================================
        # 6. Open Follow-ups Section
        # ======================================================================
        followup_statements: list[DossierStatement] = []

        pending_followups = (
            db.query(Note)
            .filter(
                Note.person_id == person_id,
                Note.deleted_at.is_(None),
                Note.is_resolved.is_(False),
                Note.due_date.is_not(None),
            )
            .order_by(Note.due_date.asc())
            .all()
        )

        overdue_notes = [n for n in pending_followups if n.due_date and n.due_date < today]
        due_soon_notes = [n for n in pending_followups if n.due_date and today <= n.due_date <= today + timedelta(days=7)]

        if overdue_notes:
            od_ev = [
                DossierEvidence(
                    kind="note",
                    id=str(n.id),
                    snippet=f"Overdue {n.due_date}: {n.body[:80]}",
                    metadata={"due_date": str(n.due_date), "priority": n.priority},
                )
                for n in overdue_notes
            ]
            followup_statements.append(
                DossierStatement(
                    key="followups_overdue",
                    text_en=f"{len(overdue_notes)} commitment(s) are overdue.",
                    text_bn=f"{len(overdue_notes)}টি প্রতিশ্রুতি বা কাজের মেয়াদ অতিক্রান্ত (overdue) হয়েছে।",
                    evidence=od_ev,
                )
            )

        if due_soon_notes:
            ds_ev = [
                DossierEvidence(
                    kind="note",
                    id=str(n.id),
                    snippet=f"Due {n.due_date}: {n.body[:80]}",
                    metadata={"due_date": str(n.due_date), "priority": n.priority},
                )
                for n in due_soon_notes
            ]
            followup_statements.append(
                DossierStatement(
                    key="followups_due_soon",
                    text_en=f"{len(due_soon_notes)} commitment(s) due within the next 7 days.",
                    text_bn=f"আগামী ৭ দিনের মধ্যে {len(due_soon_notes)}টি কাজ বা প্রতিশ্রুতি নিষ্পত্তির তারিখ রয়েছে।",
                    evidence=ds_ev,
                )
            )

        if not overdue_notes and not due_soon_notes:
            followup_statements.append(
                DossierStatement(
                    key="followups_none",
                    text_en="No pending overdue or near-term follow-ups.",
                    text_bn="কোনো বকেয়া বা আসন্ন ফলো-আপ কাজ অবশিষ্ট নেই।",
                    evidence=[
                        DossierEvidence(
                            kind="note",
                            snippet="Zero pending due_date followups",
                        )
                    ],
                )
            )

        sections.append(
            DossierSection(
                key="open_followups",
                title_en="Open Follow-ups & Deadlines",
                title_bn="বকেয়া ও আসন্ন ফলো-আপ",
                statements=followup_statements,
            )
        )

        input_hash = compute_dossier_input_hash(person_id, db, store, self.version)

        return DossierResponse(
            person_id=person_id,
            person_name=person.full_name,
            algo_version=self.version,
            input_hash=input_hash,
            generated_at=now.isoformat(),
            from_cache=False,
            sections=sections,
        )


def get_or_generate_dossier(
    person_id: uuid.UUID,
    db: Session,
    store: GraphStore,
    generator: DossierGenerator | None = None,
    force_regenerate: bool = False,
) -> DossierResponse:
    """Retrieve cached dossier or generate fresh one when invalid (§12.5)."""
    if generator is None:
        generator = RuleBasedDossier()

    current_hash = compute_dossier_input_hash(person_id, db, store, generator.version)

    if not force_regenerate:
        cached = (
            db.query(DossierCache)
            .filter(
                DossierCache.person_id == person_id,
                DossierCache.algo_version == generator.version,
                DossierCache.input_hash == current_hash,
            )
            .first()
        )
        if cached and cached.dossier_json:
            cached_data = dict(cached.dossier_json)
            cached_data["from_cache"] = True
            return DossierResponse(**cached_data)

    # Generate fresh
    ctx = DossierContext(db=db, store=store)
    dossier = generator.generate(person_id, ctx)

    # Upsert cache
    dossier_dict = dossier.model_dump(mode="json")
    cache_row = db.query(DossierCache).filter(DossierCache.person_id == person_id).first()
    if cache_row:
        cache_row.input_hash = current_hash
        cache_row.algo_version = generator.version
        cache_row.dossier_json = dossier_dict
        cache_row.generated_at = datetime.now(UTC)
    else:
        cache_row = DossierCache(
            person_id=person_id,
            input_hash=current_hash,
            algo_version=generator.version,
            dossier_json=dossier_dict,
            generated_at=datetime.now(UTC),
        )
        db.add(cache_row)
    db.commit()

    return dossier
