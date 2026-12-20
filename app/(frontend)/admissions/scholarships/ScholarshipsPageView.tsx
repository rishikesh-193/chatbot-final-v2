'use client';


import { asText } from '@/lib/content/sections';import { useState } from 'react';
import PageHeader from '@/components/PageHeader';
import Reveal from '@/components/motion/Reveal';
import SectionSideNav from '@/components/SectionSideNav';
import AdmissionsQuickNav from '@/components/AdmissionsQuickNav';

// ── Scholarship data ───────────────────────────────────────────────────────
const SCHOLARSHIPS = [
  {
    id: 'sports',
    badge: 'Sports',
    title: 'Sports Scholarship',
    color: 'border-secondary/30 bg-green-50/40',
    badgeColor: 'bg-green-50 border-green-200 text-secondary',
    eligibility: 'Students who have represented at state, national or international level in any recognised sport. Valid participation/achievement certificate from a recognised sports authority required.',
    benefit: 'Partial to full tuition fee waiver based on level of achievement — state, national or international representation.',
    amount: 'Up to full tuition fee',
    howToApply: 'Submit achievement certificates, recommendation from sports authority and scholarship application form to the Dean of Student Affairs at the time of admission.',
  },
  {
    id: 'industry',
    badge: 'Industry / External',
    title: 'Industry & External Scholarships',
    color: 'border-primary/30 bg-orange-50/40',
    badgeColor: 'bg-orange-50 border-orange-200 text-primary',
    eligibility: 'MLRIT has an active MoU with Cybage Khushboo Charitable Trust offering 15 scholarships per year to B.Tech students. Family income below ₹4 lakh per annum. 60%+ in Class 10, Intermediate or Diploma.',
    benefit: 'Full or partial fee support as defined by the industry partner or charitable trust. Renewable annually based on academic performance.',
    amount: 'As per scheme',
    howToApply: 'Apply through the respective trust/partner portal (e.g. cybagekhushboo.org). Submit mark sheets, income certificate, caste certificate and bank details.',
  },
  {
    id: 'scst',
    badge: 'SC / ST / EWS',
    title: 'SC / ST / EWS Fee Reimbursement',
    color: 'border-secondary/30 bg-green-50/40',
    badgeColor: 'bg-green-50 border-green-200 text-secondary',
    eligibility: 'Students belonging to Scheduled Caste, Scheduled Tribe or Economically Weaker Section categories. Valid caste/EWS certificate from competent authority. Family income as per state government norms.',
    benefit: 'Full tuition fee reimbursement under AP/TS state government ePass scheme. Applicable for Convener quota seats.',
    amount: 'Full tuition fee (state scheme)',
    howToApply: 'Apply through AP ePass / TS ePass portal after admission. Submit caste/EWS certificate, income certificate and bank account details.',
  },
];

