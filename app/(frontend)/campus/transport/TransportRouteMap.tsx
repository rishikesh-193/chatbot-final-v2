'use client';

import { useEffect, useRef, useState } from 'react';
import type { BusRoute } from '@/lib/transport-routes';
import { ROUTE_PATHS, STOP_POINTS, CAMPUS } from '@/lib/transport-geo';
import { Locate, Compass, Map as MapIcon, Play, Pause, RotateCcw } from 'lucide-react';

/* ── reduced-motion (exported for TransportRoutes.tsx) ── */
export function usePrefersReducedMotion() {
  const [r, setR] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const sync = () => setR(mq.matches);
    sync();
    mq.addEventListener('change', sync);
    return () => mq.removeEventListener('change', sync);
  }, []);
  return r;
}

/* ── constants ── */
const TRIP_SECONDS = 90;
const SPEEDS       = [1, 2, 5, 10] as const;
type Speed      = (typeof SPEEDS)[number];
type CameraMode = 'follow' | 'free' | 'overview';
const CAMERA_EASE = 0.08;
const ROTATE_EASE = 0.03;
const FOLLOW_ZOOM = 14.2;
const FIT_PADDING = 50;
const followZoom  = (s: number) => FOLLOW_ZOOM - Math.log2(s) * 0.75;

/* ── route colors ── */
const BASE_COLOR     = 'rgba(234,88,12,0.25)';   /* orange-600 faded */
const PROGRESS_COLOR = '#ea580c';                 /* orange-600 */
const LABEL_COLOR    = '#9a3412';                 /* orange-800 */
const HALO_COLOR     = '#ffffff';

/* ════════════════════════════════════════════════════════
   INLINE GEOMETRY — no external deps, no bundle issues
   All coords are [lng, lat] (MapLibre convention)
   ════════════════════════════════════════════════════════ */

const R = 6371; // earth radius km

function toRad(d: number) { return (d * Math.PI) / 180; }

/** Haversine distance in km between two [lng,lat] points */
function distKm(a: [number,number], b: [number,number]): number {
  const dLat = toRad(b[1] - a[1]);
  const dLng = toRad(b[0] - a[0]);
  const h = Math.sin(dLat/2)**2 + Math.cos(toRad(a[1]))*Math.cos(toRad(b[1]))*Math.sin(dLng/2)**2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

/** Total length of a polyline in km */
function lineLength(coords: [number,number][]): number {
  let len = 0;
  for (let i = 1; i < coords.length; i++) len += distKm(coords[i-1], coords[i]);
  return len;
}

/** Interpolated [lng,lat] at distance `km` along the polyline */
function along(coords: [number,number][], km: number): [number,number] {
  if (km <= 0) return coords[0];
  let acc = 0;
  for (let i = 1; i < coords.length; i++) {
    const seg = distKm(coords[i-1], coords[i]);
    if (acc + seg >= km) {
      const t = (km - acc) / seg;
      return [
        coords[i-1][0] + (coords[i][0] - coords[i-1][0]) * t,
        coords[i-1][1] + (coords[i][1] - coords[i-1][1]) * t,
      ];
    }
    acc += seg;
  }
  return coords[coords.length - 1];
}

/** Compass bearing (degrees) from point a to point b, both [lng,lat] */
function bearing(a: [number,number], b: [number,number]): number {
  const lat1 = toRad(a[1]), lat2 = toRad(b[1]);
  const dLng  = toRad(b[0] - a[0]);
  const y = Math.sin(dLng) * Math.cos(lat2);
  const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLng);
  return (Math.atan2(y, x) * 180) / Math.PI;
}

/** Distance in km from point p to its closest point on segment [a,b].
 *  Returns { distKm, t } where t∈[0,1] is the parametric position on the segment. */
function pointToSegment(p: [number,number], a: [number,number], b: [number,number]) {
  const ax = (b[0]-a[0]) * Math.cos(toRad((a[1]+b[1])/2)) * 111.32;
  const ay = (b[1]-a[1]) * 110.574;
  const px = (p[0]-a[0]) * Math.cos(toRad((a[1]+p[1])/2)) * 111.32;
  const py = (p[1]-a[1]) * 110.574;
  const len2 = ax*ax + ay*ay;
  const t = len2 === 0 ? 0 : Math.max(0, Math.min(1, (px*ax + py*ay) / len2));
  const dx = px - ax*t, dy = py - ay*t;
  return { dist: Math.sqrt(dx*dx + dy*dy), t };
}

