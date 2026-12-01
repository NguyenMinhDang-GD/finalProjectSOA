import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  daysAgoVN,
  formatDateVN,
  formatVND,
  getAdminFinancialSummary,
  getAdminUtilization,
  todayVN,
} from '../api/client';
import type {
  BranchItem,
  Court,
  CourtUtilizationResponse,
  FinancialSummaryResponse,
  UtilizationMetrics,
} from '../types';
import { AlertBanner, LoadingSkeleton } from './ui/FeedbackStates';

interface AdminAnalyticsSectionProps {
  branches: BranchItem[];
  courts: Court[];
}

function formatPct(metrics: UtilizationMetrics): string {
  if (metrics.utilization_status === 'NOT_APPLICABLE' || metrics.reservation_utilization_pct === null) {
    return 'N/A (Không khả dụng)';
  }
  return `${metrics.reservation_utilization_pct.toFixed(2)}%`;
}

function UtilizationProgressBar({
  label,
  metrics,
  accentClass = 'bg-court',
}: {
  label: string;
  metrics: UtilizationMetrics;
  accentClass?: string;
}) {
  const pct =
    metrics.utilization_status === 'AVAILABLE' && metrics.reservation_utilization_pct !== null
      ? Math.min(100, Math.max(0, metrics.reservation_utilization_pct))
      : 0;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-charcoal">{label}</span>
        <span className="font-mono tabular-nums text-court font-semibold">{formatPct(metrics)}</span>
      </div>
      <div
        className="w-full h-2.5 bg-[#ECEBE2] rounded-full overflow-hidden"
        role="progressbar"
        aria-label={label}
        aria-valuenow={Math.round(pct)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={`h-full rounded-full transition-all ${accentClass}`} style={{ width: `${pct}%` }} />
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-court-muted tabular-nums">
        <span>Xác nhận: {metrics.confirmed_reserved_hours}h</span>
        <span>Khả dụng: {metrics.usable_hours}h</span>
        <span>Bảo trì: {metrics.maintenance_blocked_hours}h</span>
        <span>Đang giữ chỗ: {metrics.pending_held_hours}h</span>
        <span>Còn trống: {metrics.available_hours}h</span>
      </div>
    </div>
  );
}

