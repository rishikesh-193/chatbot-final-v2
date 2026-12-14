import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import IQACQuickNav from '@/components/IQACQuickNav';
import { LinkList } from '@/components/IQACBits';
import { IQAC_REPORTS } from '@/lib/iqac-content';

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

      <Section compact>
        <H2 italic="">Reports</H2>
        <LinkList items={IQAC_REPORTS} />
      </Section>
    </>
  );
}
