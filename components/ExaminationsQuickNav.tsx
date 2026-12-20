'use client';

import Link from 'next/link';
import { useRef, useState, useEffect, useCallback } from 'react';
import { useHideOnScroll } from '@/lib/useHideOnScroll';
import { EXAMS_NAV } from '@/lib/examinations';

const EXAMS_SECTIONS: Record<string, { id: string; label: string }[]> = {
  '/examinations/coe':                    [],
  '/examinations/circulars':              [],
  '/examinations/notifications':          [],
  '/examinations/timetable/internal':     [],
  '/examinations/timetable/external':     [],
  '/examinations/fee-results':            [],
  '/examinations/student-verifications':  [],
  '/examinations/citizen-charter':        [],
  '/examinations/certificates':           [],
  '/examinations/downloads':              [],
  '/examinations/pyqs':                   [],
  '/examinations/annual-reports':         [],
  '/examinations/contact':                [],
};

export default function ExaminationsQuickNav({ active }: { active: string }) {
  const hidden = useHideOnScroll();
  const activeSections = EXAMS_SECTIONS[active] ?? [];
  const scrollRef = useRef<HTMLDivElement>(null);
  const [canScrollLeft,  setCanScrollLeft]  = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);

  const checkScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    setCanScrollLeft(el.scrollLeft > 2);
    setCanScrollRight(el.scrollLeft + el.clientWidth < el.scrollWidth - 2);
  }, []);

  useEffect(() => {
    checkScroll();
    const el = scrollRef.current;
    if (!el) return;
    el.addEventListener('scroll', checkScroll, { passive: true });
    const ro = new ResizeObserver(checkScroll);
    ro.observe(el);
    return () => { el.removeEventListener('scroll', checkScroll); ro.disconnect(); };
  }, [checkScroll]);

  function scrollLeft()  { scrollRef.current?.scrollBy({ left: -220 }); }
  function scrollRight() { scrollRef.current?.scrollBy({ left:  220 }); }

  function isActive(item: (typeof EXAMS_NAV)[number]) {
    return item.href === active || (item.children?.some((c) => c.href === active) ?? false);
  }

  function itemHref(item: (typeof EXAMS_NAV)[number]) {
    return item.children ? item.children[0].href : item.href;
  }

  return (
    <nav
      className={`relative bg-white/95 backdrop-blur-md border-b border-border sticky top-[var(--subnav-top)] z-30 transition-[top,transform] duration-300 ease-out-quart lg:hidden ${
        hidden ? '-translate-y-full' : 'translate-y-0'
      }`}
      aria-label="Examinations sections"
    >
      <span aria-hidden className="pointer-events-none absolute bottom-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent via-primary/25 to-transparent" />
      <div className="w-full px-4 md:px-10 lg:px-12 relative">

        {/* Mobile / tablet — pill wrap */}
        <div className="flex flex-wrap gap-1 py-1.5 lg:hidden">
          {EXAMS_NAV.map((item) => (
            <Link
              key={item.href}
              href={itemHref(item)}
              aria-current={isActive(item) ? 'page' : undefined}
              className={`px-2.5 py-1 rounded-full text-[0.7rem] leading-tight font-medium border transition-colors whitespace-nowrap ${
                isActive(item)
                  ? 'bg-primary text-white border-primary font-semibold'
                  : 'bg-white text-muted border-border hover:border-primary hover:text-foreground'
              }`}
            >
              {item.label}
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
