'use client';

import { motion } from 'framer-motion';

import { resolveAssetUrl } from '@/lib/cdn/url';
import { asGalleryItems, asText } from '@/lib/content/sections';
import { isScheduledNow } from '@/lib/content/schedule';
import { sectionDomId, useMergedSection } from '@/lib/preview/context';

type Card = {
  img: string;
  season: string;
  name: string;
  detail?: string;
};

/**
 * Fallback cards. Used whenever the CMS gallery is empty, absent or fails to
 * load, so the marquee is never blank.
 */
const CARDS: Card[] = [
  {
    img: 'https://i.ibb.co/MxvbKjRH/8.jpg',
    season: 'Placement · 2026',
    name: 'Microsoft — 51 LPA',
    detail: 'Sai Loukhya & Sailatha · CSE',
  },
  {
    img: 'https://i.ibb.co/670CTVrD/6.png',
    season: 'Faculty · Cert',
    name: 'Mrs. Vijay Keerthika',
    detail: 'Wipro TalentNext · 87 %',
  },
  {
    img: 'https://i.ibb.co/99JB52L2/4.jpg',
    season: 'Sports · 1st Place',
    name: 'MLRIT Football',
    detail: 'vs. St. Peter\'s · March 21–22',
  },
  {
    img: 'https://i.ibb.co/YFgQdGgx/1.jpg',
    season: 'Placement · 2025',
    name: '19 Students at Eidiko',
    detail: 'Eidiko Systems · ₹4.70 LPA',
  },
  {
    img: 'https://i.ibb.co/S4L7YCQY/2.jpg',
    season: 'Recognition',
    name: 'Careers360 AAAA',
    detail: 'Four-A Accredited',
  },
  {
    img: 'https://i.ibb.co/Xf6Vbj44/5.jpg',
    season: 'Placement · 2025',
    name: 'Mehta Hitech Industries',
    detail: '3 Students · Batch 2025',
  },
  {
    img: '/success-stories/iic-7-0-four-star-rating.jpg',
    season: 'Recognition · IIC',
    name: 'IIC 7.0 Four-Star Rating',
    detail: 'Institution’s Innovation Council · AY 2024–25',
  },
  {
    img: '/success-stories/greenmetric-world-university-rankings-2026.jpg',
    season: 'Ranking · 2026',
    name: 'GreenMetric World Rankings',
    detail: 'World 1341 · India 55',
  },
  {
    img: '/success-stories/mech-sae-india-baja-chairmans-award.jpg',
    season: 'Baja · Award',
    name: 'Mechanical Dept. — Chairman’s Award',
    detail: 'SAE India Chennai Baja Finals · July 2026',
  },
  {
    img: '/success-stories/ravi-teja-powerlifting-national-trials-2026.jpg',
    season: 'Sports · Gold',
    name: 'Ravi Teja — Powerlifting Champion',
    detail: '1st Place · WPC National Trials 2026',
  },
  {
    img: '/success-stories/ravi-teja-wpso-wpc-india-nationals.jpg',
    season: 'Sports · 2026',
    name: 'Ravi Teja at India Nationals',
    detail: 'WPSO & WPC Deadlift Nationals · III Year ECE',
  },
  {
    img: '/success-stories/football-vibhava-2026-first-prize.jpg',
    season: 'Sports · 1st Place',
    name: 'MLRIT Football Team',
    detail: 'Vibhava 2026 · VBIT · Sept 28–29',
  },
  {
    img: '/success-stories/cricket-vibhava-2026-first-prize.jpg',
    season: 'Sports · 1st Place',
    name: 'MLRIT Cricket Team',
    detail: 'Vibhava 2026 · VBIT · Oct 1',
  },
  {
    img: '/success-stories/m-devi-prasad-state-athletics-relay.jpg',
    season: 'Sports · 3rd Place',
    name: 'M. Devi Prasad',
    detail: '4x400m Relay · Telangana State Junior Athletics',
  },
  {
    img: '/success-stories/mlr-chairman-swimming-championship-medals.jpg',
    season: 'Sports · Medals',
    name: 'Shri Marri Laxman Reddy Garu',
    detail: '2 Gold · 1 Silver · 1 Bronze · TS Masters Swimming',
  },
  {
    img: '/success-stories/mp-lucky-pre-republic-day-parade-camp.jpg',
    season: 'NSS · Selection',
    name: 'Mr. M. P. Lucky',
    detail: 'West Zone Pre-Republic Day Parade Camp · IV Year AE',
  },
  {
    img: '/success-stories/virtusa-jatayu-season-5-runner-up.jpg',
    season: 'Competition · Runner-Up',
    name: 'Team TOXIC — Virtusa Jatayu S5',
    detail: 'Runner-up among 100+ finalist teams',
  },
  {
    img: '/success-stories/capgemini-tech4positive-hackathon.jpg',
    season: 'Hackathon · 2nd & 3rd',
    name: 'MLRIT at Capgemini Tech4Positive',
    detail: 'II & III Prize · Capgemini, Hyderabad',
  },
  {
    img: '/success-stories/ai-frontier-hackathon-iare-3rd-prize.jpg',
    season: 'Hackathon · 3rd Prize',
    name: 'III Year CSE (AI & ML)',
    detail: 'AI Frontier Hackathon · IARE',
  },
  {
    img: '/success-stories/ece-idea-hackathon-cbit-2nd-prize.jpg',
    season: 'Hackathon · 2nd Prize',
    name: 'ECE Students — Idea Hackathon',
    detail: '2nd Runner-up · CBIT College',
  },
  {
    img: '/success-stories/roboveda-hackathon-snist-3rd-prize.jpg',
    season: 'Hackathon · 3rd Prize',
    name: 'ECE at RoboVeda-2026',
    detail: '3rd Prize · SNIST',
  },
  {
    img: '/success-stories/finathon-hiring-hackathon-winners.jpg',
    season: 'Hackathon · Winners',
    name: 'FinaThon 36-Hour Hiring Hackathon',
    detail: 'Organised by CSE–AI&ML, MLRIT',
  },
  {
    img: '/success-stories/dr-ajmeera-kiran-state-best-teacher-award.jpg',
    season: 'Faculty · Award',
    name: 'Dr. Ajmeera Kiran',
    detail: 'State Level Best Teacher · Acharya Ratna Awards 2K26',
  },
  {
    img: '/success-stories/dr-dbk-kamesh-tmtia-2026-award-of-honour.jpg',
    season: 'Faculty · Award',
    name: 'Dr. D. B. K. Kamesh',
    detail: 'Award of Honour · Mother Teresa Iconic Awards 2026',
  },
  {
    img: '/success-stories/mrs-b-manjusha-tmtia-2026-award-of-honour.jpg',
    season: 'Faculty · Award',
    name: 'Mrs. B. Manjusha',
    detail: 'Award of Honour · Mother Teresa Iconic Awards 2026',
  },
  {
    img: '/success-stories/wipro-talentnext-dotnet-faculty-certification.jpg',
    season: 'Faculty · Cert',
    name: 'Mr. J Teja & Mr. P Sai Kumar',
    detail: 'TalentNext Wipro .NET Full Stack · CSE-AI&ML',
  },
];

