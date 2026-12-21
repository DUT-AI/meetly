import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

import { api } from '@/lib/api';

import type { McpTokenCreatePayload, McpTokenCreated } from '../types';
import { MCP_TOKENS_QUERY_KEY } from './use-get-mcp-tokens';

export const useCreateMcpToken = () => {
  const queryClient = useQueryClient();

  return useMutation<McpTokenCreated, Error, McpTokenCreatePayload>({
    mutationFn: async (payload) => {
      const response = await api.post<{ data: McpTokenCreated }>('/mcp/tokens', payload);
      return response.data.data;
    },
    onSuccess: () => {
      toast.success('Đã tạo khóa truy cập MCP thành công.');
      queryClient.invalidateQueries({ queryKey: MCP_TOKENS_QUERY_KEY });
    },
    onError: () => {
      toast.error('Không thể tạo khóa truy cập MCP. Vui lòng thử lại.');
    },
  });
};
