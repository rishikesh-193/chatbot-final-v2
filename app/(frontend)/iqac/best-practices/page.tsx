import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import Reveal from '@/components/motion/Reveal';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { IQAC_BEST_PRACTICES } from '@/lib/iqac-content';

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

export const metadata: Metadata = { title: 'Best Practices — IQAC — MLRIT' };

export default function BestPracticesPage() {
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="Best Practices"
        italic=""
        dek="Institutional practices at MLRIT that strengthen teaching, learning and student development."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'Best Practices' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/best-practices" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/best-practices" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">Best Practices</H2>
        <div className="mt-4 md:mt-6 grid gap-4 md:gap-5 max-w-[960px]">
          {IQAC_BEST_PRACTICES.map((p, i) => (
            <Reveal key={p.id} preset="up">
              <article className="rounded-2xl border border-border bg-white p-4 md:p-7 hover:border-secondary transition-colors">
                <div className="font-mono text-[0.7rem] font-bold tracking-[0.2em] uppercase text-secondary mb-2">Best Practice {i + 1}</div>
                <h3 className="font-sans font-extrabold text-foreground text-[1.1rem] leading-snug">{p.title}</h3>
                {p.subtitle && <p className="mt-1 font-sans font-semibold text-primary text-[0.95rem] leading-snug">{p.subtitle}</p>}
                <div className="mt-3 space-y-3">
                  {p.body.map((para) => (
                    <p key={para} className="text-muted leading-relaxed text-[0.95rem]">{para}</p>
                  ))}
                </div>
              </article>
            </Reveal>
          ))}
        </div>
      </Section>
        </div>
      </div>
    </>
  );
}
