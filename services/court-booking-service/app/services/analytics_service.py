from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time as dt_time, timedelta, timezone
import uuid
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    BookingOrder,
    BookingSlot,
    Branch,
    Court,
    Location,
    MaintenanceBlock,
    PricingRule,
)
from app.schemas import (
    BookingRecommendationItem,
    BookingRecommendationsResponse,
    CourtUtilizationItem,
    CourtUtilizationResponse,
    DateUtilizationItem,
    LocationUtilizationItem,
    PeakOffPeakBreakdown,
    UtilizationMetrics,
)
from app.services.booking_service import _find_slot_price

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
OPEN_HOUR = 5
CLOSE_HOUR = 22
MAX_UTILIZATION_DAYS = 31
MAX_RECOMMENDATIONS = 5


def _format_branch_name(branch: Branch | None) -> str:
    if not branch:
        return ""
    if branch.title_note:
        return f"Chi nhánh {branch.branch_number} - {branch.title_note}"
    return f"Chi nhánh {branch.branch_number}"


@dataclass
class _Accumulator:
    operating_hours: int = 0
    maintenance_blocked_hours: int = 0
    confirmed_reserved_hours: int = 0
    pending_held_hours: int = 0
    available_hours: int = 0
    no_show_hours: int = 0
    admitted_scheduled_hours: int = 0

    def add_cell(
        self,
        *,
        is_maint: bool,
        is_confirmed: bool,
        is_pending: bool,
        is_no_show: bool,
        is_admitted: bool,
    ) -> None:
        self.operating_hours += 1
        if is_maint:
            self.maintenance_blocked_hours += 1
        if is_confirmed:
            self.confirmed_reserved_hours += 1
        elif is_pending and not is_maint:
            self.pending_held_hours += 1
        elif not is_maint:
            self.available_hours += 1

        if is_no_show:
            self.no_show_hours += 1
        if is_admitted:
            self.admitted_scheduled_hours += 1

    def to_metrics(self) -> UtilizationMetrics:
        usable = max(0, self.operating_hours - self.maintenance_blocked_hours)
        if usable > 0:
            pct: float | None = round((self.confirmed_reserved_hours / usable) * 100.0, 2)
            util_status = "AVAILABLE"
        else:
            pct = None
            util_status = "NOT_APPLICABLE"
        return UtilizationMetrics(
            operating_hours=self.operating_hours,
            maintenance_blocked_hours=self.maintenance_blocked_hours,
            usable_hours=usable,
            confirmed_reserved_hours=self.confirmed_reserved_hours,
            pending_held_hours=self.pending_held_hours,
            available_hours=self.available_hours,
            no_show_hours=self.no_show_hours,
            admitted_scheduled_hours=self.admitted_scheduled_hours,
            reservation_utilization_pct=pct,
            utilization_status=util_status,
        )


def _zero_metrics() -> UtilizationMetrics:
    return _Accumulator().to_metrics()


