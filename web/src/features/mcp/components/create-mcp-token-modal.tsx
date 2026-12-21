'use client';

import { Check, Copy, KeyRound, ShieldAlert } from 'lucide-react';
import { useState } from 'react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

import { useCreateMcpToken } from '../api/use-create-mcp-token';
import type { McpTokenCreated, McpTokenExpiryPreset } from '../types';

interface CreateMcpTokenModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const EXPIRY_OPTIONS: { value: string; label: string; days: McpTokenExpiryPreset }[] = [
  { value: '30', label: '30 ngày', days: 30 },
  { value: '90', label: '90 ngày (Mặc định)', days: 90 },
  { value: '365', label: '1 năm', days: 365 },
  { value: 'never', label: 'Không hết hạn', days: null },
];

export const CreateMcpTokenModal = ({ open, onOpenChange }: CreateMcpTokenModalProps) => {
  const [name, setName] = useState('');
  const [expiryValue, setExpiryValue] = useState('90');
  const [createdToken, setCreatedToken] = useState<McpTokenCreated | null>(null);
  const [copied, setCopied] = useState(false);

  const { mutate: createToken, isPending } = useCreateMcpToken();

  const handleClose = (nextOpen: boolean) => {
    if (!nextOpen) {
      setName('');
      setExpiryValue('90');
      setCreatedToken(null);
      setCopied(false);
    }
    onOpenChange(nextOpen);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = name.trim();
    if (!cleaned) {
      toast.error('Vui lòng nhập tên gợi nhớ cho khóa.');
      return;
    }

    const preset = EXPIRY_OPTIONS.find((opt) => opt.value === expiryValue)?.days ?? 90;
    createToken(
      { name: cleaned, expires_in_days: preset },
      {
        onSuccess: (data) => {
          setCreatedToken(data);
        },
      },
    );
  };

  const handleCopyToken = async () => {
    if (!createdToken) return;
    try {
      await navigator.clipboard.writeText(createdToken.token);
      setCopied(true);
      toast.success('Đã sao chép khóa truy cập MCP.');
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error('Không thể tự động sao chép. Vui lòng bôi đen và copy thủ công.');
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-lg">
        {!createdToken ? (
          <form onSubmit={handleSubmit}>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <KeyRound className="size-5 text-primary" />
                Tạo khóa truy cập MCP mới
              </DialogTitle>
              <DialogDescription>
                Khóa này cho phép AI Agent kết nối vào Remote MCP Server dưới quyền tài khoản của bạn để tra cứu ngữ cảnh và tạo task tự
                động.
              </DialogDescription>
            </DialogHeader>

            <div className="my-5 space-y-4">
              <div className="space-y-2">
                <Label htmlFor="mcp-token-name">Tên gợi nhớ</Label>
                <Input
                  id="mcp-token-name"
                  placeholder="Ví dụ: Cursor - Nhóm trưởng, Trợ lý Claude..."
                  value={name}
                  maxLength={100}
                  onChange={(e) => setName(e.target.value)}
                  disabled={isPending}
                  required
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="mcp-token-expiry">Thời hạn sử dụng</Label>
                <Select value={expiryValue} onValueChange={setExpiryValue} disabled={isPending}>
                  <SelectTrigger id="mcp-token-expiry">
                    <SelectValue placeholder="Chọn thời hạn" />
                  </SelectTrigger>
                  <SelectContent>
                    {EXPIRY_OPTIONS.map((opt) => (
                      <SelectItem key={opt.value} value={opt.value}>
                        {opt.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => handleClose(false)} disabled={isPending}>
                Hủy
              </Button>
              <Button type="submit" disabled={isPending || !name.trim()}>
                {isPending ? 'Đang tạo...' : 'Tạo khóa'}
              </Button>
            </DialogFooter>
          </form>
        ) : (
          <div>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-emerald-700">
                <KeyRound className="size-5" />
                Lưu khóa truy cập ngay bây giờ
              </DialogTitle>
              <DialogDescription>
                Vì lý do bảo mật, chuỗi khóa đầy đủ chỉ hiển thị một lần duy nhất và không thể xem lại sau khi đóng hộp thoại này.
              </DialogDescription>
            </DialogHeader>

            <div className="my-5 space-y-4">
              <div className="flex items-start gap-2 rounded-md border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <ShieldAlert className="mt-0.5 size-4 shrink-0" />
                <span>
                  Giữ bí mật khóa này. Nếu nghi ngờ lộ khóa, hãy bấm <strong>Thu hồi</strong> ngay trong danh sách khóa.
                </span>
              </div>

              <div className="space-y-1.5">
                <Label>Khóa truy cập (Bearer Token)</Label>
                <div className="flex items-center gap-2">
                  <Input readOnly value={createdToken.token} className="font-mono text-xs" />
                  <Button type="button" variant="outline" size="icon" onClick={handleCopyToken} title="Sao chép khóa">
                    {copied ? <Check className="size-4 text-emerald-600" /> : <Copy className="size-4" />}
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <Label>Đường dẫn Remote MCP Endpoint</Label>
                <Input readOnly value={createdToken.mcp_endpoint_path} className="font-mono text-xs" />
              </div>
            </div>

            <DialogFooter>
              <Button type="button" onClick={() => handleClose(false)}>
                Tôi đã lưu khóa
              </Button>
            </DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
};
