import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import Reveal from '@/components/motion/Reveal';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { Bold } from '@/components/IQACBits';
import { IQAC_DISTINCTIVENESS as D } from '@/lib/iqac-content';

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

export const metadata: Metadata = {
  title: 'Distinctiveness — IQAC — MLRIT',
  description: 'Service-driven learning through the National Service Scheme at MLR Institute of Technology.',
};

export default function DistinctivenessPage() {
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="Distinctiveness"
        italic=""
        dek="What sets MLR Institute of Technology apart in how it educates and serves."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'Distinctiveness' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/distinctiveness" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/distinctiveness" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">{D.title}</H2>
        <div className="mt-4 space-y-4 max-w-[860px]">
          {D.intro.map((para, i) => (
            <Reveal key={i} preset="right" delay={i * 0.05}>
              <p className="text-foreground leading-relaxed text-[1.02rem]"><Bold>{para}</Bold></p>
            </Reveal>
          ))}
        </div>

        <div className="mt-8 md:mt-12 grid gap-4 md:gap-5 max-w-[960px]">
          {D.groups.map((g) => (
            <Reveal key={g.heading} preset="up">
              <div className="rounded-2xl border border-border bg-white p-4 md:p-7">
                <h3 className="font-sans font-extrabold text-secondary text-[1.05rem] mb-3">{g.heading}</h3>
                {g.paragraph && <p className="text-muted leading-relaxed text-[0.95rem]">{g.paragraph}</p>}
                {g.bullets.length > 0 && (
                  <ul className="space-y-2.5">
                    {g.bullets.map((b) => (
                      <li key={b} className="flex items-start gap-2.5">
                        <span className="mt-2 h-1.5 w-1.5 rounded-full bg-secondary shrink-0" />
                        <span className="text-muted leading-relaxed text-[0.95rem]"><Bold>{b}</Bold></span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </Reveal>
          ))}
        </div>
      </Section>
        </div>
      </div>
    </>
  );
}
