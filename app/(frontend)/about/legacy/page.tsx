import PageHeader from '@/components/PageHeader';
import AboutQuickNav from '@/components/AboutQuickNav';
import LeadershipCards from '@/components/LeadershipCards';
import SectionSideNav from '@/components/SectionSideNav';

const ABOUT_NAV = [
  { label: 'Overview', href: '/about', sections: [{ id: 'story', label: 'Our Story' }, { id: 'pillars', label: 'Six Pillars' }] },
  { label: 'Vision & Mission', href: '/about/vision-mission/vision-mission', sections: [{ id: 'vision', label: 'Vision' }, { id: 'mission', label: 'Mission' }, { id: 'values', label: 'Core Values' }] },
  { label: 'Legacy', href: '/about/legacy', sections: [] },
  { label: 'Timeline', href: '/about/timeline', sections: [] },
  { label: 'Rankings & Awards', href: '/about/rankings-awards', sections: [{ id: 'stats', label: 'Accreditations' }, { id: 'awards', label: 'Awards' }] },
  { label: 'Internal Governance', href: '/about/internal-governance', sections: [] },
];

export default function LegacyPage() {
  return (
    <>
      <PageHeader
        eyebrow="Legacy"
        title="Founding"
        italic="voices."
        dek="Messages from the Founder and Chairman of MLRIT — the vision and values that have guided the institution since 2005."
        crumbs={[{ label: 'Home', href: '/' }, { label: 'About', href: '/about' }, { label: 'Legacy' }]}
        variant="green"
      />
      <AboutQuickNav active="/about/legacy" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={ABOUT_NAV} active="/about/legacy" label="About Navigation" />
        </div>
        <div className="flex-1 min-w-0">
          {/* Founder & Chairman messages */}
          <LeadershipCards />
        </div>
      </div>
    </>
  );
}
