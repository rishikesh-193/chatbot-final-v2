import type { Metadata } from 'next';
import ResearchQuickNav from '@/components/ResearchQuickNav';
import { AboutRDCell } from '@/components/ResearchOverviewSections';
import SectionSideNav from '@/components/SectionSideNav';

const RESEARCH_NAV = [
  { label: 'Overview', href: '/research', sections: [] },
  { label: 'About R&D Cell', href: '/research/about-rdc', sections: [] },
  { label: 'Research Areas', href: '/research/areas', sections: [] },
  { label: 'Committees', href: '/research/committees', sections: [] },
  { label: 'Facilities', href: '/research/facilities', sections: [] },
  { label: 'Downloads', href: '/research/downloads', sections: [] },
  { label: 'Support', href: '/research/support', sections: [] },
];

export const metadata: Metadata = { title: 'About R&D Cell — MLRIT Research' };

export default function AboutRDCPage() {
  return (
    <>
      <ResearchQuickNav active="/research/about-rdc" />
      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={RESEARCH_NAV} active="/research/about-rdc" label="Research Navigation" />
        </div>
        <div className="flex-1 min-w-0">
          <AboutRDCell />
        </div>
      </div>
    </>
  );
}
