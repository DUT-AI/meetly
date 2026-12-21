export type McpTokenStatus = 'ACTIVE' | 'EXPIRED' | 'REVOKED';

export type McpTokenExpiryPreset = 30 | 90 | 365 | null;

export interface McpToken {
  id: string;
  name: string;
  token_prefix: string;
  status: McpTokenStatus;
  expires_at: string | null;
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface McpTokenCreated extends McpToken {
  token: string;
  mcp_endpoint_path: string;
}

export interface McpTokenListResponse {
  documents: McpToken[];
  total: number;
  mcp_endpoint_path: string;
}

export interface McpTokenCreatePayload {
  name: string;
  expires_in_days: McpTokenExpiryPreset;
}
