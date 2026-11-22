"""Conflict Ripple simulation service (§13.1, T12.2).

Computes:
1. Crossfire list: persons P with Tie(T, P) > 0, crossfire = closeness(P) * Tie(T, P) > 0.05.
2. Institutional exposure: institutions shared between T and owner-circle members.
3. Retaliation risk (পাল্টা ক্ষতির ঝুঁকি): 0.5 * influence_norm + 0.3 * allies + 0.2 * leverage.
4. Silver lining: T's conflict opponents who are positive to the owner (enemy-of-enemy).
5. Highlight node IDs for Spotlight Dimming visualization.
"""

from datetime import UTC, datetime
import math
import uuid
from typing import Any

from sqlalchemy import or_, select

from app.core.constants import (
    CROSSFIRE_MIN_THRESHOLD,
    CROSSFIRE_TOP_LIMIT,
    RETALIATION_ALLIES_MIN_STRENGTH,
    RETALIATION_ALLIES_SCALE,
    RETALIATION_LEVERAGE_DENOMINATOR,
    RETALIATION_LOW_THRESHOLD,
    RETALIATION_MED_THRESHOLD,
    RETALIATION_POWER_EDGE_LEVERAGE,
)
from app.core.errors import NotFoundError
from app.models.institution import Institution, PersonInstitution
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.schemas.decision import (
    ConflictSimulationResponse,
    CrossfirePerson,
    DecisionPersonInfo,
    InstitutionExposure,
    RetaliationRisk,
    SilverLiningOpponent,
)
from app.services.decision.context import DecisionContext

INSTITUTION_HEAD_KEYWORDS = (
    "head",
    "president",
    "chair",
    "director",
    "principal",
    "manager",
    "secretary",
    "সভাপতি",
    "প্রধান",
    "পরিচালক",
    "সম্পাদক",
    "অধ্যক্ষ",
)


