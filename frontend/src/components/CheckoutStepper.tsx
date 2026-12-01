import React from 'react';
import { AlertCircle, Check } from 'lucide-react';

export type StepVisualState = 'pending' | 'active' | 'completed' | 'failed';

export interface CheckoutStepItem {
  num: number;
  label: string;
  state: StepVisualState;
}

const STEP_LABELS = [
  'Giữ chỗ',
  'Thanh toán giả lập',
  'Xác nhận đơn',
  'Vé QR sẵn sàng',
] as const;

/**
 * Derives the 4-stage checkout stepper state purely from authoritative
 * booking, payment, ticket, and in-flight submission states.
 */
export function deriveCheckoutSteps(params: {
  bookingStatus: string;
  paymentStatus?: string | null;
  hasTicket: boolean;
  isSubmittingPayment: boolean;
}): CheckoutStepItem[] {
  const { bookingStatus, paymentStatus, hasTicket, isSubmittingPayment } = params;

  let states: [StepVisualState, StepVisualState, StepVisualState, StepVisualState];

  if (bookingStatus === 'PAID' && hasTicket) {
    // State E: Valid check-in ticket issued — all 4 stages completed
    states = ['completed', 'completed', 'completed', 'completed'];
  } else if (bookingStatus === 'PAID') {
    // State D: Booking confirmed, awaiting check-in ticket issuance
    states = ['completed', 'completed', 'completed', 'active'];
  } else if (paymentStatus === 'SUCCEEDED') {
    // State C: Payment succeeded, awaiting asynchronous booking confirmation
    states = ['completed', 'completed', 'active', 'pending'];
  } else if (paymentStatus === 'FAILED' && !isSubmittingPayment) {
    // Failed payment: hold completed, payment requires retry
    states = ['completed', 'failed', 'pending', 'pending'];
  } else if (paymentStatus === 'PROCESSING' || isSubmittingPayment) {
    // State B: Payment request submitted / processing
    states = ['completed', 'active', 'pending', 'pending'];
  } else {
    // State A: New booking awaiting payment
    states = ['active', 'pending', 'pending', 'pending'];
  }

  return STEP_LABELS.map((label, idx) => ({
    num: idx + 1,
    label,
    state: states[idx],
  }));
}

interface CheckoutStepperProps {
  bookingStatus: string;
  paymentStatus?: string | null;
  hasTicket: boolean;
  isSubmittingPayment: boolean;
}

export const CheckoutStepper: React.FC<CheckoutStepperProps> = ({
  bookingStatus,
  paymentStatus,
  hasTicket,
  isSubmittingPayment,
}) => {
  const items = deriveCheckoutSteps({
    bookingStatus,
    paymentStatus,
    hasTicket,
    isSubmittingPayment,
  });

  return (
    <nav
      aria-label="Tiến trình xử lý đơn"
      className="bg-white rounded-2xl border border-[#CFCFC4] px-3.5 py-3 sm:px-4 no-print"
    >
      <ol className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        {items.map(({ num, label, state }) => {
          const isActive = state === 'active';
          const isCompleted = state === 'completed';
          const isFailed = state === 'failed';

          const containerClass = isCompleted
            ? 'bg-[#E6F4EC] border-[#A7D7BA] text-[#14532D] font-semibold'
            : isActive
            ? 'bg-court text-white border-court font-semibold shadow-sm'
            : isFailed
            ? 'bg-red-50 border-red-300 text-red-900 font-semibold'
            : 'bg-warm-white border-[#E5E5DC] text-court-muted font-medium';

          const badgeClass = isCompleted
            ? 'bg-[#14532D] text-white'
            : isActive
            ? 'bg-ball-lime text-court-deep'
            : isFailed
            ? 'bg-red-600 text-white'
            : 'bg-[#ECECE4] text-court-muted';

          return (
            <li
              key={label}
              data-step-num={num}
              data-step-state={state}
              aria-current={isActive || isFailed ? 'step' : undefined}
              className={`flex items-center gap-2 px-2.5 py-2 rounded-xl border transition-colors ${containerClass}`}
            >
              <span
                className={`w-5 h-5 rounded-full flex items-center justify-center font-mono text-[10px] font-bold shrink-0 ${badgeClass}`}
              >
                {isCompleted ? (
                  <Check className="w-3 h-3 stroke-[2.75]" aria-hidden="true" />
                ) : isFailed ? (
                  <AlertCircle className="w-3 h-3 stroke-[2.5]" aria-hidden="true" />
                ) : (
                  `0${num}`
                )}
              </span>
              <span className="truncate">{label}</span>
              {isActive && (
                <span
                  className="ml-auto w-1.5 h-1.5 rounded-full bg-ball-lime animate-pulse shrink-0"
                  aria-hidden="true"
                />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
