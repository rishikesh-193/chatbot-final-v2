'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { DEFAULT_BROCHURE } from '@/lib/content/documents-shared';
import Link from 'next/link';
import { motion, AnimatePresence, useReducedMotion, MotionConfig } from 'framer-motion';
import {
  X,
  Send,
  User,
  Loader2,
  Maximize2,
  Minimize2,
  Minus,
  RefreshCw,
  ChevronDown,
} from 'lucide-react';
import { cn } from '@/lib/utils';

// ─── Types ───────────────────────────────────────────────────────────────────

type EntityLink = { label: string; url: string };

type SyllabusOption = {
  label: string;
  value: string;
  message: string;
};

type SyllabusCourseItem = {
  code: string;
  title: string;
  pdf?: string;
};

type SyllabusUI = {
  step: 'regulation' | 'department' | 'semester' | 'result' | 'prompt';
  step_number: number;
  title: string;
  selected: {
    regulation?: string | null;
    department?: string | null;
    year?: number | null;
    sem?: number | null;
  };
  options?: SyllabusOption[];
  complete_pdf?: { label: string; url: string } | null;
  syllabus_page_url?: string | null;
  courses?: SyllabusCourseItem[];
};

type ClubOption = {
  label: string;
  message: string;
  category?: string;
  url?: string;
};

type ClubsUI = {
  mode: 'detail' | 'directory';
  club_id?: string | null;
  club_name?: string | null;
  join_url?: string | null;
  category?: string | null;
  options?: ClubOption[];
};

type ChatSource = {
  source?: string;
  file?: string;
  page?: number;
  url?: string;
  source_type?: string;
  fetched_at?: string;
  verified_live?: boolean;
};

type Message = {
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  navigation_target?: string;
  navigation_url?: string;
  sources?: ChatSource[];
  isError?: boolean;
  entities?: EntityLink[];
  syllabus_ui?: SyllabusUI | null;
  clubs_ui?: ClubsUI | null;
};

type ConnectionStatus = 'idle' | 'connecting' | 'online' | 'offline';

// ─── Constants ───────────────────────────────────────────────────────────────

const rawChatbotEnvUrl =
  process.env.NEXT_PUBLIC_CHATBOT_URL ||
  process.env.NEXT_PUBLIC_CHATBOT_API_URL ||
  (process.env.NODE_ENV === 'production' ? '/chatbot-api' : 'http://127.0.0.1:8001');

const CHATBOT_URL = rawChatbotEnvUrl.trim().replace(/\/+$/, '');

const PROMO_DISMISSED_KEY = 'mlrit_chat_promo_dismissed';

const LAUNCHER_MESSAGES = [
  {
    headline: 'Have any doubts? Ask me!',
    subtext: 'Admissions, academics and campus life.',
  },
  {
    headline: 'Need help finding something?',
    subtext: "I'm here to guide you.",
  },
  {
    headline: 'Explore MLRIT with me!',
    subtext: 'Courses, placements and more.',
  },
];

const WELCOME_MESSAGE: Message = {
  role: 'assistant',
  content:
    "Hi there! Welcome to MLRIT. I'm here to help you with admissions, academics, placements, campus life and more. What would you like to know?",
  timestamp: new Date(),
};


const DEPARTMENT_SLUGS = [
  'cse', 'cse-cs', 'cse-ds', 'aiml', 'ece', 'eee', 'it', 'csit',
  'mechanical', 'aeronautical', 'mba', 'hs',
];

