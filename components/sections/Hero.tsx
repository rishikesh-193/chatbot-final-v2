'use client';

import Link from 'next/link';
import { motion } from 'framer-motion';
import { ChevronRight } from '../icons';
import { resolveAssetUrl } from '@/lib/cdn/url';
import { sectionDomId, useMergedSection } from '@/lib/preview/context';

const lineUp = {
  hidden: { opacity: 0, y: 22 },
  show:   { opacity: 1, y: 0   },
};

const DEFAULT_HEADLINE_LEAD = 'Engineering';
const DEFAULT_HEADLINE_ACCENT = 'the Future.';
const DEFAULT_BODY =
  "Two decades of shaping minds. 11,000+ engineers and counting. At MLRIT, we don't just teach the future — we build it.";
/** Bundled media, used until something is uploaded for this section. */
const DEFAULT_FILM = '/videos/hero.mp4';
const DEFAULT_POSTER = '/images/campus/SBS_1131.JPG';
type HeroProps = {
  headlineLead?: string;
  headlineAccent?: string;
  body?: string;
  /** Uploaded hero film; falls back to the bundled clip. */
  film?: string;
  /** Uploaded campus still; falls back to the bundled photograph. */
  poster?: string;
};

export default function Hero(props: HeroProps) {
  const { headlineLead, headlineAccent, body, film, poster } = useMergedSection('home/hero', props);

  const lead = headlineLead?.trim() || DEFAULT_HEADLINE_LEAD;
  const accent = headlineAccent?.trim() || DEFAULT_HEADLINE_ACCENT;
  const bodyText = body?.trim() || DEFAULT_BODY;
  // allowTransient: the live preview hands over a blob: URL for a file still
  // uploading, which is the correct source inside the editor iframe. Saved
  // content that is somehow blob: resolves to undefined and falls back.
  const filmSrc = resolveAssetUrl(film?.trim(), { allowTransient: true }) || DEFAULT_FILM;
  const posterSrc = resolveAssetUrl(poster?.trim(), { allowTransient: true }) || DEFAULT_POSTER;

  return (
    // overflow-clip, not overflow-hidden: hidden makes the section a scroll
    // container, which silently disables the sticky headline inside it.
    <section
      id={sectionDomId('home/hero')}
      className="relative z-[2] bg-ink overflow-clip"
      // Runs up behind the fixed header, which is transparent over the hero.
      style={{ marginTop: 'calc(-1 * var(--header-h))' }}
    >
      {/* ── FULL-BLEED STACKED PANELS (utexas.edu style) ─────────
          Two edge-to-edge photographs stacked vertically, no margins or
          rounded corners. The headline block is pinned to the bottom of
          the viewport and stays put while the photographs scroll past
          behind it, then settles at the bottom of the second panel. */}
      <div className="relative">
        {/* utexas.edu curtain effect: each panel's media is position:fixed,
            so it holds still against the viewport while the panel box
            scrolls. clip-path on the panel (which, unlike overflow, does clip
            fixed descendants) limits each media layer to its own panel, so
            scrolling wipes the video in over the still picture, and then the
            next section wipes in over the still video. */}

        {/* Panel 1 — the campus facade (CMS-editable poster). */}
        <div
          className="relative h-[85vh] min-h-[520px] md:h-screen md:min-h-[640px]"
          style={{ clipPath: 'inset(0)' }}
        >
          <img
            src={posterSrc}
            alt="MLR Institute of Technology main campus"
            className="fixed inset-0 w-full h-full object-cover"
          />
        </div>

        {/* Panel 2 — the campus film (CMS-editable), revealed over the
            picture as the first panel scrolls away. Poster shown until it plays. */}
        <div className="relative h-screen min-h-[520px]" style={{ clipPath: 'inset(0)' }}>
          <video
            key={filmSrc}
            src={filmSrc}
            poster={posterSrc}
            autoPlay
            muted
            loop
            playsInline
            preload="metadata"
            aria-hidden
            className="fixed inset-0 w-full h-full object-cover"
          />
        </div>

        {/* Light legibility wash — UT keeps its photographs nearly clean,
            so this only darkens the lower-left where the copy sits. */}
        <div
          aria-hidden
          className="absolute inset-0 z-[1] pointer-events-none"
          style={{
            background:
              'linear-gradient(90deg, rgba(12,12,14,0.5) 0%, rgba(12,12,14,0.18) 45%, rgba(12,12,14,0) 70%),' +
              'linear-gradient(180deg, rgba(12,12,14,0.15) 0%, rgba(12,12,14,0) 20%, rgba(12,12,14,0) 70%, rgba(12,12,14,0.45) 100%)',
          }}
        />

        {/* Copy layer spans both panels; the block inside is sticky to the
            viewport bottom, so it keeps the same bottom-left placement as
            before while the imagery moves underneath it. */}
        <div className="absolute inset-0 z-[2] flex flex-col justify-end pointer-events-none">
          <motion.div
            initial="hidden"
            animate="show"
            variants={{ show: { transition: { staggerChildren: 0.14, delayChildren: 0.35 } } }}
            className="sticky bottom-0 px-6 md:px-12 lg:px-20 pb-10 md:pb-16 lg:pb-20 pointer-events-auto"
          >
            <motion.h1
              variants={lineUp}
              transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
              className="max-w-[980px] font-sans font-semibold text-white leading-[0.94] tracking-tighter-2 text-[clamp(2.6rem,9vw,3.6rem)] lg:text-[clamp(4.4rem,7.6vw,6.8rem)]"
            >
              <span className="block">{lead}</span>
              {accent && (
                <span
                  className="editorial-italic block pb-[0.06em] mt-[0.02em]"
                  style={{
                    backgroundImage:
                      'linear-gradient(180deg, #fff 0%, #fff 55%, var(--primary) 130%)',
                    WebkitBackgroundClip: 'text',
                    backgroundClip: 'text',
                    WebkitTextFillColor: 'transparent',
                    color: 'transparent',
                  }}
                >
                  {accent}
                </span>
              )}
            </motion.h1>

            <motion.div
              variants={lineUp}
              transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
              className="mt-6 md:mt-8"
            >
              <p
                className="text-white leading-[1.6] text-[1.05rem] md:text-[1.2rem] font-normal max-w-[560px]"
                style={{ textShadow: '1px 1px 2px rgba(0,0,0,0.35)' }}
              >
                {bodyText}
              </p>

              <div className="mt-7 md:mt-9 flex flex-wrap items-center gap-x-6 gap-y-3">
                <Link
                  href="#programs"
                  className="inline-flex items-center gap-2 rounded-full g2 bg-[#e85d04] text-white px-7 py-3.5 text-[0.8rem] font-bold uppercase tracking-[0.08em] shadow-[0_10px_28px_-10px_rgba(232,93,4,0.7)] hover:bg-[#c94f02] hover:-translate-y-[1px] transition-all duration-200"
                >
                  Explore Programmes
                  <ChevronRight className="w-3.5 h-3.5" />
                </Link>
                <Link
                  href="/about"
                  className="inline-flex items-center gap-2 text-[0.8rem] font-bold uppercase tracking-[0.08em] text-white border-b-2 border-white/60 hover:border-white pb-1 transition-colors"
                >
                  About the Institute
                </Link>
              </div>
            </motion.div>
          </motion.div>
        </div>

      </div>
    </section>
  );
}
