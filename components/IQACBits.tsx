import Link from 'next/link';
import { splitBold, type LinkItem } from '@/lib/iqac-content';

/** Text with `**bold**` spans. */
export function Bold({ children }: { children: string }) {
  return (
    <>
      {splitBold(children).map(([text, bold], i) =>
        bold ? <strong key={i} className="font-semibold text-foreground">{text}</strong> : <span key={i}>{text}</span>
      )}
    </>
  );
}

/**
 * Stacked link rows. An item with no href is shown as a muted, non-clickable
 * row ("Coming soon") instead of a dead link, so the list can be published
 * before every document or form URL is available.
 */
export function LinkList({ items }: { items: LinkItem[] }) {
  const row = 'flex items-center justify-between gap-4 rounded-xl border bg-white px-4 py-3.5 md:px-5 md:py-4';
  return (
    <ul className="mt-4 md:mt-6 grid gap-3 max-w-[720px]">
      {items.map((it) => {
        const external = /^https?:\/\//.test(it.href);
        return (
          <li key={it.label}>
            {it.href ? (
              external ? (
                <a href={it.href} target="_blank" rel="noopener noreferrer" className={`${row} border-border hover:border-secondary transition-colors`}>
                  <span className="font-sans font-semibold text-foreground text-[0.97rem]">{it.label}</span>
                  <span aria-hidden className="text-secondary font-semibold">↗</span>
                </a>
              ) : (
                <Link href={it.href} className={`${row} border-border hover:border-secondary transition-colors`}>
                  <span className="font-sans font-semibold text-foreground text-[0.97rem]">{it.label}</span>
                  <span aria-hidden className="text-secondary font-semibold">→</span>
                </Link>
              )
            ) : (
              <div className={`${row} border-border/70 bg-warm-light/40`}>
                <span className="font-sans font-semibold text-muted text-[0.97rem]">{it.label}</span>
                <span className="font-mono text-[0.62rem] font-bold tracking-[0.18em] uppercase text-muted">Coming soon</span>
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
