/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  images: {
    remotePatterns: [
      {
        protocol: 'https',
        hostname: '**',
      },
      {
        protocol: 'http',
        hostname: '**',
      },
    ],
  },
  async redirects() {
    return [
      {
        source: '/',
        destination: '/tasks',
        permanent: false,
      },
      {
        source: '/meetly',
        destination: '/tasks',
        permanent: true,
      },
      {
        source: '/meetly/tasks',
        destination: '/tasks',
        permanent: true,
      },
      {
        source: '/login',
        destination: '/sign-in',
        permanent: true,
      },
    ];
  },
  async rewrites() {
    const internalApiUrl = process.env.INTERNAL_API_URL || 'http://api:8000/api/v1';
    const apiHost = internalApiUrl.replace(/\/api\/v1\/?$/, '');
    const mcpHost = (process.env.INTERNAL_MCP_URL || 'http://mcp:8002').replace(/\/$/, '');
    return [
      {
        source: '/meetly/api/:path*',
        destination: `${apiHost}/api/:path*`,
      },
      {
        source: '/api/:path*',
        destination: `${apiHost}/api/:path*`,
      },
      {
        source: '/docs',
        destination: `${apiHost}/docs`,
      },
      {
        source: '/redoc',
        destination: `${apiHost}/redoc`,
      },
      {
        source: '/openapi.json',
        destination: `${apiHost}/openapi.json`,
      },
      {
        source: '/mcp',
        destination: `${mcpHost}/mcp`,
      },
      {
        source: '/.well-known/:path*',
        destination: `${mcpHost}/.well-known/:path*`,
      },
      {
        source: '/oauth/token',
        destination: `${mcpHost}/oauth/token`,
      },
      {
        source: '/oauth/register',
        destination: `${mcpHost}/oauth/register`,
      },
    ];
  },
};

export default nextConfig;
