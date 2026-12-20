import Link from 'next/link';

const TABS = [
  { label: 'Overview',           href: '/research' },
  { label: 'About R&D Cell',     href: '/research/about-rdc' },
  { label: 'Research Areas',     href: '/research/areas' },
  { label: 'Committees',         href: '/research/committees' },
  { label: 'Sponsored Projects', href: '/research/sponsored-projects' },
  { label: 'Research Centres',   href: '/research/centers' },
  { label: 'Facilities',         href: '/research/facilities' },
  { label: 'Policies',           href: '/research/policies' },
  { label: 'Publications',       href: '/research/publications' },
  { label: 'Downloads',          href: '/research/downloads' },
  { label: 'Contact Us',         href: '/research/support' },
];

export default function ResearchQuickNav({ active }: { active: string }) {
  return (
    <nav
      className="relative bg-white border-b border-border sticky top-[var(--subnav-top)] z-30 lg:hidden"
      aria-label="Research sub-navigation"
    >
      {/* Mobile — wrapping pill buttons */}
      <div className="lg:hidden w-full px-4 py-1.5 flex flex-wrap gap-1">
        {TABS.map((t) => (
          <Link
            key={t.href}
            href={t.href}
            className={`px-2.5 py-1 rounded-full text-[0.7rem] leading-tight font-medium border transition-colors whitespace-nowrap ${
              t.href === active
                ? 'bg-primary text-white border-primary font-semibold'
                : 'bg-white text-muted border-border hover:border-primary/50 hover:text-foreground'
            }`}
          >
            {t.label}
          </Link>
        ))}
      </div>

      {/* Desktop tab bar removed — replaced by SectionSideNav in each page layout */}
    </nav>
  );
}
