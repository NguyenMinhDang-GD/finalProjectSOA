from __future__ import annotations

from datetime import date, datetime, time as dt_time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PaymentAttempt, ReconciliationCase, RefundTransaction
from app.schemas import FinancialSummaryResponse, ReconciliationReasonBreakdownItem

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_FINANCIAL_DAYS = 90
RECEIPT_ATTEMPT_OUTCOMES = ("SUCCEEDED", "OVERPAID", "UNDERPAID", "DUPLICATE", "LATE")


async def get_financial_summary(
    db: AsyncSession,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> FinancialSummaryResponse:
    today_vn = datetime.now(VN_TZ).date()

    if start_date is None and end_date is None:
        end_date = today_vn
        start_date = end_date - timedelta(days=6)
    elif start_date is not None and end_date is None:
        end_date = start_date
    elif start_date is None and end_date is not None:
        start_date = end_date

    assert start_date is not None and end_date is not None
    if end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_date must be greater than or equal to start_date",
        )
    if (end_date - start_date).days + 1 > MAX_FINANCIAL_DAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date range cannot exceed {MAX_FINANCIAL_DAYS} days",
        )

    window_start_utc = datetime.combine(start_date, dt_time.min, tzinfo=VN_TZ).astimezone(timezone.utc)
    window_end_utc = datetime.combine(end_date + timedelta(days=1), dt_time.min, tzinfo=VN_TZ).astimezone(timezone.utc)

    # 1. Receipt-level simulated collections from PaymentAttempt (by created_at).
    # Duplicate callback replays (same provider_tx_id) are short-circuited before creating PaymentAttempt rows,
    # whereas genuine partial (UNDERPAID), OVERPAID, DUPLICATE (distinct tx), and LATE receipts each have their own
    # timestamped PaymentAttempt row. Explicit FAILED attempts have outcome="FAILED" and received_amount=0.
    attempt_row = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (PaymentAttempt.outcome.in_(RECEIPT_ATTEMPT_OUTCOMES), PaymentAttempt.received_amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("gross_collected_vnd"),
                func.coalesce(
                    func.sum(case((PaymentAttempt.outcome.in_(RECEIPT_ATTEMPT_OUTCOMES), 1), else_=0)),
                    0,
                ).label("successful_payment_count"),
                func.coalesce(
                    func.sum(case((PaymentAttempt.outcome == "FAILED", 1), else_=0)),
                    0,
                ).label("failed_payment_count"),
            ).where(
                PaymentAttempt.created_at >= window_start_utc,
                PaymentAttempt.created_at < window_end_utc,
            )
        )
    ).one()

    gross_collected_vnd = int(attempt_row.gross_collected_vnd or 0)
    successful_payment_count = int(attempt_row.successful_payment_count or 0)
    failed_payment_count = int(attempt_row.failed_payment_count or 0)

    # 2. Refunds (only SUCCEEDED count toward successful_refund_vnd; pending states tracked separately)
    effective_refund_ts = func.coalesce(
        RefundTransaction.completed_at,
        RefundTransaction.updated_at,
        RefundTransaction.created_at,
    )
    refund_row = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (RefundTransaction.status == "SUCCEEDED", RefundTransaction.refunded_amount),
                            else_=0,
                        )
                    ),
                    0,
                ).label("successful_refund_vnd"),
                func.coalesce(
                    func.sum(case((RefundTransaction.status == "SUCCEEDED", 1), else_=0)),
                    0,
                ).label("successful_refund_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                RefundTransaction.status.in_(["REQUESTED", "APPROVED", "PROCESSING"]),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("pending_refund_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                RefundTransaction.status.in_(["REQUESTED", "APPROVED", "PROCESSING"]),
                                RefundTransaction.requested_amount,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ).label("pending_refund_vnd"),
            ).where(
                effective_refund_ts >= window_start_utc,
                effective_refund_ts < window_end_utc,
            )
        )
    ).one()

    successful_refund_vnd = int(refund_row.successful_refund_vnd or 0)
    successful_refund_count = int(refund_row.successful_refund_count or 0)
    pending_refund_count = int(refund_row.pending_refund_count or 0)
    pending_refund_vnd = int(refund_row.pending_refund_vnd or 0)

    net_collected_vnd = gross_collected_vnd - successful_refund_vnd

    # 3. Unresolved reconciliation breakdown by case_type (OPEN / IN_REVIEW)
    recon_rows = (
        await db.execute(
            select(
                ReconciliationCase.case_type,
                func.count(ReconciliationCase.id).label("case_count"),
                func.coalesce(func.sum(ReconciliationCase.discrepancy_amount), 0).label("total_discrepancy_vnd"),
            )
            .where(
                ReconciliationCase.status.in_(["OPEN", "IN_REVIEW"]),
                ReconciliationCase.created_at >= window_start_utc,
                ReconciliationCase.created_at < window_end_utc,
            )
            .group_by(ReconciliationCase.case_type)
            .order_by(ReconciliationCase.case_type)
        )
    ).all()

    reconciliation_by_reason = [
        ReconciliationReasonBreakdownItem(
            case_type=r.case_type,
            case_count=int(r.case_count or 0),
            total_discrepancy_vnd=int(r.total_discrepancy_vnd or 0),
        )
        for r in recon_rows
    ]
    unresolved_reconciliation_count = sum(item.case_count for item in reconciliation_by_reason)

    return FinancialSummaryResponse(
        start_date=start_date,
        end_date=end_date,
        reporting_timezone="Asia/Ho_Chi_Minh",
        currency="VND",
        is_simulated=True,
        gross_collected_vnd=gross_collected_vnd,
        successful_refund_vnd=successful_refund_vnd,
        net_collected_vnd=net_collected_vnd,
        successful_payment_count=successful_payment_count,
        successful_refund_count=successful_refund_count,
        failed_payment_count=failed_payment_count,
        pending_refund_count=pending_refund_count,
        pending_refund_vnd=pending_refund_vnd,
        unresolved_reconciliation_count=unresolved_reconciliation_count,
        reconciliation_by_reason=reconciliation_by_reason,
    )
