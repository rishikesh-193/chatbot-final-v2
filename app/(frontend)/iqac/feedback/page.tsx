import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import IQACQuickNav from '@/components/IQACQuickNav';
import { LinkList } from '@/components/IQACBits';
import { IQAC_FEEDBACK_LINKS } from '@/lib/iqac-content';

export const metadata: Metadata = { title: 'Feedback & SSS — IQAC — MLRIT' };

export default function FeedbackPage() {
  return (
    <>
      <PageHeader
        eyebrow="IQAC"
        title="Feedback & SSS"
        italic=""
        dek="Stakeholder feedback forms and the Student Satisfaction Survey."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'IQAC', href: '/iqac' }, { label: 'Feedback & SSS' }]}
        variant="green"
      />
      <IQACQuickNav active="/iqac/feedback" />

      <Section compact>
        <H2 italic="">Feedback &amp; SSS</H2>
        <LinkList items={IQAC_FEEDBACK_LINKS} />
      </Section>
    </>
  );
}
