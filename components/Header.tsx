'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { NAV_PRIMARY, NAV_RIGHT } from '@/lib/nav';
import { ChevronRight, Menu, X, ChevronDown } from './icons';
import { Search } from 'lucide-react';
import SearchOverlay from './SearchOverlay';
import ChroniclesAttentionButton from './ChroniclesAttentionButton';
import { getClubTheme, type ClubTheme } from '@/lib/club-themes';
import { AnimatePresence, motion } from 'framer-motion';
import { ArrowRight, ArrowUpRight } from 'lucide-react';
import type { NavItem } from '@/lib/nav';

/** True when the current route lives under this top-level nav item. */
function isNavItemActive(item: NavItem, pathname: string | null): boolean {
  if (!pathname || pathname === '/') return false;
  const hrefs = [item.href, ...(item.cols?.flatMap((c) => c.links.map((l) => l.href)) ?? [])].filter(
    (h): h is string => !!h && h.startsWith('/') && h !== '/',
  );
  return hrefs.some((h) => pathname === h || pathname.startsWith(`${h}/`));
}

/** Copy and photo for each section's mega panel. */
const MEGA_INFO: Record<string, { blurb: string; img: string; caption: string }> = {
  About: {
    blurb: 'Two decades of engineering education in Dundigal, Hyderabad — our story, vision and the people who lead it.',
    img: '/images/campus/campus-building-front.png',
    caption: 'Our campus, Dundigal',
  },
  Admissions: {
    blurb: 'Counselling, fees, scholarships and the support to get you through every step of joining MLRIT.',
    img: '/images/campus/entrance.png',
    caption: 'Your first day starts here',
  },
  'Life at MLR': {
    blurb: 'Clubs, sport, hostels and the everyday moments that make twenty acres feel like home.',
    img: '/images/campus/campus-life-collage.png',
    caption: 'Life beyond the classroom',
  },
  Academics: {
    blurb: 'Undergraduate and postgraduate programmes shaped with industry and taught by practitioners.',
    img: '/images/campus/conference-room.png',
    caption: 'Where learning happens',
  },
  Research: {
    blurb: 'Centres, sponsored projects, patents and publications — research that leaves the lab.',
    img: '/images/campus/SBS_1131.JPG',
    caption: 'Research at MLRIT',
  },
  IQAC: {
    blurb: 'How we measure, review and keep raising the quality of everything we teach.',
    img: '/images/campus/directors-office.png',
    caption: 'Quality, assured',
  },
  Examinations: {
    blurb: 'Circulars, timetables, results and certificates from the Office of the Controller of Examinations.',
    img: '/images/campus/campus-aerial.png',
    caption: 'Office of the COE',
  },
  Placements: {
    blurb: 'Recruiters, records and the training that turns graduates into hires.',
    img: '/images/campus/graduation.png',
    caption: 'From campus to career',
  },
};
function megaInfo(label: string) {
  return MEGA_INFO[label] ?? { blurb: '', img: '/images/campus/SBS_1131.JPG', caption: label };
}

