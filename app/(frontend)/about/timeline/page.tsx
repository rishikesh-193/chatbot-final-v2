import type { Metadata } from 'next';
import PageHeader from '@/components/PageHeader';
import AboutQuickNav from '@/components/AboutQuickNav';
import MilestonesTimeline from '@/components/MilestonesTimeline';
import SectionSideNav from '@/components/SectionSideNav';

const ABOUT_NAV = [
  { label: 'Overview', href: '/about', sections: [{ id: 'story', label: 'Our Story' }, { id: 'pillars', label: 'Six Pillars' }] },
  { label: 'Vision & Mission', href: '/about/vision-mission/vision-mission', sections: [{ id: 'vision', label: 'Vision' }, { id: 'mission', label: 'Mission' }, { id: 'values', label: 'Core Values' }] },
  { label: 'Legacy', href: '/about/legacy', sections: [] },
  { label: 'Timeline', href: '/about/timeline', sections: [] },
  { label: 'Rankings & Awards', href: '/about/rankings-awards', sections: [{ id: 'stats', label: 'Accreditations' }, { id: 'awards', label: 'Awards' }] },
  { label: 'Internal Governance', href: '/about/internal-governance', sections: [] },
];

export const metadata: Metadata = {
  title: 'Timeline — MLRIT',
  description: 'Two decades of MLRIT in milestones — from the foundation stone in 2005 to a nationally accredited institution.',
};

export default function TimelinePage() {
  return (
    <>
      <PageHeader
        eyebrow="Timeline"
        title="Two decades in"
        italic="eight moments."
        dek="From the foundation stone in 2005 to a nationally accredited institution — the institutional milestones that shaped MLRIT."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'About', href: '/about' }, { label: 'Timeline' }]}
        variant="green"
      />
      <AboutQuickNav active="/about/timeline" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={ABOUT_NAV} active="/about/timeline" label="About Navigation" />
        </div>
        <div className="flex-1 min-w-0">
          <MilestonesTimeline />
        </div>
      </div>
    </>
  );
}
