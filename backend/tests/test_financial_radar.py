"""Unit tests for Financial Risk Radar (§13.3, T12.4).

Verifies:
1. Totals (receivables, payables, overdue).
2. Single debtor default probability calculation.
3. Overdue impact on default probability.
4. Chain default risk escalation from indirect debtors.
5. Payables due soon filtering (<= 14 days / overdue).
"""

from datetime import UTC, date, datetime, timedelta
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.db import SessionLocal
from app.core.deps import get_current_user, limiter
from app.graph.store import get_graph_store
from app.main import app
from app.models.note import Note
from app.models.person import Person
from app.models.relationship import Relationship
from app.models.user import User

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    limiter.enabled = False
    test_user = User(id=uuid.uuid4(), username="test_owner", password_hash="test")
    app.dependency_overrides[get_current_user] = lambda: test_user
    store = get_graph_store()
    store._version = -1
    store._last_check = 0.0

    db = SessionLocal()
    try:
        db.query(Note).delete()
        db.query(Relationship).delete()
        db.query(Person).delete()
        db.query(User).delete()
        db.commit()
    finally:
        db.close()
    yield
    app.dependency_overrides.pop(get_current_user, None)


def test_financial_risk_radar_scenarios():
    """Test Financial Risk Radar covering single debtor, overdue debtor, and chain default."""
    db = SessionLocal()
    try:
        today = datetime.now(UTC).date()

        # 1. Create nodes:
        ego = Person(id=uuid.uuid4(), full_name="Owner Ego", is_self=True, search_text="owner")
        debtor_a = Person(id=uuid.uuid4(), full_name="Debtor Alpha", search_text="alpha")
        debtor_b = Person(id=uuid.uuid4(), full_name="Debtor Beta (Overdue)", search_text="beta")
        debtor_c = Person(id=uuid.uuid4(), full_name="Debtor Gamma (Chain)", search_text="gamma")
        y_indirect = Person(id=uuid.uuid4(), full_name="Debtor of Gamma", search_text="yind")
        creditor_ext = Person(id=uuid.uuid4(), full_name="External Creditor", search_text="crext")
        supplier_p = Person(id=uuid.uuid4(), full_name="Supplier Payable", search_text="supp")

        db.add_all([ego, debtor_a, debtor_b, debtor_c, y_indirect, creditor_ext, supplier_p])
        db.commit()

        # Helper to create directed relationship taking canonical ordering into account
        def make_rel(p_src, p_dst, cat, code_src_to_dst, strength=3, status="active"):
            # GraphStore rebuild:
            # If a < b: a->b code, b->a inverse_code
            # Here:
            # code "creditor": inverse "debtor"
            # code "debtor": inverse "creditor"
            if p_src.id < p_dst.id:
                u, v = p_src.id, p_dst.id
                code = code_src_to_dst
            else:
                u, v = p_dst.id, p_src.id
                inv = "debtor" if code_src_to_dst == "creditor" else "creditor"
                code = inv

            return Relationship(
                id=uuid.uuid4(),
                person_a_id=u,
                person_b_id=v,
                category=cat,
                type_code=code,
                strength=strength,
                status=status,
            )

        # Edges:
        # Debtor B is debtor to External Creditor (B owes creditor_ext)
        # B -> creditor_ext is debtor
        r_b_debt = make_rel(debtor_b, creditor_ext, "business", "debtor", 3)

        # Debtor C is creditor to y_indirect (y_indirect owes C)
        # C -> y_indirect is creditor
        r_c_y = make_rel(debtor_c, y_indirect, "business", "creditor", 3)

        db.add_all([r_b_debt, r_c_y])
        db.commit()

        # Notes:
        # Note 1: Debtor A owes 100,000 BDT, due in 30 days (not overdue)
        n1 = Note(
            id=uuid.uuid4(),
            person_id=debtor_a.id,
            category="money",
            priority="normal",
            body="Receivable from Alpha",
            amount=100000.0,
            money_direction="receivable",
            due_date=today + timedelta(days=30),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="receivable alpha",
        )

        # Note 2: Debtor B owes 50,000 BDT, due 10 days AGO (overdue)
        n2 = Note(
            id=uuid.uuid4(),
            person_id=debtor_b.id,
            category="money",
            priority="urgent",
            body="Overdue receivable from Beta",
            amount=50000.0,
            money_direction="receivable",
            due_date=today - timedelta(days=10),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="overdue beta",
        )

        # Note 3: Debtor C owes 200,000 BDT, due in 20 days (not overdue)
        n3 = Note(
            id=uuid.uuid4(),
            person_id=debtor_c.id,
            category="money",
            priority="important",
            body="Receivable from Gamma with chain debtor",
            amount=200000.0,
            money_direction="receivable",
            due_date=today + timedelta(days=20),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="receivable gamma",
        )

        # Payables:
        # P1: 40,000 due in 5 days (due soon)
        p1 = Note(
            id=uuid.uuid4(),
            person_id=supplier_p.id,
            category="money",
            priority="important",
            body="Payable to supplier due in 5 days",
            amount=40000.0,
            money_direction="payable",
            due_date=today + timedelta(days=5),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="payable supplier soon",
        )

        # P2: 10,000 overdue by 3 days
        p2 = Note(
            id=uuid.uuid4(),
            person_id=supplier_p.id,
            category="money",
            priority="urgent",
            body="Overdue payable to supplier",
            amount=10000.0,
            money_direction="payable",
            due_date=today - timedelta(days=3),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="overdue payable supplier",
        )

        # P3: 80,000 due in 45 days (NOT due soon, should be excluded from payables_due_soon)
        p3 = Note(
            id=uuid.uuid4(),
            person_id=supplier_p.id,
            category="money",
            priority="normal",
            body="Long term payable due in 45 days",
            amount=80000.0,
            money_direction="payable",
            due_date=today + timedelta(days=45),
            is_resolved=False,
            rank_ts=datetime.now(UTC),
            search_text="long term payable",
        )

        db.add_all([n1, n2, n3, p1, p2, p3])
        db.commit()

        get_graph_store()._last_check = 0.0

        # Run radar
        res = client.get("/api/v1/decision/financial-radar", headers={"Authorization": "Bearer t"})
        assert res.status_code == 200, res.text
        data = res.json()

        assert data["is_estimate"] is True

        # 1. Verify Totals
        # Receivables: 100k + 50k + 200k = 350,000
        assert data["receivable_total"] == 350000.0
        # Payables: 40k + 10k + 80k = 130,000
        assert data["payable_total"] == 130000.0
        # Overdue: 50,000 (from Beta)
        assert data["overdue_receivable"] == 50000.0

        # 2. Verify Debtor A (Single debtor, no overdue, no chain)
        debtors = data["debtors"]
        assert len(debtors) == 3

        d_a = next(d for d in debtors if d["person"]["id"] == str(debtor_a.id))
        assert d_a["amount_owed"] == 100000.0
        assert d_a["overdue_amount"] == 0.0
        assert d_a["overdue_ratio"] == 0.0
        assert d_a["debts_owed_count"] == 0
        # p_default = 0.5 * (1 - 0.5) + 0 + 0 = 0.25
        assert d_a["p_default"] == 0.25
        assert d_a["p_chain"] == 0.25
        assert d_a["expected_loss"] == 25000.0

        # 3. Verify Debtor B (Overdue debtor with 1 external debt)
        d_b = next(d for d in debtors if d["person"]["id"] == str(debtor_b.id))
        assert d_b["amount_owed"] == 50000.0
        assert d_b["overdue_amount"] == 50000.0
        assert d_b["overdue_ratio"] == 1.0
        assert d_b["debts_owed_count"] == 1
        # p_default = 0.5 * 0.5 + 0.3 * 1.0 + 0.2 * (1/3) = 0.25 + 0.30 + 0.0667 = 0.6167
        expected_p_def_b = round(0.25 + 0.30 + (0.2 / 3.0), 4)
        assert d_b["p_default"] == expected_p_def_b
        assert d_b["p_chain"] == expected_p_def_b
        assert d_b["expected_loss"] == round(50000.0 * (0.25 + 0.30 + (0.2 / 3.0)), 2)

        # 4. Verify Debtor C (Chain default via y_indirect)
        d_c = next(d for d in debtors if d["person"]["id"] == str(debtor_c.id))
        assert d_c["amount_owed"] == 200000.0
        assert d_c["overdue_amount"] == 0.0
        assert d_c["p_default"] == 0.25
        # y_indirect owes C, so y_indirect has 1 debtor edge (debts_count=1)
        # y_p_def = 0.5 * 0.5 + 0.2 * (1/3) = 0.25 + 0.0667 = 0.3167
        # y_factor = 1 - 0.5 * y_p_def
        # p_chain = 1 - (1 - 0.25) * y_factor > 0.25
        assert d_c["p_chain"] > d_c["p_default"], "Chain default must strictly increase risk probability"
        assert len(d_c["chain_debtors"]) == 1
        assert d_c["chain_debtors"][0]["id"] == str(y_indirect.id)

        # 5. Verify Payables Due Soon
        payables = data["payables_due_soon"]
        # Must contain P1 (due in 5 days) and P2 (overdue by 3 days), but NOT P3 (due in 45 days)
        p_ids = [p["note_id"] for p in payables]
        assert str(p1.id) in p_ids
        assert str(p2.id) in p_ids
        assert str(p3.id) not in p_ids, "Payable due in 45 days must not be in due soon list (<= 14 days)"

        # Check overdue flags
        p2_item = next(p for p in payables if p["note_id"] == str(p2.id))
        assert p2_item["is_overdue"] is True
        assert p2_item["days_left"] == -3

        p1_item = next(p for p in payables if p["note_id"] == str(p1.id))
        assert p1_item["is_overdue"] is False
        assert p1_item["days_left"] == 5

        # 6. Verify Highlights
        highlights = data["highlight_node_ids"]
        assert str(debtor_a.id) in highlights
        assert str(debtor_b.id) in highlights
        assert str(debtor_c.id) in highlights
        assert str(y_indirect.id) in highlights

    finally:
        db.close()
