import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


CourtType = Literal["INDOOR", "OUTDOOR"]
CourtStatus = Literal["ACTIVE", "MAINTENANCE"]


class BranchCreateRequest(BaseModel):
    title_note: str = Field(default="", max_length=150)


class BranchUpdateRequest(BaseModel):
    title_note: str = Field(default="", max_length=150)


class LocationCreateRequest(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=2, max_length=150)
    address: str = Field(min_length=3, max_length=300)


class LocationUpdateRequest(BaseModel):
    branch_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=150)
    address: str | None = Field(default=None, min_length=3, max_length=300)


class LocationResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    branch_number: int
    branch_name: str
    name: str
    address: str
    court_count: int = 0
    created_at: datetime


class BranchResponse(BaseModel):
    id: uuid.UUID
    branch_number: int
    title_note: str
    display_name: str
    locations: list[LocationResponse] = []
    created_at: datetime


class CourtCreateRequest(BaseModel):
    location_id: uuid.UUID
    name: str = Field(min_length=2, max_length=120)
    court_type: CourtType
    surface: str = Field(default="Acrylic 7 lớp chuẩn thi đấu", max_length=80)
    description: str = Field(default="", max_length=500)


class CourtUpdateRequest(BaseModel):
    location_id: uuid.UUID | None = None
    name: str | None = Field(default=None, min_length=2, max_length=120)
    court_type: CourtType | None = None
    surface: str | None = Field(default=None, max_length=80)
    status: CourtStatus | None = None
    description: str | None = Field(default=None, max_length=500)


class CourtResponse(BaseModel):
    id: uuid.UUID
    location_id: uuid.UUID | None = None
    branch_id: uuid.UUID | None = None
    branch_number: int | None = None
    branch_name: str = ""
    location_name: str = ""
    location_address: str = ""
    name: str
    court_type: str
    surface: str
    status: str
    description: str
    created_at: datetime


class DeleteActionResponse(BaseModel):
    deleted: bool
    mode: Literal["hard", "soft"]
    message: str


class PricingRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    court_type: str
    start_hour: int
    end_hour: int
    is_weekend: bool
    is_peak_hour: bool
    price_per_hour: float


class PricingRuleUpdateRequest(BaseModel):
    price_per_hour: Decimal = Field(gt=0, le=5000000)


class AvailabilitySlotItem(BaseModel):
    start_hour: int
    end_hour: int
    label: str
    price: float
    is_peak_hour: bool
    status: Literal["AVAILABLE", "LOCKED", "BOOKED", "MAINTENANCE", "PAST"]


class CourtAvailabilityItem(BaseModel):
    court: CourtResponse
    slots: list[AvailabilitySlotItem]


class AvailabilityResponse(BaseModel):
    play_date: date
    is_weekend: bool
    courts: list[CourtAvailabilityItem]


class CreateBookingRequest(BaseModel):
    court_id: uuid.UUID
    play_date: date
    hours: list[int] = Field(min_length=1, max_length=6)
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=8, max_length=20)
    customer_email: EmailStr

    @field_validator("hours")
    @classmethod
    def validate_contiguous_hours(cls, v: list[int]) -> list[int]:
        unique_sorted = sorted(set(v))
        if len(unique_sorted) != len(v):
            raise ValueError("Danh sách khung giờ không được trùng lặp")
        for h in unique_sorted:
            if h < 5 or h > 21:
                raise ValueError("Khung giờ đặt sân hợp lệ từ 05:00 đến 22:00 (start_hour 5..21)")
        for i in range(len(unique_sorted) - 1):
            if unique_sorted[i + 1] != unique_sorted[i] + 1:
                raise ValueError("Các slot trong cùng một đơn đặt phải liên tiếp nhau")
        return unique_sorted


class BookingSlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_hour: int
    end_hour: int
    slot_price: float
    is_peak_hour: bool
    slot_status: str


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_code: str
    user_id: uuid.UUID | None
    customer_name: str
    customer_phone: str
    customer_email: str
    court_id: uuid.UUID
    court_name_snapshot: str
    branch_name_snapshot: str = ""
    location_name_snapshot: str = ""
    location_address_snapshot: str = ""
    play_date: date
    start_hour: int
    end_hour: int
    total_amount: float
    status: str
    booking_source: str = "ONLINE"
    booking_revision: int = 1
    admission_status: str = "NONE"
    checked_in_at: datetime | None = None
    checked_in_by: str | None = None
    no_show_at: datetime | None = None
    no_show_by: str | None = None
    completed_at: datetime | None = None
    completed_by: str | None = None
    cancel_reason: str | None
    expires_at: datetime
    paid_at: datetime | None
    created_at: datetime
    slots: list[BookingSlotResponse]
    guest_access_token: str | None = None