export default function Header() {
  const [hidden, setHidden] = useState(false);
  /** True while the page is scrolled (almost) to the top. */
  const [atTop, setAtTop] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openMobileItem, setOpenMobileItem] = useState<string | null>(null);
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  /** Desktop nav item under the pointer — drives the sliding hover capsule. */
  const [hoveredNav, setHoveredNav] = useState<string | null>(null);
  /** Desktop mega menu currently open (nav item label). */
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const openMenuRef = useRef<string | null>(null);
  openMenuRef.current = openMenu;
  const openTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const cancelClose = () => { if (closeTimer.current) clearTimeout(closeTimer.current); };
  // Hover intent: a short delay so sweeping the pointer across the bar
  // doesn't flash panels open; once one is open, switching is instant.
  const scheduleOpen = (label: string) => {
    cancelClose();
    if (openTimer.current) clearTimeout(openTimer.current);
    openTimer.current = setTimeout(() => setOpenMenu(label), openMenuRef.current ? 0 : 110);
  };
  const scheduleClose = () => {
    if (openTimer.current) clearTimeout(openTimer.current);
    cancelClose();
    closeTimer.current = setTimeout(() => setOpenMenu(null), 160);
  };
  const headerRef = useRef<HTMLElement>(null);

  const pathname = usePathname();
  const isHome = pathname === '/';
  const clubTheme: ClubTheme | null = getClubTheme(pathname);
  /** Brand orange for hover / active nav text (matches the Contact button). */
  const accent = '#e85d04';
  const openItem = NAV_PRIMARY.find((i) => i.label === openMenu) ?? null;
  // Homepage, scrolled to the top, nothing open: the header is see-through
  // and floats over the hero photo with light text. Anything else (scroll,
  // a menu, search) brings back the solid cream bar.
  const overHero = isHome && !clubTheme && atTop && !openMenu && !mobileOpen && !isSearchOpen;

  // Close the mega menu on navigation and on Escape.
  useEffect(() => { setOpenMenu(null); }, [pathname]);
  useEffect(() => {
    if (!openMenu) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpenMenu(null); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [openMenu]);

  const closeMobileMenu = () => { setMobileOpen(false); setOpenMobileItem(null); };

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault();
        setIsSearchOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    const onResize = () => { if (window.innerWidth >= 1024) closeMobileMenu(); };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [mobileOpen]);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') closeMobileMenu(); };
    window.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = '';
    };
  }, [mobileOpen]);

  useEffect(() => {
    const el = headerRef.current;
    if (!el) return;

    const setHeight = () => {
      document.documentElement.style.setProperty('--header-h', `${el.offsetHeight}px`);
    };
    setHeight();

    const ro = new ResizeObserver(setHeight);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    let lastY = window.scrollY;

    const onScroll = () => {
      const y = window.scrollY;
      setAtTop(y < 40);
      if (y < 140) {
        setHidden(false);
      } else if (y > lastY + 4) {
        setHidden(true);
      } else if (y < lastY - 4) {
        setHidden(false);
      }
      lastY = y;
    };

    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-header-hidden', String(hidden));
  }, [hidden]);

  return (
    <>
      <header
        ref={headerRef}
        className={`fixed inset-x-0 top-0 z-[1000] ${overHero ? '' : 'backdrop-blur-md'} transition-transform duration-300 ease-out-quart ${
          hidden ? '-translate-y-full' : 'translate-y-0'
        }`}
        style={{
          backgroundColor: clubTheme
            ? `color-mix(in srgb, ${clubTheme.primary} 9%, rgb(8 8 8 / 0.96))`
            : overHero
              ? 'rgba(250, 248, 244, 0)'
              : 'rgb(250 248 244 / 0.95)',
          // Soft dark fade from the top keeps white text readable on any photo.
          backgroundImage: overHero
            ? 'linear-gradient(180deg, rgba(10,10,12,0.55) 0%, rgba(10,10,12,0.22) 65%, rgba(10,10,12,0) 100%)'
            : 'none',
          boxShadow: clubTheme
            ? `0 1px 0 0 ${clubTheme.primary}35`
            : undefined,
          transition: 'background-color 0.6s ease, box-shadow 0.6s ease, transform 0.3s cubic-bezier(0.22,1,0.36,1)',
        }}
      >
        <SearchOverlay isOpen={isSearchOpen} onClose={() => setIsSearchOpen(false)} />



        {/* ── ROW 1 · MASTHEAD ────────────────────────────────
            Logo lockup on the left. Right side: club identity on desktop,
            search + hamburger on mobile. */}
        <div className="relative z-[1]">
          <div className="mx-auto max-w-[1440px] flex items-center justify-between gap-4 px-5 lg:px-10 pt-4 pb-4">
            <div className="flex items-center gap-5 lg:gap-6">
              <Link href="/" aria-label="MLRIT Home" className="flex-shrink-0">
                <img
                  src="/legacy/mlrit-logo-main.png"
                  alt="MLRIT Logo"
                  className="h-11 lg:h-14 w-auto"
                />
              </Link>

              {/* Institute name */}
              <div
                className="hidden md:flex items-center pl-5 lg:pl-6 border-l"
                style={{ borderColor: clubTheme ? 'rgba(255,255,255,0.18)' : overHero ? 'rgba(255,255,255,0.35)' : undefined }}
              >
                <span
                  className="text-[1.35rem] lg:text-[1.65rem] font-medium tracking-[0.01em] leading-none transition-colors duration-500"
                  style={{
                    fontFamily: '"Times New Roman", Times, serif',
                    color: clubTheme ? 'rgba(255,255,255,0.80)' : overHero ? '#ffffff' : undefined,
                  }}
                >
                  MLR Institute of Technology
                </span>
              </div>
            </div>

            {/* Desktop right: [club identity badge] + Contact */}
            <div className="hidden lg:flex items-center gap-4">
              {/* Desktop right: club identity badge (only on club pages) */}
              {clubTheme && (
                <div className="hidden lg:flex items-center gap-3">
                  {/* Separator */}
                  <div className="h-8 w-px" style={{ backgroundColor: `${clubTheme.primary}30` }} />
                  {/* Badge */}
                  <div
                    className="flex items-center gap-2.5 px-4 h-10 rounded-full border"
                    style={{
                      borderColor: `${clubTheme.primary}50`,
                      backgroundColor: `${clubTheme.primary}0f`,
                      boxShadow: `0 0 16px 0 ${clubTheme.primary}28, inset 0 1px 0 ${clubTheme.primary}18`,
                    }}
                  >
                    {clubTheme.logo ? (
                      <img
                        src={clubTheme.logo}
                        alt={clubTheme.name}
                        className="h-5 w-auto object-contain"
                      />
                    ) : (
                      <span
                        className="font-mono text-[0.72rem] font-bold tracking-[0.22em] uppercase"
                        style={{ color: clubTheme.primary }}
                      >
                        {clubTheme.initials}
                      </span>
                    )}
                    <span
                      className="text-[0.78rem] font-semibold tracking-[0.04em]"
                      style={{ color: `${clubTheme.primary}cc` }}
                    >
                      Club
                    </span>
                  </div>
                </div>
              )}


              {/* Contact — in the masthead, opposite the logo */}
              <Link
                href="/admissions/support"
                style={{ backgroundColor: '#e85d04', color: '#ffffff', borderColor: '#e85d04' }}
                className="group inline-flex items-center gap-2 h-[44px] pl-5 pr-4 border hover:-translate-y-[1px] transition-all duration-300 ease-out-quart hover:shadow-primary-glow rounded-full g2 font-semibold tracking-[-0.005em] text-[0.85rem]"
              >
                Contact
                <ChevronRight className="w-3 h-3 transition-transform duration-300 group-hover:translate-x-0.5" />
              </Link>
            </div>

            {/* Mobile utility — search + hamburger */}
            <div className="lg:hidden flex items-center gap-2">
              <button
                type="button"
                onClick={() => setIsSearchOpen(true)}
                aria-label="Open search"
                className={`inline-flex items-center justify-center w-10 h-10 rounded-full border transition-colors ${
                  overHero ? 'border-white/40 text-white hover:bg-white/10' : 'border-border text-foreground hover:bg-white'
                }`}
              >
                <Search className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
                aria-expanded={mobileOpen}
                className={`inline-flex items-center justify-center w-10 h-10 rounded-full border transition-colors ${
                  overHero ? 'border-white/40 text-white hover:bg-white/10' : 'border-border text-foreground hover:bg-white'
                }`}
              >
                <Menu className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {/* ── ROW 2 · NAV RAIL + MEGA MENU ───────────────────────
            Editorial nav: rolling-text links with a gliding underline, and
            a full-width mega panel (title, links, photo) under the header.
            Hover opens with a short intent delay; click / Enter toggles;
            Esc or leaving the row closes. */}
        <div
          className="hidden lg:block relative z-[1]"
          onMouseLeave={() => { scheduleClose(); setHoveredNav(null); }}
          onMouseEnter={cancelClose}
        >
          <div
            className="mx-auto max-w-[1440px] flex items-center justify-between px-5 lg:px-10 border-t"
            style={{ borderColor: clubTheme ? 'rgba(255,255,255,0.08)' : overHero ? 'rgba(255,255,255,0.18)' : 'rgba(24,20,15,0.07)' }}
          >
            <nav aria-label="Main" className="relative -ml-2">
              <ul className="flex items-stretch">
                {!isHome && (
                  <>
                    <li onMouseEnter={() => { setHoveredNav(null); scheduleClose(); }}>
                      <Link
                        href="/"
                        aria-label="Home"
                        className="relative flex items-center justify-center h-[58px] px-3 transition-colors hover:text-primary"
                        style={{ color: clubTheme ? 'rgba(255,255,255,0.5)' : undefined }}
                      >
                        <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden>
                          <path d="M3 9.5L10 3l7 6.5V17a1 1 0 01-1 1H13v-4H7v4H4a1 1 0 01-1-1V9.5z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round"/>
                        </svg>
                      </Link>
                    </li>
                    <li
                      className="self-center w-px h-4 mx-1"
                      style={{ backgroundColor: clubTheme ? 'rgba(255,255,255,0.15)' : 'rgba(24,20,15,0.12)' }}
                      aria-hidden
                    />
                  </>
                )}
                {NAV_PRIMARY.map((item) => {
                  const active = isNavItemActive(item, pathname);
                  const isOpen = openMenu === item.label;
                  const lit = active || isOpen || hoveredNav === item.label;
                  const baseColor = clubTheme ? 'rgba(255,255,255,0.78)' : overHero ? 'rgba(255,255,255,0.94)' : 'rgba(24,20,15,0.86)';
                  const litColor = clubTheme ? '#ffffff' : overHero ? '#ff9a52' : accent;
                  const itemClass =
                    // Slightly tighter below 2xl (1536px) so the full row — nav,
                    // search, Chronicles, Contact — fits on 1440px screens.
                    'group/item relative flex items-center gap-1.5 h-[58px] px-2 2xl:px-3.5 whitespace-nowrap text-[1.05rem] 2xl:text-[1.12rem] font-medium tracking-[-0.01em] outline-none';
                  const label = (
                    // Rolling label: the ink copy slides up and an orange copy
                    // rolls in from below on hover.
                    <span className="relative block overflow-hidden leading-[1.35]">
                      <span
                        className="block transition-transform duration-[450ms] ease-[cubic-bezier(0.2,0.8,0.2,1)] group-hover/item:-translate-y-full group-focus-visible/item:-translate-y-full"
                        style={{ color: active || isOpen ? litColor : baseColor }}
                      >
                        {item.label}
                      </span>
                      <span
                        aria-hidden
                        className="absolute inset-x-0 top-full block transition-transform duration-[450ms] ease-[cubic-bezier(0.2,0.8,0.2,1)] group-hover/item:-translate-y-full group-focus-visible/item:-translate-y-full"
                        style={{ color: litColor }}
                      >
                        {item.label}
                      </span>
                    </span>
                  );
                  return (
                    <li
                      key={item.label}
                      className="relative"
                      onMouseEnter={() => {
                        setHoveredNav(item.label);
                        if (item.cols) scheduleOpen(item.label);
                        else scheduleClose();
                      }}
                    >
                      {item.href && !item.cols ? (
                        <Link
                          href={item.href}
                          aria-current={active ? 'page' : undefined}
                          className={itemClass}
                          onFocus={() => setHoveredNav(item.label)}
                        >
                          {label}
                        </Link>
                      ) : (
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          aria-controls="mega-menu"
                          aria-current={active ? 'true' : undefined}
                          className={itemClass}
                          onFocus={() => setHoveredNav(item.label)}
                          onClick={() => setOpenMenu((m) => (m === item.label ? null : item.label))}
                        >
                          {label}
                          <ChevronDown
                            className={`w-3.5 h-3.5 transition-transform duration-300 ${isOpen ? 'rotate-180 opacity-100' : 'opacity-45'}`}
                            style={{ color: lit ? litColor : baseColor }}
                          />
                        </button>
                      )}

                      {/* Gliding underline — one shared layoutId, so it travels
                          between items instead of blinking on and off. */}
                      {(hoveredNav === item.label || (isOpen && !hoveredNav)) && (
                        <motion.span
                          layoutId="nav-underline"
                          aria-hidden
                          className="absolute left-2 right-2 2xl:left-3.5 2xl:right-3.5 -bottom-px h-[2px] rounded-full pointer-events-none"
                          style={{ backgroundColor: litColor }}
                          transition={{ type: 'spring', stiffness: 500, damping: 40, mass: 0.6 }}
                        />
                      )}

                      {/* Current-section marker */}
                      {active && hoveredNav !== item.label && !isOpen && (
                        <span
                          aria-hidden
                          className="absolute left-1/2 -translate-x-1/2 bottom-[7px] w-1 h-1 rounded-full pointer-events-none"
                          style={{ backgroundColor: clubTheme ? clubTheme.primary : accent }}
                        />
                      )}
                    </li>
                  );
                })}
              </ul>
            </nav>

            {/* Utility rail — right side: search, Chronicles, [club badge], Contact */}
            <div
              className="flex items-center gap-2"
              onMouseEnter={() => { setHoveredNav(null); scheduleClose(); }}
            >
              <button
                id="search-trigger-btn"
                type="button"
                onClick={() => setIsSearchOpen(true)}
                className="inline-flex items-center justify-center w-9 h-9 rounded-full transition-colors hover:text-primary"
                style={{ color: clubTheme ? 'rgba(255,255,255,0.5)' : overHero ? 'rgba(255,255,255,0.92)' : undefined }}
                title="Search (Ctrl+K)"
                aria-label="Open search (Ctrl+K)"
              >
                <Search className="w-[18px] h-[18px]" />
              </button>

              <ChroniclesAttentionButton href={NAV_RIGHT.href ?? '/chronicles'} />

            </div>
          </div>

          {/* ── MEGA PANEL ─────────────────────────────────────── */}
          <AnimatePresence>
            {openItem && openItem.cols && (
              <motion.div
                id="mega-menu"
                key="mega"
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6, transition: { duration: 0.16 } }}
                transition={{ duration: 0.32, ease: [0.16, 1, 0.3, 1] }}
                className="absolute inset-x-0 top-full rounded-b-[28px] g2 overflow-hidden"
                style={{
                  backgroundColor: 'rgb(250 248 244)',
                  borderTop: '1px solid rgba(24,20,15,0.07)',
                  boxShadow: '0 50px 90px -40px rgba(24,20,15,0.38), 0 1px 0 rgba(24,20,15,0.04)',
                }}
              >
                <AnimatePresence mode="wait" initial={false}>
                  <motion.div
                    key={openItem.label}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -4 }}
                    transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
                    className="mx-auto max-w-[1440px] px-5 lg:px-10 pt-10 pb-12 grid grid-cols-12 gap-10"
                  >
                    {/* Intro */}
                    <div className="col-span-3 flex flex-col">
                      <span className="font-mono text-[0.68rem] font-bold tracking-[0.22em] uppercase text-foreground/45">
                        {String(NAV_PRIMARY.indexOf(openItem) + 1).padStart(2, '0')} / {String(NAV_PRIMARY.length).padStart(2, '0')}
                      </span>
                      <h3
                        className="mt-4 font-display italic font-medium leading-[0.95] text-[clamp(2.4rem,3.4vw,3.4rem)] pb-[0.06em]"
                        style={{
                          backgroundImage: 'linear-gradient(180deg, var(--foreground) 0%, var(--primary) 120%)',
                          WebkitBackgroundClip: 'text', backgroundClip: 'text',
                          WebkitTextFillColor: 'transparent', color: 'transparent',
                        }}
                      >
                        {openItem.label}
                      </h3>
                      <p className="mt-4 text-[0.95rem] leading-[1.65] text-foreground/65 max-w-[300px]">
                        {megaInfo(openItem.label).blurb}
                      </p>
                      <Link
                        href={openItem.href ?? openItem.cols[0]?.links[0]?.href ?? '/'}
                        onClick={() => setOpenMenu(null)}
                        className="group/cta mt-auto pt-8 inline-flex items-center gap-2 self-start text-[0.9rem] font-semibold text-foreground hover:text-primary transition-colors"
                      >
                        <span className="border-b border-current pb-0.5">Explore {openItem.label}</span>
                        <ArrowRight className="w-4 h-4 transition-transform duration-300 group-hover/cta:translate-x-1" />
                      </Link>
                    </div>

                    {/* Links */}
                    <div
                      className="col-span-6 grid gap-x-8 gap-y-6 content-start"
                      style={{ gridTemplateColumns: `repeat(${openItem.cols.length}, minmax(0, 1fr))` }}
                    >
                      {openItem.cols.map((col) => (
                        <div key={col.heading}>
                          <h4 className="font-mono text-[0.66rem] font-bold tracking-[0.22em] uppercase text-primary mb-3">
                            {col.heading}
                          </h4>
                          <ul>
                            {col.links.map((link) => {
                              const here = pathname === link.href;
                              return (
                                <li key={link.label}>
                                  <Link
                                    href={link.href}
                                    target={link.external ? '_blank' : undefined}
                                    rel={link.external ? 'noopener' : undefined}
                                    onClick={() => setOpenMenu(null)}
                                    className={`group/link flex items-center justify-between gap-4 py-2.5 border-b border-foreground/[0.07] text-[0.98rem] font-medium transition-colors ${
                                      here ? 'text-primary' : 'text-foreground/85 hover:text-primary'
                                    }`}
                                  >
                                    <span className="transition-transform duration-300 ease-out group-hover/link:translate-x-1">
                                      {link.label}
                                    </span>
                                    <ArrowUpRight className="w-4 h-4 flex-shrink-0 opacity-0 -translate-x-1 translate-y-1 transition-all duration-300 group-hover/link:opacity-100 group-hover/link:translate-x-0 group-hover/link:translate-y-0" />
                                  </Link>
                                </li>
                              );
                            })}
                          </ul>
                        </div>
                      ))}
                    </div>

                    {/* Photo */}
                    <Link
                      href={openItem.href ?? openItem.cols[0]?.links[0]?.href ?? '/'}
                      onClick={() => setOpenMenu(null)}
                      className="group/img col-span-3 relative block aspect-[4/5] max-h-[340px] w-full justify-self-end rounded-[22px] g2 overflow-hidden bg-ink"
                      tabIndex={-1}
                      aria-hidden
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={megaInfo(openItem.label).img}
                        alt=""
                        className="absolute inset-0 w-full h-full object-cover transition-transform duration-[900ms] ease-[cubic-bezier(0.16,1,0.3,1)] group-hover/img:scale-[1.05]"
                      />
                      <div
                        className="absolute inset-0"
                        style={{ background: 'linear-gradient(180deg, rgba(12,12,14,0) 45%, rgba(12,12,14,0.72) 100%)' }}
                      />
                      <span className="absolute left-5 right-5 bottom-5 text-white">
                        <span className="block font-mono text-[0.62rem] font-bold tracking-[0.22em] uppercase text-white/70">
                          MLRIT
                        </span>
                        <span className="mt-1 block font-display italic text-[1.35rem] leading-tight">
                          {megaInfo(openItem.label).caption}
                        </span>
                      </span>
                    </Link>
                  </motion.div>
                </AnimatePresence>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </header>

      {/* Page dim behind the open mega menu (desktop) */}
      <AnimatePresence>
        {openItem?.cols && (
          <motion.div
            key="mega-dim"
            aria-hidden
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
            className="hidden lg:block fixed inset-0 z-[990] pointer-events-none"
            style={{ backgroundColor: 'rgba(24,20,15,0.22)', backdropFilter: 'blur(3px)', WebkitBackdropFilter: 'blur(3px)' }}
          />
        )}
      </AnimatePresence>

      {/* ── MOBILE DRAWER ─────────────────────────────────────── */}
      <div
        className={`lg:hidden fixed inset-0 z-[1100] bg-black/45 transition-opacity duration-300 ease-out-quart ${
          mobileOpen ? 'opacity-100 pointer-events-auto' : 'opacity-0 pointer-events-none'
        }`}
        onClick={closeMobileMenu}
        aria-hidden={!mobileOpen}
      />
      <div
        className={`lg:hidden fixed inset-y-0 right-0 z-[1200] w-[86vw] max-w-[380px] bg-paper shadow-[-16px_0_48px_rgba(17,17,17,0.18)] flex flex-col transition-transform duration-300 ease-out-quart ${
          mobileOpen ? 'translate-x-0' : 'translate-x-full'
        }`}
        role="dialog"
        aria-modal="true"
        aria-label="Main menu"
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-border flex-shrink-0">
          <span className="editorial-eyebrow">Menu</span>
          <button
            type="button"
            onClick={closeMobileMenu}
            aria-label="Close menu"
            className="inline-flex items-center justify-center w-10 h-10 rounded-full hover:bg-white transition-colors text-foreground border border-border"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2 py-2" aria-label="Mobile main">
          <ul>
            {NAV_PRIMARY.map((item) => (
              <li key={item.label} className="border-b border-border/60 last:border-0">
                {item.href && !item.cols ? (
                  <Link
                    href={item.href}
                    onClick={closeMobileMenu}
                    className="flex items-center min-h-[52px] px-3 text-[0.95rem] font-semibold text-foreground hover:text-primary transition-colors"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => setOpenMobileItem((cur) => (cur === item.label ? null : item.label))}
                      aria-expanded={openMobileItem === item.label}
                      className="w-full flex items-center justify-between min-h-[52px] px-3 text-[0.95rem] font-semibold text-foreground"
                    >
                      {item.label}
                      <ChevronDown
                        className={`w-4 h-4 text-muted transition-transform duration-200 ${
                          openMobileItem === item.label ? 'rotate-180' : ''
                        }`}
                      />
                    </button>
                    <div
                      className="overflow-hidden transition-all duration-300 ease-in-out"
                      style={{ maxHeight: openMobileItem === item.label ? '600px' : '0px' }}
                    >
                      <div className="pb-3 pl-3 pr-2 grid gap-4">
                        {item.cols?.map((col) => (
                          <div key={col.heading}>
                            <h4 className="editorial-eyebrow mb-1.5">
                              {col.heading}
                            </h4>
                            <ul className="space-y-0.5">
                              {col.links.map((link) => (
                                <li key={link.label}>
                                  <Link
                                    href={link.href}
                                    target={link.external ? '_blank' : undefined}
                                    rel={link.external ? 'noopener' : undefined}
                                    onClick={closeMobileMenu}
                                    className="flex items-center min-h-[44px] text-[0.9rem] font-medium text-foreground hover:text-primary transition-colors"
                                  >
                                    {link.label}
                                  </Link>
                                </li>
                              ))}
                            </ul>
                          </div>
                        ))}
                      </div>
                    </div>
                  </>
                )}
              </li>
            ))}
            <li className="border-b border-border/60">
              <Link
                href={NAV_RIGHT.href ?? '#'}
                onClick={closeMobileMenu}
                className="flex items-center min-h-[52px] px-3 text-[0.95rem] font-semibold text-foreground hover:text-primary transition-colors"
              >
                {NAV_RIGHT.label}
              </Link>
            </li>
          </ul>
        </nav>

        <div className="flex-shrink-0 p-4 border-t border-border space-y-3">
          {clubTheme && (
            <div
              className="flex items-center gap-2.5 px-4 h-10 rounded-full border"
              style={{
                borderColor: `${clubTheme.primary}44`,
                backgroundColor: `${clubTheme.primary}10`,
              }}
            >
              {clubTheme.logo ? (
                <img
                  src={clubTheme.logo}
                  alt={clubTheme.name}
                  className="h-4 w-auto object-contain"
                  style={{ filter: 'brightness(0) invert(1)' }}
                />
              ) : (
                <span
                  className="font-mono text-[0.62rem] font-bold tracking-[0.18em] uppercase"
                  style={{ color: clubTheme.primary }}
                >
                  {clubTheme.initials}
                </span>
              )}
              <span className="text-[0.82rem] font-medium text-foreground/70">
                {clubTheme.name} Club
              </span>
            </div>
          )}
          <Link
            href="/admissions/support"
            onClick={closeMobileMenu}
            className="flex items-center justify-center gap-2.5 h-12 rounded-full bg-ink text-white font-semibold text-[0.92rem] border border-ink hover:bg-ink-2 transition-all duration-300 ease-out-quart"
          >
            Contact the Institute
            <ChevronRight className="w-3.5 h-3.5 opacity-80" />
          </Link>
        </div>
      </div>
    </>
  );
}