function ScholarshipCard({ s }: { s: (typeof SCHOLARSHIPS)[number] }) {
  const [open, setOpen] = useState(false);

  return (
    <div className={`border-2 rounded-2xl overflow-hidden transition-all duration-300 ${s.color} ${open ? 'shadow-card-strong' : 'shadow-card-soft'}`}>
      {/* Header */}
      <button
        className="w-full flex items-start justify-between gap-4 p-4 md:p-6 text-left"
        onClick={() => setOpen(v => !v)}
        aria-expanded={open}
      >
        <div className="flex flex-col gap-2">
          <span className={`inline-flex items-center px-3 py-1 rounded-full border text-[0.68rem] font-mono font-bold tracking-widest uppercase ${s.badgeColor} w-fit`}>
            {s.badge}
          </span>
          <h3 className="font-sans font-bold text-[1.12rem] text-foreground">{s.title}</h3>
          <p className="font-sans font-black text-secondary text-[1.05rem]">{s.amount}</p>
        </div>
        <span className={`shrink-0 mt-1 w-8 h-8 rounded-full flex items-center justify-center transition-all ${open ? 'bg-secondary text-white rotate-180' : 'bg-white border border-border text-muted'}`}>
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden>
            <path d="M2 4l4 4 4-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </span>
      </button>

      {/* Expanded content */}
      <div
        style={{
          maxHeight: open ? '600px' : '0',
          overflow: 'hidden',
          transition: 'max-height 0.45s cubic-bezier(0.16,1,0.3,1)',
        }}
      >
        <div className="px-4 pb-5 md:px-6 md:pb-7 grid md:grid-cols-3 gap-3 md:gap-5 border-t border-border/50 pt-5">
          {[
            { heading: 'Eligibility',  text: s.eligibility  },
            { heading: 'Benefit',      text: s.benefit      },
            { heading: 'How to Apply', text: s.howToApply   },
          ].map(item => (
            <div key={item.heading}>
              <p className="font-mono text-[0.68rem] uppercase tracking-[0.16em] text-secondary font-bold mb-2">{item.heading}</p>
              <p className="text-muted text-[0.9rem] leading-relaxed">{item.text}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

const ADMISSIONS_NAV = [
  { label: 'Overview', href: '/admissions', sections: [] },
  { label: 'Why MLRIT', href: '/admissions/why-mlrit', sections: [] },
  { label: 'How to Apply', href: '/admissions/how-to-apply', sections: [] },
  { label: 'Eligibility', href: '/admissions/eligibility', sections: [] },
  { label: 'Counselling', href: '/admissions/counselling', sections: [{ id: 'process', label: 'Admission Process' }, { id: 'schedule', label: 'Counselling Schedule' }, { id: 'documents', label: 'Documents' }, { id: 'cutoff', label: 'Cutoff Ranks' }, { id: 'instructions', label: 'Instructions' }, { id: 'bcategory', label: 'B-Category' }] },
  { label: 'Fee Structure', href: '/admissions/fees', sections: [{ id: 'fees', label: 'Fee Structure' }, { id: 'other', label: 'Other Fees' }] },
  { label: 'Scholarships', href: '/admissions/scholarships', sections: [] },
  { label: 'Support', href: '/admissions/support', sections: [] },
];

export default function ScholarshipsPageView({ content }: { content: Record<string, unknown> }) {
  const copy = (key: string, fallback: string) => asText(content[key], fallback);
  return (
    <>
      <PageHeader
        variant="green"
        eyebrow="Financial Support"
        title="Scholarships &"
        italic="fee support."
        dek="MLRIT believes financial constraints should never stand between talent and opportunity. Explore our merit-based, sports and government-linked scholarship programmes."
        crumbs={[
          { label: 'Home', href: '/' },
          { label: 'Admissions', href: '/admissions' },
          { label: 'Scholarships' },
        ]}
      />
      <AdmissionsQuickNav active="/admissions/scholarships" />

      <div className="bg-warm-light min-h-screen">
        <div className="lg:flex lg:gap-6 items-start">
          <div className="pt-12 pl-6">
            <SectionSideNav items={ADMISSIONS_NAV} active="/admissions/scholarships" label="Admissions Navigation" />
          </div>
          <div className="flex-1 min-w-0 py-10 md:py-14">
            <section id="scholarships">
              <div className="max-w-[960px] mx-auto px-6 md:px-12 lg:px-20">
                {/* Intro note */}
                <Reveal preset="up">
                  <div className="bg-white border border-border rounded-2xl p-4 md:p-6 shadow-card-soft mb-8 md:mb-12 flex gap-4 items-start">
                    <span className="shrink-0 w-9 h-9 rounded-full bg-secondary/10 text-secondary flex items-center justify-center mt-0.5">
                      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden>
                        <circle cx="9" cy="9" r="7.5" stroke="currentColor" strokeWidth="1.5"/>
                        <path d="M9 8v5M9 6v.01" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
                      </svg>
                    </span>
                    <div>
                      <p className="font-sans font-semibold text-foreground text-[0.95rem]">{copy('applicationsAreProcessedAt', 'Applications are processed at the time of admission')}</p>
                      <p className="text-muted text-[0.88rem] mt-1">{copy('allScholarshipAndFee', 'All scholarship and fee-reimbursement applications must be submitted during or within 30 days of admission. Late applications may not be considered. For queries, contact the accounts or student affairs office.')}</p>
                    </div>
                  </div>
                </Reveal>

                {/* Scholarship cards */}
                <div className="flex flex-col gap-3 md:gap-5">
                  {SCHOLARSHIPS.map((s, i) => (
                    <Reveal key={s.id} preset="up" delay={i * 0.08}>
                      <ScholarshipCard s={s} />
                    </Reveal>
                  ))}
                </div>

                {/* External schemes note */}
                <Reveal preset="up" delay={0.2}>
                  <div className="mt-8 md:mt-12 bg-green-hero rounded-2xl p-5 md:p-7 text-white">
                    <h3 className="font-sans font-bold text-[1.05rem] mb-3">{copy('governmentExternalSchemes', 'Government & External Schemes')}</h3>
                    <p className="text-white/80 text-[0.9rem] leading-relaxed mb-4">{copy('studentsMayAlsoBenefit', 'Students may also benefit from the following state and central government schemes: AP ePass / TS ePass fee reimbursement, Post-Matric Scholarship for SC/ST/OBC, EWS scholarships, and AICTE/UGC sponsored fellowships.')}</p>
                    <a
                      href="https://telanganaepass.cgg.gov.in"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-full bg-white/15 border border-white/25 text-white font-semibold text-sm hover:bg-white/25 transition-colors"
                    >{copy('telanganaEpassPortal', 'Telangana ePass Portal ↗')}</a>
                  </div>
                </Reveal>
              </div>
            </section>
          </div>
        </div>
      </div>
    </>
  );
}
