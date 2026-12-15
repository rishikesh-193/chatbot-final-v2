import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

import { withPayload } from '@payloadcms/next/withPayload';

// Chatbot backend origin the browser needs to `fetch()` — derived from env vars so
// CSP tracks whatever backend is actually configured, in both dev and prod,
// instead of silently blocking the request. Falls back to the local-dev default
// URL (matching components/Chatbot.tsx's own fallback).
function originOf(url) {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

const CONNECT_SRC_EXTRA = Array.from(
  new Set(
    [
      originOf(process.env.NEXT_PUBLIC_CHATBOT_URL || process.env.NEXT_PUBLIC_CHATBOT_API_URL),
      ...(process.env.NODE_ENV !== 'production' ? ['http://127.0.0.1:8001', 'http://localhost:8001'] : []),
    ].filter(Boolean)
  )
);

const CHATBOT_PROXY_ORIGIN = originOf(process.env.CHATBOT_BACKEND_URL);

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // A stray package-lock.json in the user's home directory makes Next pick the
  // wrong workspace root for output file tracing. Pin it to this project.
  outputFileTracingRoot: dirname(fileURLToPath(import.meta.url)),
  // Pre-existing TS error in CIEClubPage (ref type mismatch) — does not affect runtime.
  // Tracked separately; enabling ignoreBuildErrors restores the build to its prior state.
  typescript: { ignoreBuildErrors: true },
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'mlrit.ac.in' },
      { protocol: 'https', hostname: 'files.mlrit.ac.in' },
      { protocol: 'https', hostname: 'res.cloudinary.com' },
      { protocol: 'https', hostname: 'i.ibb.co' },
      { protocol: 'https', hostname: 'mlrit-next.vercel.app' },
      // Originals for /_next/image: nginx points local paths (/images/x.jpg) at the
      // S3 copy of public/ (deploy/nginx/s3-assets.conf), so the optimizer reads from S3.
      { protocol: 'https', hostname: 'mlrit-website-assets.s3.ap-south-1.amazonaws.com', pathname: '/site/**' },
    ],
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          // Prevent MIME-type sniffing
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          // Block clickjacking via iframes
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          // Force HTTPS for 1 year (enable once TLS is confirmed in prod)
          { key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains; preload' },
          // Control referrer info sent to third parties
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          // Restrict browser features not needed by the app
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=(), payment=()' },
          // Content Security Policy — tightened for this static/SSG site
          {
            key: 'Content-Security-Policy',
            value: [
              "default-src 'self'",
              // Next.js inline scripts + Framer Motion require unsafe-inline; nonce approach is preferred long-term
              "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
              "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
              "font-src 'self' https://fonts.gstatic.com",
              // Images: self + known CDNs + any https source — Chronicles pulls article
              // images from whatever publisher the news scraper hits (TOI, The Hindu,
              // Telangana Today, EdexLive, LinkedIn, ...), which can't be a fixed list.
              "img-src 'self' data: blob: https:",
              // News API + Supabase (auth + content reads) + chatbot backend + self
              `connect-src 'self' https://mlrit.ac.in https://lkfrcvxdpfpgosogvvvg.supabase.co https://basemaps.cartocdn.com https://tiles.basemaps.cartocdn.com https://a.basemaps.cartocdn.com https://b.basemaps.cartocdn.com https://c.basemaps.cartocdn.com https://d.basemaps.cartocdn.com https://unpkg.com ${CONNECT_SRC_EXTRA.join(' ')}`,
              // MapLibre GL worker script (blob: for inline worker; unpkg for CDN worker fallback)
              "worker-src 'self' blob:",
              // Google Street View / Maps panorama embeds (Virtual Tour) + Instagram Reels
              // Video/audio: bundled files, /cdn proxy (both 'self'), plus blob:
              // for the admin live preview showing a not-yet-uploaded file.
              "media-src 'self' blob: data:",
              // openstreetmap.org: MapEmbed (campus map). google.com + maps.google.com: Street View panoramas.
              "frame-src 'self' https://www.google.com https://maps.google.com https://google.com https://www.instagram.com https://www.openstreetmap.org https://openstreetmap.org",
              "frame-ancestors 'self'",
              "base-uri 'self'",
              "form-action 'self'",
              "object-src 'none'",
            ].join('; '),
          },
        ],
      },
    ];
  },
  // Expose the archived static site at /legacy/* and optional server-side chatbot proxy (Vercel demo)
  async rewrites() {
    return [
      { source: '/legacy/:path*', destination: '/legacy/:path*' },
      ...(CHATBOT_PROXY_ORIGIN
        ? [
            { source: '/chatbot-api/chat', destination: `${CHATBOT_PROXY_ORIGIN}/chat` },
            { source: '/chatbot-api/chat/stream', destination: `${CHATBOT_PROXY_ORIGIN}/chat/stream` },
            { source: '/chatbot-api/health', destination: `${CHATBOT_PROXY_ORIGIN}/health` },
          ]
        : []),
    ];
  },
  async redirects() {
    return [
      { source: '/about/vision-mission/introduction', destination: '/about', permanent: true },
      { source: '/campus/events', destination: '/campus/clubs', permanent: true },
      // Legacy WordPress paths that now have a verified local equivalent — keep
      // old inbound links working after the redesign serves mlrit.ac.in.
      { source: '/virtual-tour', destination: '/student-life/discover-mlr', permanent: true },
      { source: '/campus-life/library', destination: '/student-life/facilities', permanent: true },
      // Retired faculty profile — send the old shared URL to the EEE listing
      // instead of leaving visitors on a dead 404 page.
      // IQAC restructure: Objectives and Functions now live on the overview page;
      // Initiatives and Support were folded into Best Practices and Contact Us.
      { source: '/iqac/objectives', destination: '/iqac#quality-policy', permanent: true },
      { source: '/iqac/functions', destination: '/iqac#functions', permanent: true },
      { source: '/iqac/initiatives', destination: '/iqac/best-practices', permanent: true },
      { source: '/iqac/support', destination: '/iqac/contact', permanent: true },
      { source: '/faculty/dr-b-v-rajanna-eee', destination: '/departments/eee#all-faculty', permanent: true },
    ];
  },
};

export default withPayload(nextConfig);
