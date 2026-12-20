import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2, Lede } from '@/components/PageSection';
import Reveal from '@/components/motion/Reveal';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { IQAC_COMPOSITION, IQAC_COMPOSITION_INTRO } from '@/lib/iqac-content';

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
  title: 'IQAC Composition — IQAC — MLRIT',
  description: 'Members of the Internal Quality Assurance Cell at MLR Institute of Technology.',
};

const TH = 'px-3 md:px-5 py-2.5 md:py-3 font-mono text-[0.68rem] font-bold tracking-[0.18em] uppercase text-muted';
const TD = 'px-3 md:px-5 py-2.5 md:py-3 text-foreground text-[0.93rem] align-top';

export default function CompositionPage() {
  let sno = 0;
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="IQAC Composition"
        italic=""
        dek="Institutional leadership, management, faculty, industry, alumni, students and the wider community working together on quality."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'IQAC Composition' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/composition" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/composition" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">IQAC Composition</H2>
        <Lede>{IQAC_COMPOSITION_INTRO}</Lede>
        <Reveal preset="up" delay={0.08}>
          <div className="mt-5 md:mt-8 overflow-x-auto rounded-2xl border border-border">
            <table className="w-full text-left min-w-[640px]">
              <caption className="sr-only">IQAC member composition</caption>
              <thead>
                <tr className="bg-warm-light border-b border-border">
                  <th scope="col" className={`${TH} w-14`}>S.No</th>
                  <th scope="col" className={TH}>Name</th>
                  <th scope="col" className={TH}>Designation</th>
                  <th scope="col" className={TH}>Role in IQAC</th>
                </tr>
              </thead>
              {IQAC_COMPOSITION.map((group) => (
                <tbody key={group.heading} className="divide-y divide-border border-t border-border">
                  <tr className="bg-green-50/60">
                    <th colSpan={4} scope="colgroup" className="px-3 md:px-5 py-2 text-center font-sans font-bold text-secondary text-[0.85rem]">
                      {group.heading}
                    </th>
                  </tr>
                  {group.rows.map((r) => {
                    sno += 1;
                    return (
                      <tr key={r.name} className="bg-white hover:bg-warm-light/40 transition-colors">
                        <td className={`${TD} font-mono text-muted text-[0.82rem]`}>{sno}</td>
                        <td className={`${TD} font-semibold`}>{r.name}</td>
                        <td className={TD}>{r.designation}</td>
                        <td className={TD}>{r.role}</td>
                      </tr>
                    );
                  })}
                </tbody>
              ))}
            </table>
          </div>
        </Reveal>
      </Section>
        </div>
      </div>
    </>
  );
}
