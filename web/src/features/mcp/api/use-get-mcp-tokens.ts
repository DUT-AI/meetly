import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';

import type { McpTokenListResponse } from '../types';

export const MCP_TOKENS_QUERY_KEY = ['mcp-tokens'] as const;

export const useGetMcpTokens = () => {
  return useQuery<McpTokenListResponse>({
    queryKey: MCP_TOKENS_QUERY_KEY,
    queryFn: async () => {
      const response = await api.get<{ data: McpTokenListResponse }>('/mcp/tokens');
      return response.data.data;
    },
  });
};
