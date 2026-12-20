'use client';

import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';

export type SectionNavItem = {
  label: string;
  href: string;
  sections?: { id: string; label: string }[];
};

export default function SectionSideNav({
  items,
  active,
  label = 'Navigation',
}: {
  items: SectionNavItem[];
  active: string;
  label?: string;
}) {
  const [activeAnchor, setActiveAnchor] = useState<string>('');
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const router = useRouter();
  const clicking = useRef(false);
  const activeItem = items.find((i) => i.href === active);
  const activeSections = activeItem?.sections ?? [];

  // Scroll-spy for anchor items on the current page
  useEffect(() => {
    if (!activeSections.length) return;
    setActiveAnchor(activeSections[0].id);

    const onScroll = () => {
      if (clicking.current) return;
      const mid = window.innerHeight * 0.35;
      let closest = activeSections[0].id;
      let minDist = Infinity;
      activeSections.forEach(({ id }) => {
        const el = document.getElementById(id);
        if (!el) return;
        const dist = Math.abs(el.getBoundingClientRect().top - mid);
        if (dist < minDist) { minDist = dist; closest = id; }
      });
      setActiveAnchor(closest);
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active]);

  const scrollTo = (id: string) => {
    const el = document.getElementById(id);
    if (!el) return;
    clicking.current = true;
    setActiveAnchor(id);
    const top = el.getBoundingClientRect().top + window.scrollY - 120;
    window.scrollTo({ top, behavior: 'smooth' });
    setTimeout(() => { clicking.current = false; }, 800);
  };

  const toggleCollapse = (href: string) =>
    setCollapsed((prev) => ({ ...prev, [href]: !prev[href] }));

  return (
    <div
      className="hidden lg:block overflow-y-auto"
      style={{
        position: 'sticky',
        top: 'calc(var(--subnav-top, 64px) + 24px)',
        height: 'calc(100dvh - var(--subnav-top, 64px) - 48px)',
        alignSelf: 'flex-start',
        scrollbarWidth: 'none',
        width: '220px',
        flexShrink: 0,
      }}
    >
      {/* Back + Home row */}
      <div className="flex items-center gap-1 mb-4 px-1">
        <button
          type="button"
          onClick={() => router.back()}
          title="Go back"
          className="flex items-center gap-1 text-[0.72rem] font-medium text-muted hover:text-foreground transition-colors px-2 py-1 rounded-md hover:bg-neutral-100"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
            <path d="M7.5 2L3.5 6L7.5 10" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
          Back
        </button>
        <span className="text-border select-none">·</span>
        <Link
          href="/"
          title="Go to Home"
          className="flex items-center gap-1 text-[0.72rem] font-medium text-muted hover:text-foreground transition-colors px-2 py-1 rounded-md hover:bg-neutral-100"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
            <path d="M1.5 5.5L6 1.5L10.5 5.5V10.5H7.5V7.5H4.5V10.5H1.5V5.5Z" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
          Home
        </Link>
      </div>

      <p className="font-mono text-[0.6rem] font-extrabold tracking-[0.22em] uppercase text-secondary mb-3 px-1">
        {label}
      </p>
      <nav className="flex flex-col">
        {items.map((item) => {
          const isActivePage = item.href === active;
          const subs = item.sections ?? [];
          const isOpen = !collapsed[item.href];

          return (
            <div key={item.href}>
              {/* Section heading row */}
              <div className={`flex items-center border-l-2 rounded-r-md transition-all duration-200 ${
                isActivePage
                  ? 'border-secondary bg-secondary/[0.07]'
                  : 'border-transparent hover:border-border hover:bg-neutral-50'
              }`}>
                <Link
                  href={item.href}
                  aria-current={isActivePage ? 'page' : undefined}
                  className={`flex-1 flex items-center gap-2.5 px-3 py-2 text-[0.84rem] leading-snug transition-colors duration-200 ${
                    isActivePage
                      ? 'text-secondary font-bold'
                      : 'text-foreground font-medium'
                  }`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full shrink-0 transition-colors ${isActivePage ? 'bg-secondary' : 'bg-subtle'}`} />
                  {item.label}
                </Link>
                {subs.length > 0 && (
                  <button
                    type="button"
                    onClick={() => toggleCollapse(item.href)}
                    aria-label={isOpen ? 'Collapse sub-items' : 'Expand sub-items'}
                    className="px-2 py-2 text-subtle hover:text-muted transition-colors shrink-0"
                  >
                    <svg
                      width="10" height="10" viewBox="0 0 10 10" fill="none"
                      className={`transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
                    >
                      <path d="M2 3.5L5 6.5L8 3.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"/>
                    </svg>
                  </button>
                )}
              </div>

              {/* Anchor sub-items — collapsible, always rendered but hidden */}
              {subs.length > 0 && isOpen && (
                <div className="pl-6 pb-0.5">
                  {subs.map((s) => {
                    const isActiveAnchor = isActivePage && activeAnchor === s.id;
                    return isActivePage ? (
                      <button
                        key={s.id}
                        type="button"
                        onClick={() => scrollTo(s.id)}
                        className={`group w-full flex items-center gap-2 text-left px-2 py-1.5 border-l transition-all duration-150 ${
                          isActiveAnchor
                            ? 'border-primary text-primary'
                            : 'border-border/60 text-muted hover:text-foreground hover:border-primary/50'
                        }`}
                      >
                        <span className={`w-1 h-1 rounded-full shrink-0 transition-colors ${isActiveAnchor ? 'bg-primary' : 'bg-subtle group-hover:bg-muted'}`} />
                        <span className={`font-sans text-[0.78rem] leading-snug ${isActiveAnchor ? 'font-semibold' : ''}`}>
                          {s.label}
                        </span>
                      </button>
                    ) : (
                      <Link
                        key={s.id}
                        href={`${item.href}#${s.id}`}
                        className="group flex items-center gap-2 px-2 py-1.5 border-l border-border/40 text-muted hover:text-foreground hover:border-primary/50 transition-all duration-150"
                      >
                        <span className="w-1 h-1 rounded-full shrink-0 bg-subtle group-hover:bg-muted transition-colors" />
                        <span className="font-sans text-[0.78rem] leading-snug">{s.label}</span>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>
    </div>
  );
}
