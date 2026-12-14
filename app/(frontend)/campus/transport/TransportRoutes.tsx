'use client';

import { useEffect, useRef, useState, type KeyboardEvent } from 'react';
import { usePrefersReducedMotion } from './TransportRouteMap';
import { Info, Phone, Search } from 'lucide-react';
import type { BusRoute } from '@/lib/transport-routes';
import { searchRoutes, viaSummary } from '@/lib/transport-routes';
import { routeKm } from '@/lib/transport-geo';
import TransportRouteMap from './TransportRouteMap';

/* ── constants ── */
const GREEN      = '#16a34a';
const GREEN_DARK = '#15803d';
const ORANGE     = '#e85d04';

/* ══════════════════════════════════════ ROUTE ROW ═══════════════ */

function RouteRow({
  route,
  selected,
  onSelect,
  registerRef,
}: {
  route: BusRoute;
  selected: boolean;
  onSelect: (n: number) => void;
  registerRef: (el: HTMLButtonElement | null) => void;
}) {
  return (
    <li>
      <button
        type="button"
        ref={registerRef}
        onClick={() => onSelect(route.routeNumber)}
        aria-current={selected ? 'true' : undefined}
        aria-label={`Route ${route.routeNumber} from ${route.stops[0]} to MLRIT, ${route.stops.length} stops`}
        className={`group flex w-full items-center gap-3 rounded-2xl border px-3.5 py-3 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#16a34a]/50 ${
          selected
            ? 'border-[#16a34a] bg-[#16a34a] text-white shadow-sm'
            : 'border-[#e5e7eb] bg-white hover:border-[#16a34a]/40'
        }`}
      >
        {/* Route number badge */}
        <span
          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-sm font-bold tabular-nums ${
            selected
              ? 'bg-white/15 text-white'
              : 'bg-[#16a34a]/[0.07] text-[#16a34a]'
          }`}
        >
          {String(route.routeNumber).padStart(2, '0')}
        </span>

        <span className="min-w-0 flex-1">
          <span
            className={`block truncate font-sans font-bold ${
              selected ? 'text-white' : 'text-[#14532d]'
            }`}
            style={{ fontSize: '0.88rem' }}
          >
            {route.stops[0]}
          </span>
          <span
            className={`block truncate font-sans text-xs mt-0.5 ${
              selected ? 'text-white/60' : 'text-[#64748b]'
            }`}
          >
            via {viaSummary(route.stops)}
          </span>
        </span>
      </button>
    </li>
  );
}

/* ══════════════════════════════════════ CONTACT CARD ════════════ */

function ContactCard({ label, name, contact }: { label: string; name: string; contact: string }) {
  return (
    <a
      href={`tel:${contact.replace(/\s/g, '')}`}
      className="group flex min-w-0 items-center gap-2.5 rounded-2xl border border-[#e5e7eb] px-3 py-2 transition hover:border-[#16a34a] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#16a34a]/50"
      style={{ textDecoration: 'none' }}
    >
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#16a34a]/10 text-[#16a34a]">
        <Phone className="h-3.5 w-3.5" aria-hidden="true" />
      </span>
      <span className="min-w-0 leading-tight">
        <span className="block text-[10px] font-bold uppercase tracking-wider text-[#64748b]">
          {label}
        </span>
        <span className="block truncate text-sm font-semibold text-[#14532d]">
          {name}
        </span>
        <span className="block text-xs tabular-nums text-[#596d86] group-hover:text-[#16a34a]">
          {contact}
        </span>
      </span>
    </a>
  );
}

/* ══════════════════════════════════════ MAIN COMPONENT ══════════ */

export default function TransportRoutes({ routes }: { routes: BusRoute[] }) {
  const prefersReduced = usePrefersReducedMotion();
  const [query,      setQuery]      = useState('');
  const [selectedNo, setSelectedNo] = useState(routes[0]?.routeNumber ?? 1);
  const detailRef  = useRef<HTMLDivElement>(null);
  const itemRefs   = useRef(new Map<number, HTMLButtonElement>());

  const filtered = query.trim() ? searchRoutes(query) : routes;
  const selected = filtered.find(r => r.routeNumber === selectedNo) ?? filtered[0] ?? routes[0];
  const km       = selected ? routeKm(selected.routeNumber) : undefined;

  useEffect(() => {
    if (filtered.length && !filtered.some(r => r.routeNumber === selectedNo))
      setSelectedNo(filtered[0].routeNumber);
  }, [filtered, selectedNo]);

  useEffect(() => {
    if (!window.matchMedia('(max-width: 1023px)').matches) return;
    detailRef.current?.scrollIntoView({
      behavior: prefersReduced ? 'auto' : 'smooth', block: 'start',
    });
  }, [selectedNo, prefersReduced]);

  const onListKey = (e: KeyboardEvent<HTMLUListElement>) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const i    = filtered.findIndex(r => r.routeNumber === selected?.routeNumber);
    const next = e.key === 'ArrowDown' ? Math.min(i + 1, filtered.length - 1) : Math.max(i - 1, 0);
    const route = filtered[next];
    if (!route) return;
    setSelectedNo(route.routeNumber);
    itemRefs.current.get(route.routeNumber)?.focus();
  };

  return (
    <div className="relative z-10 mx-auto w-full max-w-[1280px] px-4 pb-20 pt-8 sm:px-8 sm:pt-12 lg:px-12">

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">

        {/* ── Route picker sidebar ── */}
        <aside className="lg:col-span-4 lg:sticky lg:top-28 lg:self-start">

          {/* Search input */}
          <label className="relative block" htmlFor="route-search">
            <span className="sr-only">Search routes by area or stop</span>
            <Search
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94a3b8]"
              aria-hidden="true"
            />
            <input
              id="route-search"
              type="search"
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={e => { if (e.key === 'Escape') setQuery(''); }}
              placeholder="Search your area or stop, e.g. Miyapur"
              className="w-full rounded-2xl border border-[#e5e7eb] bg-white py-3 pl-11 pr-4 text-sm text-[#14532d] outline-none transition placeholder:text-[#94a3b8] focus:border-[#16a34a]"
            />
          </label>

          {/* Route count */}
          <p className="mt-3 px-1 text-xs font-semibold uppercase tracking-wider text-[#64748b]">
            <span role="status" aria-live="polite">
              {filtered.length} of {routes.length} routes
            </span>
          </p>

          {/* Route list */}
          <ul
            onKeyDown={onListKey}
            className="mt-2 flex max-h-[420px] flex-col gap-1.5 overflow-y-auto pr-1 lg:max-h-[calc(100vh-15rem)]"
          >
            {filtered.map(route => (
              <RouteRow
                key={route.id}
                route={route}
                selected={route.routeNumber === selected?.routeNumber}
                onSelect={setSelectedNo}
                registerRef={btn => {
                  if (btn) itemRefs.current.set(route.routeNumber, btn);
                  else     itemRefs.current.delete(route.routeNumber);
                }}
              />
            ))}
            {!filtered.length && (
              <li className="px-1 py-3.5 text-sm text-[#64748b]">
                No route stops at &ldquo;{query.trim()}&rdquo;. Try an area name such as Miyapur,
                Uppal or Ameerpet.
              </li>
            )}
          </ul>
        </aside>

        {/* ── Selected route detail ── */}
        {selected && (
          <section
            ref={detailRef}
            className="scroll-mt-24 lg:col-span-8"
            aria-labelledby={`route-${selected.routeNumber}-heading`}
          >
            <div className="rounded-[28px] border border-[#e5e7eb] bg-white p-4 shadow-[0_10px_30px_rgba(0,0,0,0.04)] sm:p-6">

              {/* Route header */}
              <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
                <div className="min-w-0">
                  <p className="text-xs font-bold uppercase tracking-[0.18em] text-[#16a34a]">
                    Route {String(selected.routeNumber).padStart(2, '0')}
                  </p>
                  <h2
                    id={`route-${selected.routeNumber}-heading`}
                    className="mt-1 text-xl font-bold tracking-tight text-[#14532d] sm:text-2xl"
                  >
                    {selected.stops[0]}{' '}
                    <span className="text-[#94a3b8]">→</span>{' '}
                    <span style={{ color: ORANGE }}>MLRIT</span>
                  </h2>
                  <p className="mt-1 text-sm text-[#596d86]">
                    {selected.stops.length} stops
                    {km ? ` · approx. ${Math.round(km)} km by road` : ''}
                  </p>
                </div>

                {/* Contact cards */}
                <div className="grid grid-cols-1 min-[360px]:grid-cols-2 gap-2 sm:flex sm:shrink-0">
                  <ContactCard
                    label="Route Incharge"
                    name={selected.inchargeName}
                    contact={selected.inchargeContact}
                  />
                  <ContactCard
                    label="Driver"
                    name={selected.driverName}
                    contact={selected.driverContact}
                  />
                </div>
              </div>

              {/* Map + controls + stop list */}
              <TransportRouteMap key={selected.routeNumber} route={selected} />

              {/* Disclaimer */}
              <p className="mt-4 flex gap-2 px-1 text-xs leading-relaxed text-[#64748b]">
                <Info className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                The map is an animated preview of the route, not live GPS tracking. Stop positions are
                approximate — for pick-up timings, call the route incharge.
              </p>
            </div>
          </section>
        )}
      </div>

      {/* ── Transport incharges strip ── */}
      <div className="mt-10 border-t border-[#e5e7eb] pt-8 md:mt-14">
        <h2
          className="mb-4 font-sans font-extrabold"
          style={{
            fontSize: 'clamp(1.1rem,2.2vw,1.5rem)',
            letterSpacing: '-0.02em',
            color: GREEN_DARK,
          }}
        >
          Transport Incharges
        </h2>
        <div className="flex flex-wrap gap-3">
          {[
            { name: 'Mr. J Pradeep', phone: '97039 95722' },
            { name: 'Mr. Hanmandhulu', phone: '91604 04652' },
          ].map(({ name, phone }) => (
            <ContactCard
              key={name}
              label="Transport Incharge"
              name={name}
              contact={phone}
            />
          ))}
        </div>
        <p className="mt-5 text-xs text-[#94a3b8]">
          Routes and contacts verified from mlrit.ac.in/campus-life/transport-facility/ ·
          Confirm current details with the transport office.
        </p>
      </div>
    </div>
  );
}