class BookingAuthorizeRequest(BaseModel):
    user_id: str | None = None
    role: str | None = None
    guest_token: str | None = None
    require_owner: bool = False


class BookingAuthorizeResponse(BaseModel):
    authorized: bool
    booking_code: str
    status: str
    total_amount: float
    reason: str | None = None


class ClaimCheckinRequest(BaseModel):
    ticket_id: str = Field(min_length=4, max_length=64)
    staff_email: str = Field(min_length=2, max_length=150)
    expected_revision: int | None = None


class ClaimCheckinResponse(BaseModel):
    admitted: bool
    already_admitted_same_ticket: bool = False
    booking_code: str
    status: str
    admission_status: str
    message: str


class CancelBookingRequest(BaseModel):
    reason: str = Field(default="Khách hàng hủy đặt sân", max_length=300)
    admin_exception: bool = False
    override_refund_percent: int | None = Field(default=None, ge=0, le=100)


class CancellationQuoteResponse(BaseModel):
    booking_code: str
    status: str
    eligible: bool
    is_checked_in: bool = False
    hours_until_play: float
    policy_tier: str
    refund_percent: int
    total_amount: int
    estimated_refund_amount: int
    message: str


class AdminStatsResponse(BaseModel):
    total_bookings: int
    paid_bookings: int
    pending_bookings: int
    cancelled_or_expired: int
    total_revenue: float
    active_courts: int


class RescheduleQuoteRequest(BaseModel):
    court_id: uuid.UUID
    play_date: date
    hours: list[int] = Field(min_length=1, max_length=6)

    @field_validator("hours")
    @classmethod
    def validate_hours(cls, v: list[int]) -> list[int]:
        return CreateBookingRequest.validate_contiguous_hours(v)


class RescheduleQuoteResponse(BaseModel):
    booking_code: str
    eligible: bool
    reason: str | None = None
    current_amount: float
    new_amount: float
    same_price: bool
    hours_until_current_start: float


class RescheduleBookingRequest(BaseModel):
    court_id: uuid.UUID
    play_date: date
    hours: list[int] = Field(min_length=1, max_length=6)
    idempotency_key: str | None = Field(default=None, max_length=80)
    expected_revision: int | None = None
    reason: str | None = Field(default=None, max_length=300)
    staff_override: bool = False

    @field_validator("hours")
    @classmethod
    def validate_hours(cls, v: list[int]) -> list[int]:
        return CreateBookingRequest.validate_contiguous_hours(v)


class RescheduleHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_code: str
    previous_revision: int
    new_revision: int
    previous_court_name: str
    previous_play_date: date
    previous_start_hour: int
    previous_end_hour: int
    previous_amount: float
    new_court_name: str
    new_play_date: date
    new_start_hour: int
    new_end_hour: int
    new_amount: float
    actor: str
    actor_role: str
    reason: str | None
    created_at: datetime


class WalkInBookingRequest(BaseModel):
    court_id: uuid.UUID
    play_date: date
    hours: list[int] = Field(min_length=1, max_length=6)
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=8, max_length=20)
    customer_email: EmailStr | None = None

    @field_validator("hours")
    @classmethod
    def validate_hours(cls, v: list[int]) -> list[int]:
        return CreateBookingRequest.validate_contiguous_hours(v)


class CreateMaintenanceRequest(BaseModel):
    court_id: uuid.UUID
    play_date: date
    start_hour: int = Field(ge=5, le=21)
    end_hour: int = Field(ge=6, le=22)
    reason: str = Field(min_length=3, max_length=300)
    idempotency_key: str | None = Field(default=None, max_length=80)


class MaintenanceBlockResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    court_id: uuid.UUID
    court_name_snapshot: str
    play_date: date
    start_hour: int
    end_hour: int
    reason: str
    status: str
    created_by: str
    cancelled_by: str | None = None
    cancelled_at: datetime | None = None
    created_at: datetime