export default function AdminAnalyticsSection({ branches, courts }: AdminAnalyticsSectionProps) {
  const [startDate, setStartDate] = useState<string>(() => daysAgoVN(6));
  const [endDate, setEndDate] = useState<string>(() => todayVN());
  const [branchId, setBranchId] = useState<string>('');
  const [locationId, setLocationId] = useState<string>('');
  const [courtId, setCourtId] = useState<string>('');

  const [utilization, setUtilization] = useState<CourtUtilizationResponse | null>(null);
  const [financial, setFinancial] = useState<FinancialSummaryResponse | null>(null);
  const [utilizationError, setUtilizationError] = useState<string | null>(null);
  const [financialError, setFinancialError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const reqSeqRef = useRef(0);

  const availableLocations = useMemo(() => {
    const locs = branches.flatMap((b) => b.locations);
    if (!branchId) return locs;
    return locs.filter((l) => l.branch_id === branchId);
  }, [branches, branchId]);

  const availableCourts = useMemo(() => {
    return courts.filter((c) => {
      if (locationId && c.location_id !== locationId) return false;
      if (branchId && c.branch_id !== branchId) return false;
      return true;
    });
  }, [courts, branchId, locationId]);

  const loadAnalytics = useCallback(async () => {
    const seq = ++reqSeqRef.current;
    setLoading(true);
    setUtilizationError(null);
    setFinancialError(null);

    const [utilRes, finRes] = await Promise.allSettled([
      getAdminUtilization({
        start_date: startDate,
        end_date: endDate,
        branch_id: branchId || undefined,
        location_id: locationId || undefined,
        court_id: courtId || undefined,
      }),
      getAdminFinancialSummary({
        start_date: startDate,
        end_date: endDate,
      }),
    ]);

    if (seq !== reqSeqRef.current) return;

    if (utilRes.status === 'fulfilled') {
      setUtilization(utilRes.value);
    } else {
      setUtilization(null);
      setUtilizationError(utilRes.reason instanceof Error ? utilRes.reason.message : 'Không thể tải dữ liệu công suất sân');
    }

    if (finRes.status === 'fulfilled') {
      setFinancial(finRes.value);
    } else {
      setFinancial(null);
      setFinancialError(finRes.reason instanceof Error ? finRes.reason.message : 'Không thể tải dữ liệu tài chính mô phỏng');
    }

    setLoading(false);
  }, [startDate, endDate, branchId, locationId, courtId]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const handleBranchChange = (nextBranchId: string) => {
    setBranchId(nextBranchId);
    setLocationId('');
    setCourtId('');
  };

  const handleLocationChange = (nextLocId: string) => {
    setLocationId(nextLocId);
    setCourtId('');
  };

  return (
    <div className="space-y-6" data-testid="admin-analytics-section">
      {/* Filter Bar */}
      <section className="bg-white rounded-2xl border border-[#D4D6CD] p-4 sm:p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h2 className="font-display font-bold text-lg text-charcoal">Bộ lọc phân tích vận hành & tài chính</h2>
            <p className="text-xs text-court-muted">
              Múi giờ báo cáo: Asia/Ho_Chi_Minh. Công suất tối đa 31 ngày/lần truy vấn.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAnalytics}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-court text-white text-xs font-semibold hover:bg-court-soft disabled:opacity-50 transition-colors cursor-pointer"
          >
            {loading ? 'Đang tải...' : 'Cập nhật báo cáo'}
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label htmlFor="analytics-start-date" className="block text-[11px] font-semibold text-court-muted mb-1">
              Từ ngày
            </label>
            <input
              id="analytics-start-date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#CFCFC4] text-sm bg-warm-white/60"
            />
          </div>
          <div>
            <label htmlFor="analytics-end-date" className="block text-[11px] font-semibold text-court-muted mb-1">
              Đến ngày
            </label>
            <input
              id="analytics-end-date"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#CFCFC4] text-sm bg-warm-white/60"
            />
          </div>
          <div>
            <label htmlFor="analytics-branch" className="block text-[11px] font-semibold text-court-muted mb-1">
              Chi nhánh (Công suất)
            </label>
            <select
              id="analytics-branch"
              value={branchId}
              onChange={(e) => handleBranchChange(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#CFCFC4] text-sm bg-white"
            >
              <option value="">Tất cả chi nhánh</option>
              {branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.display_name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="analytics-location" className="block text-[11px] font-semibold text-court-muted mb-1">
              Địa điểm (Công suất)
            </label>
            <select
              id="analytics-location"
              value={locationId}
              onChange={(e) => handleLocationChange(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#CFCFC4] text-sm bg-white"
            >
              <option value="">Tất cả địa điểm</option>
              {availableLocations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="analytics-court" className="block text-[11px] font-semibold text-court-muted mb-1">
              Sân (Công suất)
            </label>
            <select
              id="analytics-court"
              value={courtId}
              onChange={(e) => setCourtId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#CFCFC4] text-sm bg-white"
            >
              <option value="">Tất cả sân</option>
              {availableCourts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {loading && !utilization && !financial && <LoadingSkeleton rows={4} />}

      {/* Feature A: Court Utilization Analytics */}
      <section className="bg-white rounded-2xl border border-[#D4D6CD] p-4 sm:p-5 space-y-5" data-testid="utilization-panel">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h3 className="font-display font-bold text-lg text-charcoal">Hiệu suất sử dụng sân (Court Utilization)</h3>
            {utilization && (
              <p className="text-xs text-court-muted">
                Kỳ báo cáo: {formatDateVN(utilization.start_date)} – {formatDateVN(utilization.end_date)} ·{' '}
                <span className="font-medium text-charcoal">{utilization.period_scope}</span>
              </p>
            )}
          </div>
        </div>

        {utilizationError && (
          <AlertBanner tone="warning" title="Không thể tải dữ liệu công suất từ Booking Service" onRetry={loadAnalytics}>
            {utilizationError}
          </AlertBanner>
        )}

        {utilization && (
          <>
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Tỷ lệ đặt chỗ xác nhận</p>
                <p className="font-display font-bold text-2xl text-court mt-1 tabular-nums">
                  {formatPct(utilization.summary)}
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  {utilization.summary.confirmed_reserved_hours}h xác nhận / {utilization.summary.usable_hours}h khả dụng
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Công suất khả dụng & Trống</p>
                <p className="font-display font-bold text-2xl text-charcoal mt-1 tabular-nums">
                  {utilization.summary.usable_hours}h
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  Còn trống: {utilization.summary.available_hours}h · Tổng vận hành: {utilization.summary.operating_hours}h
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Tác động bảo trì & Giữ chỗ</p>
                <p className="font-display font-bold text-2xl text-terracotta mt-1 tabular-nums">
                  {utilization.summary.maintenance_blocked_hours}h
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  Đang giữ chờ thanh toán: {utilization.summary.pending_held_hours}h
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Check-in & No-Show (giờ đặt)</p>
                <p className="font-display font-bold text-2xl text-charcoal mt-1 tabular-nums">
                  {utilization.summary.admitted_scheduled_hours}h
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  No-show tiêu tốn chỗ: {utilization.summary.no_show_hours}h (không tính hiện diện)
                </p>
              </div>
            </div>

            {/* Peak vs Off-Peak */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
              <div className="rounded-xl border border-[#E2E2D8] p-4 bg-warm-white/40">
                <UtilizationProgressBar
                  label="Khung giờ Cao điểm (Peak)"
                  metrics={utilization.peak_vs_off_peak.peak}
                  accentClass="bg-court"
                />
              </div>
              <div className="rounded-xl border border-[#E2E2D8] p-4 bg-warm-white/40">
                <UtilizationProgressBar
                  label="Khung giờ Thường (Off-Peak)"
                  metrics={utilization.peak_vs_off_peak.off_peak}
                  accentClass="bg-[#5E8D7A]"
                />
              </div>
            </div>

            {/* By Court Breakdown */}
            <div className="space-y-2">
              <h4 className="font-semibold text-sm text-charcoal">Chi tiết theo từng sân</h4>
              {utilization.by_court.length === 0 ? (
                <p className="text-xs text-court-muted py-4 text-center border border-dashed border-[#D4D6CD] rounded-xl">
                  Không có sân nào khớp với bộ lọc hiện tại.
                </p>
              ) : (
                <div className="overflow-x-auto border border-[#ECEBE2] rounded-xl">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-warm-white border-b border-[#D4D6CD] text-[11px] uppercase text-court-muted">
                      <tr>
                        <th className="px-3 py-2.5">Sân</th>
                        <th className="px-3 py-2.5">Địa điểm</th>
                        <th className="px-3 py-2.5 text-right">Vận hành</th>
                        <th className="px-3 py-2.5 text-right">Bảo trì</th>
                        <th className="px-3 py-2.5 text-right">Khả dụng</th>
                        <th className="px-3 py-2.5 text-right">Đã đặt</th>
                        <th className="px-3 py-2.5 text-right">Giữ chỗ</th>
                        <th className="px-3 py-2.5 text-right">Trống</th>
                        <th className="px-3 py-2.5 w-40">Tỷ lệ lấp đầy</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#ECEBE2] tabular-nums">
                      {utilization.by_court.map((row) => {
                        const pctVal =
                          row.utilization_status === 'AVAILABLE' && row.reservation_utilization_pct !== null
                            ? Math.min(100, Math.max(0, row.reservation_utilization_pct))
                            : 0;
                        return (
                          <tr key={row.court_id} className="hover:bg-warm-white/50">
                            <td className="px-3 py-2.5 font-semibold text-charcoal">
                              {row.court_name}{' '}
                              <span className="text-[10px] font-normal text-court-muted">({row.court_type})</span>
                            </td>
                            <td className="px-3 py-2.5 text-court-muted">{row.location_name}</td>
                            <td className="px-3 py-2.5 text-right">{row.operating_hours}h</td>
                            <td className="px-3 py-2.5 text-right text-terracotta">{row.maintenance_blocked_hours}h</td>
                            <td className="px-3 py-2.5 text-right font-medium">{row.usable_hours}h</td>
                            <td className="px-3 py-2.5 text-right font-semibold text-court">
                              {row.confirmed_reserved_hours}h
                            </td>
                            <td className="px-3 py-2.5 text-right">{row.pending_held_hours}h</td>
                            <td className="px-3 py-2.5 text-right">{row.available_hours}h</td>
                            <td className="px-3 py-2.5">
                              <div className="flex items-center gap-2">
                                <div className="flex-1 h-2 bg-[#ECEBE2] rounded-full overflow-hidden">
                                  <div className="h-full bg-court rounded-full" style={{ width: `${pctVal}%` }} />
                                </div>
                                <span className="font-mono text-[11px] w-16 text-right">
                                  {row.reservation_utilization_pct !== null
                                    ? `${row.reservation_utilization_pct.toFixed(1)}%`
                                    : 'N/A'}
                                </span>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <p className="text-[11px] text-court-muted bg-warm-white/70 border border-[#ECEBE2] rounded-xl p-3">
              {utilization.methodology_note}
            </p>
          </>
        )}
      </section>

      {/* Feature C: Simulated Financial Analytics */}
      <section className="bg-white rounded-2xl border border-[#D4D6CD] p-4 sm:p-5 space-y-5" data-testid="financial-panel">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div>
            <h3 className="font-display font-bold text-lg text-charcoal">
              Tổng hợp tài chính mô phỏng (Simulated Financial Summary)
            </h3>
            {financial && (
              <p className="text-xs text-court-muted">
                Kỳ dòng tiền: {formatDateVN(financial.start_date)} – {formatDateVN(financial.end_date)} · Tiền tệ:{' '}
                {financial.currency}
              </p>
            )}
          </div>
          <span className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">
            SIMULATED / NON-REAL VND
          </span>
        </div>

        {financialError && (
          <AlertBanner tone="warning" title="Không thể tải dữ liệu tài chính từ Payment Service" onRetry={loadAnalytics}>
            {financialError}
          </AlertBanner>
        )}

        {financial && (
          <>
            <div className="grid grid-cols-2 xl:grid-cols-4 gap-3">
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Tổng thu mô phỏng (Gross)</p>
                <p className="font-display font-bold text-xl sm:text-2xl text-court mt-1 tabular-nums">
                  {formatVND(financial.gross_collected_vnd)}
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  {financial.successful_payment_count} giao dịch thành công · {financial.failed_payment_count} thất bại
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Hoàn tiền thành công</p>
                <p className="font-display font-bold text-xl sm:text-2xl text-terracotta mt-1 tabular-nums">
                  {formatVND(financial.successful_refund_vnd)}
                </p>
                <p className="text-[11px] text-court-muted mt-1 tabular-nums">
                  {financial.successful_refund_count} đơn hoàn thành công · {financial.pending_refund_count} chờ xử lý (
                  {formatVND(financial.pending_refund_vnd)})
                </p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Thu ròng mô phỏng (Net Cash)</p>
                <p className="font-display font-bold text-xl sm:text-2xl text-charcoal mt-1 tabular-nums">
                  {formatVND(financial.net_collected_vnd)}
                </p>
                <p className="text-[11px] text-court-muted mt-1">Gross − Hoàn tiền thành công (không phải lợi nhuận)</p>
              </div>
              <div className="rounded-xl border border-[#E2E2D8] bg-warm-white/60 p-3.5">
                <p className="text-xs text-court-muted">Đối soát chưa xử lý</p>
                <p className="font-display font-bold text-xl sm:text-2xl text-charcoal mt-1 tabular-nums">
                  {financial.unresolved_reconciliation_count}
                </p>
                <p className="text-[11px] text-court-muted mt-1">Hồ sơ OPEN / IN_REVIEW (không trừ vào Net Cash)</p>
              </div>
            </div>

            <div className="space-y-2">
              <h4 className="font-semibold text-sm text-charcoal">Phân loại đối soát chưa xử lý</h4>
              {financial.reconciliation_by_reason.length === 0 ? (
                <p className="text-xs text-court-muted py-3 px-4 border border-dashed border-[#D4D6CD] rounded-xl">
                  Không có hồ sơ đối soát tồn đọng trong khoảng thời gian đã chọn.
                </p>
              ) : (
                <div className="overflow-x-auto border border-[#ECEBE2] rounded-xl">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-warm-white border-b border-[#D4D6CD] text-[11px] uppercase text-court-muted">
                      <tr>
                        <th className="px-3 py-2.5">Loại sai lệch</th>
                        <th className="px-3 py-2.5 text-right">Số hồ sơ</th>
                        <th className="px-3 py-2.5 text-right">Tổng chênh lệch (VND mô phỏng)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#ECEBE2] tabular-nums">
                      {financial.reconciliation_by_reason.map((item) => (
                        <tr key={item.case_type}>
                          <td className="px-3 py-2.5 font-mono font-semibold text-charcoal">{item.case_type}</td>
                          <td className="px-3 py-2.5 text-right">{item.case_count}</td>
                          <td className="px-3 py-2.5 text-right font-semibold">
                            {formatVND(item.total_discrepancy_vnd)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="text-[11px] text-court-muted bg-warm-white/70 border border-[#ECEBE2] rounded-xl p-3 space-y-1">
              <p className="font-medium text-charcoal">{financial.simulation_notice}</p>
              <p>{financial.date_basis_note}</p>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
