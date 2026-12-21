'use client';

import { Bot, Copy, KeyRound, Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

import { useGetMcpTokens } from '../api/use-get-mcp-tokens';
import { useRevokeMcpToken } from '../api/use-revoke-mcp-token';
import type { McpToken, McpTokenStatus } from '../types';
import { CreateMcpTokenModal } from './create-mcp-token-modal';

const STATUS_BADGE: Record<McpTokenStatus, { label: string; className: string }> = {
  ACTIVE: { label: 'Đang hoạt động', className: 'bg-emerald-100 text-emerald-800 hover:bg-emerald-100' },
  EXPIRED: { label: 'Hết hạn', className: 'bg-amber-100 text-amber-800 hover:bg-amber-100' },
  REVOKED: { label: 'Đã thu hồi', className: 'bg-neutral-200 text-neutral-700 hover:bg-neutral-200' },
};

const formatDate = (value: string | null) => {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString('vi-VN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
};

export const McpTokensCard = () => {
  const [modalOpen, setModalOpen] = useState(false);
  const { data, isLoading } = useGetMcpTokens();
  const { mutate: revokeToken, isPending: isRevoking } = useRevokeMcpToken();

  const endpointPath = data?.mcp_endpoint_path || '/mcp';
  const tokens: McpToken[] = data?.documents || [];

  const handleCopyEndpoint = async () => {
    const fullUrl = typeof window !== 'undefined' ? `${window.location.origin}${endpointPath}` : endpointPath;
    try {
      await navigator.clipboard.writeText(fullUrl);
      toast.success('Đã sao chép địa chỉ Remote MCP Server.');
    } catch {
      toast.error('Không thể sao chép địa chỉ.');
    }
  };

  const handleRevoke = (token: McpToken) => {
    const confirmed = window.confirm(
      `Bạn chắc chắn muốn thu hồi khóa "${token.name}" (${token.token_prefix}...)? Mọi AI Agent đang dùng khóa này sẽ bị ngắt kết nối ngay lập tức.`,
    );
    if (!confirmed) return;
    revokeToken({ tokenId: token.id });
  };

  return (
    <>
      <CreateMcpTokenModal open={modalOpen} onOpenChange={setModalOpen} />

      <Card className="w-full border shadow-sm">
        <CardHeader className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <CardTitle className="flex items-center gap-2 text-lg">
              <Bot className="size-5 text-primary" />
              Kết nối AI Agent (MCP Server)
            </CardTitle>
            <CardDescription>
              Tạo khóa truy cập cá nhân để AI Agent (Cursor, Claude Desktop, Chatbot nội bộ...) tự động tra cứu ngữ cảnh và tạo task trên
              Meetly.
            </CardDescription>
          </div>
          <Button onClick={() => setModalOpen(true)} className="shrink-0">
            <Plus className="mr-2 size-4" />
            Tạo khóa MCP
          </Button>
        </CardHeader>

        <CardContent className="space-y-5">
          <div className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-0.5 text-sm">
              <p className="font-medium">Remote MCP Endpoint (Streamable HTTP)</p>
              <p className="font-mono text-xs text-muted-foreground">POST {endpointPath} • Header: Authorization: Bearer mtly_mcp_...</p>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={handleCopyEndpoint}>
              <Copy className="mr-2 size-3.5" />
              Copy URL
            </Button>
          </div>

          {isLoading ? (
            <div className="py-8 text-center text-sm text-muted-foreground">Đang tải danh sách khóa truy cập...</div>
          ) : tokens.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-2 rounded-lg border border-dashed py-10 text-center">
              <KeyRound className="size-8 text-muted-foreground/60" />
              <p className="text-sm font-medium">Chưa có khóa truy cập MCP nào</p>
              <p className="max-w-md text-xs text-muted-foreground">
                Tạo khóa đầu tiên để kết nối AI Agent của bạn và tự động hóa việc giao task từ hội thoại.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto rounded-md border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Tên khóa</TableHead>
                    <TableHead>Tiền tố</TableHead>
                    <TableHead>Trạng thái</TableHead>
                    <TableHead>Hết hạn</TableHead>
                    <TableHead>Dùng gần nhất</TableHead>
                    <TableHead className="text-right">Thao tác</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {tokens.map((token) => {
                    const badge = STATUS_BADGE[token.status];
                    return (
                      <TableRow key={token.id}>
                        <TableCell className="font-medium">{token.name}</TableCell>
                        <TableCell className="font-mono text-xs text-muted-foreground">{token.token_prefix}...</TableCell>
                        <TableCell>
                          <Badge className={badge.className}>{badge.label}</Badge>
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          {token.expires_at ? formatDate(token.expires_at) : 'Không hết hạn'}
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">{formatDate(token.last_used_at)}</TableCell>
                        <TableCell className="text-right">
                          {token.status === 'ACTIVE' ? (
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              disabled={isRevoking}
                              onClick={() => handleRevoke(token)}
                              className="text-destructive hover:text-destructive"
                            >
                              <Trash2 className="mr-1.5 size-3.5" />
                              Thu hồi
                            </Button>
                          ) : (
                            <span className="text-xs text-muted-foreground">—</span>
                          )}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            </div>
          )}
        </CardContent>
      </Card>
    </>
  );
};