def simulate_conflict_ripple(
    target_id: uuid.UUID,
    ctx: DecisionContext,
) -> ConflictSimulationResponse:
    """Execute Conflict Ripple simulation against target person T (§13.1)."""
    target_id_str = str(target_id)
    target_person = ctx.get_person(target_id)
    if not target_person:
        raise NotFoundError("Target person not found", code="target_not_found")

    now = datetime.now(UTC)
    highlight_node_ids: set[str] = {target_id_str}

    # ==========================================================================
    # 1. Crossfire List (§13.1.1)
    # ==========================================================================
    # For every P with Tie(T, P) > 0, P != owner, T:
    # crossfire(P) = closeness(P) * Tie(T, P); keep > 0.05
    ties_from_target = ctx.get_ties_from(target_id)
    crossfire_items: list[CrossfirePerson] = []

    # Map direct edges from owner to classify category
    owner_direct_edges: dict[str, str] = {}
    if ctx.ego_id_str:
        for e in ctx.store._adj.get(ctx.ego_id_str, []):
            if e.status != "ended" and e.category != "conflict":
                owner_direct_edges[e.target_id] = e.category

    for p_id_str, tie_val in ties_from_target.items():
        if p_id_str == target_id_str or (ctx.ego_id_str and p_id_str == ctx.ego_id_str):
            continue

        if tie_val <= 0:
            continue

        closeness_val = ctx.get_closeness(p_id_str)
        crossfire_val = round(closeness_val * tie_val, 4)

        if crossfire_val > CROSSFIRE_MIN_THRESHOLD:
            # Classification
            if p_id_str in owner_direct_edges:
                cat = owner_direct_edges[p_id_str]
            else:
                # Find first hop category along positive path from owner
                cat = "other"
                if ctx.ego_id_str:
                    for e in ctx.store._adj.get(ctx.ego_id_str, []):
                        if e.status != "ended" and e.category != "conflict":
                            # Check if p_id_str is reachable through this neighbor
                            # Fallback classification
                            pass

            if cat == "family":
                mapped_cat = "family"
                rel_label = "পরিবার"
            elif cat == "social":
                mapped_cat = "friend"
                rel_label = "বন্ধু / সামাজিক"
            elif cat in ("business", "power"):
                mapped_cat = "business_partner"
                rel_label = "ব্যবসায়িক / ক্ষমতা বলয়"
            else:
                mapped_cat = "other"
                rel_label = "অন্যান্য"

            reason = f"মালিকের ঘনিষ্ঠতা {round(closeness_val * 100)}% ও টার্গেটের সাথে টাই {round(tie_val * 100)}% ({rel_label})"

            crossfire_items.append(
                CrossfirePerson(
                    person=ctx.get_person_info(p_id_str),
                    closeness=closeness_val,
                    tie_to_target=tie_val,
                    crossfire_score=crossfire_val,
                    relationship_category=mapped_cat,
                    reason=reason,
                )
            )

    crossfire_items.sort(key=lambda x: x.crossfire_score, reverse=True)
    crossfire_items = crossfire_items[:CROSSFIRE_TOP_LIMIT]
    for cf in crossfire_items:
        highlight_node_ids.add(cf.person.id)

    # ==========================================================================
    # 2. Institutional Exposure (§13.1.2)
    # ==========================================================================
    # Institutions where T is currently linked
    target_inst_rows = (
        ctx.db.query(PersonInstitution, Institution)
        .join(Institution, PersonInstitution.institution_id == Institution.id)
        .filter(
            PersonInstitution.person_id == target_id,
            PersonInstitution.is_current.is_(True),
            PersonInstitution.deleted_at.is_(None),
        )
        .all()
    )

    owner_inst_ids = set()
    if ctx.ego_id:
        rows = (
            ctx.db.query(PersonInstitution.institution_id)
            .filter(
                PersonInstitution.person_id == ctx.ego_id,
                PersonInstitution.is_current.is_(True),
                PersonInstitution.deleted_at.is_(None),
            )
            .all()
        )
        owner_inst_ids = {r[0] for r in rows}

    owner_circle = ctx.get_owner_circle()
    inst_exposures: list[InstitutionExposure] = []
    total_closeness_sum = 0.0
    owner_linked_institutions_count = 0

    for pi, inst in target_inst_rows:
        is_owner_linked = inst.id in owner_inst_ids
        if is_owner_linked:
            owner_linked_institutions_count += 1

        # Current members from owner circle in this institution (excluding target and owner)
        circle_member_uuids = [
            uuid.UUID(x) for x in owner_circle if x != target_id_str and x != ctx.ego_id_str
        ]
        circle_pis = (
            ctx.db.query(PersonInstitution.person_id)
            .filter(
                PersonInstitution.institution_id == inst.id,
                PersonInstitution.person_id.in_(circle_member_uuids),
                PersonInstitution.is_current.is_(True),
                PersonInstitution.deleted_at.is_(None),
            )
            .all()
        ) if circle_member_uuids else []

        circle_pids = [str(r[0]) for r in circle_pis]
        closeness_sum = sum(ctx.get_closeness(pid) for pid in circle_pids)
        total_closeness_sum += closeness_sum

        owner_circle_members = [ctx.get_person_info(pid) for pid in circle_pids]
        for m in owner_circle_members:
            highlight_node_ids.add(m.id)

        inst_exposures.append(
            InstitutionExposure(
                institution_id=str(inst.id),
                institution_name=inst.name,
                institution_type=inst.type,
                is_owner_linked=is_owner_linked,
                owner_circle_members=owner_circle_members,
                closeness_sum=round(closeness_sum, 4),
            )
        )

    exposure_score = round(
        100.0 * (1.0 - math.exp(-total_closeness_sum / 2.0)) + float(owner_linked_institutions_count),
        2,
    )

    # ==========================================================================
    # 3. Retaliation Risk (§13.1.3)
    # ==========================================================================
    # risk = 100 * clamp(0.5 * influence_norm(T) + 0.3 * min(1, allies(T)/10) + 0.2 * leverage(T), 0, 1)
    inf_norm = ctx.get_influence_norm(target_id)

    # Allies: # of T's active positive edges with strength >= 3 to owner-circle-adjacent or institution heads
    allies_count = 0
    t_adj_edges = ctx.store._adj.get(target_id_str, [])

    # Find owner-circle adjacent set (nodes directly connected to owner-circle nodes)
    owner_circle_adjacent: set[str] = set()
    for oc_pid in owner_circle:
        owner_circle_adjacent.add(oc_pid)
        for e in ctx.store._adj.get(oc_pid, []):
            if e.status != "ended" and e.category != "conflict":
                owner_circle_adjacent.add(e.target_id)

    # Check institution heads
    inst_heads: set[str] = set()
    head_rows = (
        ctx.db.query(PersonInstitution.person_id, PersonInstitution.designation)
        .filter(PersonInstitution.is_current.is_(True), PersonInstitution.deleted_at.is_(None))
        .all()
    )
    for p_id_val, desig in head_rows:
        if desig and any(k in desig.lower() for k in INSTITUTION_HEAD_KEYWORDS):
            inst_heads.add(str(p_id_val))

    for e in t_adj_edges:
        if (
            e.category != "conflict"
            and e.status != "ended"
            and e.strength >= RETALIATION_ALLIES_MIN_STRENGTH
        ):
            if e.target_id in owner_circle_adjacent or e.target_id in inst_heads:
                allies_count += 1
                highlight_node_ids.add(e.target_id)

    # Leverage of T:
    # 1) outstanding payable to T (owner owes T)
    payable_notes = (
        ctx.db.query(Note.amount)
        .filter(
            Note.person_id == target_id,
            Note.deleted_at.is_(None),
            Note.is_resolved.is_(False),
            Note.money_direction == "payable",
            Note.amount.is_not(None),
        )
        .all()
    )
    payable_sum = sum(float(r[0] or 0) for r in payable_notes)
    payable_score = min(1.0, payable_sum / RETALIATION_LEVERAGE_DENOMINATOR)

    # 2) power edge over owner circle
    holds_power = False
    for e in t_adj_edges:
        if (
            e.status != "ended"
            and e.category == "power"
            and e.type_code in ("leader", "patron", "boss")
            and e.target_id in owner_circle
        ):
            holds_power = True
            break

    power_bonus = RETALIATION_POWER_EDGE_LEVERAGE if holds_power else 0.0
    leverage_val = min(1.0, payable_score + power_bonus)

    inf_contrib = 0.5 * inf_norm
    allies_contrib = 0.3 * min(1.0, allies_count / RETALIATION_ALLIES_SCALE)
    lev_contrib = 0.2 * leverage_val
    raw_risk = inf_contrib + allies_contrib + lev_contrib
    risk_score = round(100.0 * min(1.0, max(0.0, raw_risk)), 2)

    if risk_score < RETALIATION_LOW_THRESHOLD:
        risk_label = "low"
    elif risk_score < RETALIATION_MED_THRESHOLD:
        risk_label = "medium"
    else:
        risk_label = "high"

    retaliation_risk = RetaliationRisk(
        score=risk_score,
        label=risk_label,
        influence_contribution=round(inf_contrib * 100, 2),
        allies_count=allies_count,
        allies_contribution=round(allies_contrib * 100, 2),
        leverage_score=round(leverage_val, 2),
        leverage_contribution=round(lev_contrib * 100, 2),
        payable_amount=payable_sum,
        holds_power_over_circle=holds_power,
        explanation=f"পাল্টা ক্ষতির ঝুঁকি স্কোর: {risk_score}% ({risk_label.upper()})। প্রভাব অবদান: {round(inf_contrib * 100)}%, মিত্র বলয়: {allies_count} জন, লিভারেজ: {round(leverage_val * 100)}%",
    )

    # ==========================================================================
    # 4. Silver Lining (§13.1.4)
    # ==========================================================================
    # T's existing conflict opponents who are positive to the owner (enemy-of-enemy)
    silver_lining: list[SilverLiningOpponent] = []
    for e in t_adj_edges:
        if e.category == "conflict" and e.status != "ended":
            opp_id = e.target_id
            closeness_to_owner = ctx.get_closeness(opp_id)
            if closeness_to_owner > 0.0:
                highlight_node_ids.add(opp_id)
                silver_lining.append(
                    SilverLiningOpponent(
                        person=ctx.get_person_info(opp_id),
                        conflict_strength_with_target=e.strength,
                        closeness_to_owner=closeness_to_owner,
                        reason=f"টার্গেটের সাথে সংঘাত তীব্রতা {e.strength}/৫ এবং মালিকের সাথে ঘনিষ্ঠতা {round(closeness_to_owner * 100)}%",
                    )
                )

    silver_lining.sort(
        key=lambda x: (x.conflict_strength_with_target, x.closeness_to_owner),
        reverse=True,
    )

    # ==========================================================================
    # 5. Summaries
    # ==========================================================================
    summary_en = (
        f"Conflict with {target_person.full_name} exposes {len(crossfire_items)} crossfire contacts "
        f"and {len(inst_exposures)} institutions (Exposure: {exposure_score}). "
        f"Retaliation risk is {risk_label.upper()} ({risk_score}%). "
        f"{len(silver_lining)} potential allies (enemy-of-enemy) identified."
    )
    summary_bn = (
        f"{target_person.full_name}-এর সাথে সংঘাতে জড়ালে {len(crossfire_items)} জন ব্যক্তি ক্রসবহ্হির শিকার হবেন "
        f"এবং {len(inst_exposures)}টি প্রতিষ্ঠান ক্ষতিগ্রস্ত হতে পারে (এক্সপোজার: {exposure_score})। "
        f"পাল্টা ক্ষতির ঝুঁকি: {risk_label.upper()} ({risk_score}%)। "
        f"{len(silver_lining)} জন প্রতিপক্ষের শত্রু (সম্ভাব্য মিত্র) শনাক্ত হয়েছে।"
    )

    return ConflictSimulationResponse(
        target=ctx.get_person_info(target_id),
        crossfire_list=crossfire_items,
        institutional_exposure=inst_exposures,
        exposure_score=exposure_score,
        retaliation_risk=retaliation_risk,
        silver_lining=silver_lining,
        highlight_node_ids=sorted(list(highlight_node_ids)),
        generated_at=now.isoformat(),
        summary_en=summary_en,
        summary_bn=summary_bn,
        is_estimate=True,
    )