const PAGE_LINK_PHRASES: Record<string, { label: string; sentence: (l: string) => string }> = {
  admissions: { label: 'Admissions page', sentence: (l) => `You can visit the ${l} for complete admission details.` },
  placements: { label: 'Placements page', sentence: (l) => `Explore the ${l} for placement records and recruiters.` },
  academics: { label: 'Academics page', sentence: (l) => `See the ${l} for curriculum and program details.` },
  examinations: { label: 'Examinations page', sentence: (l) => `Visit the ${l} for exam schedules, regulations and circulars.` },
  contact: { label: 'Contact page', sentence: (l) => `You can reach the institute via the ${l}.` },
  research: { label: 'Research page', sentence: (l) => `Explore the ${l} for ongoing projects, labs and publications.` },
  chronicles: { label: 'Chronicles page', sentence: (l) => `Read campus news and updates on the ${l}.` },
  faculty: { label: 'Faculty directory', sentence: (l) => `Browse profiles on the ${l}.` },
  departments: { label: 'Departments page', sentence: (l) => `Explore all branches on the ${l}.` },
  clubs: { label: 'Clubs page', sentence: (l) => `Discover student societies on the ${l}.` },
  hostel: { label: 'Hostels page', sentence: (l) => `Read more about accommodation on the ${l}.` },
  transport: { label: 'Transport page', sentence: (l) => `Check bus routes and details on the ${l}.` },
  library: { label: 'Library page', sentence: (l) => `Visit the ${l} for resources and timings.` },
  'student-life': { label: 'Campus Facilities page', sentence: (l) => `Explore student amenities on the ${l}.` },
  policies: { label: 'Admissions Policies page', sentence: (l) => `Read official guidelines on the ${l}.` },
  'mandatory-disclosures': { label: 'Mandatory Disclosures page', sentence: (l) => `View statutory disclosures on the ${l}.` },
  'citizen-charter': { label: 'Examination Citizen Charter', sentence: (l) => `Check examination services on the ${l}.` },
  committees: { label: 'Internal Governance & Committees page', sentence: (l) => `Explore institutional governance on the ${l}.` },
  'anti-ragging': { label: 'Anti-Ragging Committee Circular', sentence: (l) => `View the official ${l}.` },
  'sc-st': { label: 'SC-ST Committee Circular', sentence: (l) => `View the official ${l}.` },
  icc: { label: 'Internal Complaints Committee (ICC) document', sentence: (l) => `View the official ${l}.` },
  'women-cell': { label: 'Women Empowerment Cell Circular', sentence: (l) => `View the official ${l}.` },
  'student-counsellor': { label: 'Student Counsellor Committee Circular', sentence: (l) => `View the official ${l}.` },
  iic: { label: 'Institution Industry Cell Circular', sentence: (l) => `View the official ${l}.` },
  rti: { label: 'RTI Committee Circular', sentence: (l) => `View the official ${l}.` },
  grievance: { label: 'MLRIT Grievance Portal', sentence: (l) => `Submit or track grievances via the ${l}.` },
  instagram: { label: 'official Instagram page', sentence: (l) => `Follow MLRIT on its ${l}.` },
  linkedin: { label: 'official LinkedIn page', sentence: (l) => `Connect with MLRIT on its ${l}.` },
  facebook: { label: 'official Facebook page', sentence: (l) => `Follow MLRIT on its ${l}.` },
  youtube: { label: 'official YouTube channel', sentence: (l) => `Subscribe to MLRIT on its ${l}.` },
  twitter: { label: 'official X (Twitter) page', sentence: (l) => `Follow MLRIT on its ${l}.` },
  x: { label: 'official X.com page', sentence: (l) => `Follow MLRIT on its ${l}.` },
  brochure: { label: 'MLRIT Official Brochure PDF', sentence: (l) => `Download the ${l}.` },
  campushub: { label: 'CampusHub Portal', sentence: (l) => `Access student services on the ${l}.` },
  lms: { label: 'LMS Portal', sentence: (l) => `Log in to the ${l}.` },
  'exam-portal': { label: 'Exam Portal', sentence: (l) => `Check examination updates on the ${l}.` },
  obe: { label: 'OBE Portal', sentence: (l) => `Access Outcome-Based Education resources on the ${l}.` },
  'naac-ssr': { label: 'NAAC SSR Portal', sentence: (l) => `View accreditation records on the ${l}.` },
  about: { label: 'About MLRIT page', sentence: (l) => `Learn more on the ${l}.` },
  legacy: { label: 'MLRIT Legacy page', sentence: (l) => `Read our founding story on the ${l}.` },
  'internal-governance': { label: 'Internal Governance page', sentence: (l) => `View statutory bodies on the ${l}.` },
  governance: { label: 'Internal Governance page', sentence: (l) => `View statutory bodies on the ${l}.` },
  rankings: { label: 'Rankings & Awards page', sentence: (l) => `View institutional recognitions on the ${l}.` },
  facilities: { label: 'Campus Facilities page', sentence: (l) => `Explore amenities on the ${l}.` },
  iqac: { label: 'IQAC page', sentence: (l) => `See quality assurance details on the ${l}.` },
  naac: { label: 'NAAC Accreditation page', sentence: (l) => `View accreditation records on the ${l}.` },
  nba: { label: 'NBA Accreditation page', sentence: (l) => `View program accreditation on the ${l}.` },
  nirf: { label: 'NIRF Rankings page', sentence: (l) => `Check ranking details on the ${l}.` },
  fees: { label: 'Fee Structure page', sentence: (l) => `Visit the ${l} for official fee details.` },
  eligibility: { label: 'Admissions Eligibility page', sentence: (l) => `Check qualifying requirements on the ${l}.` },
  'b-category': { label: 'B-Category Admissions page', sentence: (l) => `See management quota details on the ${l}.` },
  counselling: { label: 'Counselling page', sentence: (l) => `View seat allotment steps on the ${l}.` },
  'how-to-apply': { label: 'How to Apply page', sentence: (l) => `Follow admission instructions on the ${l}.` },
  'placement-statistics': { label: 'Placement Statistics page', sentence: (l) => `Explore batch-wise placement numbers on the ${l}.` },
  recruiters: { label: 'Recruiters page', sentence: (l) => `See visiting companies on the ${l}.` },
  certifications: { label: 'Global Certifications page', sentence: (l) => `Explore industry academies on the ${l}.` },
  mous: { label: 'MoUs & Partnerships page', sentence: (l) => `View corporate collaborations on the ${l}.` },
  timetable: { label: 'Examinations Timetable page', sentence: (l) => `Check exam schedules on the ${l}.` },
  syllabus: { label: 'Syllabus page', sentence: (l) => `Browse curriculum documents on the ${l}.` },
  regulations: { label: 'Academic Regulations page', sentence: (l) => `Read academic guidelines on the ${l}.` },
  results: { label: 'Exam Fee & Results page', sentence: (l) => `Check examination notices on the ${l}.` },
  ug: { label: 'Undergraduate Departments page', sentence: (l) => `Explore B.Tech programmes on the ${l}.` },
  pg: { label: 'Postgraduate Programmes page', sentence: (l) => `Explore M.Tech and MBA programmes on the ${l}.` },
  scholarships: { label: 'Scholarships page', sentence: (l) => `Check eligibility and schemes on the ${l}.` },
  sports: { label: 'Sports Facilities page', sentence: (l) => `Explore athletic facilities on the ${l}.` },
  events: { label: 'Campus Events page', sentence: (l) => `See fests and activities on the ${l}.` },
  publications: { label: 'Research Publications page', sentence: (l) => `Browse faculty publications on the ${l}.` },
};

function isExternalOrAsset(href: string): boolean {
  if (/^https?:\/\//.test(href)) return true;
  const path = href.split('#')[0].split('?')[0];
  return /\.[a-z0-9]{2,5}$/i.test(path);
}

export function isSafeUrl(href: string): boolean {
  if (!href || typeof href !== 'string') return false;
  const trimmed = href.trim();
  if (!trimmed) return false;
  if (/[\x00-\x1f\x7f]/.test(trimmed)) return false;
  if (/^(javascript|data|vbscript|file|blob|about|chrome|intent):/i.test(trimmed)) return false;
  if (trimmed.startsWith('//')) return false;
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) {
    if (/[\s\\]/.test(trimmed)) return false;
    return true;
  }
  if (trimmed.startsWith('#') || trimmed.startsWith('?')) {
    return !/[\s]/.test(trimmed);
  }
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return Boolean(parsed.hostname && parsed.hostname.length > 0);
    }
    return false;
  } catch {
    return false;
  }
}

function SmartLink({ href, className, children }: { href: string; className?: string; children: React.ReactNode }) {
  if (!isSafeUrl(href)) return <span className={className}>{children}</span>;
  if (isExternalOrAsset(href)) {
    return <a href={href} target="_blank" rel="noopener noreferrer" className={className}>{children}</a>;
  }
  return <Link href={href} className={className}>{children}</Link>;
}

const TITLE_CASE_ACRONYMS = new Set(['naac', 'nirf', 'iqac', 'nba', 'mlrit', 'ug', 'pg', 'cse', 'ece', 'eee', 'aiml', 'mba']);