class NoShowRequest(BaseModel):
    reason: str = Field(default="Khách không đến sau thời gian chờ", max_length=300)
    grace_minutes_override: int | None = Field(default=None, ge=0, le=240)


class CompleteBookingRequest(BaseModel):
    reason: str = Field(default="Hoàn tất ca chơi", max_length=300)
    early_completion: bool = False


class OperationalAuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    entity_type: str
    entity_id: str
    action: str
    actor: str
    actor_role: str
    previous_state: str | None
    new_state: str | None
    reason: str | None
    correlation_id: str | None
    metadata_json: dict
    created_at: datetime


class IndoorCourtRecommendationItem(BaseModel):
    court_id: uuid.UUID
    court_name: str
    branch_name: str = ""
    location_name: str = ""
    total_price: float


class WeatherAdvisoryResponse(BaseModel):
    court_id: uuid.UUID
    court_name: str
    court_type: str
    location_name: str = ""
    play_date: date
    start_hour: int
    end_hour: int
    forecast_available: bool
    weather_condition: str | None = None
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    max_precipitation_probability: int | None = None
    total_precipitation_mm: float | None = None
    max_wind_speed_kmh: float | None = None
    advisory_severity: str  # NONE | CAUTION | RAIN_WARNING | UNAVAILABLE
    advisory_message: str
    provider: str = "OPEN_METEO"
    retrieved_at: str | None = None
    cache_status: str = "UNAVAILABLE"
    freshness_status: str = "UNAVAILABLE"
    attribution: str = "Dữ liệu thời tiết từ Open-Meteo (open-meteo.com)"
    indoor_alternatives: list[IndoorCourtRecommendationItem] = []


# ---- P03: Utilization Analytics & Alternative Recommendations ----

UtilizationStatus = Literal["AVAILABLE", "NOT_APPLICABLE"]
PeriodScope = Literal["HISTORICAL", "MIXED", "CURRENT_OR_FUTURE"]


class UtilizationMetrics(BaseModel):
    operating_hours: int
    maintenance_blocked_hours: int
    usable_hours: int
    confirmed_reserved_hours: int
    pending_held_hours: int
    available_hours: int
    no_show_hours: int
    admitted_scheduled_hours: int
    reservation_utilization_pct: float | None = None
    utilization_status: UtilizationStatus


class CourtUtilizationItem(UtilizationMetrics):
    court_id: uuid.UUID
    court_name: str
    court_type: str
    court_status: str
    branch_id: uuid.UUID | None = None
    branch_name: str = ""
    location_id: uuid.UUID | None = None
    location_name: str = ""


class DateUtilizationItem(UtilizationMetrics):
    play_date: date
    is_weekend: bool


class LocationUtilizationItem(UtilizationMetrics):
    location_id: uuid.UUID | None = None
    location_name: str
    branch_id: uuid.UUID | None = None
    branch_name: str = ""


class PeakOffPeakBreakdown(BaseModel):
    peak: UtilizationMetrics
    off_peak: UtilizationMetrics


class CourtUtilizationResponse(BaseModel):
    start_date: date
    end_date: date
    reporting_timezone: str = "Asia/Ho_Chi_Minh"
    period_scope: PeriodScope
    methodology_note: str
    summary: UtilizationMetrics
    peak_vs_off_peak: PeakOffPeakBreakdown
    by_court: list[CourtUtilizationItem]
    by_date: list[DateUtilizationItem]
    by_location: list[LocationUtilizationItem]


class BookingRecommendationItem(BaseModel):
    court_id: uuid.UUID
    court_name: str
    court_type: str
    branch_id: uuid.UUID | None = None
    branch_name: str = ""
    location_id: uuid.UUID | None = None
    location_name: str = ""
    play_date: date
    start_hour: int
    end_hour: int
    duration_hours: int
    total_price: int
    matches_court_type: bool
    reason_code: str
    reason: str


class BookingRecommendationsResponse(BaseModel):
    requested_court_id: uuid.UUID
    requested_court_name: str
    requested_play_date: date
    requested_start_hour: int
    requested_end_hour: int
    requested_duration_hours: int
    requested_slot_available: bool
    is_advisory_only: bool = True
    notice: str = "Gợi ý chỉ mang tính tham khảo tại thời điểm kiểm tra, không giữ chỗ trước."
    recommendations: list[BookingRecommendationItem] = []
