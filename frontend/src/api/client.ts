const TOKEN_KEY = 'pkb_access_token';
const USER_KEY = 'pkb_user';
const GUEST_TOKEN_PREFIX = 'pkb_guest_token_';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getGuestToken(bookingCode: string): string | null {
  if (!bookingCode) return null;
  try {
    return sessionStorage.getItem(`${GUEST_TOKEN_PREFIX}${bookingCode.trim()}`);
  } catch {
    return null;
  }
}

export function setGuestToken(bookingCode: string, token: string): void {
  if (!bookingCode || !token) return;
  try {
    sessionStorage.setItem(`${GUEST_TOKEN_PREFIX}${bookingCode.trim()}`, token);
  } catch {
    // Ignore storage quota errors
  }
}

export function setAuthStorage(token: string, user: unknown): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthStorage(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

function extractApiErrorMessage(data: unknown, status: number): string {
  if (!data || typeof data !== 'object') {
    return `HTTP ${status}`;
  }
  const obj = data as { detail?: unknown; message?: unknown };
  if (typeof obj.detail === 'string' && obj.detail.trim()) {
    return obj.detail;
  }
  if (Array.isArray(obj.detail)) {
    const msgs = obj.detail
      .map((item) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object' && 'msg' in item) {
          const msg = (item as { msg?: unknown }).msg;
          return typeof msg === 'string' ? msg : '';
        }
        return '';
      })
      .filter(Boolean);
    if (msgs.length > 0) return msgs.join('; ');
  }
  if (typeof obj.message === 'string' && obj.message.trim()) {
    return obj.message;
  }
  return `HTTP ${status}`;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  guestBookingCode?: string
): Promise<T> {
  const token = getStoredToken();
  const guestToken = guestBookingCode ? getGuestToken(guestBookingCode) : null;
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (guestToken) {
    headers['X-Guest-Token'] = guestToken;
  }

  const res = await fetch(path, { credentials: 'same-origin', ...options, headers });
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }

  if (!res.ok) {
    throw new Error(extractApiErrorMessage(data, res.status));
  }
  return data as T;
}

export function formatVND(amount: number): string {
  return new Intl.NumberFormat('vi-VN').format(Math.round(amount)) + ' đ';
}

export function formatHourRange(startHour: number, endHour: number): string {
  return `${String(startHour).padStart(2, '0')}:00 – ${String(endHour).padStart(2, '0')}:00`;
}

export function formatDateVN(isoDate: string): string {
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}/${parts[0]}`;
}

export function todayVN(): string {
  const now = new Date();
  const vnTime = new Date(now.getTime() + 7 * 60 * 60 * 1000);
  return vnTime.toISOString().slice(0, 10);
}

export function daysAgoVN(days: number): string {
  const now = new Date();
  const vnTime = new Date(now.getTime() + 7 * 60 * 60 * 1000 - days * 24 * 60 * 60 * 1000);
  return vnTime.toISOString().slice(0, 10);
}

import type {
  BookingRecommendationsResponse,
  CourtUtilizationResponse,
  FinancialSummaryResponse,
} from '../types';

export async function getAdminUtilization(params: {
  start_date: string;
  end_date: string;
  branch_id?: string;
  location_id?: string;
  court_id?: string;
}): Promise<CourtUtilizationResponse> {
  const qs = new URLSearchParams({
    start_date: params.start_date,
    end_date: params.end_date,
  });
  if (params.branch_id) qs.set('branch_id', params.branch_id);
  if (params.location_id) qs.set('location_id', params.location_id);
  if (params.court_id) qs.set('court_id', params.court_id);
  return apiRequest<CourtUtilizationResponse>(`/api/bookings/admin/utilization?${qs.toString()}`);
}

export async function getAdminFinancialSummary(params: {
  start_date: string;
  end_date: string;
}): Promise<FinancialSummaryResponse> {
  const qs = new URLSearchParams({
    start_date: params.start_date,
    end_date: params.end_date,
  });
  return apiRequest<FinancialSummaryResponse>(`/api/payments/admin/financial-summary?${qs.toString()}`);
}

export async function getBookingRecommendations(params: {
  court_id: string;
  play_date: string;
  start_hour: number;
  end_hour: number;
}): Promise<BookingRecommendationsResponse> {
  const qs = new URLSearchParams({
    court_id: params.court_id,
    play_date: params.play_date,
    start_hour: String(params.start_hour),
    end_hour: String(params.end_hour),
  });
  return apiRequest<BookingRecommendationsResponse>(`/api/bookings/recommendations?${qs.toString()}`);
}
