import type { Metadata } from 'next';
import ResearchQuickNav from '@/components/ResearchQuickNav';
import { Downloads } from '@/components/ResearchOverviewSections';
import { getSection } from '@/lib/content/client';
import { asText } from '@/lib/content/sections';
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

export const metadata: Metadata = { title: 'Downloads — MLRIT Research' };

// Edited under Research, Downloads in the admin; a publish shows within a minute.
export const revalidate = 60;

export default async function ResearchDownloadsPage() {
  const row = await getSection('research', 'downloads').catch(() => null);
  const c = (row?.content ?? {}) as Record<string, unknown>;
  const text = (key: string) => asText(c[key]) || undefined;

  return (
    <>
      <ResearchQuickNav active="/research/downloads" />
      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-8 pl-6">
          <SectionSideNav items={RESEARCH_NAV} active="/research/downloads" label="Research Navigation" />
        </div>
        <div className="flex-1 min-w-0">
      <Downloads
        eyebrow={text('eyebrow')}
        titleLead={text('titleLead')}
        titleAccent={text('titleAccent')}
        intro={text('intro')}
        email={text('email')}
        note={text('note')}
        documents={c.documents}
      />
        </div>
      </div>
    </>
  );
}