async def get_court_utilization(
    db: AsyncSession,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    branch_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    court_id: uuid.UUID | None = None,
) -> CourtUtilizationResponse:
    now_vn = datetime.now(VN_TZ)
    today_vn = now_vn.date()
    now_utc = datetime.now(timezone.utc)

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
    total_days = (end_date - start_date).days + 1
    if total_days > MAX_UTILIZATION_DAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date range cannot exceed {MAX_UTILIZATION_DAYS} days",
        )

    if end_date < today_vn:
        period_scope = "HISTORICAL"
    elif start_date >= today_vn:
        period_scope = "CURRENT_OR_FUTURE"
    else:
        period_scope = "MIXED"

    methodology_note = (
        "Múi giờ báo cáo: Asia/Ho_Chi_Minh. Công suất khả dụng = tổng giờ vận hành (05:00-22:00) "
        "trừ các khung giờ bảo trì không trùng lặp. Chỉ các đơn PAID, COMPLETED, NO_SHOW được tính vào "
        "giờ đã xác nhận; PENDING_PAYMENT còn hiệu lực được tách riêng; CANCELLED và EXPIRED bị loại trừ. "
        "NO_SHOW tiêu tốn công suất đặt chỗ nhưng không phản ánh khách thực tế đến sân; "
        "admitted_scheduled_hours là tổng giờ đặt của các đơn đã check-in (ADMITTED), không phải thời gian chơi thực đo. "
        "Trạng thái sân và phân loại giờ cao điểm sử dụng cấu hình PricingRule và Court.status hiện hành."
    )

    stmt = (
        select(Court)
        .options(selectinload(Court.location).selectinload(Location.branch))
        .where(Court.is_deleted.is_(False))
        .order_by(Court.name)
    )
    if court_id:
        stmt = stmt.where(Court.id == court_id)
    if location_id:
        stmt = stmt.where(Court.location_id == location_id)
    elif branch_id:
        stmt = stmt.join(Location, Court.location_id == Location.id).where(
            Location.branch_id == branch_id,
            Location.is_deleted.is_(False),
        )

    courts = [
        c
        for c in (await db.scalars(stmt)).all()
        if (c.location is None)
        or (not c.location.is_deleted and (c.location.branch is None or not c.location.branch.is_deleted))
    ]

    date_list = [start_date + timedelta(days=i) for i in range(total_days)]

    if not courts:
        return CourtUtilizationResponse(
            start_date=start_date,
            end_date=end_date,
            reporting_timezone="Asia/Ho_Chi_Minh",
            period_scope=period_scope,
            methodology_note=methodology_note,
            summary=_zero_metrics(),
            peak_vs_off_peak=PeakOffPeakBreakdown(peak=_zero_metrics(), off_peak=_zero_metrics()),
            by_court=[],
            by_date=[
                DateUtilizationItem(
                    play_date=d,
                    is_weekend=d.weekday() >= 5,
                    **_zero_metrics().model_dump(),
                )
                for d in date_list
            ],
            by_location=[],
        )

    court_ids = [c.id for c in courts]
    rules = (await db.scalars(select(PricingRule))).all()

    maint_rows = (
        await db.scalars(
            select(MaintenanceBlock).where(
                MaintenanceBlock.court_id.in_(court_ids),
                MaintenanceBlock.play_date >= start_date,
                MaintenanceBlock.play_date <= end_date,
                MaintenanceBlock.status == "SCHEDULED",
            )
        )
    ).all()

    maint_set: set[tuple[uuid.UUID, date, int]] = set()
    for mb in maint_rows:
        for h in range(max(OPEN_HOUR, mb.start_hour), min(CLOSE_HOUR, mb.end_hour)):
            maint_set.add((mb.court_id, mb.play_date, h))

    order_rows = (
        await db.scalars(
            select(BookingOrder)
            .options(selectinload(BookingOrder.slots))
            .where(
                BookingOrder.court_id.in_(court_ids),
                BookingOrder.play_date >= start_date,
                BookingOrder.play_date <= end_date,
                BookingOrder.status.in_(["PAID", "COMPLETED", "NO_SHOW", "PENDING_PAYMENT"]),
            )
        )
    ).all()

    confirmed_set: set[tuple[uuid.UUID, date, int]] = set()
    pending_set: set[tuple[uuid.UUID, date, int]] = set()
    no_show_set: set[tuple[uuid.UUID, date, int]] = set()
    admitted_set: set[tuple[uuid.UUID, date, int]] = set()

    for order in order_rows:
        hours_for_order: list[int] = []
        if order.slots:
            for sl in order.slots:
                if sl.slot_status != "RELEASED" and OPEN_HOUR <= sl.start_hour < CLOSE_HOUR:
                    hours_for_order.append(sl.start_hour)
        else:
            hours_for_order = [h for h in range(order.start_hour, order.end_hour) if OPEN_HOUR <= h < CLOSE_HOUR]

        if order.status in ("PAID", "COMPLETED", "NO_SHOW"):
            for h in hours_for_order:
                key = (order.court_id, order.play_date, h)
                confirmed_set.add(key)
                if order.status == "NO_SHOW":
                    no_show_set.add(key)
                if order.status in ("PAID", "COMPLETED") and order.admission_status == "ADMITTED":
                    admitted_set.add(key)
        elif order.status == "PENDING_PAYMENT":
            expires_at = order.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at > now_utc:
                for h in hours_for_order:
                    key = (order.court_id, order.play_date, h)
                    pending_set.add(key)

    summary_acc = _Accumulator()
    peak_acc = _Accumulator()
    off_peak_acc = _Accumulator()
    court_accs: dict[uuid.UUID, _Accumulator] = {c.id: _Accumulator() for c in courts}
    date_accs: dict[date, _Accumulator] = {d: _Accumulator() for d in date_list}
    loc_accs: dict[uuid.UUID | None, _Accumulator] = defaultdict(_Accumulator)
    loc_meta: dict[uuid.UUID | None, tuple[str, uuid.UUID | None, str]] = {}

    for court in courts:
        loc_id = court.location_id
        loc_name = court.location.name if court.location else "Chưa gắn địa điểm"
        b_id = court.location.branch_id if court.location else None
        b_name = _format_branch_name(court.location.branch) if (court.location and court.location.branch) else ""
        loc_meta[loc_id] = (loc_name, b_id, b_name)

        court_inactive = court.status != "ACTIVE"
        for d in date_list:
            is_weekend = d.weekday() >= 5
            for h in range(OPEN_HOUR, CLOSE_HOUR):
                key = (court.id, d, h)
                is_maint = court_inactive or (key in maint_set)
                is_confirmed = key in confirmed_set
                is_pending = (key in pending_set) and not is_confirmed
                is_no_show = key in no_show_set
                is_admitted = key in admitted_set

                _, is_peak = _find_slot_price(rules, court.court_type, is_weekend, h)

                cell_kwargs = {
                    "is_maint": is_maint,
                    "is_confirmed": is_confirmed,
                    "is_pending": is_pending,
                    "is_no_show": is_no_show,
                    "is_admitted": is_admitted,
                }
                summary_acc.add_cell(**cell_kwargs)
                court_accs[court.id].add_cell(**cell_kwargs)
                date_accs[d].add_cell(**cell_kwargs)
                loc_accs[loc_id].add_cell(**cell_kwargs)
                if is_peak:
                    peak_acc.add_cell(**cell_kwargs)
                else:
                    off_peak_acc.add_cell(**cell_kwargs)

    by_court: list[CourtUtilizationItem] = []
    for c in courts:
        m = court_accs[c.id].to_metrics()
        loc_name, b_id, b_name = loc_meta[c.location_id]
        by_court.append(
            CourtUtilizationItem(
                court_id=c.id,
                court_name=c.name,
                court_type=c.court_type,
                court_status=c.status,
                branch_id=b_id,
                branch_name=b_name,
                location_id=c.location_id,
                location_name=loc_name,
                **m.model_dump(),
            )
        )

    by_date: list[DateUtilizationItem] = [
        DateUtilizationItem(
            play_date=d,
            is_weekend=d.weekday() >= 5,
            **date_accs[d].to_metrics().model_dump(),
        )
        for d in date_list
    ]

    by_location: list[LocationUtilizationItem] = []
    for loc_id, acc in loc_accs.items():
        loc_name, b_id, b_name = loc_meta[loc_id]
        by_location.append(
            LocationUtilizationItem(
                location_id=loc_id,
                location_name=loc_name,
                branch_id=b_id,
                branch_name=b_name,
                **acc.to_metrics().model_dump(),
            )
        )
    by_location.sort(key=lambda item: (item.branch_name, item.location_name))

    return CourtUtilizationResponse(
        start_date=start_date,
        end_date=end_date,
        reporting_timezone="Asia/Ho_Chi_Minh",
        period_scope=period_scope,
        methodology_note=methodology_note,
        summary=summary_acc.to_metrics(),
        peak_vs_off_peak=PeakOffPeakBreakdown(
            peak=peak_acc.to_metrics(),
            off_peak=off_peak_acc.to_metrics(),
        ),
        by_court=by_court,
        by_date=by_date,
        by_location=by_location,
    )


