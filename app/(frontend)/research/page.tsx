import type { Metadata } from 'next';
import ResearchHero from '@/components/ResearchHero';
import ResearchQuickNav from '@/components/ResearchQuickNav';
import ResearchOverviewSections from '@/components/ResearchOverviewSections';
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

export const metadata: Metadata = {
  title: 'Research & Development — MLRIT',
  description:
    'Research and innovation at MLR Institute of Technology — R&D Cell, research areas, committees, sponsored projects, centres, facilities, publications and contact.',
};

export default function ResearchPage() {
  return (
    <>
      <ResearchHero
        title="Research and Development"
        italic="at MLR Institute of Technology."
        dek="MLR Institute of Technology drives research through an independent R&D Cell — promoting, monitoring and elevating the research culture across faculty, scholars and student innovators."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'Research' }, { label: 'Overview' }]}
      />
      <ResearchQuickNav active="/research" />
      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={RESEARCH_NAV} active="/research" label="Research Navigation" />
        </div>
        <div className="flex-1 min-w-0">
          <ResearchOverviewSections />
        </div>
      </div>
    </>
  );
}