function toTitleCase(target: string): string {
  return target
    .split(/[-\s]+/)
    .map((w) => (TITLE_CASE_ACRONYMS.has(w) ? w.toUpperCase() : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(' ');
}

function getInlineDestinationDescription(msg: Message): { label: string; href: string; prefix?: string } | null {
  const url = msg.navigation_url?.trim();
  if (!url || !isSafeUrl(url)) return null;
  const target = msg.navigation_target?.toLowerCase() ?? '';
  if (msg.content.includes(`(${url})`)) return null;
  if (url.includes('#all-faculty')) {
    return { label: `${toTitleCase(target)} faculty directory`, href: url, prefix: 'You can browse the ' };
  }
  if (url.startsWith('/campus/clubs/')) {
    const clubLabel = msg.clubs_ui?.club_name ? `${msg.clubs_ui.club_name} page` : 'club page';
    return { label: clubLabel, href: url, prefix: 'You can explore the ' };
  }
  if (target && DEPARTMENT_SLUGS.includes(target)) {
    return { label: `${toTitleCase(target)} department page`, href: url, prefix: 'Explore the ' };
  }
  const preset = PAGE_LINK_PHRASES[target];
  if (preset) return { label: preset.label, href: url, prefix: 'For more details, visit the ' };
  return { label: target ? `${toTitleCase(target)} page` : 'official page', href: url, prefix: 'You can visit the ' };
}

// ─── Text Formatting & Inline Hyperlinks ──────────────────────────────────────

const KEY_INFO_REGEX = new RegExp(
  [
    '[\\w.+-]+@[\\w-]+\\.[\\w.-]+',
    '(?:\\+91[\\s-]?)?\\d{10}\\b',
    '\\b\\d{1,2}\\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-zA-Z]*\\.?\\s+\\d{4}\\b',
    '\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-zA-Z]*\\.?\\s+\\d{1,2},?\\s+\\d{4}\\b',
  ].join('|'),
  'g'
);

const LINK_TEXT_CLASSNAME =
  'font-medium [color:#01741f] underline [decoration-color:#01741f]/60 decoration-[1.5px] underline-offset-[3px] hover:[color:#015416] hover:[decoration-color:#015416] active:[decoration-color:#e85d04] transition-colors cursor-pointer rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e85d04]/50 focus-visible:ring-offset-1';

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function buildEntityRegex(entities: EntityLink[]): RegExp {
  const labels = [...entities].sort((a, b) => b.label.length - a.label.length).map((e) => escapeRegExp(e.label));
  return new RegExp(`(?<![\\w-])(?:${labels.join('|')})(?![\\w-])`, 'g');
}

function highlightText(text: string, keyPrefix: string, entities?: EntityLink[]): React.ReactNode {
  if (!text) return text;
  const hasEntities = !!entities && entities.length > 0;
  const regex = hasEntities
    ? new RegExp(`${buildEntityRegex(entities!).source}|${KEY_INFO_REGEX.source}`, 'g')
    : new RegExp(KEY_INFO_REGEX.source, 'g');
  const entityMap = hasEntities ? new Map(entities!.map((e) => [e.label, e.url])) : null;
  const nodes: React.ReactNode[] = [];
  let lastIdx = 0;
  let idx = 0;
  for (const m of text.matchAll(regex)) {
    const start = m.index ?? 0;
    const matched = m[0];
    if (start > lastIdx) {
      nodes.push(<React.Fragment key={`${keyPrefix}-t${idx}`}>{text.slice(lastIdx, start)}</React.Fragment>);
    }
    const href = entityMap?.get(matched);
    nodes.push(
      href ? (
        <SmartLink key={`${keyPrefix}-h${idx}`} href={href} className={LINK_TEXT_CLASSNAME}>{matched}</SmartLink>
      ) : (
        <strong key={`${keyPrefix}-h${idx}`} className="font-semibold" style={{ color: '#01741f' }}>{matched}</strong>
      )
    );
    lastIdx = start + matched.length;
    idx += 1;
  }
  if (idx === 0) return text;
  if (lastIdx < text.length) {
    nodes.push(<React.Fragment key={`${keyPrefix}-t${idx}`}>{text.slice(lastIdx)}</React.Fragment>);
  }
  return nodes;
}

function unescapeMarkdownLinks(text: string): string {
  return text.replace(/\\([[\]()])/g, '$1');
}

function stripBoldMarkers(text: string): string {
  return text.replace(/\*\*/g, '');
}

function renderBoldSegment(inner: string, keyPrefix: string, entities?: EntityLink[]): React.ReactNode {
  const linkTokenRe = /\[([^\]]+)\]\(([^)]+)\)/g;
  const linkMatches = [...inner.matchAll(linkTokenRe)];
  if (linkMatches.length > 0) {
    const out: React.ReactNode[] = [];
    let cursor = 0;
    linkMatches.forEach((m, idx) => {
      const start = m.index ?? 0;
      if (start > cursor) {
        out.push(<strong key={`${keyPrefix}-bm-t${idx}`} className="font-semibold text-slate-900">{inner.slice(cursor, start)}</strong>);
      }
      out.push(
        <SmartLink key={`${keyPrefix}-bm-l${idx}`} href={m[2]} className={LINK_TEXT_CLASSNAME}>
          {stripBoldMarkers(m[1])}
        </SmartLink>
      );
      cursor = start + m[0].length;
    });
    if (cursor < inner.length) {
      out.push(<strong key={`${keyPrefix}-bm-tail`} className="font-semibold text-slate-900">{inner.slice(cursor)}</strong>);
    }
    return <>{out}</>;
  }

  const boldFallback = <strong className="font-semibold text-slate-900">{inner}</strong>;
  if (!entities || entities.length === 0) return boldFallback;

  const exact = entities.find((e) => e.label === inner);
  if (exact) {
    return <SmartLink href={exact.url} className={LINK_TEXT_CLASSNAME}>{inner}</SmartLink>;
  }

  const regex = buildEntityRegex(entities);
  const entityMap = new Map(entities.map((e) => [e.label, e.url]));
  const nodes: React.ReactNode[] = [];
  let lastIdx = 0;
  let idx = 0;
  for (const m of inner.matchAll(regex)) {
    const start = m.index ?? 0;
    const matched = m[0];
    if (start > lastIdx) {
      nodes.push(<strong key={`${keyPrefix}-bs-t${idx}`} className="font-semibold text-slate-900">{inner.slice(lastIdx, start)}</strong>);
    }
    const url = entityMap.get(matched);
    nodes.push(
      url ? (
        <SmartLink key={`${keyPrefix}-bs-l${idx}`} href={url} className={LINK_TEXT_CLASSNAME}>{matched}</SmartLink>
      ) : (
        <strong key={`${keyPrefix}-bs-s${idx}`} className="font-semibold text-slate-900">{matched}</strong>
      )
    );
    lastIdx = start + matched.length;
    idx += 1;
  }
  if (idx === 0) return boldFallback;
  if (lastIdx < inner.length) {
    nodes.push(<strong key={`${keyPrefix}-bs-t${idx}`} className="font-semibold text-slate-900">{inner.slice(lastIdx)}</strong>);
  }
  return <>{nodes}</>;
}

function parseInline(text: string, keyPrefix: string, entities?: EntityLink[]): React.ReactNode {
  const normalized = unescapeMarkdownLinks(text);
  return normalized.split(/(\*\*\[[^\]]+\]\([^)]+\)\*\*|\[[^\]]+\]\([^)]+\)|\*\*.*?\*\*)/g).map((part, i) => {
    const boldLinkMatch = part.match(/^\*\*\[([^\]]+)\]\(([^)]+)\)\*\*$/);
    if (boldLinkMatch) {
      return (
        <SmartLink key={`${keyPrefix}-bl${i}`} href={boldLinkMatch[2]} className={LINK_TEXT_CLASSNAME}>
          {stripBoldMarkers(boldLinkMatch[1])}
        </SmartLink>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (linkMatch) {
      return (
        <SmartLink key={`${keyPrefix}-l${i}`} href={linkMatch[2]} className={LINK_TEXT_CLASSNAME}>
          {stripBoldMarkers(linkMatch[1])}
        </SmartLink>
      );
    }
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <React.Fragment key={`${keyPrefix}-b${i}`}>
          {renderBoldSegment(part.slice(2, -2), `${keyPrefix}-b${i}`, entities)}
        </React.Fragment>
      );
    }
    return (
      <React.Fragment key={`${keyPrefix}-p${i}`}>{highlightText(part, `${keyPrefix}-${i}`, entities)}</React.Fragment>
    );
  });
}