const DEFAULT_EYEBROW = 'Wall of Achievements';
const DEFAULT_HEADING_LEAD = 'Building Real Careers,';
const DEFAULT_HEADING_ACCENT = 'Not Just Degrees.';
const DEFAULT_BODY =
  "Real placements, real achievements — MLRIT students on the biggest campus stages and the country's top recruiters.";

type SuccessStoriesProps = {
  eyebrow?: string;
  headingLead?: string;
  headingAccent?: string;
  body?: string;
  /** Gallery items from the CMS; falls back to the bundled CARDS. */
  cards?: unknown;
};

/**
 * The banners to show. The CMS list is the whole truth once it has any rows:
 * only rows that are active and inside their start/end dates are shown, so
 * deleting, switching off or timing a banner in the admin really removes it.
 * The bundled CARDS are only the fallback for a list that was never filled in,
 * so the marquee is never blank on a fresh install.
 */
function cardsFrom(value: unknown, now: number = Date.now()): Card[] {
  const items = asGalleryItems(value);
  if (items.length === 0) return CARDS;

  return items
    .filter((item) => isScheduledNow(item, now))
    .map((item) => ({
      img: resolveAssetUrl(item.key, { allowTransient: true }) ?? '',
      season: asText(item.season),
      name: asText(item.name),
      detail: asText(item.detail) || undefined,
    }))
    .filter((card) => card.img);
}

