import type { Metadata } from 'next';
import { getSection } from '@/lib/content/client';
import { asText } from '@/lib/content/sections';
import ExaminationsHero from '@/components/ExaminationsHero';
import ExaminationsQuickNav from '@/components/ExaminationsQuickNav';
import Reveal, { Stagger, StaggerItem } from '@/components/motion/Reveal';
import DocActions from '@/components/examinations/DocActions';
import SectionSideNav from '@/components/SectionSideNav';
import { EXAMS_NAV } from '@/lib/examinations';

export const metadata: Metadata = {
  title: 'Application of Certificates — Examinations — MLRIT',
  description: 'Apply for provisional certificate, degree certificate, transcript, migration certificate and other official documents from the MLRIT COE office.',
};

const CERTIFICATES = [
  {
    title: 'Provisional Certificate',
    desc: 'Issued to graduating students after clearing all dues and obtaining library NOC. Used for employment and PG admissions until the degree certificate is ready.',
    timeline: '15 working days after final semester result',
    fee: 'As per schedule',
  },
  {
    title: 'Degree Certificate',
    desc: 'The official degree conferred during the annual convocation. Students who cannot attend convocation may collect it from the administrative office.',
    timeline: 'Issued at/after convocation',
    fee: 'As per schedule',
  },
  {
    title: 'Consolidated Grade Card',
    desc: 'A single document listing all semester grades from I to VIII (B.Tech) or I to IV (M.Tech / MBA). Required for GATE, GRE, UPSC applications.',
    timeline: '10 working days',
    fee: 'As per schedule',
  },
  {
    title: 'Official Transcript',
    desc: 'Sealed, signed transcript for foreign universities, WES/NACES credential evaluators or employment abroad.',
    timeline: '10 working days',
    fee: 'As per schedule',
  },
  {
    title: 'Migration Certificate',
    desc: 'Required for students transferring to another university. Issued only after all dues are cleared.',
    timeline: '15 working days',
    fee: 'As per schedule',
  },
  {
    title: 'Medium of Instruction (MOI) Letter',
    desc: 'Certifies that the medium of instruction was English throughout the programme. Required for foreign university applications.',
    timeline: '5 working days',
    fee: 'As per schedule',
  },
  {
    title: 'Duplicate Grade Card',
    desc: 'Replacement for a lost or damaged grade card. Requires an affidavit and prescribed fee.',
    timeline: '7 working days',
    fee: 'As per schedule',
  },
  {
    title: 'Name Correction',
    desc: 'Correction of name in official records on submission of gazette notification or court affidavit.',
    timeline: '10 working days',
    fee: 'As per schedule',
  },
];

const gradientText: React.CSSProperties = {
  backgroundImage: 'linear-gradient(180deg, var(--foreground) 0%, var(--primary) 115%)',
  WebkitBackgroundClip: 'text', backgroundClip: 'text',
  WebkitTextFillColor: 'transparent', color: 'transparent',
};


export const revalidate = 60;

export default async function CertificatesPage() {
  const row = await getSection('examinations', 'certificates').catch(() => null);
  const c = (row?.content ?? {}) as Record<string, unknown>;
  const copy = (key: string, fallback: string) => asText(c[key], fallback);

  return (
    <>
      <ExaminationsHero
        title="Application of"
        italic="Certificates."
        dek="Apply for official documents from the Controller of Examinations — provisional certificates, transcripts, grade cards, migration certificates and more."
        crumbs={[
          { label: 'Home', href: '/' },
          { label: 'Examinations', href: '/examinations/coe' },
          { label: 'Application of Certificates' },
        ]}
      />
      <ExaminationsQuickNav active="/examinations/certificates" />

      <div className="lg:flex lg:gap-6 items-start">
        <div className="pt-12 pl-6">
          <SectionSideNav items={EXAMS_NAV.map(item => ({ label: item.label, href: item.href, sections: item.sections ?? [] }))} active="/examinations/certificates" label="Examinations Navigation" />
        </div>
        <div className="flex-1 min-w-0">

      <section id="certificates" className="bg-white py-8 md:py-14">
        <div className="w-full px-4 md:px-10 lg:px-12">

          {/* Application form download */}
          <Reveal>
            <span className="font-mono text-[0.7rem] font-bold tracking-[0.22em] uppercase text-secondary">{copy('startHere', 'Start Here')}</span>
            <h2 className="mt-3 font-sans font-black tracking-tighter text-foreground text-[clamp(1.8rem,3vw,2.6rem)] leading-[1.04]">
              Download the{' '}
              <span className="font-display italic font-medium" style={gradientText}>{copy('applicationForm', 'application form.')}</span>
            </h2>
            <p className="mt-4 text-muted text-[0.93rem] max-w-[600px] leading-relaxed">
              A single application form covers all certificate types. Select the certificate(s) you need, complete the form and submit it to the COE office in person or by email.
            </p>
            <div className="mt-4 md:mt-6 flex flex-wrap items-center gap-3">
              <DocActions href="/examinations/apply-for-certificates.pdf" viewLabel={copy('viewLabel', 'View Form')} downloadLabel={copy('downloadLabel', 'Download Form')} />
              <a
                href="/examinations/contact"
                className="inline-flex items-center gap-2 px-4 py-2 md:px-5 md:py-2.5 rounded-full border border-border text-foreground font-semibold text-sm hover:border-secondary transition-colors"
              >{copy('contactCoeOffice', 'Contact COE Office →')}</a>
            </div>
          </Reveal>

          {/* Certificate cards */}
          <div className="mt-10 md:mt-16">
            <Reveal>
              <span className="font-mono text-[0.68rem] font-bold tracking-[0.2em] uppercase text-muted">{copy('availableDocuments', 'Available Documents')}</span>
            </Reveal>
            <Stagger className="mt-4 md:mt-6 grid md:grid-cols-2 gap-3 md:gap-4" delay={0.05}>
              {CERTIFICATES.map((c) => (
                <StaggerItem key={c.title}>
                  <div className="rounded-2xl border border-border bg-warm-light p-4 md:p-6 h-full">
                    <h3 className="font-sans font-extrabold text-foreground text-[0.97rem] mb-2">{c.title}</h3>
                    <p className="text-muted text-[0.84rem] leading-relaxed mb-3 md:mb-4">{c.desc}</p>
                    <div className="flex flex-wrap gap-2 mt-auto">
                      <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-white border border-border font-mono text-[0.65rem] font-bold text-secondary">
                        {c.timeline}
                      </span>
                    </div>
                  </div>
                </StaggerItem>
              ))}
            </Stagger>
          </div>

          {/* Submission note */}
          <Reveal preset="up" delay={0.2}>
            <div className="mt-8 md:mt-12 p-4 md:p-5 rounded-xl border border-border bg-warm-light flex items-start gap-3">
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none"
                className="text-secondary shrink-0 mt-0.5" aria-hidden>
                <circle cx="8" cy="8" r="7" stroke="currentColor" strokeWidth="1.5"/>
                <path d="M8 7v5M8 5v.01" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"/>
              </svg>
              <p className="text-muted text-[0.85rem] leading-relaxed">
                Submit your completed application at the COE office (Administrative Block) or email it to{' '}
                <a href="mailto:coe@mlrinstitutions.ac.in" className="text-secondary font-semibold hover:underline">{copy('coeMlrinstitutionsAcIn', 'coe@mlrinstitutions.ac.in')}</a>{copy('attachSupportingDocumentsAnd', '. Attach supporting documents and proof of fee payment where applicable.')}</p>
            </div>
          </Reveal>

        </div>
      </section>

        </div>
      </div>
    </>
  );
}