function formatContent(content: string, entities?: EntityLink[]) {
  const lines = content.split('\n');
  const elements: React.ReactNode[] = [];
  let bulletBuffer: React.ReactNode[] = [];
  let numberedBuffer: React.ReactNode[] = [];

  const flushBullets = () => {
    if (bulletBuffer.length > 0) {
      elements.push(
        <ul key={`ul-${elements.length}`} className="my-2 space-y-1.5 pl-0.5">
          {bulletBuffer}
        </ul>
      );
      bulletBuffer = [];
    }
  };

  const flushNumbered = () => {
    if (numberedBuffer.length > 0) {
      elements.push(
        <ol key={`ol-${elements.length}`} className="my-2 space-y-1.5 pl-5 list-decimal marker:[color:#01741f] marker:font-semibold">
          {numberedBuffer}
        </ol>
      );
      numberedBuffer = [];
    }
  };

  const flushAll = () => { flushBullets(); flushNumbered(); };

  lines.forEach((line, lineIdx) => {
    const trimmed = line.trim();
    const isBullet = trimmed.startsWith('- ') || trimmed.startsWith('* ') || trimmed.startsWith('• ');
    const numberedMatch = trimmed.match(/^(\d+)\.\s+(.*)$/);
    const headingMatch = trimmed.match(/^\*\*(.+?)\*\*:?$/) || trimmed.match(/^#{1,6}\s+(.+?)\s*#*$/);

    if (headingMatch) {
      flushAll();
      elements.push(
        <p key={lineIdx} className="text-[0.88rem] font-semibold [color:#01741f] mt-3 mb-1 first:mt-0 tracking-tight">
          {parseInline(headingMatch[1], `${lineIdx}-hd`, entities)}
        </p>
      );
      return;
    }

    if (isBullet) {
      flushNumbered();
      const cleanLine = trimmed.replace(/^[-*•]\s+/, '');
      bulletBuffer.push(
        <li key={lineIdx} className="flex items-start gap-2.5 text-[0.855rem] leading-[1.6] text-slate-700">
          <span className="mt-[9px] w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: '#01741f' }} aria-hidden="true" />
          <span className="min-w-0 [overflow-wrap:anywhere]">{parseInline(cleanLine, `${lineIdx}`, entities)}</span>
        </li>
      );
      return;
    }

    if (numberedMatch) {
      flushBullets();
      numberedBuffer.push(
        <li key={lineIdx} className="text-[0.855rem] leading-[1.6] text-slate-700 pl-1 [overflow-wrap:anywhere]">
          {parseInline(numberedMatch[2], `${lineIdx}`, entities)}
        </li>
      );
      return;
    }

    flushAll();
    if (trimmed === '') {
      elements.push(<div key={lineIdx} className="h-1.5" />);
    } else {
      elements.push(
        <p key={lineIdx} className="text-[0.855rem] leading-[1.65] text-slate-700 mb-1.5 last:mb-0 [overflow-wrap:anywhere]">
          {parseInline(line, `${lineIdx}`, entities)}
        </p>
      );
    }
  });

  flushAll();
  return elements;
}

function AssistantContextualLinks({ msg, brochureUrl }: { msg: Message; brochureUrl: string }) {
  if (msg.role !== 'assistant' || msg.isError) return null;

  const links: React.ReactNode[] = [];
  const existingUrls = new Set<string>();
  const markdownUrlRe = /\[[^\]]+\]\(([^)]+)\)/g;
  let m: RegExpExecArray | null;
  while ((m = markdownUrlRe.exec(msg.content)) !== null) {
    existingUrls.add(m[1]);
  }
  if (msg.entities) {
    msg.entities.forEach((e) => existingUrls.add(e.url));
  }

  if (msg.syllabus_ui?.step === 'result') {
    const completePdf = msg.syllabus_ui.complete_pdf;
    if (completePdf && isSafeUrl(completePdf.url) && !existingUrls.has(completePdf.url)) {
      const reg = msg.syllabus_ui.selected?.regulation?.toUpperCase() ?? '';
      const dept = msg.syllabus_ui.selected?.department?.toUpperCase() ?? '';
      const semNum = msg.syllabus_ui.selected?.sem;
      const semCode = semNum ? `${Math.ceil(semNum / 2)}-${semNum % 2 === 1 ? 1 : 2}` : '';
      const descriptiveLabel = reg && dept && semCode ? `View ${reg} ${dept} ${semCode} syllabus` : completePdf.label || 'View syllabus PDF';
      links.push(
        <p key="syl-pdf" className="text-[0.84rem] leading-[1.6] text-slate-600 mt-2">
          <SmartLink href={completePdf.url} className={LINK_TEXT_CLASSNAME}>{descriptiveLabel}</SmartLink>
          {msg.syllabus_ui.syllabus_page_url && isSafeUrl(msg.syllabus_ui.syllabus_page_url) && !existingUrls.has(msg.syllabus_ui.syllabus_page_url) && (
            <> or browse more on the{' '}
              <SmartLink href={msg.syllabus_ui.syllabus_page_url} className={LINK_TEXT_CLASSNAME}>Syllabus Portal</SmartLink>.
            </>
          )}
        </p>
      );
      return <>{links}</>;
    }
  }

  if (msg.clubs_ui?.join_url && isSafeUrl(msg.clubs_ui.join_url) && !existingUrls.has(msg.clubs_ui.join_url)) {
    links.push(
      <p key="club-join" className="text-[0.84rem] leading-[1.6] text-slate-600 mt-2">
        <SmartLink href={msg.clubs_ui.join_url} className={LINK_TEXT_CLASSNAME}>
          {msg.clubs_ui.club_name ? `Join ${msg.clubs_ui.club_name}` : 'Join this club'}
        </SmartLink>.
      </p>
    );
  }

  const primary = getInlineDestinationDescription(msg);
  if (primary && !existingUrls.has(primary.href)) {
    const targetLower = msg.navigation_target?.toLowerCase();
    const extraLinks: React.ReactNode[] = [];

    if (targetLower === 'admissions') {
      if (isSafeUrl(brochureUrl) && !existingUrls.has(brochureUrl) && brochureUrl !== primary.href) {
        extraLinks.push(
          <React.Fragment key="adm-brochure">
            {', download the '}
            <SmartLink href={brochureUrl} className={LINK_TEXT_CLASSNAME}>admission brochure</SmartLink>
          </React.Fragment>
        );
      }
      if (!existingUrls.has('/admissions/support')) {
        extraLinks.push(
          <React.Fragment key="adm-support">
            {', or '}
            <SmartLink href="/admissions/support" className={LINK_TEXT_CLASSNAME}>contact the admissions team</SmartLink>
          </React.Fragment>
        );
      }
    } else if (targetLower === 'location') {
      links.push(
        <p key="loc-links" className="text-[0.84rem] leading-[1.6] text-slate-600 mt-2">
          You can view the campus on{' '}
          <SmartLink href="https://maps.app.goo.gl/UJSbCCDzhnMJ82Vd8" className={LINK_TEXT_CLASSNAME}>Google Maps</SmartLink>
          {' or visit the '}
          <SmartLink href="/contact" className={LINK_TEXT_CLASSNAME}>Contact page</SmartLink>.
        </p>
      );
      return <>{links}</>;
    }

    links.push(
      <p key="primary-link" className="text-[0.84rem] leading-[1.6] text-slate-600 mt-2">
        {primary.prefix}
        <SmartLink href={primary.href} className={LINK_TEXT_CLASSNAME}>{primary.label}</SmartLink>
        {extraLinks}.
      </p>
    );
  }

  if (links.length === 0) return null;
  return <>{links}</>;
}