export default function SuccessStories(props: SuccessStoriesProps) {
  // Live-preview draft wins over the saved props; fallbacks below are unchanged.
  const { eyebrow, headingLead, headingAccent, body, cards } = useMergedSection(
    'home/success-stories',
    props
  );

  const eyebrowText = eyebrow?.trim() || DEFAULT_EYEBROW;
  const headingLeadText = headingLead?.trim() || DEFAULT_HEADING_LEAD;
  const headingAccentText = headingAccent?.trim() || DEFAULT_HEADING_ACCENT;
  const bodyText = body?.trim() || DEFAULT_BODY;
  const items = cardsFrom(cards);

  return (
    <div id={sectionDomId('home/success-stories')}>
    <section id="ssSection" className="relative bg-paper grain-texture text-foreground overflow-hidden py-16 md:py-20">
      {/* Soft warm glows */}
      <div
        aria-hidden
        className="absolute inset-0 pointer-events-none opacity-60"
        style={{
          background:
            'radial-gradient(1100px 500px at 20% 30%, rgba(232,93,4,0.06) 0%, transparent 60%),' +
            'radial-gradient(900px 500px at 85% 70%, rgba(1,116,31,0.05) 0%, transparent 60%)',
        }}
      />

      <div className="mx-auto max-w-[1440px] px-6 md:px-10 lg:px-16 w-full">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-80px' }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="text-center max-w-[900px] mx-auto mb-10 md:mb-12"
        >
          {/* Eyebrow */}
          <div className="flex items-center justify-center gap-3 mb-5">
            <span aria-hidden className="h-px w-8 bg-primary/70" />
            <span className="font-mono text-[0.7rem] font-bold tracking-[0.3em] uppercase text-primary">
              {eyebrowText}
            </span>
            <span aria-hidden className="h-px w-8 bg-primary/70" />
          </div>

          <h2 className="font-sans font-black text-foreground leading-[0.96] tracking-tighter-3 text-[clamp(2.2rem,4.8vw,4.2rem)]">
            <span className="block">{headingLeadText}</span>
            {/* Same treatment as "and Approvals." in Achievements: Playfair
                italic, dark ink fading to brand orange at the baseline. */}
            <span
              className="block mt-1 md:mt-2 pb-[0.08em] font-display italic font-medium"
              style={{
                backgroundImage: 'linear-gradient(180deg, var(--foreground) 0%, var(--primary) 115%)',
                WebkitBackgroundClip: 'text', backgroundClip: 'text',
                WebkitTextFillColor: 'transparent', color: 'transparent',
              }}
            >
              {headingAccentText.split('J').flatMap((part, i, arr) =>
                i < arr.length - 1
                  ? [part, <span key={i} style={{ fontFamily: 'var(--font-manrope), ui-sans-serif, system-ui, sans-serif', fontStyle: 'normal' }}>J</span>]
                  : [part]
              )}
            </span>
          </h2>
          <p className="mt-6 mx-auto max-w-[620px] text-muted leading-[1.7] text-[0.98rem] md:text-[1.02rem]">
            {bodyText}
          </p>
        </motion.div>
      </div>

      {/* ── Infinite marquee — cards scroll continuously; hover pauses. ── */}
      {items.length > 0 && (
      <div
        className="relative overflow-hidden"
        style={{
          WebkitMaskImage:
            'linear-gradient(90deg, transparent 0, #000 5%, #000 95%, transparent 100%)',
          maskImage:
            'linear-gradient(90deg, transparent 0, #000 5%, #000 95%, transparent 100%)',
        }}
      >
        {/* Mobile spaces cards with margin (not gap) so -50% lands exactly on
            the duplicated set; md+ keeps gap-6 as before. */}
        <div className="flex w-max gap-0 md:gap-6 py-2 marquee-cards">
          {/* Duplicated once so the track loops seamlessly at -50% */}
          {[...items, ...items].map((c, i) => (
            <div
              key={i}
              className="flex-shrink-0 mr-4 md:mr-0 w-[60vw] max-w-[260px] md:w-[36vw] md:max-w-[440px] lg:w-[26vw] lg:max-w-[420px] aspect-[3/4] relative rounded-2xl md:rounded-[24px] overflow-hidden bg-ink-2 group cursor-pointer"
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={c.img}
                alt={c.name}
                loading={i < 4 ? 'eager' : 'lazy'}
                className="absolute inset-0 w-full h-full object-cover transition-transform duration-700 group-hover:scale-105"
              />
              <div
                aria-hidden
                className="absolute inset-x-0 bottom-0 h-[55%] pointer-events-none"
                style={{
                  background:
                    'linear-gradient(180deg, rgba(12,12,14,0) 0%, rgba(12,12,14,0.9) 100%)',
                }}
              />
              <div className="absolute top-3 left-3 md:top-5 md:left-5 z-[2]">
                <span className="inline-flex items-center h-6 md:h-8 px-2.5 md:px-3 rounded-full bg-black/45 backdrop-blur-sm border border-white/15 text-white/85 font-mono text-[0.55rem] md:text-[0.65rem] font-bold tracking-[0.14em] md:tracking-[0.18em] uppercase">
                  {c.season}
                </span>
              </div>
              <div className="absolute inset-x-0 bottom-0 z-[2] p-4 md:p-6">
                <div className="font-sans font-black text-white text-[0.95rem] md:text-[1.2rem] leading-[1.15] tracking-tight">
                  {c.name}
                </div>
                {c.detail && (
                  <div className="mt-1 md:mt-1.5 text-white/70 text-[0.76rem] md:text-[0.88rem] leading-snug">
                    {c.detail}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
      )}

      {/* Local marquee keyframes — duration scales with the card count so the
          track keeps a brisk pace; pauses on hover so users can inspect a
          card. */}
      <style jsx>{`
        .marquee-cards {
          animation: ss-marquee 110s linear infinite;
        }
        .marquee-cards:hover {
          animation-play-state: paused;
        }
        /* Mobile only: smaller cards, so a shorter loop keeps a lively pace;
           a tap leaves :hover stuck on touch screens, so never pause there. */
        @media (max-width: 767px) {
          .marquee-cards { animation-duration: 55s; }
          .marquee-cards:hover { animation-play-state: running; }
        }
        @keyframes ss-marquee {
          from { transform: translateX(0); }
          to   { transform: translateX(-50%); }
        }
        @media (prefers-reduced-motion: reduce) {
          .marquee-cards { animation: none; }
        }
      `}</style>
    </section>
    </div>
  );
}
