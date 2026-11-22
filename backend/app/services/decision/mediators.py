"""Leverage & Mediator Finder service (§13.4, T12.5).

Modes:
1. 'request' (get work done from T):
   score(M) = closeness(M) * Tie(M, T) * (0.5 + 0.5 * influence_norm(M)) * (0.5 + 0.5 * reliability(M)/100)
   Exclude M with conflict edge to owner or T.
2. 'mediate' (resolve conflict between T and other):
   score(M) = min(Tie(M, T), Tie(M, other)) * (0.5 + 0.5 * influence_norm(M)) * (0.5 + 0.5 * reliability(M)/100)
   Exclude M with conflict edge to either.
"""

from datetime import UTC, datetime
import uuid

from app.core.constants import MEDIATOR_TOP_LIMIT
from app.core.errors import BadRequestError, NotFoundError
from app.schemas.decision import (
    DecisionPersonInfo,
    MediatorCandidate,
    MediatorRequest,
    MediatorResponse,
)
from app.services.decision.context import DecisionContext


def find_mediators(
    payload: MediatorRequest,
    ctx: DecisionContext,
) -> MediatorResponse:
    """Find and rank mediators / leverage intermediaries (§13.4)."""
    target_id_str = str(payload.target_id)
    target_person = ctx.get_person(payload.target_id)
    if not target_person:
        raise NotFoundError("Target person not found", code="target_not_found")

    other_id_str: str | None = None
    other_person = None
    if payload.mode == "mediate":
        if not payload.other_id:
            raise BadRequestError(
                message="other_id is required in mediate mode",
                code="missing_other_id",
            )
        if payload.other_id == payload.target_id:
            raise BadRequestError(
                message="target_id and other_id must be different",
                code="identical_persons",
            )
        other_id_str = str(payload.other_id)
        other_person = ctx.get_person(payload.other_id)
        if not other_person:
            raise NotFoundError("Other person not found", code="other_not_found")

    now = datetime.now(UTC)
    highlight_node_ids: set[str] = {target_id_str}
    if other_id_str:
        highlight_node_ids.add(other_id_str)

    # 1. Identify conflict exclusions
    target_conflicts = {
        e.target_id
        for e in ctx.store._adj.get(target_id_str, [])
        if e.status != "ended" and e.category == "conflict"
    }

    excluded_ids: set[str] = {target_id_str}
    if ctx.ego_id_str:
        excluded_ids.add(ctx.ego_id_str)

    if payload.mode == "request":
        owner_conflicts = set()
        if ctx.ego_id_str:
            owner_conflicts = {
                e.target_id
                for e in ctx.store._adj.get(ctx.ego_id_str, [])
                if e.status != "ended" and e.category == "conflict"
            }
        excluded_ids.update(owner_conflicts)
        excluded_ids.update(target_conflicts)

    elif payload.mode == "mediate" and other_id_str:
        excluded_ids.add(other_id_str)
        other_conflicts = {
            e.target_id
            for e in ctx.store._adj.get(other_id_str, [])
            if e.status != "ended" and e.category == "conflict"
        }
        excluded_ids.update(target_conflicts)
        excluded_ids.update(other_conflicts)

    # 2. Ties
    ties_from_target = ctx.get_ties_from(payload.target_id)
    ties_from_other = ctx.get_ties_from(payload.other_id) if other_id_str and payload.other_id else {}

    # 3. Score Candidates
    candidates_raw: list[tuple[float, str, dict]] = []
    excluded_count = 0

    # Potential candidates pool
    pool = set(ties_from_target.keys())
    if payload.mode == "mediate":
        pool = pool.intersection(set(ties_from_other.keys()))

    for m_id in pool:
        if m_id in excluded_ids:
            if m_id not in (target_id_str, other_id_str, ctx.ego_id_str):
                excluded_count += 1
            continue

        tie_t = ties_from_target.get(m_id, 0.0)
        tie_o = ties_from_other.get(m_id, 0.0) if other_id_str else None

        if tie_t <= 0.0:
            continue
        if payload.mode == "mediate" and (tie_o is None or tie_o <= 0.0):
            continue

        closeness_m = ctx.get_closeness(m_id)
        if payload.mode == "request" and closeness_m <= 0.0:
            continue

        inf_norm = ctx.get_influence_norm(m_id)
        rel_norm = ctx.get_reliability_norm(m_id)

        if payload.mode == "request":
            score = (
                closeness_m
                * tie_t
                * (0.5 + 0.5 * inf_norm)
                * (0.5 + 0.5 * rel_norm)
            )
        else:
            tie_min = min(tie_t, tie_o if tie_o is not None else 0.0)
            score = (
                tie_min
                * (0.5 + 0.5 * inf_norm)
                * (0.5 + 0.5 * rel_norm)
            )

        candidates_raw.append(
            (
                score,
                m_id,
                {
                    "closeness": closeness_m,
                    "tie_t": tie_t,
                    "tie_o": tie_o,
                    "inf": inf_norm,
                    "rel": rel_norm,
                },
            )
        )

    candidates_raw.sort(key=lambda x: x[0], reverse=True)
    top_candidates_raw = candidates_raw[:MEDIATOR_TOP_LIMIT]

    final_candidates: list[MediatorCandidate] = []
    for idx, (sc, m_id, meta) in enumerate(top_candidates_raw, start=1):
        highlight_node_ids.add(m_id)
        p_info = ctx.get_person_info(m_id)

        # Approach recommendation logic
        if idx == 1:
            approach = "১ম অগ্রাধিকার: সার্বিক গ্রহণযোগ্যতা ও সমন্বয়কারী সক্ষমতা সর্বোচ্চ।"
        elif meta["rel"] >= 0.70:
            approach = "নির্ভরযোগ্য মধ্যস্থতাকারী: প্রতিশ্রুতি রক্ষা ও বিশ্বাসযোগ্যতার রেকর্ড ভালো।"
        elif meta["inf"] >= 0.70:
            approach = "প্রভাবশালী ব্যক্তি: সামাজিক ও কাঠামোগত প্রভাব কাজে লাগানো কার্যকর হবে।"
        else:
            approach = "বিকল্প সংযোগকারী: প্রাথমিক পর্যায়ে অনানুষ্ঠানিক আলোচনার জন্য উপযুক্ত।"

        if payload.mode == "request":
            path_desc = f"মালিক ({round(meta['closeness'] * 100)}%) -> {p_info.full_name} -> {target_person.full_name} ({round(meta['tie_t'] * 100)}%)"
            reason = (
                f"ঘনিষ্ঠতা: {round(meta['closeness'] * 100)}%, "
                f"টার্গেটের সাথে টাই: {round(meta['tie_t'] * 100)}%, "
                f"প্রভাব: {round(meta['inf'] * 100)}%, "
                f"নির্ভরযোগ্যতা: {round(meta['rel'] * 100)}%"
            )
        else:
            other_name = other_person.full_name if other_person else "অন্যপক্ষ"
            tie_o_val = meta['tie_o'] or 0.0
            path_desc = f"{target_person.full_name} ({round(meta['tie_t'] * 100)}%) <- {p_info.full_name} -> {other_name} ({round(tie_o_val * 100)}%)"
            reason = (
                f"ভারসাম্যপূর্ণ সম্পর্ক (টার্গেট: {round(meta['tie_t'] * 100)}%, অপরপক্ষ: {round(tie_o_val * 100)}%), "
                f"প্রভাব: {round(meta['inf'] * 100)}%, "
                f"নির্ভরযোগ্যতা: {round(meta['rel'] * 100)}%"
            )

        final_candidates.append(
            MediatorCandidate(
                rank=idx,
                person=p_info,
                score=round(sc, 4),
                closeness_to_owner=round(meta["closeness"], 4),
                tie_to_target=round(meta["tie_t"], 4),
                tie_to_other=round(meta["tie_o"], 4) if meta["tie_o"] is not None else None,
                influence_score=round(meta["inf"], 4),
                reliability_score=round(meta["rel"], 4),
                path_description=path_desc,
                recommended_approach=approach,
                reason=reason,
            )
        )

    # 4. Summaries
    if payload.mode == "request":
        summary_en = (
            f"Found {len(final_candidates)} leverage intermediaries to reach {target_person.full_name} "
            f"({excluded_count} conflicted persons excluded). Top pick: "
            + (final_candidates[0].person.full_name if final_candidates else "None")
            + "."
        )
        summary_bn = (
            f"{target_person.full_name}-এর নিকট কাজ আদায়ের জন্য {len(final_candidates)} জন সমন্বয়কারী শনাক্ত হয়েছে "
            f"({excluded_count} জন দ্বন্দ্বপূর্ণ ব্যক্তিকে বাদ দেওয়া হয়েছে)। শীর্ষ পছন্দ: "
            + (final_candidates[0].person.full_name if final_candidates else "কেউ নেই")
            + "।"
        )
    else:
        other_name = other_person.full_name if other_person else ""
        summary_en = (
            f"Found {len(final_candidates)} neutral mediators to resolve conflict between {target_person.full_name} "
            f"and {other_name} ({excluded_count} conflicted persons excluded). Top pick: "
            + (final_candidates[0].person.full_name if final_candidates else "None")
            + "."
        )
        summary_bn = (
            f"{target_person.full_name} এবং {other_name}-এর সংঘাত মেটাতে {len(final_candidates)} জন নিরপেক্ষ মধ্যস্থতাকারী পাওয়া গেছে "
            f"({excluded_count} জন দ্বন্দ্বপূর্ণ ব্যক্তি বাদ)। শীর্ষ পছন্দ: "
            + (final_candidates[0].person.full_name if final_candidates else "কেউ নেই")
            + "।"
        )

    return MediatorResponse(
        mode=payload.mode,
        target=ctx.get_person_info(payload.target_id),
        other=ctx.get_person_info(payload.other_id) if other_id_str and payload.other_id else None,
        candidates=final_candidates,
        excluded_count=excluded_count,
        highlight_node_ids=sorted(list(highlight_node_ids)),
        generated_at=now.isoformat(),
        summary_en=summary_en,
        summary_bn=summary_bn,
        is_estimate=True,
    )
