import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import { Section, H2 } from '@/components/PageSection';
import IQACQuickNav from '@/components/IQACQuickNav';
import SectionSideNav from '@/components/SectionSideNav';
import { LinkList } from '@/components/IQACBits';
import { IQAC_FEEDBACK_LINKS } from '@/lib/iqac-content';

const IQAC_NAV = [
  { label: 'Overview', href: '/iqac', sections: [{ id: 'about', label: 'About IQAC' }, { id: 'vision-mission', label: 'Vision & Mission' }, { id: 'quality-policy', label: 'Quality Policy' }, { id: 'functions', label: 'Functions' }] },
  { label: 'IQAC Composition', href: '/iqac/composition', sections: [] },
  { label: 'Best Practices', href: '/iqac/best-practices', sections: [] },
  { label: 'Distinctiveness', href: '/iqac/distinctiveness', sections: [] },
  { label: 'Reports', href: '/iqac/reports', sections: [] },
  { label: 'Feedback & SSS', href: '/iqac/feedback', sections: [] },
  { label: 'Contact Us', href: '/iqac/contact', sections: [] },
];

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

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={IQAC_NAV} active="/iqac/feedback" label="Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Section compact>
        <H2 italic="">Feedback &amp; SSS</H2>
        <LinkList items={IQAC_FEEDBACK_LINKS} />
      </Section>
        </div>
      </div>
    </>
  );
}
