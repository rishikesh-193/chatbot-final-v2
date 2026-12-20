import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import Reveal from '@/components/motion/Reveal';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { IQAC_CONTACT as C } from '@/lib/iqac-content';

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

export const metadata: Metadata = { title: 'Contact Us — IQAC — MLRIT' };

export default function ContactIQACPage() {
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="Contact Us"
        italic=""
        dek="Reach the Dean, IQAC for queries on quality assurance, accreditation and reports."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'Contact Us' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/contact" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/contact" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">Contact Us</H2>
        <Reveal preset="up">
          <div className="mt-4 md:mt-6 rounded-2xl border border-border bg-white p-5 md:p-8 max-w-[560px]">
            <h3 className="font-sans font-black text-foreground text-[1.3rem] tracking-tight">{C.name}</h3>
            <p className="mt-1 font-sans font-semibold text-secondary text-[0.98rem]">{C.designation}</p>
            <div className="mt-5 h-px bg-border" />
            <dl className="mt-5 space-y-4">
              <div>
                <dt className="font-mono text-[0.65rem] font-bold tracking-[0.18em] uppercase text-muted">Phone Number</dt>
                <dd className="mt-0.5"><a href={`tel:${C.phone.replace(/\s/g, '')}`} className="text-foreground text-[0.97rem] hover:text-primary transition-colors">{C.phone}</a></dd>
              </div>
              <div>
                <dt className="font-mono text-[0.65rem] font-bold tracking-[0.18em] uppercase text-muted">E Mail</dt>
                <dd className="mt-0.5"><a href={`mailto:${C.email}`} className="text-foreground text-[0.97rem] hover:text-primary transition-colors break-all">{C.email}</a></dd>
              </div>
            </dl>
          </div>
        </Reveal>
      </Section>
        </div>
      </div>
    </>
  );
}
