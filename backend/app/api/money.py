import json
import re
from datetime import date
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import AppError, current_user
from app.core.time_utils import iso_utc, today_ist
from app.models import Budget, Expense, SavingsGoal
from app.schemas import text
from app.services import llm

router = APIRouter(prefix="/money", tags=["money"])

DEFAULT_CATEGORIES = ["food", "travel", "bills", "learning", "personal", "other"]


def _paise_to_rupees_str(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    p = abs(paise)
    return f"{sign}{p // 100}.{p % 100:02d}"


def _parse_month(month: str | None) -> tuple[str, date, date]:
    if not month:
        d = today_ist()
        month = f"{d.year:04d}-{d.month:02d}"
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise AppError(422, "invalid_month", "Month must be YYYY-MM")
    year, mon = int(month[:4]), int(month[5:7])
    if mon < 1 or mon > 12:
        raise AppError(422, "invalid_month", "Month must be 01..12")
    start = date(year, mon, 1)
    end = date(year + (mon == 12), (mon % 12) + 1, 1)
    return month, start, end


class ExpenseCreate(BaseModel):
    amount_paise: int = Field(gt=0, le=100_000_000)
    category: text(40)
    note: str = Field("", max_length=200)
    day: date | None = None


class ExpenseUpdate(BaseModel):
    amount_paise: int | None = Field(None, gt=0, le=100_000_000)
    category: text(40) | None = None
    note: str | None = Field(None, max_length=200)
    day: date | None = None


class BudgetSet(BaseModel):
    monthly_limit_paise: int = Field(ge=0, le=100_000_000)


class GoalCreate(BaseModel):
    name: text(120)
    target_paise: int = Field(gt=0, le=1_000_000_000)
    saved_paise: int = Field(0, ge=0, le=1_000_000_000)
    target_date: date | None = None


class GoalUpdate(BaseModel):
    name: text(120) | None = None
    target_paise: int | None = Field(None, gt=0, le=1_000_000_000)
    saved_paise: int | None = Field(None, ge=0, le=1_000_000_000)
    target_date: date | None = None


def _expense_out(e: Expense) -> dict:
    return {
        "id": e.id,
        "user_id": e.user_id,
        "amount_paise": e.amount_paise,
        "amount_rupees": _paise_to_rupees_str(e.amount_paise),
        "category": e.category,
        "note": e.note,
        "day": e.day.isoformat(),
        "created_at": iso_utc(e.created_at),
        "updated_at": iso_utc(e.updated_at),
    }


def _budget_out(b: Budget) -> dict:
    return {
        "id": b.id,
        "user_id": b.user_id,
        "category": b.category,
        "monthly_limit_paise": b.monthly_limit_paise,
        "monthly_limit_rupees": _paise_to_rupees_str(b.monthly_limit_paise),
        "created_at": iso_utc(b.created_at),
        "updated_at": iso_utc(b.updated_at),
    }


def _goal_out(g: SavingsGoal) -> dict:
    pct = round(100 * g.saved_paise / g.target_paise, 1) if g.target_paise else 0.0
    return {
        "id": g.id,
        "user_id": g.user_id,
        "name": g.name,
        "target_paise": g.target_paise,
        "target_rupees": _paise_to_rupees_str(g.target_paise),
        "saved_paise": g.saved_paise,
        "saved_rupees": _paise_to_rupees_str(g.saved_paise),
        "progress_percent": min(100.0, pct),
        "target_date": g.target_date.isoformat() if g.target_date else None,
        "created_at": iso_utc(g.created_at),
        "updated_at": iso_utc(g.updated_at),
    }


@router.post("/expenses", status_code=201)
def create_expense(body: ExpenseCreate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    exp = Expense(
        user_id=uid,
        amount_paise=body.amount_paise,
        category=body.category.lower(),
        note=body.note.strip(),
        day=body.day or today_ist(),
    )
    db.add(exp)
    db.commit()
    return _expense_out(exp)


@router.get("/expenses")
def list_expenses(
    month: str | None = Query(None),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    _, start, end = _parse_month(month)
    rows = db.scalars(
        select(Expense)
        .where(Expense.user_id == uid, Expense.day >= start, Expense.day < end)
        .order_by(Expense.day.desc(), Expense.id.desc())
    ).all()
    return [_expense_out(e) for e in rows]


@router.patch("/expenses/{expense_id}")
def update_expense(
    expense_id: int,
    body: ExpenseUpdate,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp or exp.user_id != uid:
        raise AppError(404, "expense_not_found", "Expense not found")
    if body.amount_paise is not None:
        exp.amount_paise = body.amount_paise
    if body.category is not None:
        exp.category = body.category.lower()
    if body.note is not None:
        exp.note = body.note.strip()
    if body.day is not None:
        exp.day = body.day
    db.commit()
    return _expense_out(exp)


@router.delete("/expenses/{expense_id}")
def delete_expense(expense_id: int, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    exp = db.get(Expense, expense_id)
    if not exp or exp.user_id != uid:
        raise AppError(404, "expense_not_found", "Expense not found")
    db.delete(exp)
    db.commit()
    return {"deleted": True, "id": expense_id}


@router.get("/budgets")
def list_budgets(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Budget).where(Budget.user_id == uid).order_by(Budget.category)).all()
    return [_budget_out(b) for b in rows]


@router.put("/budgets/{category}")
def set_budget(
    category: str,
    body: BudgetSet,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    cat = category.strip().lower()
    if not cat or len(cat) > 40:
        raise AppError(422, "invalid_category", "Invalid category name")
    b = db.scalar(select(Budget).where(Budget.user_id == uid, Budget.category == cat))
    b = b or Budget(user_id=uid, category=cat, monthly_limit_paise=body.monthly_limit_paise)
    b.monthly_limit_paise = body.monthly_limit_paise
    db.add(b)
    db.commit()
    return _budget_out(b)


@router.get("/summary")
def monthly_summary(
    month: str | None = Query(None),
    explain: bool = Query(False),
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    month_str, start, end = _parse_month(month)
    expenses = db.scalars(
        select(Expense).where(Expense.user_id == uid, Expense.day >= start, Expense.day < end)
    ).all()
    budgets = {
        b.category: b.monthly_limit_paise
        for b in db.scalars(select(Budget).where(Budget.user_id == uid)).all()
    }
    totals_paise: dict[str, int] = {}
    for e in expenses:
        totals_paise[e.category] = totals_paise.get(e.category, 0) + e.amount_paise

    cats = sorted(set(totals_paise) | set(budgets))
    by_category = []
    nudges = []
    for cat in cats:
        spent = totals_paise.get(cat, 0)
        limit = budgets.get(cat)
        pct = round(100 * spent / limit, 1) if limit and limit > 0 else None
        status = "ok"
        if pct is not None and pct >= 100.0:
            status = "exceeded"
            nudges.append(
                {
                    "category": cat,
                    "level": "exceeded",
                    "percent_used": pct,
                    "message": f"{cat.title()} exceeded its monthly budget ({pct}% used).",
                }
            )
        elif pct is not None and pct >= 80.0:
            status = "warning"
            nudges.append(
                {
                    "category": cat,
                    "level": "warning",
                    "percent_used": pct,
                    "message": f"{cat.title()} reached {pct}% of its monthly budget.",
                }
            )
        by_category.append(
            {
                "category": cat,
                "spent_paise": spent,
                "spent_rupees": _paise_to_rupees_str(spent),
                "budget_paise": limit,
                "budget_rupees": _paise_to_rupees_str(limit) if limit is not None else None,
                "percent_used": pct,
                "status": status,
            }
        )
    by_category.sort(key=lambda x: x["spent_paise"], reverse=True)
    total_spent = sum(totals_paise.values())
    result = {
        "month": month_str,
        "categories": DEFAULT_CATEGORIES,
        "total_paise": total_spent,
        "total_rupees": _paise_to_rupees_str(total_spent),
        "by_category": by_category,
        "nudges": nudges,
        "explanation": None,
    }
    if explain and total_spent > 0:
        try:
            prompt = (
                "Explain these monthly spending numbers in 2 plain sentences. "
                "NEVER give investment advice or invent numbers."
            )
            raw = llm.get_llm().complete(prompt, json.dumps({"total_rupees": result["total_rupees"], "by_category": by_category, "nudges": nudges}))
            result["explanation"] = raw if "stub" not in raw.lower() else None
        except llm.ProviderError:
            result["explanation"] = None
    return result


@router.get("/goals")
def list_goals(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == uid).order_by(SavingsGoal.id.desc())).all()
    return [_goal_out(g) for g in rows]


@router.post("/goals", status_code=201)
def create_goal(body: GoalCreate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    g = SavingsGoal(
        user_id=uid,
        name=body.name,
        target_paise=body.target_paise,
        saved_paise=body.saved_paise,
        target_date=body.target_date,
    )
    db.add(g)
    db.commit()
    return _goal_out(g)


@router.patch("/goals/{goal_id}")
def update_goal(
    goal_id: int,
    body: GoalUpdate,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    g = db.get(SavingsGoal, goal_id)
    if not g or g.user_id != uid:
        raise AppError(404, "goal_not_found", "Savings goal not found")
    if body.name is not None:
        g.name = body.name
    if body.target_paise is not None:
        g.target_paise = body.target_paise
    if body.saved_paise is not None:
        g.saved_paise = body.saved_paise
    if body.target_date is not None:
        g.target_date = body.target_date
    db.commit()
    return _goal_out(g)
