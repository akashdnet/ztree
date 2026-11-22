"""Alliance & Deal Ripple simulation service (§13.2, T12.3).

Computes:
1. Gains (access/profit): for persons P with Tie(T, P) > 0 and closeness(P) < 0.10
   gain(P) = Tie(T, P) * (0.5 + 0.5 * influence_norm(P)) * (1.2 if business/power edge to T else 1.0)
2. Hidden losses:
   (a) owner-circle Q with conflict edge to T: loss = closeness(Q) * (strength / 5)
   (b) Q with conflict edge to T's inner circle (Tie >= 0.5): loss = 0.5 * closeness(Q) * (strength / 5)
3. Derived net balance (indicative only) normalized by reference constants.
"""

from datetime import UTC, datetime
import uuid

from app.core.constants import (
    ALLIANCE_BUSINESS_POWER_FACTOR,
    ALLIANCE_GAIN_REF_P95,
    ALLIANCE_INNER_CIRCLE_TIE_THRESHOLD,
    ALLIANCE_LOSS_INNER_CIRCLE_FACTOR,
    ALLIANCE_LOSS_REF_P95,
    ALLIANCE_OUTSIDE_CLOSENESS_THRESHOLD,
    ALLIANCE_TOP_GAINS_LIMIT,
)
from app.core.errors import NotFoundError
from app.schemas.decision import (
    AllianceGainItem,
    AllianceLossItem,
    AllianceSimulationResponse,
)
from app.services.decision.context import DecisionContext


