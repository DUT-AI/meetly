import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

import { api } from '@/lib/api';

import type { McpToken } from '../types';
import { MCP_TOKENS_QUERY_KEY } from './use-get-mcp-tokens';

export const useRevokeMcpToken = () => {
  const queryClient = useQueryClient();

  return useMutation<McpToken, Error, { tokenId: string }>({
    mutationFn: async ({ tokenId }) => {
      const response = await api.delete<{ data: McpToken }>(`/mcp/tokens/${tokenId}`);
      return response.data.data;
    },
    onSuccess: () => {
      toast.success('Đã thu hồi khóa truy cập MCP ngay lập tức.');
      queryClient.invalidateQueries({ queryKey: MCP_TOKENS_QUERY_KEY });
    },
    onError: () => {
      toast.error('Không thể thu hồi khóa truy cập MCP.');
    },
  });
};
