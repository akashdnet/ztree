r"""Financial Risk Radar service (§13.3, T12.4).

Computes:
1. Totals: receivable_total, payable_total, overdue_receivable.
2. Per debtor X:
   p_default(X) = clamp(0.5 * (1 - reliability(X)/100) + 0.3 * overdue_ratio(X) + 0.2 * min(1, debts_owed_by(X)/3), 0, 1)
3. Chain default risk:
   p_chain(X) = 1 - (1 - p_default(X)) * \prod_{Y \in debtors_of(X)} (1 - 0.5 * p_default(Y))
4. Expected loss = amount_owed(X) * p_chain(X)
5. Payables due soon (within 14 days or overdue).
"""

from datetime import UTC, datetime, timedelta
import uuid

from app.core.constants import (
    DEFAULT_RELIABILITY_NORM,
    FINANCIAL_PAYABLES_DUE_DAYS,
    FINANCIAL_RADAR_DEBTS_SCALE,
    FINANCIAL_RADAR_INDIRECT_FACTOR,
    FINANCIAL_RISK_LOW_THRESHOLD,
    FINANCIAL_RISK_MED_THRESHOLD,
)
from app.models.institution import Institution
from app.models.note import Note
from app.models.person import Person
from app.schemas.decision import (
    DebtorRiskItem,
    DecisionPersonInfo,
    FinancialRiskRadarResponse,
    PayableItem,
)
from app.services.decision.context import DecisionContext