def simulate_alliance_ripple(
    target_id: uuid.UUID,
    ctx: DecisionContext,
) -> AllianceSimulationResponse:
    """Execute Alliance & Deal Ripple simulation for target person T (§13.2)."""
    target_id_str = str(target_id)
    target_person = ctx.get_person(target_id)
    if not target_person:
        raise NotFoundError("Target person not found", code="target_not_found")

    now = datetime.now(UTC)
    highlight_node_ids: set[str] = {target_id_str}

    # 1. Gains:
    # for persons P with Tie(T, P) > 0 and closeness(P) < 0.10:
    # gain(P) = Tie(T, P) * (0.5 + 0.5 * influence_norm(P)) * (1.2 if P has business/power edge to T else 1.0)
    ties_from_target = ctx.get_ties_from(target_id)
    t_adj = ctx.store._adj.get(target_id_str, [])
    biz_power_partners = {
        e.target_id
        for e in t_adj
        if e.status != "ended" and e.category in ("business", "power")
    }

    eligible_gains: list[AllianceGainItem] = []
    for p_id_str, tie_val in ties_from_target.items():
        if p_id_str == target_id_str or (ctx.ego_id_str and p_id_str == ctx.ego_id_str):
            continue
        if tie_val <= 0:
            continue

        closeness_val = ctx.get_closeness(p_id_str)
        if closeness_val < ALLIANCE_OUTSIDE_CLOSENESS_THRESHOLD:
            inf_norm = ctx.get_influence_norm(p_id_str)
            has_bp = p_id_str in biz_power_partners
            bp_factor = ALLIANCE_BUSINESS_POWER_FACTOR if has_bp else 1.0
            gain_val = round(tie_val * (0.5 + 0.5 * inf_norm) * bp_factor, 4)

            reason_desc = f"টার্গেটের মাধ্যমে নতুন সংযোগ (টাই: {round(tie_val * 100)}%, প্রভাব: {round(inf_norm * 100)}%)"
            if has_bp:
                reason_desc += " [ব্যবসায়িক/পাওয়ার নেটওয়ার্ক]"

            eligible_gains.append(
                AllianceGainItem(
                    person=ctx.get_person_info(p_id_str),
                    tie_to_target=tie_val,
                    closeness_to_owner=closeness_val,
                    influence_score=round(inf_norm, 4),
                    has_business_power_edge=has_bp,
                    gain_score=gain_val,
                    reason=reason_desc,
                )
            )

    eligible_gains.sort(key=lambda x: x.gain_score, reverse=True)
    gain_sum = round(sum(g.gain_score for g in eligible_gains), 4)
    top_gains = eligible_gains[:ALLIANCE_TOP_GAINS_LIMIT]
    for g in top_gains:
        highlight_node_ids.add(g.person.id)

    # 2. Hidden Losses:
    # (a) owner-circle Q with a conflict edge to T:
    # loss = closeness(Q) * strength/5.0
    # (b) Q with a conflict edge to someone in T's inner circle (Tie >= 0.5):
    # loss = 0.5 * closeness(Q) * strength/5.0
    owner_circle = ctx.get_owner_circle()  # persons Q with closeness(Q) >= 0.20, excluding ego & target
    t_inner_circle = {
        pid
        for pid, tie in ties_from_target.items()
        if tie >= ALLIANCE_INNER_CIRCLE_TIE_THRESHOLD
        and pid != target_id_str
        and (not ctx.ego_id_str or pid != ctx.ego_id_str)
    }

    losses: list[AllianceLossItem] = []
    seen_loss_edges: set[tuple[str, str]] = set()

    for q_id_str in owner_circle:
        q_closeness = ctx.get_closeness(q_id_str)
        q_info = ctx.get_person_info(q_id_str)
        q_adj = ctx.store._adj.get(q_id_str, [])

        for e in q_adj:
            if e.status != "ended" and e.category == "conflict":
                # Check (a): direct conflict with T
                if e.target_id == target_id_str:
                    edge_key = (q_id_str, target_id_str)
                    if edge_key not in seen_loss_edges:
                        seen_loss_edges.add(edge_key)
                        loss_val = round(q_closeness * (e.strength / 5.0), 4)
                        reason = (
                            f"মালিকের ঘনিষ্ঠ ব্যক্তি ({q_info.full_name})-এর সাথে "
                            f"টার্গেটের সরাসরি সংঘাত রয়েছে (তীব্রতা {e.strength}/৫)"
                        )
                        losses.append(
                            AllianceLossItem(
                                person=q_info,
                                target_conflict_person=ctx.get_person_info(target_id_str),
                                is_direct_target_conflict=True,
                                conflict_strength=e.strength,
                                closeness_to_owner=q_closeness,
                                loss_score=loss_val,
                                reason=reason,
                            )
                        )
                        highlight_node_ids.add(q_id_str)

                # Check (b): conflict with someone in T's inner circle (K != Q, K != target)
                elif e.target_id in t_inner_circle and e.target_id != q_id_str:
                    k_id_str = e.target_id
                    edge_key = (q_id_str, k_id_str)
                    if edge_key not in seen_loss_edges:
                        seen_loss_edges.add(edge_key)
                        loss_val = round(
                            ALLIANCE_LOSS_INNER_CIRCLE_FACTOR * q_closeness * (e.strength / 5.0),
                            4,
                        )
                        k_info = ctx.get_person_info(k_id_str)
                        reason = (
                            f"মালিকের ঘনিষ্ঠ ব্যক্তি ({q_info.full_name})-এর সাথে টার্গেটের ঘনিষ্ঠ সহচর "
                            f"({k_info.full_name})-এর সংঘাত রয়েছে (তীব্রতা {e.strength}/৫)"
                        )
                        losses.append(
                            AllianceLossItem(
                                person=q_info,
                                target_conflict_person=k_info,
                                is_direct_target_conflict=False,
                                conflict_strength=e.strength,
                                closeness_to_owner=q_closeness,
                                loss_score=loss_val,
                                reason=reason,
                            )
                        )
                        highlight_node_ids.add(q_id_str)
                        highlight_node_ids.add(k_id_str)

    losses.sort(key=lambda x: x.loss_score, reverse=True)
    loss_sum = round(sum(l.loss_score for l in losses), 4)

    # 3. Derived Net & Normalization:
    gain_sum_norm = gain_sum / ALLIANCE_GAIN_REF_P95
    loss_sum_norm = loss_sum / ALLIANCE_LOSS_REF_P95
    net_normalized = round(gain_sum_norm - loss_sum_norm, 4)
    net_val = round(gain_sum - loss_sum, 4)

    # 4. Summaries:
    summary_en = (
        f"Alliance with {target_person.full_name} unlocks access to {len(eligible_gains)} new contacts "
        f"(Gain Sum: {gain_sum}). However, it triggers {len(losses)} internal friction points "
        f"(Loss Sum: {loss_sum}). Normalized net indicator: {net_normalized:+.2f} (indicative only)."
    )
    summary_bn = (
        f"{target_person.full_name}-এর সাথে জোট গড়লে {len(eligible_gains)} জন নতুন ব্যক্তির সংযোগ অর্জিত হবে "
        f"(লাভ স্কোর: {gain_sum})। কিন্তু এতে মালিকের বলয়ের {len(losses)}টি অভ্যন্তরীণ দ্বন্দ্ব মাথাচাড়া দিতে পারে "
        f"(ক্ষতি স্কোর: {loss_sum})। নেট নির্দেশক: {net_normalized:+.2f} (শুধুমাত্র নির্দেশক)।"
    )

    return AllianceSimulationResponse(
        target=ctx.get_person_info(target_id),
        gains=top_gains,
        gain_sum=gain_sum,
        losses=losses,
        loss_sum=loss_sum,
        net=net_val,
        net_normalized=net_normalized,
        net_label="indicative only",
        highlight_node_ids=sorted(list(highlight_node_ids)),
        generated_at=now.isoformat(),
        summary_en=summary_en,
        summary_bn=summary_bn,
        is_estimate=True,
    )