/** km along polyline at which point p is closest */
function nearestKm(coords: [number,number][], p: [number,number]): number {
  let bestDist = Infinity, bestKm = 0, acc = 0;
  for (let i = 1; i < coords.length; i++) {
    const seg = distKm(coords[i-1], coords[i]);
    const { dist, t } = pointToSegment(p, coords[i-1], coords[i]);
    if (dist < bestDist) { bestDist = dist; bestKm = acc + seg * t; }
    acc += seg;
  }
  return bestKm;
}

/* ── coord helpers ── */
function toLngLat(c: [number,number]): [number,number] { return [c[1], c[0]]; }

function getCoords(routeNumber: number): [number,number][] {
  const p = ROUTE_PATHS[routeNumber];
  return p && p.length >= 2 ? p.map(toLngLat) : [];
}

function stopLL(name: string): [number,number] | null {
  const pt = STOP_POINTS[name] ?? (name === 'MLRIT' ? CAMPUS : null);
  return pt ? [pt[1], pt[0]] : null;
}

/* ── lerp helpers ── */
function lerp(a: number, b: number, t: number) { return a + (b - a) * t; }
function lerpBearing(a: number, b: number, t: number) {
  return a + (((b - a) % 360 + 540) % 360 - 180) * t;
}

/* ── geometry cache (built once per route in useEffect) ── */
interface GeoCache {
  coords:  [number,number][];
  totalKm: number;
  stopKm:  number[];
  stopPos: [number,number][];
  bounds:  [[number,number],[number,number]];
}

function buildGeo(route: BusRoute): GeoCache | null {
  const coords = getCoords(route.routeNumber);
  if (coords.length < 2) return null;

  const totalKm = lineLength(coords);

  /* stop km: find nearest km along route for each stop, monotonically increasing */
  let prev = 0;
  const stopKm = route.stops.map((name, i) => {
    if (i === route.stops.length - 1) return totalKm; // last stop = end
    const ll = stopLL(name);
    if (!ll) return prev;
    const km = nearestKm(coords, ll);
    prev = Math.max(prev, km);
    return prev;
  });

  /* display position: use STOP_POINTS when available, else interpolate */
  const stopPos: [number,number][] = route.stops.map((name, i) =>
    stopLL(name) ?? along(coords, stopKm[i])
  );

  const lngs = coords.map(c => c[0]);
  const lats  = coords.map(c => c[1]);
  const bounds: [[number,number],[number,number]] = [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];

  return { coords, totalKm, stopKm, stopPos, bounds };
}

/* ═══════════════════════════════════════════════════════════════════════
   COMPONENT
   ═══════════════════════════════════════════════════════════════════════ */