def get_financial_risk_radar(
    ctx: DecisionContext,
) -> FinancialRiskRadarResponse:
    """Compute Financial Risk Radar (§13.3)."""
    now = datetime.now(UTC)
    today = now.date()
    highlight_node_ids: set[str] = set()

    # 1. Fetch all unresolved money notes
    notes = (
        ctx.db.query(Note)
        .filter(
            Note.category == "money",
            Note.is_resolved.is_(False),
            Note.deleted_at.is_(None),
            Note.amount.is_not(None),
            Note.amount > 0,
        )
        .all()
    )

    receivable_notes: list[Note] = []
    payable_notes: list[Note] = []
    receivable_total = 0.0
    payable_total = 0.0
    overdue_receivable = 0.0

    for n in notes:
        amt = float(n.amount or 0)
        if n.money_direction == "receivable":
            receivable_notes.append(n)
            receivable_total += amt
            if n.due_date and n.due_date < today:
                overdue_receivable += amt
        elif n.money_direction == "payable":
            payable_notes.append(n)
            payable_total += amt

    receivable_total = round(receivable_total, 2)
    payable_total = round(payable_total, 2)
    overdue_receivable = round(overdue_receivable, 2)

    # Set of persons who have direct notes with owner
    direct_note_person_ids = {str(n.person_id) for n in notes if n.person_id}

    # 2. Group receivable notes by debtor person_id
    debtor_map: dict[str, list[Note]] = {}
    for n in receivable_notes:
        if n.person_id:
            pid_str = str(n.person_id)
            debtor_map.setdefault(pid_str, []).append(n)

    debtor_items: list[DebtorRiskItem] = []

    for pid_str, p_notes in debtor_map.items():
        highlight_node_ids.add(pid_str)
        p_info = ctx.get_person_info(pid_str)

        amount_owed = sum(float(n.amount or 0) for n in p_notes)
        overdue_amt = sum(float(n.amount or 0) for n in p_notes if n.due_date and n.due_date < today)
        overdue_ratio = round(overdue_amt / amount_owed, 4) if amount_owed > 0 else 0.0

        # Debts owed by X: active edges where X is the debtor
        x_adj = ctx.store._adj.get(pid_str, [])
        debts_owed_count = sum(
            1 for e in x_adj if e.status != "ended" and e.type_code == "debtor"
        )

        rel_norm = ctx.get_reliability_norm(pid_str)
        p_def_raw = (
            0.5 * (1.0 - rel_norm)
            + 0.3 * overdue_ratio
            + 0.2 * min(1.0, debts_owed_count / FINANCIAL_RADAR_DEBTS_SCALE)
        )
        p_default = min(1.0, max(0.0, p_def_raw))

        # Chain default risk: persons Y who are X's debtors by edge (X is creditor)
        # and for whom the owner has no direct note
        chain_debtor_ids: list[str] = []
        chain_product = 1.0

        for e in x_adj:
            if (
                e.status != "ended"
                and e.type_code == "creditor"
                and e.target_id not in direct_note_person_ids
                and (not ctx.ego_id_str or e.target_id != ctx.ego_id_str)
                and e.target_id != pid_str
            ):
                y_id_str = e.target_id
                chain_debtor_ids.append(y_id_str)
                highlight_node_ids.add(y_id_str)

                # Compute p_default for Y
                y_rel_norm = ctx.get_reliability_norm(y_id_str)
                y_adj = ctx.store._adj.get(y_id_str, [])
                y_debts_count = sum(
                    1 for ye in y_adj if ye.status != "ended" and ye.type_code == "debtor"
                )
                y_p_def_raw = 0.5 * (1.0 - y_rel_norm) + 0.2 * min(
                    1.0, y_debts_count / FINANCIAL_RADAR_DEBTS_SCALE
                )
                y_p_default = min(1.0, max(0.0, y_p_def_raw))

                chain_product *= 1.0 - FINANCIAL_RADAR_INDIRECT_FACTOR * y_p_default

        p_chain = min(1.0, max(0.0, 1.0 - (1.0 - p_default) * chain_product))
        expected_loss = round(amount_owed * p_chain, 2)

        if p_chain < FINANCIAL_RISK_LOW_THRESHOLD:
            risk_label = "low"
        elif p_chain < FINANCIAL_RISK_MED_THRESHOLD:
            risk_label = "medium"
        else:
            risk_label = "high"

        chain_debtor_infos = [ctx.get_person_info(yid) for yid in chain_debtor_ids]

        reason_parts = [
            f"ডিফল্ট সম্ভাবনা: {round(p_default * 100)}%",
            f"নির্ভরযোগ্যতা: {round(rel_norm * 100)}%",
        ]
        if overdue_amt > 0:
            reason_parts.append(f"মেয়াদোত্তীর্ণ: {round(overdue_amt):,} ৳ ({round(overdue_ratio * 100)}%)")
        if debts_owed_count > 0:
            reason_parts.append(f"অন্যান্য ঋণ: {debts_owed_count}টি")
        if chain_debtor_ids:
            reason_parts.append(
                f"শৃঙ্খল ডিফল্ট প্রভাব: {len(chain_debtor_ids)} জন দেনাদার বকেয়া রাখলে ঝুঁকি বেড়ে {round(p_chain * 100)}%"
            )

        reason = " | ".join(reason_parts)

        debtor_items.append(
            DebtorRiskItem(
                person=p_info,
                amount_owed=round(amount_owed, 2),
                overdue_amount=round(overdue_amt, 2),
                overdue_ratio=round(overdue_ratio, 4),
                debts_owed_count=debts_owed_count,
                reliability_score=round(rel_norm, 4),
                p_default=round(p_default, 4),
                p_chain=round(p_chain, 4),
                chain_debtors=chain_debtor_infos,
                expected_loss=expected_loss,
                risk_label=risk_label,
                reason=reason,
            )
        )

    debtor_items.sort(key=lambda x: x.expected_loss, reverse=True)
    total_expected_loss = round(sum(d.expected_loss for d in debtor_items), 2)

    # 3. Payables due soon (within 14 days or overdue)
    due_limit = today + timedelta(days=FINANCIAL_PAYABLES_DUE_DAYS)
    payables_due_soon: list[PayableItem] = []

    for n in payable_notes:
        is_relevant = False
        days_left = None
        is_overdue = False

        if n.due_date:
            if n.due_date <= due_limit:
                is_relevant = True
                days_diff = (n.due_date - today).days
                days_left = days_diff
                is_overdue = days_diff < 0
        elif n.priority in ("important", "urgent"):
            # If no due date but high priority, surface as pending payable
            is_relevant = True
            is_overdue = False

        if is_relevant:
            person_info = ctx.get_person_info(str(n.person_id)) if n.person_id else None
            inst_name = None
            if n.institution_id:
                inst = ctx.db.query(Institution).filter(Institution.id == n.institution_id).first()
                if inst:
                    inst_name = inst.name

            body_snip = (n.body[:60] + "...") if len(n.body) > 60 else n.body
            payables_due_soon.append(
                PayableItem(
                    note_id=str(n.id),
                    person=person_info,
                    institution_name=inst_name,
                    amount=round(float(n.amount or 0), 2),
                    due_date=n.due_date.isoformat() if n.due_date else None,
                    days_left=days_left,
                    is_overdue=is_overdue,
                    priority=n.priority,
                    body_snippet=body_snip,
                )
            )

    payables_due_soon.sort(
        key=lambda x: (x.days_left if x.days_left is not None else 9999, -x.amount)
    )

    # 4. Summaries
    summary_en = (
        f"Receivables: {receivable_total:,.2f} BDT (Overdue: {overdue_receivable:,.2f} BDT across {len(debtor_items)} debtors). "
        f"Total Expected Loss: {total_expected_loss:,.2f} BDT. "
        f"Payables: {payable_total:,.2f} BDT ({len(payables_due_soon)} due soon/urgent)."
    )
    summary_bn = (
        f"মোট পাওনা: {receivable_total:,.2f} ৳ (মেয়াদোত্তীর্ণ: {overdue_receivable:,.2f} ৳, দেনাদার: {len(debtor_items)} জন)। "
        f"প্রত্যাশিত ক্ষতি: {total_expected_loss:,.2f} ৳। "
        f"মোট দেনা: {payable_total:,.2f} ৳ (আসন্ন/জরুরি পরিশোধ: {len(payables_due_soon)}টি)।"
    )

    return FinancialRiskRadarResponse(
        receivable_total=receivable_total,
        payable_total=payable_total,
        overdue_receivable=overdue_receivable,
        total_expected_loss=total_expected_loss,
        debtors=debtor_items,
        payables_due_soon=payables_due_soon,
        highlight_node_ids=sorted(list(highlight_node_ids)),
        generated_at=now.isoformat(),
        summary_en=summary_en,
        summary_bn=summary_bn,
        is_estimate=True,
    )
