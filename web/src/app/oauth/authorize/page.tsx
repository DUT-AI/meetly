'use client';

import { AlertCircle, CheckCircle2, Loader2, LogIn, ShieldCheck } from 'lucide-react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useState } from 'react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '@/components/ui/card';
import { useCurrent } from '@/features/auth/api/use-current';
import { api } from '@/lib/api';

interface ClientInfo {
  client_id: string;
  client_name: string;
  redirect_uri: string;
  scope: string;
}

const OAuthAuthorizeContent = () => {
  const searchParams = useSearchParams();
  const { data: user, isLoading: isLoadingUser, refetch: refetchUser } = useCurrent();

  const clientId = searchParams.get('client_id') || '';
  const redirectUri = searchParams.get('redirect_uri') || '';
  const responseType = searchParams.get('response_type') || 'code';
  const codeChallenge = searchParams.get('code_challenge') || '';
  const codeChallengeMethod = searchParams.get('code_challenge_method') || 'S256';
  const state = searchParams.get('state') || '';
  const scope = searchParams.get('scope') || 'mcp:tools';

  const [clientInfo, setClientInfo] = useState<ClientInfo | null>(null);
  const [clientError, setClientError] = useState<string | null>(null);
  const [isLoadingClient, setIsLoadingClient] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const hasValidParams = Boolean(
    clientId && redirectUri && responseType === 'code' && codeChallenge && codeChallengeMethod.toUpperCase() === 'S256',
  );

  useEffect(() => {
    if (!user || !hasValidParams) return;
    let cancelled = false;

    const loadClient = async () => {
      setIsLoadingClient(true);
      setClientError(null);
      try {
        const res = await api.get<{ data: ClientInfo }>(`/mcp/oauth/client/${encodeURIComponent(clientId)}`, {
          params: { redirect_uri: redirectUri, scope },
        });
        if (!cancelled) {
          setClientInfo(res.data.data);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          const message =
            (err as { response?: { data?: { error_description?: string; detail?: string } } })?.response?.data?.error_description ||
            (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
            'Không thể xác minh ứng dụng OAuth này.';
          setClientError(message);
        }
      } finally {
        if (!cancelled) setIsLoadingClient(false);
      }
    };

    loadClient();
    return () => {
      cancelled = true;
    };
  }, [user, hasValidParams, clientId, redirectUri, scope]);

  const handleApprove = async () => {
    setIsSubmitting(true);
    setClientError(null);
    try {
      const res = await api.post<{ data: { redirect_url: string } }>('/mcp/oauth/approve', {
        client_id: clientId,
        redirect_uri: redirectUri,
        code_challenge: codeChallenge,
        code_challenge_method: codeChallengeMethod,
        state: state || null,
        scope,
      });
      window.location.href = res.data.data.redirect_url;
    } catch (err: unknown) {
      const message =
        (err as { response?: { data?: { error_description?: string; detail?: string } } })?.response?.data?.error_description ||
        'Không thể phê duyệt kết nối. Vui lòng thử lại.';
      setClientError(message);
      setIsSubmitting(false);
    }
  };

  const handleDeny = () => {
    if (!redirectUri) return;
    try {
      const url = new URL(redirectUri);
      url.searchParams.set('error', 'access_denied');
      if (state) url.searchParams.set('state', state);
      window.location.href = url.toString();
    } catch {
      setClientError('Redirect URI không hợp lệ.');
    }
  };

  if (isLoadingUser) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-4">
        <Loader2 className="size-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!hasValidParams) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-rose-600">
              <AlertCircle className="size-5" />
              Yêu cầu OAuth không hợp lệ
            </CardTitle>
            <CardDescription>
              Thiếu tham số bắt buộc (<code>client_id</code>, <code>redirect_uri</code>, <code>code_challenge</code> với <code>S256</code>).
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-4">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="size-5 text-primary" />
              Đăng nhập để kết nối Meetly MCP
            </CardTitle>
            <CardDescription>Bạn cần đăng nhập tài khoản Meetly trước khi cấp quyền truy cập cho AI Agent.</CardDescription>
          </CardHeader>
          <CardFooter className="flex flex-col gap-2 sm:flex-row sm:justify-end">
            <Button type="button" variant="outline" onClick={() => refetchUser()}>
              Tôi đã đăng nhập
            </Button>
            <Button asChild>
              <Link href="/sign-in" target="_blank" rel="noopener noreferrer">
                <LogIn className="mr-1.5 size-4" />
                Mở trang đăng nhập
              </Link>
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-4">
      <Card className="w-full max-w-md shadow-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="size-5 text-primary" />
            Cho phép kết nối Meetly MCP?
          </CardTitle>
          <CardDescription>
            Ứng dụng <strong className="text-neutral-900">{clientInfo?.client_name || clientId}</strong> muốn truy cập Meetly dưới tài khoản{' '}
            <strong className="text-neutral-900">{user.name || user.email}</strong>.
          </CardDescription>
        </CardHeader>

        <CardContent className="space-y-4">
          {isLoadingClient ? (
            <div className="flex items-center justify-center py-6 text-muted-foreground">
              <Loader2 className="size-5 animate-spin" />
            </div>
          ) : clientError ? (
            <div className="flex items-start gap-2 rounded-md border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 size-4 shrink-0" />
              <span>{clientError}</span>
            </div>
          ) : (
            <div className="space-y-2 rounded-lg border border-neutral-200 bg-neutral-50/70 p-3.5 text-xs text-neutral-700">
              <p className="font-semibold text-neutral-900">Quyền được cấp ({scope}):</p>
              <ul className="space-y-1.5">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="size-3.5 shrink-0 text-emerald-600" />
                  <span>Xem danh sách Workspace, Dự án và Thành viên mà bạn tham gia</span>
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="size-3.5 shrink-0 text-emerald-600" />
                  <span>Tìm kiếm và tạo công việc (Task) mới thay mặt bạn</span>
                </li>
              </ul>
              <p className="pt-1 text-[11px] text-muted-foreground">
                Bạn có thể thu hồi quyền này bất cứ lúc nào tại trang <strong>Cài đặt → MCP AI Agent</strong>.
              </p>
            </div>
          )}
        </CardContent>

        <CardFooter className="flex items-center justify-end gap-2">
          <Button type="button" variant="outline" onClick={handleDeny} disabled={isSubmitting}>
            Từ chối
          </Button>
          <Button type="button" onClick={handleApprove} disabled={isSubmitting || isLoadingClient || Boolean(clientError)}>
            {isSubmitting ? (
              <>
                <Loader2 className="mr-1.5 size-4 animate-spin" />
                Đang xác nhận...
              </>
            ) : (
              'Cho phép kết nối'
            )}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
};

export default function OAuthAuthorizePage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-neutral-50 p-4">
          <Loader2 className="size-6 animate-spin text-muted-foreground" />
        </div>
      }
    >
      <OAuthAuthorizeContent />
    </Suspense>
  );
}