export default function TransportRouteMap({ route }: { route: BusRoute }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef       = useRef<import('maplibre-gl').Map | null>(null);
  const busRef       = useRef<import('@/lib/busLayer').BusLayerHandle | null>(null);
  const geoRef       = useRef<GeoCache | null>(null);
  const rafRef       = useRef<number>(0);
  const mapReady     = useRef(false);
  const userMoving   = useRef(false);

  const progressRef  = useRef(0);
  const speedRef     = useRef<Speed>(1);
  const cameraRef    = useRef<CameraMode>('overview');

  const camZoom      = useRef(10);
  const camPitch     = useRef(0);
  const camBearing   = useRef(0);
  const lastBusPos   = useRef<[number,number] | null>(null);

  const [loaded,   setLoaded]   = useState(false);
  const [errored,  setErrored]  = useState(false);
  const [playing,  setPlaying]  = useState(false);
  const [speed,    setSpeed]    = useState<Speed>(1);
  const [camera,   setCamera]   = useState<CameraMode>('overview');
  const [progress, setProgress] = useState(0);

  /* ── init map ── */
  useEffect(() => {
    if (!containerRef.current) return;
    let cancelled = false;

    /* Build geometry synchronously — pure math, no external deps */
    const geo = buildGeo(route);
    if (!geo) { setErrored(true); return; }
    geoRef.current = geo;

    async function initMap() {
      /* Load maplibre + busLayer in parallel */
      const [maplibre, { createBusLayer }] = await Promise.all([
        import('maplibre-gl'),
        import('@/lib/busLayer'),
      ]);

      if (cancelled) return;

      /* Worker served from public/ — copied from node_modules at build time */
      try { maplibre.setWorkerUrl('/maplibre-worker.mjs'); } catch { /* already set */ }

      const map = new maplibre.Map({
        container: containerRef.current!,
        style: 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json',
        bounds: geo.bounds,
        fitBoundsOptions: { padding: FIT_PADDING },
        attributionControl: { compact: true },
        cooperativeGestures: true,
      });
      mapRef.current = map;

      map.addControl(new maplibre.NavigationControl(), 'top-right');

      map.on('dragstart', () => {
        userMoving.current = true;
        if (cameraRef.current === 'follow') {
          cameraRef.current = 'free';
          setCamera('free');
        }
      });
      map.on('dragend', () => { userMoving.current = false; });

      map.on('load', () => {
        if (cancelled) return;

        /* route line — lineMetrics: true is required for line-gradient */
        map.addSource('route', {
          type: 'geojson',
          lineMetrics: true,
          data: {
            type: 'Feature',
            geometry: { type: 'LineString', coordinates: geo.coords },
            properties: {},
          },
        });

        map.addLayer({
          id: 'route',
          type: 'line',
          source: 'route',
          layout: { 'line-join': 'round', 'line-cap': 'round' },
          paint: {
            'line-width': ['interpolate', ['linear'], ['zoom'], 10, 3.5, 15, 6],
            'line-gradient': ['step', ['line-progress'], PROGRESS_COLOR, 1e-6, BASE_COLOR] as never,
          },
        });

        /* stops */
        map.addSource('stops', {
          type: 'geojson',
          data: {
            type: 'FeatureCollection',
            features: route.stops.map((name, i) => ({
              type: 'Feature' as const,
              id: i,
              properties: { name, no: String(i + 1) },
              geometry: { type: 'Point' as const, coordinates: geo.stopPos[i] },
            })),
          },
        });

        map.addLayer({
          id: 'stop-dots',
          type: 'circle',
          source: 'stops',
          paint: {
            'circle-radius':       ['match', ['feature-state', 'status'], 'current', 13, 10] as never,
            'circle-color':        ['match', ['feature-state', 'status'], 'passed', '#ea580c', 'current', '#c2410c', '#ffffff'] as never,
            'circle-stroke-color': ['match', ['feature-state', 'status'], 'current', '#fdba74', '#ea580c'] as never,
            'circle-stroke-width': ['match', ['feature-state', 'status'], 'current', 3, 2] as never,
          },
        });

        map.addLayer({
          id: 'stop-numbers',
          type: 'symbol',
          source: 'stops',
          layout: {
            'text-field': ['get', 'no'],
            'text-font': ['Open Sans Bold', 'Arial Unicode MS Bold'],
            'text-size': 10,
            'text-allow-overlap': true,
            'text-padding': 7,
          },
          paint: {
            'text-color': ['match', ['feature-state', 'status'], 'passed', '#ffffff', 'current', '#ffffff', '#ea580c'] as never,
          },
        });

        map.addLayer(
          {
            id: 'stop-names',
            type: 'symbol',
            source: 'stops',
            layout: {
              'text-field': ['get', 'name'],
              'text-font': ['Open Sans Regular', 'Arial Unicode MS Regular'],
              'text-size': ['interpolate', ['linear'], ['zoom'], 10, 11, 15, 13] as never,
              'text-variable-anchor': ['left', 'right', 'top', 'bottom'],
              'text-radial-offset': 1.3,
              'text-justify': 'auto',
              'text-max-width': 9,
              'text-padding': 4,
            },
            paint: {
              'text-color': LABEL_COLOR,
              'text-halo-color': HALO_COLOR,
              'text-halo-width': 1.6,
            },
          },
          'stop-numbers',
        );

        /* 3-D bus */
        const bus = createBusLayer('bus-3d', 1);
        busRef.current = bus;
        map.addLayer(bus.layer);

        const initBearing = bearing(geo.coords[0], geo.coords[Math.min(1, geo.coords.length - 1)]);
        bus.setPosition(geo.coords[0], initBearing, true);

        route.stops.forEach((_, i) => {
          try { map.setFeatureState({ source: 'stops', id: i }, { status: 'upcoming' }); } catch {}
        });
        try { map.setFeatureState({ source: 'stops', id: 0 }, { status: 'current' }); } catch {}

        map.on('click', 'stop-dots', e => {
          const idx = Number(e.features?.[0]?.id ?? -1);
          if (idx >= 0) handleJumpToStop(idx);
        });
        map.on('mouseenter', 'stop-dots', () => { map.getCanvas().style.cursor = 'pointer'; });
        map.on('mouseleave', 'stop-dots', () => { map.getCanvas().style.cursor = ''; });

        mapReady.current = true;
        setLoaded(true);
      });

      map.on('error', e => console.error('[map]', e.error));
    }

    initMap().catch(err => {
      console.error('[transport map] init failed:', err);
      if (!cancelled) setErrored(true);
    });

    return () => {
      cancelled = true;
      cancelAnimationFrame(rafRef.current);
      mapRef.current?.remove();
      mapRef.current  = null;
      busRef.current  = null;
      geoRef.current  = null;
      mapReady.current = false;
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [route.routeNumber]);

  /* ── jump to stop ── */
  function handleJumpToStop(idx: number) {
    const geo = geoRef.current;
    if (!geo) return;
    const km = geo.stopKm[idx] ?? 0;
    const p  = km / geo.totalKm;
    progressRef.current = p;
    setProgress(p);
    if (cameraRef.current !== 'free') {
      mapRef.current?.easeTo({ center: geo.stopPos[idx], zoom: followZoom(speedRef.current), pitch: 45, duration: 600 });
    }
  }

  /* ── rAF animation loop ── */
  useEffect(() => {
    if (!loaded) return;
    speedRef.current  = speed;
    cameraRef.current = camera;

    if (!playing) {
      cancelAnimationFrame(rafRef.current);
      /* ease to bus when paused in follow mode */
      const geo = geoRef.current;
      const map = mapRef.current;
      if (geo && map && camera === 'follow') {
        const km  = progressRef.current * geo.totalKm;
        const pos = along(geo.coords, km);
        const spd = speedRef.current;
        const vb  = bearing(along(geo.coords, Math.max(0, km - 0.08 * Math.sqrt(spd))),
                            along(geo.coords, Math.min(geo.totalKm, km + 0.35 * Math.sqrt(spd))));
        map.easeTo({ center: pos, zoom: followZoom(spd), pitch: 45, bearing: vb, duration: 600 });
      }
      return;
    }

    let last: number | null = null;

    const tick = (t: number) => {
      const dt   = last == null ? 0 : (t - last) / 1000;
      last = t;
      const next = Math.min(1, progressRef.current + (dt * speedRef.current) / TRIP_SECONDS);
      progressRef.current = next;
      setProgress(next);

      if (next >= 1) { setPlaying(false); return; }

      const geo = geoRef.current;
      const map = mapRef.current;
      const bus = busRef.current;
      if (!geo || !map || !bus || !mapReady.current) {
        rafRef.current = requestAnimationFrame(tick);
        return;
      }

      const spd = speedRef.current;
      const km  = next * geo.totalKm;
      const lookBack  = Math.max(0.04, 0.02  * Math.sqrt(spd));
      const lookAhead = Math.max(0.05, 0.035 * Math.sqrt(spd));

      const pos = along(geo.coords, km);
      const hdg = bearing(along(geo.coords, Math.max(0, km - lookBack)),
                          along(geo.coords, Math.min(geo.totalKm, km + lookAhead)));

      bus.setPosition(pos, hdg);
      bus.setSpeed(spd);

      /* trail gradient */
      try {
        map.setPaintProperty('route', 'line-gradient',
          ['step', ['line-progress'], PROGRESS_COLOR, Math.max(next, 1e-6), BASE_COLOR] as never);
      } catch {}

      /* stop badges */
      for (let i = 0; i < geo.stopKm.length; i++) {
        const st = km + 1e-6 >= (geo.stopKm[i+1] ?? geo.totalKm) ? 'passed'
                 : km + 1e-6 >= geo.stopKm[i]                     ? 'current'
                 :                                                    'upcoming';
        try { map.setFeatureState({ source: 'stops', id: i }, { status: st }); } catch {}
      }

      /* camera follow */
      if (cameraRef.current === 'follow' && !userMoving.current) {
        const vb = bearing(along(geo.coords, Math.max(0, km - 0.08 * Math.sqrt(spd))),
                           along(geo.coords, Math.min(geo.totalKm, km + 0.35 * Math.sqrt(spd))));
        const curC = map.getCenter();
        const ref  = lastBusPos.current ?? pos;
        lastBusPos.current = pos;
        const k = 1 - CAMERA_EASE;

        camZoom.current    = lerp(camZoom.current,    followZoom(spd), CAMERA_EASE);
        camPitch.current   = lerp(camPitch.current,   45,              CAMERA_EASE);
        camBearing.current = lerpBearing(camBearing.current, vb, ROTATE_EASE);

        map.jumpTo({
          center:  [pos[0] + (curC.lng - ref[0]) * k, pos[1] + (curC.lat - ref[1]) * k],
          zoom:    camZoom.current,
          pitch:   camPitch.current,
          bearing: camBearing.current,
        });
      }

      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafRef.current);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, speed, camera, loaded]);

  /* ── handlers ── */
  const togglePlay = () => {
    if (progress >= 1) { progressRef.current = 0; setProgress(0); }
    if (!playing && cameraRef.current === 'overview') {
      cameraRef.current = 'follow';
      setCamera('follow');
      const map = mapRef.current;
      if (map) {
        camZoom.current    = map.getZoom();
        camPitch.current   = map.getPitch();
        camBearing.current = map.getBearing();
        lastBusPos.current = null;
      }
    }
    setPlaying(p => !p);
  };

  const handleRestart = () => {
    progressRef.current = 0;
    setProgress(0);
    if (cameraRef.current === 'overview') { cameraRef.current = 'follow'; setCamera('follow'); }
    setPlaying(true);
  };

  const handleScrub = (e: React.ChangeEvent<HTMLInputElement>) => {
    const frac = Number(e.target.value) / 1000;
    progressRef.current = frac;
    setProgress(frac);
  };

  const cycleSpeed = () => {
    const next = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length];
    speedRef.current = next;
    setSpeed(next);
    busRef.current?.setSpeed(next);
  };

  const switchCamera = (mode: CameraMode) => {
    cameraRef.current = mode;
    setCamera(mode);
    const map = mapRef.current;
    const geo = geoRef.current;
    if (!map || !mapReady.current) return;
    if (mode === 'overview' && geo) {
      map.fitBounds(geo.bounds, { padding: FIT_PADDING, pitch: 0, bearing: 0, duration: 800 });
      camPitch.current = 0; camBearing.current = 0;
    } else if (mode === 'follow') {
      camZoom.current    = map.getZoom();
      camPitch.current   = map.getPitch();
      camBearing.current = map.getBearing();
      lastBusPos.current = null;
    }
  };

  /* ── derived state ── */
  const geo = geoRef.current;
  const km  = progress * (geo?.totalKm ?? 1);
  const currentStopIdx = geo
    ? geo.stopKm.reduce((cur, d, i) => (km + 1e-6 >= d ? i : cur), 0)
    : 0;
  const isFirst   = currentStopIdx === 0 && progress < 0.01;
  const isLast    = progress >= 1;
  const stopLabel = isLast ? 'Arrived' : isFirst ? 'Starts at' : 'Passed';
  const stopName  = route.stops[currentStopIdx] ?? route.stops[0];

  const getStatus = (i: number): 'passed' | 'current' | 'upcoming' => {
    if (!geo) return i === 0 ? 'current' : 'upcoming';
    const nextKm = geo.stopKm[i + 1] ?? geo.totalKm;
    return km + 1e-6 >= nextKm   ? 'passed'
         : km + 1e-6 >= geo.stopKm[i] ? 'current'
         :                              'upcoming';
  };

  /* ══════════════════════════════ JSX ═══════════════════════════════ */
  return (
    <>
      <div className="relative mt-5 h-[420px] overflow-hidden rounded-2xl sm:h-[520px]">
        <div ref={containerRef} className="absolute inset-0" />

        {!loaded && !errored && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#f8fafc]">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-[#ea580c] border-t-transparent" />
          </div>
        )}

        {errored && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#f8fafc] text-sm text-[#64748b]">
            Map unavailable for this route.
          </div>
        )}

        {/* current-stop overlay */}
        {loaded && (
          <div className="pointer-events-none absolute left-3 top-16 z-10">
            <div className="rounded-xl bg-white/90 px-3 py-1.5 shadow-sm backdrop-blur-sm">
              <p className="text-[10px] font-bold uppercase tracking-wider text-[#64748b]">{stopLabel}</p>
              <p className="text-sm font-semibold text-[#9a3412]">{stopName}</p>
            </div>
          </div>
        )}

        {/* camera pill */}
        {loaded && (
          <div className="pointer-events-auto absolute left-3 top-3 z-10 flex overflow-hidden rounded-xl border border-[#e5e7eb] bg-white shadow-sm">
            {([['follow','Follow',Locate],['free','Free',Compass],['overview','Overview',MapIcon]] as const).map(
              ([mode, label, Icon], mi) => (
                <button key={mode} type="button" onClick={() => switchCamera(mode)}
                  className={`flex items-center gap-1.5 px-3 py-2 text-xs font-semibold transition ${mi > 0 ? 'border-l border-[#e5e7eb]' : ''} ${camera === mode ? 'bg-[#ea580c] text-white' : 'text-[#64748b] hover:bg-[#f1f5f9]'}`}>
                  <Icon className="h-3.5 w-3.5" aria-hidden />
                  {label}
                </button>
              )
            )}
          </div>
        )}

        {/* playback controls */}
        {loaded && (
          <div className="pointer-events-auto absolute bottom-3 left-3 right-3 z-10">
            <div className="flex items-center gap-2 rounded-2xl border border-[#e5e7eb] bg-white/90 px-3 py-2 shadow-sm backdrop-blur-sm">
              <button type="button" onClick={handleRestart} title="Restart"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[#64748b] transition hover:bg-[#f1f5f9] hover:text-[#ea580c]">
                <RotateCcw className="h-4 w-4" />
              </button>
              <button type="button" onClick={togglePlay} title={playing ? 'Pause' : 'Play'}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#ea580c] text-white shadow transition hover:bg-[#c2410c]">
                {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4 translate-x-px" />}
              </button>
              <input type="range" min={0} max={1000} value={Math.round(progress * 1000)}
                onChange={handleScrub} aria-label="Route progress"
                className="h-1.5 flex-1 cursor-pointer accent-[#ea580c]" />
              <button type="button" onClick={cycleSpeed} title="Change speed"
                className="flex h-8 shrink-0 items-center justify-center rounded-full border border-[#e5e7eb] px-3 text-xs font-bold tabular-nums text-[#ea580c] transition hover:border-[#ea580c]">
                {speed}×
              </button>
            </div>
          </div>
        )}
      </div>

      {/* stop list */}
      <ol className="mt-4 grid grid-cols-1 gap-1 sm:grid-cols-2 xl:grid-cols-3">
        {route.stops.map((name, i) => {
          const st = getStatus(i);
          return (
            <li key={`${name}-${i}`}>
              <button type="button" onClick={() => handleJumpToStop(i)}
                className="group flex w-full items-center gap-2.5 rounded-xl border border-transparent px-3 py-2 text-left text-sm transition hover:border-[#e5e7eb] hover:bg-slate-50">
                <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${st==='current'?'bg-[#c2410c] text-white':st==='passed'?'bg-[#ea580c] text-white':'bg-[#e5e7eb] text-[#64748b]'}`}>
                  {i + 1}
                </span>
                <span className={`min-w-0 flex-1 truncate font-medium ${st==='current'?'text-[#c2410c]':st==='passed'?'text-[#ea580c]':'text-[#64748b]'}`}>
                  {name}
                </span>
                {st === 'current' && (
                  <span className="ml-auto shrink-0 text-[10px] font-bold uppercase tracking-wider text-[#c2410c]">Now</span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </>
  );
}