async def get_booking_recommendations(
    db: AsyncSession,
    *,
    court_id: uuid.UUID,
    play_date: date,
    start_hour: int,
    end_hour: int,
) -> BookingRecommendationsResponse:
    if end_hour <= start_hour:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="end_hour must be greater than start_hour",
        )
    duration = end_hour - start_hour
    if duration > 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Requested duration cannot exceed 6 consecutive hours",
        )
    if start_hour < OPEN_HOUR or end_hour > CLOSE_HOUR:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Operating hours are {OPEN_HOUR:02d}:00 to {CLOSE_HOUR:02d}:00",
        )

    stmt = (
        select(Court)
        .options(selectinload(Court.location).selectinload(Location.branch))
        .where(Court.is_deleted.is_(False))
        .order_by(Court.name)
    )
    all_courts = [
        c
        for c in (await db.scalars(stmt)).all()
        if (c.location is None)
        or (not c.location.is_deleted and (c.location.branch is None or not c.location.branch.is_deleted))
    ]
    target_court = next((c for c in all_courts if c.id == court_id), None)
    if not target_court:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Court not found")

    active_courts = [c for c in all_courts if c.status == "ACTIVE"]
    rules = (await db.scalars(select(PricingRule))).all()

    now_vn = datetime.now(VN_TZ)
    next_date = play_date + timedelta(days=1)
    search_dates = [play_date, next_date]

    occupied_rows = (
        await db.scalars(
            select(BookingSlot).where(
                BookingSlot.play_date.in_(search_dates),
                BookingSlot.slot_status.in_(["LOCKED", "BOOKED"]),
            )
        )
    ).all()
    occupied_set: set[tuple[uuid.UUID, date, int]] = {
        (s.court_id, s.play_date, s.start_hour) for s in occupied_rows
    }

    maint_rows = (
        await db.scalars(
            select(MaintenanceBlock).where(
                MaintenanceBlock.play_date.in_(search_dates),
                MaintenanceBlock.status == "SCHEDULED",
            )
        )
    ).all()
    maint_set: set[tuple[uuid.UUID, date, int]] = set()
    for mb in maint_rows:
        for h in range(max(OPEN_HOUR, mb.start_hour), min(CLOSE_HOUR, mb.end_hour)):
            maint_set.add((mb.court_id, mb.play_date, h))

    def _is_range_available(c: Court, d: date, s_hr: int, e_hr: int) -> bool:
        if c.status != "ACTIVE" or c.is_deleted:
            return False
        for h in range(s_hr, e_hr):
            if (c.id, d, h) in occupied_set or (c.id, d, h) in maint_set:
                return False
            slot_start_vn = datetime.combine(d, dt_time(h, 0), tzinfo=VN_TZ)
            if slot_start_vn <= now_vn:
                return False
        return True

    def _calc_range_price(c: Court, d: date, s_hr: int, e_hr: int) -> int:
        is_wk = d.weekday() >= 5
        total = 0
        for h in range(s_hr, e_hr):
            p, _ = _find_slot_price(rules, c.court_type, is_wk, h)
            total += int(p)
        return total

    requested_slot_available = _is_range_available(target_court, play_date, start_hour, end_hour)
    requested_price = _calc_range_price(target_court, play_date, start_hour, end_hour)

    target_loc_id = target_court.location_id
    target_branch_id = target_court.location.branch_id if target_court.location else None

    @dataclass(order=False)
    class _Candidate:
        sort_key: tuple
        item: BookingRecommendationItem

    candidates: list[_Candidate] = []
    seen_keys: set[tuple[uuid.UUID, date, int]] = set()

    for c in active_courts:
        c_loc_id = c.location_id
        c_branch_id = c.location.branch_id if c.location else None
        same_court = c.id == target_court.id
        same_location = target_loc_id is not None and c_loc_id == target_loc_id
        same_branch = target_branch_id is not None and c_branch_id == target_branch_id
        matches_type = c.court_type == target_court.court_type

        for d in search_dates:
            # On next_date, only consider same court or same location to keep search bounded & relevant
            if d != play_date and not (same_court or same_location):
                continue

            for cand_start in range(OPEN_HOUR, CLOSE_HOUR - duration + 1):
                cand_end = cand_start + duration
                if same_court and d == play_date and cand_start == start_hour:
                    continue
                if not _is_range_available(c, d, cand_start, cand_end):
                    continue

                dedup_key = (c.id, d, cand_start)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                total_price = _calc_range_price(c, d, cand_start, cand_end)
                hour_diff = abs(cand_start - start_hour)
                day_diff = (d - play_date).days

                if d == play_date and cand_start == start_hour and same_location:
                    tier = 1
                    reason_code = "SAME_TIME_SAME_LOCATION"
                    reason = (
                        "Cùng khung giờ, giá thấp hơn tại cùng địa điểm"
                        if total_price < requested_price
                        else "Cùng khung giờ, sân khác tại cùng địa điểm"
                    )
                elif d == play_date and cand_start == start_hour and same_branch:
                    tier = 2
                    reason_code = "SAME_TIME_SAME_BRANCH"
                    reason = "Cùng khung giờ, sân khác trong cùng chi nhánh"
                elif same_court and d == play_date:
                    tier = 3
                    reason_code = "SAME_COURT_NEARBY_TIME"
                    diff_label = f"sớm hơn {hour_diff} giờ" if cand_start < start_hour else f"muộn hơn {hour_diff} giờ"
                    reason = f"Cùng sân, khung giờ lân cận ({diff_label})"
                elif same_location and d == play_date:
                    tier = 4
                    reason_code = "SAME_LOCATION_NEARBY_TIME"
                    reason = f"Cùng địa điểm, lệch {hour_diff} giờ"
                elif same_branch and d == play_date:
                    tier = 5
                    reason_code = "SAME_BRANCH_NEARBY_TIME"
                    reason = f"Cùng chi nhánh, lệch {hour_diff} giờ"
                elif d == play_date and cand_start == start_hour:
                    tier = 6
                    reason_code = "SAME_TIME_OTHER_BRANCH"
                    reason = "Cùng khung giờ tại chi nhánh khác"
                elif d == play_date:
                    tier = 7
                    reason_code = "OTHER_AVAILABLE_SAME_DAY"
                    reason = f"Khung giờ trống cùng ngày tại {c.location.name if c.location else 'cơ sở khác'}"
                else:
                    tier = 8
                    reason_code = "NEXT_DAY_SAME_TIME" if cand_start == start_hour else "NEXT_DAY_NEARBY"
                    reason = "Ngày kế tiếp, cùng khung giờ" if cand_start == start_hour else "Ngày kế tiếp, khung giờ lân cận"

                time_distance = hour_diff + (day_diff * 24)
                sort_key = (
                    tier,
                    0 if matches_type else 1,
                    time_distance,
                    total_price,
                    c.name,
                    str(c.id),
                    cand_start,
                )
                candidates.append(
                    _Candidate(
                        sort_key=sort_key,
                        item=BookingRecommendationItem(
                            court_id=c.id,
                            court_name=c.name,
                            court_type=c.court_type,
                            branch_id=c_branch_id,
                            branch_name=_format_branch_name(c.location.branch) if (c.location and c.location.branch) else "",
                            location_id=c_loc_id,
                            location_name=c.location.name if c.location else "",
                            play_date=d,
                            start_hour=cand_start,
                            end_hour=cand_end,
                            duration_hours=duration,
                            total_price=total_price,
                            matches_court_type=matches_type,
                            reason_code=reason_code,
                            reason=reason,
                        ),
                    )
                )

    candidates.sort(key=lambda cand: cand.sort_key)
    top_items = [cand.item for cand in candidates[:MAX_RECOMMENDATIONS]]

    return BookingRecommendationsResponse(
        requested_court_id=target_court.id,
        requested_court_name=target_court.name,
        requested_play_date=play_date,
        requested_start_hour=start_hour,
        requested_end_hour=end_hour,
        requested_duration_hours=duration,
        requested_slot_available=requested_slot_available,
        is_advisory_only=True,
        recommendations=top_items,
    )
