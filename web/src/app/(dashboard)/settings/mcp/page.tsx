import { McpTokensCard } from '@/features/mcp/components/mcp-tokens-card';

export default function McpSettingsPage() {
  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6 p-4 md:p-6">
      <McpTokensCard />
    </div>
  );
}
