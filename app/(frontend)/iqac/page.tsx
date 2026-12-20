import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import Reveal from '@/components/motion/Reveal';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import {
  IQAC_OVERVIEW,
  IQAC_MOTTO,
  IQAC_VISION,
  IQAC_MISSION,
  IQAC_QUALITY_POLICY,
  IQAC_FUNCTIONS,
} from '@/lib/iqac-content';

export const metadata: Metadata = {
  title: 'IQAC — MLRIT',
  description: 'Internal Quality Assurance Cell of MLR Institute of Technology — fostering a culture of quality, innovation, and continuous improvement.',
};

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

export default function IQACPage() {
  return (
    <>
      <PageHeader
        eyebrow="Quality Assurance"
        title="Internal Quality Assurance Cell (IQAC)"
        italic=""
        dek="The IQAC of MLR Institute of Technology is the central body that sustains and enhances the quality of the Institute's academic and administrative functions."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-12 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">

          <Section compact id="about">
            <H2 italic="">Overview</H2>
            <Reveal preset="right">
              <p className="mt-6 text-foreground leading-relaxed text-[1.05rem] max-w-[860px]">{IQAC_OVERVIEW}</p>
            </Reveal>
            <Reveal preset="up" delay={0.12}>
              <blockquote className="mt-5 md:mt-8 rounded-2xl border-l-4 border-secondary bg-green-50/40 px-4 md:px-7 py-4 md:py-5 max-w-[860px]">
                <p className="font-sans font-semibold text-foreground text-[1rem] leading-relaxed italic">{IQAC_MOTTO}</p>
                <footer className="mt-2 font-mono text-[0.68rem] font-bold tracking-[0.18em] uppercase text-secondary">IQAC Motto</footer>
              </blockquote>
            </Reveal>
          </Section>

          <Section compact id="vision-mission">
            <H2 italic="">Vision &amp; Mission</H2>
            <div className="mt-4 md:mt-6 grid md:grid-cols-2 gap-3 md:gap-6">
              <Reveal preset="right">
                <div className="rounded-2xl border-2 border-secondary bg-green-50/40 p-4 md:p-7 h-full">
                  <div className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-secondary mb-3">Vision</div>
                  <p className="font-sans font-extrabold text-foreground text-[1rem] leading-snug">{IQAC_VISION}</p>
                </div>
              </Reveal>
              <Reveal preset="up" delay={0.1}>
                <div className="rounded-2xl border border-border bg-white p-4 md:p-7 h-full">
                  <div className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-secondary mb-4">Mission</div>
                  <ul className="space-y-2.5">
                    {IQAC_MISSION.map((point) => (
                      <li key={point} className="flex items-start gap-2.5">
                        <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-secondary shrink-0" />
                        <span className="text-foreground leading-relaxed text-[0.93rem]">{point}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </Reveal>
            </div>
          </Section>

          <Section compact id="quality-policy">
            <H2 italic="">Quality Policy</H2>
            <Reveal preset="right">
              <p className="mt-6 text-foreground leading-relaxed text-[1.05rem] max-w-[860px]">{IQAC_QUALITY_POLICY}</p>
            </Reveal>
          </Section>

          <Section compact id="functions">
            <H2 italic="">Functions</H2>
            <ol className="mt-4 md:mt-6 grid md:grid-cols-2 gap-3 max-w-[1000px]">
              {IQAC_FUNCTIONS.map((fn, i) => (
                <li key={fn}>
                  <Reveal preset="up" delay={(i % 4) * 0.04}>
                    <div className="flex items-start gap-3 rounded-xl border border-border bg-white px-4 py-3.5 h-full hover:border-secondary transition-colors">
                      <span className="font-mono text-[0.72rem] font-bold text-secondary mt-0.5 shrink-0">{String(i + 1).padStart(2, '0')}</span>
                      <span className="text-foreground leading-relaxed text-[0.93rem]">{fn}</span>
                    </div>
                  </Reveal>
                </li>
              ))}
            </ol>
          </Section>

        </div>
      </div>
    </>
  );
}
