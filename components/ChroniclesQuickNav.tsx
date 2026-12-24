export default function ChroniclesQuickNav({
  hasRecent = true,
  hasIssue = true,
}: {
  hasRecent?: boolean;
  hasIssue?: boolean;
} = {}) {
  const links = [
    { label: 'Front Page',     href: '#top',         show: true },
    { label: 'Recent Stories', href: '#recent',      show: hasRecent },
    { label: 'In Brief',       href: '#brief',       show: true },
    { label: 'More Stories',   href: '#issue',       show: hasIssue },
    { label: 'Photo Essay',    href: '#photo-essay', show: true },
    { label: 'Archive',        href: '#archive',     show: true },
    { label: 'Newsletters',    href: '#newsletters', show: true },
  ].filter((item) => item.show);

  return (
    <nav
      aria-label="Chronicles sections"
      className="bg-white border-b border-black/20 sticky top-[var(--subnav-top)] z-30 transition-[top] duration-300 ease-out-quart"
    >
      <div className="max-w-[1200px] mx-auto px-4">
        <div
          className="grid grid-cols-3 gap-px bg-black/15 md:bg-transparent md:gap-0 md:flex md:items-center md:overflow-x-auto md:divide-x md:divide-black/15"
          style={{ scrollbarWidth: 'none' }}
        >
          {links.map((l) => (
            <a
              key={l.href}
              href={l.href}
              className="shrink-0 bg-white text-center md:text-left px-1 py-2.5 md:px-4 md:py-3 font-sans font-bold uppercase text-[0.6rem] md:text-[0.7rem] tracking-[0.08em] md:tracking-[0.15em] text-black hover:bg-black hover:text-white transition-colors duration-200 whitespace-nowrap"
            >
              {l.label}
            </a>
          ))}
        </div>
      </div>
    </nav>
  );
}
