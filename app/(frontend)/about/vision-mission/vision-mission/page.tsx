import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import AboutQuickNav from '@/components/AboutQuickNav';
import Reveal from '@/components/motion/Reveal';
import SectionSideNav from '@/components/SectionSideNav';
import { getSection } from '@/lib/content/client';
import { asText } from '@/lib/content/sections';

export const metadata: Metadata = {
  title: 'Vision & Mission — MLRIT',
  description: 'The vision and mission of MLR Institute of Technology — academic excellence, research, innovation and producing graduates with human values and leadership qualities.',
};

const gradientText: React.CSSProperties = {
  backgroundImage: 'linear-gradient(180deg, var(--foreground) 0%, var(--primary) 115%)',
  WebkitBackgroundClip: 'text', backgroundClip: 'text',
  WebkitTextFillColor: 'transparent', color: 'transparent',
};

const ABOUT_NAV = [
  { label: 'Overview', href: '/about', sections: [{ id: 'story', label: 'Our Story' }, { id: 'pillars', label: 'Six Pillars' }] },
  { label: 'Vision & Mission', href: '/about/vision-mission/vision-mission', sections: [{ id: 'vision', label: 'Vision' }, { id: 'mission', label: 'Mission' }, { id: 'values', label: 'Core Values' }] },
  { label: 'Legacy', href: '/about/legacy', sections: [] },
  { label: 'Timeline', href: '/about/timeline', sections: [] },
  { label: 'Rankings & Awards', href: '/about/rankings-awards', sections: [{ id: 'stats', label: 'Accreditations' }, { id: 'awards', label: 'Awards' }] },
  { label: 'Internal Governance', href: '/about/internal-governance', sections: [] },
];

export default async function VisionMissionPage() {
  const row = await getSection('about', 'vision-mission').catch(() => null);
  const c = (row?.content ?? {}) as Record<string, unknown>;
  const copy = (key: string, fallback: string) => asText(c[key], fallback);
  return (
    <>
      <PageHeader
        eyebrow="Vision & Mission"
        title="What we"
        italic="stand for."
        dek="The guiding principles that shape every academic, research and institutional decision at MLRIT."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'About', href: '/about' }, { label: 'Vision & Mission' }]}
        variant="green"
      />
      <AboutQuickNav active="/about/vision-mission/vision-mission" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-12 pl-6">
          <SectionSideNav items={ABOUT_NAV} active="/about/vision-mission/vision-mission" label="About Navigation" />
        </div>
        <div className="flex-1 min-w-0">

          <section id="vision" className="bg-white py-8 md:py-14">
            <div className="w-full px-6 md:px-10 lg:px-12 space-y-10">

              {/* Vision */}
              <Reveal preset="right">
                <div className="rounded-2xl border-2 border-secondary bg-white p-6 md:p-12">
                  <span className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-secondary">{copy('vision', 'Vision')}</span>
                  <p className="mt-5 font-sans font-black text-foreground text-[clamp(1.4rem,2.8vw,2.2rem)] leading-[1.25] tracking-tight max-w-[760px]">{copy('promoteAcademicExcellenceResearch', 'Promote academic excellence, research, innovation, and entrepreneurial skills to produce graduates with human values and leadership qualities to serve the nation.')}</p>
                </div>
              </Reveal>

            </div>
          </section>

          <section id="mission" className="bg-white pb-12 md:pb-28">
            <div className="w-full px-6 md:px-10 lg:px-12 space-y-10">

              {/* Mission */}
              <Reveal preset="up" delay={0.1}>
                <div className="rounded-2xl border border-border bg-warm-light p-6 md:p-12">
                  <span className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-primary">{copy('mission', 'Mission')}</span>
                  <ul className="mt-6 space-y-3 md:space-y-5">
                    {[
                      'Provide student-centric education and training on cutting-edge technologies to make the students globally competitive and socially responsible citizens.',
                      'Create an environment to strengthen the research, innovation and entrepreneurship to solve societal problems.',
                      'Deliver an outcome-based curriculum aligned with industry and research demands.',
                      'Build a placement engine that prepares every student for global careers.',
                    ].map((m, i) => (
                      <li key={i} className="flex items-start gap-3 md:gap-5">
                        <span className="shrink-0 w-8 h-8 rounded-full bg-secondary/10 border border-secondary/20 flex items-center justify-center font-mono text-[0.72rem] font-bold text-secondary mt-0.5">
                          {String(i + 1).padStart(2, '0')}
                        </span>
                        <p className="text-foreground leading-relaxed text-[0.92rem] md:text-[1.05rem]">{m}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              </Reveal>

            </div>
          </section>

          <section id="values" className="bg-white pb-12 md:pb-28">
            <div className="w-full px-6 md:px-10 lg:px-12 space-y-10">

              {/* Core values strip */}
              <Reveal preset="up" delay={0.2}>
                <div className="rounded-2xl border border-border bg-white p-5 md:p-8">
                  <span className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-muted">{copy('coreValues', 'Core Values')}</span>
                  <div className="mt-5 flex flex-wrap gap-3">
                    {['Integrity', 'Inclusivity', 'Empathy', 'Excellence', 'Innovation', 'Learning for Life'].map((v) => (
                      <span key={v} className="px-4 md:px-5 py-2 md:py-2.5 rounded-full bg-warm-light border border-border font-sans font-semibold text-[0.85rem] md:text-[0.95rem] text-foreground">
                        {v}
                      </span>
                    ))}
                  </div>
                </div>
              </Reveal>

            </div>
          </section>

        </div>
      </div>
    </>
  );
}
