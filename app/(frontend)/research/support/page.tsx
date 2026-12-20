import type { Metadata } from 'next';
import ResearchQuickNav from '@/components/ResearchQuickNav';
import Reveal from '@/components/motion/Reveal';
import SectionSideNav from '@/components/SectionSideNav';
import { getSection } from '@/lib/content/client';
import { asText } from '@/lib/content/sections';

export const metadata: Metadata = {
  title: 'Research Support — MLRIT',
  description: 'Contact the Dean Research & R&D Cell at MLRIT for queries related to sponsored projects, publications, patents and research scholars.',
};

const CONTACTS = [
  {
    name: 'Dr. T. Arun Kumar',
    role: 'Dean — Research & Development',
    phone: '9491465303',
    email: 'deanresearch@mlrit.ac.in',
    purpose: 'Sponsored projects, research scholars, JNTUH research centre, R&D strategy, publications and patents.',
  },
  {
    name: 'IPFC Cell',
    role: 'Intellectual Property Facilitation Centre',
    phone: 'To be updated',
    email: 'ipfc@mlrinstitutions.ac.in',
    purpose: 'Patent filing, IP disclosures, copyright and technology transfer.',
  },
  {
    name: 'R&D Cell',
    role: 'General Research Enquiries',
    phone: 'To be updated',
    email: 'deanresearch@mlrit.ac.in',
    purpose: 'Consultancy, publications, scholar registrations and project tracking.',
  },
];

const RESEARCH_NAV = [
  { label: 'Overview', href: '/research', sections: [] },
  { label: 'About R&D Cell', href: '/research/about-rdc', sections: [] },
  { label: 'Research Areas', href: '/research/areas', sections: [] },
  { label: 'Committees', href: '/research/committees', sections: [] },
  { label: 'Facilities', href: '/research/facilities', sections: [] },
  { label: 'Downloads', href: '/research/downloads', sections: [] },
  { label: 'Support', href: '/research/support', sections: [] },
];

export default async function ResearchSupportPage() {
  const row = await getSection('research', 'support').catch(() => null);
  const c = (row?.content ?? {}) as Record<string, unknown>;
  const copy = (key: string, fallback: string) => asText(c[key], fallback);
  return (
    <>
      <ResearchQuickNav active="/research/support" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-12 pl-6">
          <SectionSideNav items={RESEARCH_NAV} active="/research/support" label="Research Navigation" />
        </div>
        <div className="flex-1 min-w-0">

      <section id="support" className="bg-warm-light min-h-screen py-6 md:py-14">
        <div className="max-w-[720px] mx-auto px-4 md:px-12 lg:px-20 space-y-4 md:space-y-6">

          {CONTACTS.map((c) => (
            <Reveal key={c.role} preset="up">
              <div className="bg-white rounded-2xl border border-border p-4 md:p-7 shadow-card-soft">
                <p className="font-mono text-[0.65rem] font-bold tracking-[0.18em] uppercase text-muted mb-1">{c.role}</p>
                <h3 className="font-sans font-extrabold text-foreground text-[1.1rem]">{c.name}</h3>
                <p className="mt-1 text-muted text-[0.88rem]">{c.purpose}</p>
                <div className="mt-4 md:mt-5 flex flex-col gap-2.5">
                  {c.phone === 'To be updated' ? (
                    <span className="inline-flex items-center gap-2 text-muted text-[0.88rem] italic">{copy('phoneToBeUpdated', 'Phone — To be updated')}</span>
                  ) : (
                    <a
                      href={`tel:+91${c.phone.replace(/\s/g, '')}`}
                      className="inline-flex items-center gap-2 text-secondary font-semibold text-[0.93rem] hover:underline"
                    >
                      <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden>
                        <path d="M12 9.17a.7.7 0 01-.23.46l-.94.94a.7.7 0 01-.55.19C4.61 10.76 3.28 4.67 3.28 4.67a.7.7 0 01.23-.7l.94-.94a.7.7 0 01.47-.19l1.75 3.5a.7.7 0 01-.19.89l-.56.56a4.2 4.2 0 00.35.35l.56-.56a.7.7 0 01.89-.19L12 9.17z" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round"/>
                      </svg>
                      {c.phone}
                    </a>
                  )}
                  <a
                    href={`mailto:${c.email}`}
                    className="inline-flex items-center gap-2 text-secondary font-semibold text-[0.93rem] hover:underline"
                  >
                    <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden>
                      <rect x="1" y="3" width="12" height="8" rx="1" stroke="currentColor" strokeWidth="1.3"/>
                      <path d="M1 5l6 3.5L13 5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round"/>
                    </svg>
                    {c.email}
                  </a>
                </div>
              </div>
            </Reveal>
          ))}

          <Reveal preset="up">
            <div className="bg-white rounded-2xl border border-border p-4 md:p-7 shadow-card-soft">
              <p className="font-mono text-[0.65rem] font-bold tracking-[0.18em] uppercase text-muted mb-1">{copy('officeLocation', 'Office Location')}</p>
              <h3 className="font-sans font-extrabold text-foreground text-[1.05rem] mb-3">{copy('rDCellResearch', 'R&D Cell — Research Block')}</h3>
              <p className="text-foreground text-[0.93rem] leading-relaxed">{copy('mlrInstituteOfTechnology', 'MLR Institute of Technology')}<br />{copy('surveyNo444Dundigal', 'Survey No. 444, Dundigal, Gandi Maisamma')}<br />{copy('medchalMalkajgiriTelangana500', 'Medchal Malkajgiri, Telangana – 500 043')}</p>
              <div className="mt-4 md:mt-5">
                <a
                  href="mailto:research@mlrinstitutions.ac.in"
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-secondary text-white font-semibold text-sm hover:bg-secondary/90 transition-colors"
                >{copy('emailRDCell', 'Email R&D Cell')}</a>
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