// ─── Welcome Screen ───────────────────────────────────────────────────────────

function WelcomeScreen() {
  return (
    <div className="flex flex-col items-center justify-center h-full px-6 py-8 text-center select-none">
      {/* MLRIT logo */}
      <div className="mb-5">
        <div className="w-16 h-16 rounded-full bg-white border border-slate-200 shadow-sm flex items-center justify-center overflow-hidden p-2">
          <img
            src="/vectors/mlrit-logo-colorful.svg"
            alt="MLRIT"
            className="w-full h-full object-contain"
            onError={(e) => {
              const t = e.currentTarget;
              if (t.src.endsWith('/vectors/mlrit-logo-colorful.svg')) {
                t.src = '/vectors/mlrit-logo.svg';
              } else {
                t.style.display = 'none';
              }
            }}
          />
        </div>
      </div>

      <h3 className="text-[1rem] font-bold text-slate-900 mb-2 tracking-tight">
        MLRIT Campus Assistant
      </h3>

      <p className="text-[0.9rem] text-slate-600 leading-relaxed">
        Hi! Ask me about MLR.
      </p>
    </div>
  );
}

// ─── Component ────────────────────────────────────────────────────────────────

export default function Chatbot({ brochureUrl = DEFAULT_BROCHURE }: { brochureUrl?: string }) {
  const [mounted, setMounted] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>([WELCOME_MESSAGE]);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<ConnectionStatus>('idle');
  const [unreadCount, setUnreadCount] = useState(0);
  const [showScrollDown, setShowScrollDown] = useState(false);
  const [logoFailed, setLogoFailed] = useState(false);
  const [hasInteracted, setHasInteracted] = useState(false);

  const [promoIndex, setPromoIndex] = useState(0);
  const [promoDismissed, setPromoDismissed] = useState(true);

  const [sessionId] = useState(() => {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) {
      return `session-${crypto.randomUUID()}`;
    }
    return `session-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
  });

  const prefersReducedMotion = useReducedMotion();
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const launcherRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setMounted(true);
    try {
      const dismissed = sessionStorage.getItem(PROMO_DISMISSED_KEY) === '1';
      setPromoDismissed(dismissed);
    } catch {
      setPromoDismissed(false);
    }
  }, []);

  useEffect(() => {
    if (!mounted || isOpen || promoDismissed) return;
    const timer = window.setInterval(() => {
      setPromoIndex((prev) => (prev + 1) % LAUNCHER_MESSAGES.length);
    }, 4500);
    return () => window.clearInterval(timer);
  }, [mounted, isOpen, promoDismissed]);

  const dismissPromo = useCallback(() => {
    setPromoDismissed(true);
    try {
      sessionStorage.setItem(PROMO_DISMISSED_KEY, '1');
    } catch {
      // ignore
    }
  }, []);

  const scrollToBottom = useCallback(
    (smooth = true) => {
      if (scrollRef.current) {
        scrollRef.current.scrollTo({
          top: scrollRef.current.scrollHeight,
          behavior: smooth && !prefersReducedMotion ? 'smooth' : 'auto',
        });
      }
    },
    [prefersReducedMotion]
  );

  useEffect(() => { scrollToBottom(); }, [messages, isLoading, scrollToBottom]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const handleScroll = () => {
      const isScrolledUp = el.scrollHeight - el.scrollTop - el.clientHeight > 72;
      setShowScrollDown(isScrolledUp);
    };
    const handleWheel = (e: WheelEvent) => { e.stopPropagation(); };
    el.addEventListener('scroll', handleScroll);
    el.addEventListener('wheel', handleWheel, { passive: true });
    return () => {
      el.removeEventListener('scroll', handleScroll);
      el.removeEventListener('wheel', handleWheel);
    };
  }, [isOpen, isMinimized]);

  useEffect(() => {
    if (!isOpen || isMinimized) {
      const lastMsg = messages[messages.length - 1];
      if (lastMsg?.role === 'assistant' && messages.length > 1) {
        setUnreadCount((c) => c + 1);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages]);

  const clearUnread = () => setUnreadCount(0);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === '/') {
        e.preventDefault();
        setIsOpen((v) => !v);
        setIsMinimized(false);
        clearUnread();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, []);

  useEffect(() => {
    if (isOpen && !isMinimized) {
      clearUnread();
      const t = window.setTimeout(() => inputRef.current?.focus(), 200);
      return () => window.clearTimeout(t);
    }
  }, [isOpen, isMinimized]);

  // ─── Send Message ───────────────────────────────────────────────────────────

  const sendMessage = async (text: string) => {
    if (!text.trim() || isLoading) return;

    if (!hasInteracted) setHasInteracted(true);

    const userMsg: Message = { role: 'user', content: text, timestamp: new Date() };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);
    setStatus('connecting');

    try {
      const res = await fetch(`${CHATBOT_URL}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: text, session_id: sessionId }),
        signal: AbortSignal.timeout(60000),
      });

      if (!res.ok) {
        const statusErr = new Error(`HTTP ${res.status}`);
        (statusErr as Error & { status?: number }).status = res.status;
        throw statusErr;
      }
      const data = await res.json();
      setStatus('online');
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: data.answer,
          timestamp: new Date(),
          navigation_target: data.navigation_target,
          navigation_url: data.navigation_url,
          entities: data.entities,
          sources: data.sources,
          syllabus_ui: data.syllabus_ui ?? null,
          clubs_ui: data.clubs_ui ?? null,
        },
      ]);
    } catch (err) {
      console.error('Chatbot request failed:', err);
      const isTimeout = err instanceof DOMException && err.name === 'TimeoutError';
      const httpStatus = (err as { status?: number } | null)?.status;
      setStatus('offline');
      let errorMsg = 'MLRIT Assistant is temporarily unreachable. Please try again in a moment.';
      if (isTimeout) errorMsg = 'The request took longer than expected. Please try again.';
      else if (httpStatus === 429) errorMsg = 'Too many requests in a short time. Please wait a moment and try again.';
      else if (httpStatus && httpStatus >= 500) errorMsg = 'MLRIT Assistant is temporarily busy. Please try again in a moment.';
      setMessages((prev) => [...prev, { role: 'assistant', content: errorMsg, timestamp: new Date(), isError: true }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSend = () => sendMessage(input);

  const handleOpen = () => { setIsOpen(true); setIsMinimized(false); clearUnread(); };
  const handleClose = () => {
    setIsOpen(false);
    setIsMinimized(false);
    window.setTimeout(() => launcherRef.current?.focus(), 60);
  };
  const handleMinimize = () => setIsMinimized(true);
  const handleRestore = () => { setIsMinimized(false); clearUnread(); };
  const handleRetry = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUser) sendMessage(lastUser.content);
  };

  const currentPromo = LAUNCHER_MESSAGES[promoIndex];
  const showInvitation = mounted && !isOpen && !promoDismissed;

  // Show welcome screen only when conversation is at the initial welcome-only state
  const showWelcomeScreen = messages.length === 1 && messages[0].role === 'assistant' && !hasInteracted;

  // ─── Render ─────────────────────────────────────────────────────────────────

  return (
    <MotionConfig reducedMotion="user">
      <div
        className="fixed bottom-4 right-4 sm:bottom-6 sm:right-6 z-[9999] flex flex-col items-end gap-3 pointer-events-none"
        role="region"
        aria-label="MLRIT Digital Campus Assistant"
      >
        {/* ── Main Chat Panel ── */}
        <AnimatePresence>
          {isOpen && !isMinimized && (
            <motion.div
              key="chat-panel"
              data-lenis-prevent="true"
              data-testid="chat-panel"
              role="dialog"
              aria-modal="false"
              aria-label="MLRIT Assistant conversation"
              onKeyDown={(e) => {
                if (e.key === 'Escape') { e.stopPropagation(); handleClose(); }
              }}
              initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, scale: 0.85, y: 20 }}
              animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, scale: [0.85, 1.07, 0.97, 1.03, 1], y: 0 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, scale: 0.88, y: 16 }}
              transition={prefersReducedMotion ? { duration: 0.15 } : { duration: 0.52, times: [0, 0.35, 0.6, 0.8, 1], ease: 'easeOut' }}
              className={cn(
                'pointer-events-auto flex flex-col overflow-hidden rounded-2xl',
                'bg-white shadow-[0_20px_60px_rgba(15,23,42,0.18),0_4px_16px_rgba(15,23,42,0.08)]',
                'border border-slate-200/60',
                'transition-[width,height] duration-200',
                isExpanded
                  ? 'w-[calc(100vw-2rem)] sm:w-[560px] h-[min(700px,calc(100dvh-6rem))]'
                  : 'w-[calc(100vw-2rem)] sm:w-[420px] h-[min(600px,calc(100dvh-6rem))]'
              )}
            >
              {/* ── Header ── */}
              <div
                className="flex-shrink-0 flex items-center justify-between px-4 py-3"
                style={{ background: 'linear-gradient(135deg, #015a18 0%, #01741f 60%, #018f28 100%)' }}
              >
                {/* Identity */}
                <div className="flex items-center gap-3 min-w-0">
                  {/* Logo container */}
                  <div className="relative flex-shrink-0">
                    <div className="w-10 h-10 rounded-xl bg-white/15 backdrop-blur-sm border border-white/25 flex items-center justify-center overflow-hidden p-1 shadow-[inset_0_1px_0_rgba(255,255,255,0.2)]">
                      {!logoFailed ? (
                        <img
                          src="/vectors/mlrit-logo-colorful.svg"
                          alt="MLRIT Logo"
                          className="w-full h-full object-contain"
                          onError={(e) => {
                            const target = e.currentTarget;
                            if (target.src.endsWith('/vectors/mlrit-logo-colorful.svg')) {
                              target.src = '/vectors/mlrit-logo.svg';
                            } else {
                              setLogoFailed(true);
                            }
                          }}
                        />
                      ) : (
                        <span className="text-[11px] font-extrabold text-white tracking-tight leading-none">MLR</span>
                      )}
                    </div>
                    {/* Online status dot */}
                    <span
                      className={cn(
                        'absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-green-700',
                        status === 'offline' ? 'bg-amber-400' : 'bg-emerald-400'
                      )}
                      title={status === 'offline' ? 'Temporarily offline' : 'Online'}
                      aria-hidden="true"
                    />
                  </div>

                  <div className="min-w-0">
                    <h2 className="font-bold text-[0.95rem] leading-tight text-white truncate tracking-tight">
                      MLRIT Assistant
                    </h2>
                    <p className="text-[11px] text-white/70 leading-tight truncate font-medium">
                      {status === 'connecting' ? 'Thinking…' : status === 'offline' ? 'Temporarily offline' : 'Official Campus Guide · Online'}
                    </p>
                  </div>
                </div>

                {/* Controls */}
                <div className="flex items-center gap-0.5 flex-shrink-0">
                  <button
                    type="button"
                    onClick={() => setIsExpanded((v) => !v)}
                    className="hidden sm:inline-flex w-8 h-8 items-center justify-center rounded-lg text-white/70 hover:text-white hover:bg-white/15 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/60"
                    title={isExpanded ? 'Restore size' : 'Expand window'}
                    aria-label={isExpanded ? 'Restore chatbot window size' : 'Expand chatbot window size'}
                  >
                    {isExpanded ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
                  </button>
                  <button
                    type="button"
                    onClick={handleMinimize}
                    className="w-8 h-8 inline-flex items-center justify-center rounded-lg text-white/70 hover:text-white hover:bg-white/15 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/60"
                    title="Minimise"
                    aria-label="Minimise chatbot"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={handleClose}
                    className="w-8 h-8 inline-flex items-center justify-center rounded-lg text-white/70 hover:text-white hover:bg-white/15 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/60"
                    title="Close"
                    aria-label="Close chatbot"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* ── Conversation Body ── */}
              <div
                ref={scrollRef}
                data-lenis-prevent="true"
                aria-live="polite"
                className="flex-1 overflow-y-auto overscroll-contain touch-pan-y relative"
                style={{ background: '#faf7f0' }}
              >
                {showWelcomeScreen ? (
                  <WelcomeScreen />
                ) : (
                  <div className="px-4 py-4 space-y-4">
                    {messages.map((msg, idx) => {
                      const isUser = msg.role === 'user';
                      return (
                        <div
                          key={idx}
                          data-testid={isUser ? 'user-message' : 'assistant-message'}
                          className={cn('flex gap-2.5 items-end', isUser ? 'justify-end' : 'justify-start')}
                        >
                          {/* Assistant avatar */}
                          {!isUser && (
                            <div
                              className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mb-0.5 shadow-sm overflow-hidden bg-white border"
                              style={{ borderColor: '#e4e0d7' }}
                              aria-hidden="true"
                            >
                              {!logoFailed ? (
                                <img
                                  src="/vectors/mlrit-logo-colorful.svg"
                                  alt="MLRIT"
                                  className="w-5 h-5 object-contain"
                                  onError={(e) => {
                                    const t = e.currentTarget;
                                    if (t.src.endsWith('mlrit-logo-colorful.svg')) { t.src = '/vectors/mlrit-logo.svg'; }
                                    else { setLogoFailed(true); }
                                  }}
                                />
                              ) : (
                                <span className="text-[9px] font-extrabold leading-none" style={{ color: '#01741f' }}>MLR</span>
                              )}
                            </div>
                          )}

                          {/* Message bubble */}
                          {isUser ? (
                            <div className="max-w-[80%] text-white rounded-2xl rounded-br-sm px-4 py-2.5 text-[0.855rem] leading-relaxed [overflow-wrap:anywhere] shadow-sm" style={{ background: '#01741f' }}>
                              <p>{msg.content}</p>
                            </div>
                          ) : (
                            <div className={cn('flex-1 min-w-0 max-w-[88%]')}>
                              <div
                                className={cn('rounded-2xl rounded-bl-sm px-4 py-3 text-[0.86rem]', msg.isError ? 'bg-red-50 border border-red-200/80' : 'bg-white border shadow-sm')}
                                style={msg.isError ? undefined : { borderColor: '#e4e0d7' }}
                              >
                                {formatContent(msg.content, msg.entities)}
                                <AssistantContextualLinks msg={msg} brochureUrl={brochureUrl} />
                                {msg.isError && (
                                  <button
                                    type="button"
                                    onClick={handleRetry}
                                    className="mt-2.5 inline-flex items-center gap-1.5 text-[11.5px] font-semibold text-red-600 hover:text-red-800 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 rounded"
                                  >
                                    <RefreshCw className="w-3 h-3" /> Try again
                                  </button>
                                )}
                              </div>
                            </div>
                          )}

                          {/* User avatar */}
                          {isUser && (
                            <div
                              className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mb-0.5"
                              style={{ background: '#e4e0d7' }}
                              aria-hidden="true"
                            >
                              <User className="w-3.5 h-3.5" style={{ color: '#01741f' }} />
                            </div>
                          )}
                        </div>
                      );
                    })}

                    {/* Loading indicator */}
                    {isLoading && (
                      <div className="flex gap-2.5 items-end justify-start" aria-label="MLRIT Assistant is typing">
                        <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 mb-0.5 shadow-sm overflow-hidden bg-white border" style={{ borderColor: '#e4e0d7' }} aria-hidden="true">
                          {!logoFailed ? (
                            <img
                              src="/vectors/mlrit-logo-colorful.svg"
                              alt="MLRIT"
                              className="w-5 h-5 object-contain"
                              onError={(e) => {
                                const t = e.currentTarget;
                                if (t.src.endsWith('mlrit-logo-colorful.svg')) { t.src = '/vectors/mlrit-logo.svg'; }
                                else { setLogoFailed(true); }
                              }}
                            />
                          ) : (
                            <span className="text-[9px] font-extrabold leading-none" style={{ color: '#01741f' }}>MLR</span>
                          )}
                        </div>
                        <div className="bg-white border rounded-2xl rounded-bl-sm px-4 py-3 shadow-sm" style={{ borderColor: '#e4e0d7' }}>
                          <div className="flex items-center gap-1.5">
                            {[0, 1, 2].map((i) => (
                              <span
                                key={i}
                                className={cn('w-2 h-2 rounded-full', !prefersReducedMotion && 'animate-bounce')}
                                style={!prefersReducedMotion ? { background: '#01741f', animationDelay: `${i * 0.15}s` } : { background: '#01741f' }}
                              />
                            ))}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Scroll-to-latest pill */}
                <AnimatePresence>
                  {showScrollDown && (
                    <motion.button
                      type="button"
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: 6 }}
                      onClick={() => scrollToBottom()}
                      aria-label="Scroll to latest messages"
                      className="absolute bottom-3 left-1/2 -translate-x-1/2 z-10 flex items-center gap-1.5 backdrop-blur-sm text-white text-[11px] font-medium px-3.5 py-1.5 rounded-full shadow-lg transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2"
                      style={{ background: '#01741f' }}
                      onMouseEnter={(e) => { e.currentTarget.style.background = '#e85d04'; }}
                      onMouseLeave={(e) => { e.currentTarget.style.background = '#01741f'; }}
                    >
                      <ChevronDown className="w-3.5 h-3.5" /> Latest
                    </motion.button>
                  )}
                </AnimatePresence>
              </div>

              {/* ── Composer ── */}
              <div className="flex-shrink-0 border-t px-3.5 pt-3 pb-3" style={{ background: '#faf7f0', borderColor: '#e4e0d7' }}>
                <div className={cn(
                  'flex items-center gap-2 rounded-xl px-3.5 py-2.5 transition-all duration-150',
                  'border',
                  'focus-within:ring-2'
                )} style={{ background: '#fff', borderColor: '#e4e0d7' }}
                  onFocus={(e) => { const el = e.currentTarget; el.style.borderColor = '#e85d04'; el.style.boxShadow = '0 0 0 3px rgba(232,93,4,0.12)'; }}
                  onBlur={(e) => { const el = e.currentTarget; el.style.borderColor = '#e4e0d7'; el.style.boxShadow = 'none'; }}
                >
                  <input
                    ref={inputRef}
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && handleSend()}
                    placeholder="Ask anything about MLRIT…"
                    aria-label="Message MLRIT Assistant"
                    maxLength={2000}
                    disabled={isLoading}
                    className="flex-1 bg-transparent border-none outline-none text-[0.875rem] text-slate-900 placeholder:text-slate-400 disabled:opacity-60"
                  />
                  <button
                    type="button"
                    onClick={handleSend}
                    disabled={!input.trim() || isLoading}
                    aria-label="Send message"
                    className={cn(
                      'flex-shrink-0 w-8 h-8 rounded-lg flex items-center justify-center transition-all duration-150',
                      'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-1',
                      input.trim() && !isLoading
                        ? 'text-white shadow-sm cursor-pointer'
                        : 'bg-transparent text-slate-300 cursor-not-allowed'
                    )}
                    style={input.trim() && !isLoading ? { background: '#01741f' } : undefined}
                    onMouseEnter={(e) => { if (input.trim() && !isLoading) { e.currentTarget.style.background = '#e85d04'; e.currentTarget.style.boxShadow = '0 0 0 2px rgba(232,93,4,0.25)'; } }}
                    onMouseLeave={(e) => { if (input.trim() && !isLoading) { e.currentTarget.style.background = '#01741f'; e.currentTarget.style.boxShadow = ''; } }}
                    onFocus={(e) => { if (input.trim() && !isLoading) { e.currentTarget.style.boxShadow = '0 0 0 3px rgba(232,93,4,0.30)'; } }}
                    onBlur={(e) => { e.currentTarget.style.boxShadow = ''; }}
                  >
                    {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                  </button>
                </div>
                <p className="text-[9.5px] text-center mt-2 font-medium tracking-wide" style={{ color: '#9d9b94' }}>
                  MLRIT Official Campus Assistant &nbsp;·&nbsp; Press{' '}
                  <kbd className="font-mono rounded px-1 py-px" style={{ background: '#f1ece1', color: '#6a6a64', border: '1px solid #e4e0d7' }}>Ctrl+/</kbd>
                  {' '}to toggle
                </p>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* ── Minimised Pill ── */}
        <AnimatePresence>
          {isMinimized && isOpen && (
            <motion.button
              type="button"
              key="minimised-pill"
              initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 10, scale: 0.94 }}
              animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, y: 0, scale: 1 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 10, scale: 0.94 }}
              onClick={handleRestore}
              aria-label="Restore MLRIT Assistant conversation"
              style={{ background: 'linear-gradient(135deg, #015a18 0%, #01741f 100%)' }}
              className="pointer-events-auto flex items-center gap-2.5 text-white px-4 py-2.5 rounded-full shadow-[0_8px_24px_rgba(1,116,31,0.35)] hover:shadow-[0_12px_32px_rgba(1,116,31,0.45)] transition-shadow font-semibold text-[0.82rem] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-500 focus-visible:ring-offset-2"
            >
              <Maximize2 className="w-3.5 h-3.5" />
              <span>MLRIT Assistant</span>
              {unreadCount > 0 && (
                <span className="w-5 h-5 rounded-full bg-orange-500 text-white font-bold text-[10px] flex items-center justify-center shadow-sm">
                  {unreadCount}
                </span>
              )}
            </motion.button>
          )}
        </AnimatePresence>

        {/* ── Floating Launcher Row ── */}
        <div className="pointer-events-auto flex items-center gap-3">
          {/* Invitation bubble */}
          <AnimatePresence>
            {showInvitation && (
              <motion.div
                key="launcher-invitation"
                data-testid="chatbot-invitation"
                initial={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 16, scale: 0.95 }}
                animate={prefersReducedMotion ? { opacity: 1 } : { opacity: 1, x: 0, scale: 1 }}
                exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 16, scale: 0.95 }}
                transition={{ duration: 0.24, ease: [0.22, 1, 0.36, 1] }}
                className="relative flex items-center bg-white rounded-2xl shadow-[0_8px_28px_rgba(1,116,31,0.14)] max-w-[calc(100vw-6.5rem)] sm:max-w-[300px] pr-2 py-2.5 pl-3.5" style={{ border: '1px solid #e4e0d7' }}
              >
                <button
                  type="button"
                  onClick={handleOpen}
                  className="text-left min-w-0 flex-1 pr-1.5 cursor-pointer rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-500"
                  aria-label={`${currentPromo.headline} ${currentPromo.subtext} Open MLRIT Assistant`}
                >
                  <AnimatePresence mode="wait">
                    <motion.div
                      key={promoIndex}
                      initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: -4 }}
                      transition={{ duration: 0.2 }}
                    >
                      <div className="flex items-center gap-1.5">
                        <span
                          className={cn('w-2 h-2 rounded-full flex-shrink-0', !prefersReducedMotion && 'animate-pulse')}
                          style={{ background: '#01741f' }}
                          aria-hidden="true"
                        />
                        <p className="text-[12.5px] sm:text-[13px] font-bold text-slate-900 leading-snug">
                          {currentPromo.headline}
                        </p>
                      </div>
                      <p className="text-[11px] sm:text-[11.5px] text-slate-500 leading-snug mt-0.5 pl-3.5">
                        {currentPromo.subtext}
                      </p>
                    </motion.div>
                  </AnimatePresence>
                </button>

                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); dismissPromo(); }}
                  aria-label="Dismiss assistant invitation"
                  title="Dismiss"
                  className="p-1 rounded-full text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors flex-shrink-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-green-500"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </motion.div>
            )}
          </AnimatePresence>

          {/* FAB — Launcher Button */}
          <motion.button
            ref={launcherRef}
            type="button"
            data-testid="chatbot-launcher"
            whileHover={prefersReducedMotion ? undefined : { scale: 1.06 }}
            whileTap={prefersReducedMotion ? undefined : { scale: 0.94 }}
            onClick={isOpen ? handleClose : handleOpen}
            style={!isOpen ? { background: 'linear-gradient(135deg, #015a18 0%, #01741f 60%, #018f28 100%)' } : undefined}
            className={cn(
              'relative w-14 h-14 rounded-full flex items-center justify-center transition-all duration-200 cursor-pointer',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#e85d04]/60 focus-visible:ring-offset-2',
              isOpen
                ? 'bg-white text-slate-700 border border-slate-200 hover:bg-slate-50 shadow-[0_4px_16px_rgba(15,23,42,0.12)]'
                : 'text-white shadow-[0_8px_28px_rgba(1,116,31,0.40)] hover:shadow-[0_12px_36px_rgba(1,116,31,0.50)]'
            )}
            aria-label={isOpen ? 'Close MLRIT Assistant (Ctrl+/)' : 'Open MLRIT Assistant (Ctrl+/)'}
            aria-expanded={isOpen && !isMinimized}
            title="MLRIT Assistant (Ctrl+/)"
          >
            {/* Pulse ring — only when closed */}
            {!isOpen && !prefersReducedMotion && (
              <span
                className="absolute inset-0 rounded-full bg-green-500/25 animate-ping pointer-events-none"
                style={{ animationDuration: '3s' }}
                aria-hidden="true"
              />
            )}

            <AnimatePresence mode="wait">
              {isOpen ? (
                <motion.div
                  key="x"
                  initial={prefersReducedMotion ? undefined : { rotate: -90, opacity: 0 }}
                  animate={{ rotate: 0, opacity: 1 }}
                  exit={prefersReducedMotion ? undefined : { rotate: 90, opacity: 0 }}
                  transition={{ duration: 0.14 }}
                >
                  <X className="w-5 h-5" />
                </motion.div>
              ) : (
                <motion.div
                  key="chat"
                  initial={prefersReducedMotion ? undefined : { rotate: 90, opacity: 0 }}
                  animate={{ rotate: 0, opacity: 1 }}
                  exit={prefersReducedMotion ? undefined : { rotate: -90, opacity: 0 }}
                  transition={{ duration: 0.14 }}
                  className="w-9 h-9 flex items-center justify-center"
                >
                  {!logoFailed ? (
                    <img
                      src="/vectors/mlrit-logo-colorful.svg"
                      alt="MLRIT"
                      className="w-full h-full object-contain"
                      onError={(e) => {
                        const t = e.currentTarget;
                        if (t.src.endsWith('/vectors/mlrit-logo-colorful.svg')) {
                          t.src = '/vectors/mlrit-logo.svg';
                        } else {
                          setLogoFailed(true);
                        }
                      }}
                    />
                  ) : (
                    <span className="text-[11px] font-extrabold text-white leading-none tracking-tight">MLR</span>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Unread badge */}
            {!isOpen && unreadCount > 0 && (
              <motion.span
                initial={prefersReducedMotion ? undefined : { scale: 0 }}
                animate={{ scale: 1 }}
                className="absolute -top-1 -right-1 w-5 h-5 rounded-full bg-orange-500 text-white font-bold text-[10px] flex items-center justify-center shadow"
              >
                {unreadCount}
              </motion.span>
            )}
          </motion.button>
        </div>
      </div>
    </MotionConfig>
  );
}
