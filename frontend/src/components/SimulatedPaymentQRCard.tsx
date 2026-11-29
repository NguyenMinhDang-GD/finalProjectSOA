import React, { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { AlertTriangle, Check, CheckCircle2, Copy, QrCode, ShieldCheck } from 'lucide-react';
import { formatVND } from '../api/client';
import { Button } from './ui/Button';

interface SimulatedPaymentQRCardProps {
  bookingCode: string;
  amountVnd: number;
  referenceCode: string;
  qrImageUrl?: string | null;
  paymentMode?: string | null;
  provider?: string | null;
  copied: boolean;
  onCopyReference: () => void;
  canDemoCheckout?: boolean;
  demoCheckoutLoading?: boolean;
  onDemoCheckout?: () => void;
  children?: React.ReactNode;
}

/**
 * Renders either the explicitly enabled VietQR compact2 demonstration image
 * (with automatic offline fallback) or the local non-financial QR code,
 * keeping all simulated checkout controls clearly separated from real transfers.
 */
export const SimulatedPaymentQRCard: React.FC<SimulatedPaymentQRCardProps> = ({
  bookingCode,
  amountVnd,
  referenceCode,
  qrImageUrl,
  paymentMode,
  provider,
  copied,
  onCopyReference,
  canDemoCheckout = false,
  demoCheckoutLoading = false,
  onDemoCheckout,
  children,
}) => {
  const [qrDataUrl, setQrDataUrl] = useState<string>('');
  const [qrError, setQrError] = useState<boolean>(false);
  const [vietQrLoadFailed, setVietQrLoadFailed] = useState<boolean>(false);

  const isVietQrQuickLink = Boolean(
    qrImageUrl && qrImageUrl.startsWith('https://img.vietqr.io/')
  );
  const showVietQr = isVietQrQuickLink && !vietQrLoadFailed;
  const demoPayload = `PKB-DEMO-PAYMENT|${bookingCode}|${Math.round(amountVnd)}`;
  const displayReference = referenceCode.replace(/^PKB\s+(?=PKB-)/i, '');

  useEffect(() => {
    setVietQrLoadFailed(false);
  }, [qrImageUrl]);

  useEffect(() => {
    if (showVietQr) return;
    let cancelled = false;
    setQrError(false);

    QRCode.toDataURL(demoPayload, {
      width: 280,
      margin: 2,
      errorCorrectionLevel: 'M',
      color: {
        dark: '#0F172A',
        light: '#FFFFFF',
      },
    })
      .then((url) => {
        if (!cancelled) {
          setQrDataUrl(url);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setQrError(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [demoPayload, showVietQr]);

  return (
    <div className="bg-white rounded-2xl border border-[#CFCFC4] shadow-sm overflow-hidden text-center">
      <div className="bg-court text-white px-4 py-3 flex items-center justify-between gap-2 text-left">
        <div className="flex items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-lg bg-court-deep border border-white/15 flex items-center justify-center shrink-0">
            <ShieldCheck className="w-4 h-4 text-ball-lime" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-extrabold tracking-wide truncate">
              PICKLEBALL SOA ARENA
            </div>
            <div className="text-[10px] text-[#D1DDD6] truncate">
              {showVietQr ? 'VietQR minh họa • Thanh toán mô phỏng' : 'Cổng thanh toán mô phỏng'}
            </div>
          </div>
        </div>
        <span className="shrink-0 inline-flex items-center px-2 py-0.5 rounded-full bg-amber-300/20 border border-amber-200/40 text-amber-100 text-[10px] font-bold uppercase tracking-wider">
          DEMO • MÔ PHỎNG
        </span>
      </div>

      <div className="p-5">
        <h2 className="text-sm font-bold text-charcoal mb-3">
          Mã QR thanh toán mô phỏng
        </h2>

        {showVietQr ? (
          <div className="space-y-3">
            <div className="bg-white p-2.5 rounded-2xl border border-[#D4D6CD] inline-block shadow-sm">
              <img
                src={qrImageUrl!}
                alt={`Mã QR thanh toán giả lập đơn ${bookingCode}`}
                onError={() => setVietQrLoadFailed(true)}
                className="w-64 sm:w-72 h-auto object-contain block mx-auto rounded-lg"
              />
            </div>
            <div
              role="note"
              className="flex items-start gap-2 text-left text-xs text-amber-950 bg-amber-50 border border-amber-300 rounded-xl px-3 py-2.5"
            >
              <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
              <span className="font-semibold leading-relaxed">
                QR VietQR dùng để minh họa. Không thực hiện chuyển khoản thật.
              </span>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="relative inline-block p-3 bg-white rounded-2xl border border-[#D4D6CD] shadow-sm">
              <span className="pointer-events-none absolute top-1.5 left-1.5 w-3.5 h-3.5 border-t-2 border-l-2 border-court rounded-tl-md" />
              <span className="pointer-events-none absolute top-1.5 right-1.5 w-3.5 h-3.5 border-t-2 border-r-2 border-court rounded-tr-md" />
              <span className="pointer-events-none absolute bottom-1.5 left-1.5 w-3.5 h-3.5 border-b-2 border-l-2 border-court rounded-bl-md" />
              <span className="pointer-events-none absolute bottom-1.5 right-1.5 w-3.5 h-3.5 border-b-2 border-r-2 border-court rounded-br-md" />

              {qrDataUrl && !qrError ? (
                <img
                  src={qrDataUrl}
                  alt={`Mã QR thanh toán giả lập đơn ${bookingCode}`}
                  className="w-48 h-48 sm:w-52 sm:h-52 block rounded-lg"
                />
              ) : (
                <div className="w-48 h-48 sm:w-52 sm:h-52 bg-warm-white rounded-lg flex flex-col items-center justify-center gap-2 text-xs text-court-muted">
                  <QrCode className="w-8 h-8 opacity-50" />
                  <span>{qrError ? 'Không thể tạo mã QR mô phỏng' : 'Đang tạo mã QR mô phỏng...'}</span>
                </div>
              )}
            </div>

            {vietQrLoadFailed && (
              <div
                role="status"
                className="flex items-start gap-2 text-left text-[11px] text-amber-950 bg-amber-50 border border-amber-300 rounded-xl px-3 py-2"
              >
                <AlertTriangle className="w-3.5 h-3.5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
                <span>
                  Không thể tải ảnh VietQR bên ngoài — đang hiển thị mã QR mô phỏng cục bộ (ngoại tuyến).
                </span>
              </div>
            )}
          </div>
        )}

        {children}

        <div className="mt-4 bg-[#F7F7F2] rounded-xl border border-[#E2E4DB] p-3.5 text-left text-xs space-y-2">
          <div className="flex justify-between items-baseline gap-2">
            <span className="text-court-muted whitespace-nowrap shrink-0">Đơn vị nhận:</span>
            <span className="font-bold text-charcoal text-right">
              PICKLEBALL SOA ARENA (Mô phỏng)
            </span>
          </div>
          <div className="flex justify-between items-baseline gap-2 pt-1.5 border-t border-[#E2E4DB]">
            <span className="text-court-muted whitespace-nowrap shrink-0">Số tiền mô phỏng:</span>
            <span className="font-mono font-extrabold text-sm text-court tabular-nums">
              {formatVND(amountVnd)}
            </span>
          </div>
          <div className="flex justify-between items-baseline gap-2 pt-1.5 border-t border-[#E2E4DB]">
            <span className="text-court-muted whitespace-nowrap shrink-0">Chế độ cổng:</span>
            <span className="font-mono font-semibold text-charcoal text-right">
              {paymentMode || 'MOCK_DEMO'} ({provider || 'SIMULATED_GATEWAY'})
            </span>
          </div>
          <div className="flex justify-between items-center gap-2 pt-1.5 border-t border-[#E2E4DB]">
            <span className="text-court-muted whitespace-nowrap shrink-0">Mã tham chiếu:</span>
            <button
              type="button"
              onClick={onCopyReference}
              className="inline-flex items-center gap-1.5 font-mono font-bold text-court bg-[#E9EFEA] hover:bg-[#DCE7DF] px-2.5 py-1 rounded-md transition-colors text-right"
              title="Sao chép mã tham chiếu"
            >
              <span>{displayReference}</span>
              {copied ? (
                <Check className="w-3.5 h-3.5 text-[#14532D]" aria-hidden="true" />
              ) : (
                <Copy className="w-3.5 h-3.5" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {canDemoCheckout && onDemoCheckout && (
          <div className="mt-4 space-y-2">
            <p className="text-xs text-court-muted leading-relaxed">
              Đây là mã QR minh họa. Nhấn nút bên dưới để thực hiện thanh toán giả lập.
            </p>
            <Button
              type="button"
              variant="primary"
              size="md"
              loading={demoCheckoutLoading}
              disabled={demoCheckoutLoading}
              onClick={onDemoCheckout}
              className="w-full justify-center"
            >
              <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
              Giả lập đã thanh toán
            </Button>
          </div>
        )}

        <p className="mt-3 text-[11px] text-court-muted">
          Không phát sinh giao dịch tiền thật.
        </p>
      </div>
    </div>
  );
};
