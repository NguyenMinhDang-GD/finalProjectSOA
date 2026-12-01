import React, { useEffect, useRef, useState } from 'react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { GoogleChallengeResponse, GoogleConfigResponse, User } from '../types';

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (options: {
            client_id: string;
            nonce?: string;
            callback: (response: { credential?: string }) => void;
            auto_select?: boolean;
            cancel_on_tap_outside?: boolean;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              theme?: 'outline' | 'filled_blue' | 'filled_black';
              size?: 'large' | 'medium' | 'small';
              text?: 'signin_with' | 'signup_with' | 'continue_with' | 'signin';
              shape?: 'rectangular' | 'pill' | 'circle' | 'square';
              width?: number | string;
              locale?: string;
            }
          ) => void;
        };
      };
    };
  }
}

const GIS_SCRIPT_ID = 'google-identity-services-script';
const GIS_SCRIPT_SRC = 'https://accounts.google.com/gsi/client';

function loadGisScript(): Promise<void> {
  if (window.google?.accounts?.id) {
    return Promise.resolve();
  }
  return new Promise((resolve, reject) => {
    const existing = document.getElementById(GIS_SCRIPT_ID) as HTMLScriptElement | null;
    if (existing) {
      if (window.google?.accounts?.id) {
        resolve();
        return;
      }
      existing.addEventListener('load', () => resolve(), { once: true });
      existing.addEventListener('error', () => reject(new Error('GIS script load failed')), { once: true });
      return;
    }
    const script = document.createElement('script');
    script.id = GIS_SCRIPT_ID;
    script.src = GIS_SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error('GIS script load failed'));
    document.head.appendChild(script);
  });
}

interface GoogleSignInButtonProps {
  mode: 'signin' | 'signup';
  onSuccess: (user: User) => void;
  onError: (message: string) => void;
}

export const GoogleSignInButton: React.FC<GoogleSignInButtonProps> = ({
  mode,
  onSuccess,
  onError,
}) => {
  const { loginWithGoogle } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const submittingRef = useRef(false);
  const onSuccessRef = useRef(onSuccess);
  const onErrorRef = useRef(onError);
  onSuccessRef.current = onSuccess;
  onErrorRef.current = onError;
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(false);
  const [scriptError, setScriptError] = useState('');

  useEffect(() => {
    let cancelled = false;

    async function handleCredential(clientId: string, credential: string) {
      if (submittingRef.current) return;
      if (!credential) {
        onErrorRef.current('Không nhận được thông tin xác thực từ Google.');
        return;
      }
      submittingRef.current = true;
      setLoading(true);
      try {
        const authenticatedUser = await loginWithGoogle(credential);
        onSuccessRef.current(authenticatedUser);
      } catch (err) {
        onErrorRef.current(err instanceof Error ? err.message : 'Đăng nhập Google thất bại');
        try {
          const fresh = await apiRequest<GoogleChallengeResponse>('/api/auth/google/challenge');
          window.google?.accounts?.id?.initialize({
            client_id: clientId,
            nonce: fresh.nonce,
            auto_select: false,
            cancel_on_tap_outside: true,
            callback: (retryResp) => {
              void handleCredential(clientId, retryResp?.credential || '');
            },
          });
        } catch {
          // Ignore challenge refresh error
        }
      } finally {
        submittingRef.current = false;
        setLoading(false);
      }
    }

    async function initGoogle() {
      try {
        const cfg = await apiRequest<GoogleConfigResponse>('/api/auth/google/config');
        const buildClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim();
        const clientId = (cfg.client_id || buildClientId).trim();
        if (!cfg.enabled || !clientId) {
          if (!cancelled) setEnabled(false);
          return;
        }
        if (!cancelled) setEnabled(true);

        const [challenge] = await Promise.all([
          apiRequest<GoogleChallengeResponse>('/api/auth/google/challenge'),
          loadGisScript(),
        ]);

        if (cancelled || !containerRef.current || !window.google?.accounts?.id) {
          return;
        }

        containerRef.current.innerHTML = '';
        window.google.accounts.id.initialize({
          client_id: clientId,
          nonce: challenge.nonce,
          auto_select: false,
          cancel_on_tap_outside: true,
          callback: (resp) => {
            void handleCredential(clientId, resp?.credential || '');
          },
        });

        const width = Math.min(360, Math.max(240, containerRef.current.parentElement?.clientWidth || 340));
        window.google.accounts.id.renderButton(containerRef.current, {
          theme: 'outline',
          size: 'large',
          text: mode === 'signup' ? 'signup_with' : 'signin_with',
          shape: 'rectangular',
          width,
          locale: 'vi',
        });
      } catch {
        if (!cancelled) {
          setScriptError('Không thể tải Google Identity Services. Vui lòng dùng email và mật khẩu.');
        }
      }
    }

    initGoogle();
    return () => {
      cancelled = true;
    };
  }, [mode, loginWithGoogle]);

  if (!enabled && !scriptError) {
    return null;
  }

  return (
    <div className="space-y-3" data-testid="google-auth-section">
      <div className="relative flex items-center py-1">
        <div className="flex-grow border-t border-[#DCDCD2]" />
        <span className="shrink mx-3 text-[11px] font-semibold uppercase tracking-wider text-court-muted">
          Hoặc với Google (Khách hàng)
        </span>
        <div className="flex-grow border-t border-[#DCDCD2]" />
      </div>

      {scriptError ? (
        <div
          role="status"
          className="text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2 text-center"
        >
          {scriptError}
        </div>
      ) : (
        <div className="flex flex-col items-center gap-2">
          <div
            ref={containerRef}
            className={`min-h-[44px] flex items-center justify-center w-full ${
              loading ? 'opacity-60 pointer-events-none' : ''
            }`}
          />
          {loading && (
            <span className="text-xs text-court-muted">Đang xác thực tài khoản Google...</span>
          )}
        </div>
      )}
    </div>
  );
};
