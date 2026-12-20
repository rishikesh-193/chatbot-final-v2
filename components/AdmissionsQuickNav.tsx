'use client';

import Link from 'next/link';
import { useHideOnScroll } from '@/lib/useHideOnScroll';

const ADMISSIONS_NAV = [
  { label: 'Overview',      href: '/admissions',              sections: [] },
  { label: 'Why MLRIT',     href: '/admissions/why-mlrit',    sections: [] },
  { label: 'How to Apply',  href: '/admissions/how-to-apply', sections: [] },
  { label: 'Eligibility',   href: '/admissions/eligibility',  sections: [] },
  {
    label: 'Counselling',
    href: '/admissions/counselling',
    sections: [
      { id: 'process',      label: 'Admission Process'    },
      { id: 'schedule',     label: 'Counselling Schedule' },
      { id: 'documents',    label: 'Documents'            },
      { id: 'cutoff',       label: 'Cutoff Ranks'         },
      { id: 'instructions', label: 'Instructions'         },
      { id: 'bcategory',    label: 'B-Category'           },
    ],
  },
  {
    label: 'Fee Structure',
    href: '/admissions/fees',
    sections: [
      { id: 'fees',  label: 'Fee Structure' },
      { id: 'other', label: 'Other Fees'   },
    ],
  },
  { label: 'Scholarships', href: '/admissions/scholarships', sections: [] },
  { label: 'Support',      href: '/admissions/support',      sections: [] },
];

export default function AdmissionsQuickNav({ active }: { active: string }) {
  const hidden = useHideOnScroll();
  const activeItem = ADMISSIONS_NAV.find((l) => l.href === active);
  const activeSections = activeItem?.sections ?? [];

  return (
    <nav
      className={`relative bg-white/95 backdrop-blur-md border-b border-border sticky top-[var(--subnav-top)] z-30 transition-[top,transform] duration-300 ease-out-quart lg:hidden ${
        hidden ? '-translate-y-full' : 'translate-y-0'
      }`}
      aria-label="Admissions sub-navigation"
    >
      <span aria-hidden className="pointer-events-none absolute bottom-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent via-primary/25 to-transparent" />
      <div className="w-full px-4 md:px-10 lg:px-12">
        <div className="flex flex-wrap gap-1 py-1.5 lg:hidden">
          {ADMISSIONS_NAV.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              className={`px-2.5 py-1 rounded-full text-[0.7rem] leading-tight font-medium border transition-colors whitespace-nowrap ${
                l.href === active
                  ? 'bg-primary text-white border-primary font-semibold'
                  : 'bg-white text-muted border-border hover:border-primary hover:text-foreground'
              }`}
            >
              {l.label}
            </Link>
          ))}
        </div>
        {activeSections.length > 0 && (
          <div className="flex flex-wrap gap-1 pb-1.5 border-t border-border/50 pt-1 lg:hidden">
            {activeSections.map((s) => (
              <a key={s.id} href={`#${s.id}`} className="px-2 py-0.5 rounded-full text-[0.65rem] leading-tight font-medium bg-orange-50 text-primary border border-primary/20 hover:bg-primary/10 transition-colors whitespace-nowrap">
                {s.label}
              </a>
            ))}
          </div>
        )}

        {/* Desktop tab bar removed — replaced by SectionSideNav in each page layout */}
      </div>
    </nav>
  );
}
