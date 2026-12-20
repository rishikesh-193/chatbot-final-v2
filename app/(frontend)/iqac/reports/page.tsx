import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { LinkList } from '@/components/IQACBits';
import { IQAC_REPORTS } from '@/lib/iqac-content';

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

export const metadata: Metadata = { title: 'Reports — IQAC — MLRIT' };

export default function ReportsPage() {
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="Reports"
        italic=""
        dek="Annual, audit and accreditation reports published by the IQAC."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'Reports' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/reports" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/reports" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">Reports</H2>
        <LinkList items={IQAC_REPORTS} />
      </Section>
        </div>
      </div>
    </>
  );
}
