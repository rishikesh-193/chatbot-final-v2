/**
 * IQAC page copy, from "IQAC Website.pdf" (final text supplied by the IQAC office).
 *
 * Kept in code rather than in CONTENT_SECTIONS on purpose: every CMS section is
 * a Payload global with real database columns, so reshaping the IQAC sections
 * (new fields, a new Distinctiveness page) needs a generated migration. Until
 * that is done, these pages render from this file and ignore any older rows
 * saved from the admin, so the approved text is what visitors see.
 *
 * Inline `**bold**` is supported wherever a string is rendered with renderBold().
 */

export const IQAC_OVERVIEW =
  "The Internal Quality Assurance Cell (IQAC) of MLR Institute of Technology serves as the Institute's principal mechanism for sustaining and enhancing the quality of its academic and administrative functions. IQAC works in close coordination with the Director, Principal, Deans, Heads of Departments and the Controller of Examinations to plan, monitor and review institutional processes through a systematic cycle of planning, implementation, review and improvement. IQAC promotes outcome-based education, collects structured feedback from students, alumni, employers and parents, conducts academic and administrative audits, and coordinates accreditation and ranking submissions such as AQAR, NBA and NIRF. Through these efforts, quality remains integral to teaching, research, governance and student support as the Institute continues to grow.";

export const IQAC_MOTTO = '“Quality is not an event; it is a continuous journey towards excellence.”';

export const IQAC_VISION =
  'To nurture a culture of continuous quality enhancement and innovation that transforms MLR Institute of Technology into a globally recognized institution of academic excellence, research, innovation, and societal impact.';

export const IQAC_MISSION = [
  'To institutionalize a culture of quality through well-defined, documented and periodically reviewed academic and administrative processes.',
  'To enhance teaching, learning, research and innovation through outcome-based education, curriculum renewal and academic audits.',
  'To benchmark institutional performance against national and international standards, treating accreditation and rankings as milestones of continuous improvement.',
  'To involve students, faculty, alumni, employers and the community in institutional development through structured feedback and timely action.',
  'To strengthen transparent, accountable and data-driven governance supported by robust documentation and reporting.',
  'To promote extension, outreach and sustainability initiatives that deliver measurable benefit to society.',
];

export const IQAC_QUALITY_POLICY =
  'MLR Institute of Technology is committed to providing outcome-based, student-centric education and to the continuous improvement of its academic, research and administrative processes. This commitment is upheld through systematic planning, stakeholder feedback, periodic audits and data-driven reviews, in compliance with statutory and accreditation requirements. Quality is regarded as a shared responsibility of all faculty, staff and students, with the objective of developing graduates who combine technical competence, innovative thinking and human values to serve society.';

export const IQAC_FUNCTIONS = [
  'Develop quality benchmarks and parameters for the academic and administrative activities of the Institute.',
  'Ensure systematic implementation of quality policies and action plans across all departments and support units.',
  'Promote outcome-based education by monitoring curriculum design, teaching-learning processes and attainment of Program and Course Outcomes.',
  'Collect, analyse and act on structured feedback from students, faculty, alumni, employers and parents.',
  'Conduct periodic Academic and Administrative Audits and follow up on their recommendations.',
  'Coordinate the preparation and timely submission of AQAR, NBA, NIRF, AISHE and other accreditation and ranking documentation.',
  'Organize workshops, Faculty Development Programmes and awareness sessions on quality assurance and emerging practices in higher education.',
  'Encourage research, innovation, industry collaboration, extension and sustainability initiatives that contribute to societal development.',
  'Identify, document and disseminate best practices across the Institute.',
  'Maintain records of meetings, minutes and action-taken reports, and review the effectiveness of quality initiatives to recommend improvement measures.',
];

// ── Composition ─────────────────────────────────────────────────────────────

export interface CompositionGroup {
  heading: string;
  rows: { name: string; designation: string; role: string }[];
}

const m = (name: string, designation: string, role = 'Member') => ({ name, designation, role });

export const IQAC_COMPOSITION_INTRO =
  'The IQAC of MLR Institute of Technology comprises representatives from institutional leadership, management, faculty, administration, alumni, industry and the wider community. This combination of internal and external perspectives ensures balanced quality planning and consistent implementation across all departments.';

export const IQAC_COMPOSITION: CompositionGroup[] = [
  { heading: 'Head of the Institution', rows: [m('Dr. V Radhika Devi', 'Director/Principal', 'Chairperson')] },
  { heading: 'Management Members', rows: [m('Shri. Marri Laxman Reddy', 'Chairman')] },
  {
    heading: 'Senior Administrative Officers',
    rows: [
      m('Dr. D. B. K. Kamesh', 'Dean – Academics, Professor, Dept. of CSIT'),
      m('Dr. P Subhashini', 'Dean – Teaching & Learning Centre, Professor, Dept. of CSE-DS'),
      m('Dr. K Sai Prasad', 'Dean – Information & Communications Technology, Assoc. Prof., Dept. of AIML'),
      m('Dr. Ch. Achi Reddy', 'Dean – Admissions, Professor, Dept. of H & S'),
      m('Dr. T Arun Kumar', 'Dean – Research & Development, Professor, Dept. of H & S'),
      m('Dr. Ajmeera Kiran', 'Dean – Innovation & Entrepreneurship, Assoc. Prof., Dept. of CSE'),
      m('Dr. P Pramod Kumar', 'Dean – Human Resources, Assoc. Prof., Dept. of MECH'),
      m('Prof. G. Prabhakar Reddy', 'Controller of Examinations'),
    ],
  },
  {
    heading: 'Senior Teachers',
    rows: [
      m('Dr. N Prameela', 'Executive HoD, Computer Science & Engineering, Associate Professor'),
      m('Dr. Sridhar Mourya', 'Executive HoD, Computer Science & Engineering (Data Science), Associate Professor'),
      m('Dr. Sivakrishna', 'Executive HoD, Computer Science & Engineering (AI & ML), Associate Professor'),
      m('Dr. V Thrimurthulu', 'Executive HoD, Electronics & Communication Engineering, Associate Professor'),
      m('Dr. T. Bhargava Ramu', 'Executive HoD, Electrical & Electronics Engineering, Associate Professor'),
      m('Dr. N Anuradha', 'Executive HoD, Mechanical Engineering, Associate Professor'),
      m('Mr. A. Sai Kumar', 'Executive HoD, Aeronautical Engineering, Assistant Professor'),
      m('Dr. M. Vijaya Bhaskar Reddy', 'Executive HoD, Dept. of Humanities & Sciences, Professor'),
      m('Dr. T Shanmugapriya', 'HoD, Master of Business Administration'),
    ],
  },
  {
    heading: 'Employer / Industry / Stake Holder / Academic Expert',
    rows: [
      m('Dr. Nagarjun Malladi', 'AI & Quantum Capability Leader, Tech Mahindra, Hyderabad'),
      m('Shri. Suresh Narra', 'Development Centre Head, Infosys, Hyderabad'),
      m('Shri. Shanthi Kumar', 'Director, Work Force Planning and Management, EPAM Systems, Hyderabad'),
      m('Shri. Narendar Reddy', 'Managing Director, SVS Products Pvt. Ltd., Hyderabad'),
      m('Prof. S Srinath', 'Ex-Director IQAC, University of Hyderabad, Hyderabad'),
    ],
  },
  {
    heading: 'Alumni / Student / Local Society',
    rows: [
      m('Shri. Akhilesh Rao Kanduri', 'Director, Z9 Labs Pvt. Ltd., Hyderabad'),
      m('Shri. V Praveen Kumar', 'Lead Mechanical Engineer, Capgemini Engineering, Netherlands'),
      m('Shri. K Sai Ram Harsha', 'Physical design Engineer, Eleven Labs, London, United Kingdom'),
      m('Dr. S. Venkatamanikiran', 'Deputy Commissioner, Dundigal'),
      m('Ms. A Sirisha', 'B.Tech – VI Semester (AERO)'),
      m('Mr. B Varun Rahul', 'B.Tech – VI Semester (ECE)'),
      m('Mr. S Dinesh Chandra', 'MBA – III Semester'),
    ],
  },
  { heading: 'IQAC Coordinator', rows: [m('Dr. Vivek Anand', 'Dean – IQAC, Assoc. Prof., Dept. of AERO', 'Coordinator')] },
];

// ── Best practices ──────────────────────────────────────────────────────────

export interface BestPractice {
  id: string;
  title: string;
  subtitle?: string;
  /** Paragraphs; each string renders as its own <p>. */
  body: string[];
}

export const IQAC_BEST_PRACTICES: BestPractice[] = [
  {
    id: 'bodhana',
    title: 'BODHANA',
    subtitle: 'A Monthly Peer-Learning Forum for Reflective Teaching',
    body: [
      'BODHANA (Beyond Ordinary: Discovering Holistic Approaches to Nurturing Academics) is a monthly faculty forum jointly introduced by the Teaching and Learning Center (TLC) and the IQAC. Faculty members meet in short breakout sessions to share classroom experiences, discuss teaching challenges and examine innovative pedagogies. Over a six-month cycle, the forum progresses from group discussions to presentations and a faculty conclave. The aim is to build a community of reflective teachers and to generate research papers and funded project proposals in engineering education.',
    ],
  },
  {
    id: 'active-collaborative-learning',
    title: 'Structured Active and Collaborative Learning with Evidence-Based Reporting',
    body: [
      'The Institute has adopted a uniform framework for active and collaborative learning in classrooms. It comprises 22 defined activities, ranging from five-minute micro activities to 45-minute structured group strategies. Every course unit must include at least one single-session activity along with two to three micro activities. Each activity follows a prescribed procedure covering roles, steps and timing, and is documented through unit-wise reports with student artifacts, feedback, faculty reflection and geo-tagged photographs. The practice moves teaching from content delivery towards student engagement and generates verifiable evidence for outcome-based education.',
    ],
  },
  {
    id: 'faculty-induction-conclave',
    title: 'Faculty Induction Program and Faculty Conclave',
    subtitle: 'A Training-to-Practice Pathway for Educator Certification',
    body: [
      'The Faculty Induction Program (FIP) trains faculty across eight modules covering outcome-based education, active learning, assessment, real-time applications and the use of modern and AI tools. After training, faculty apply these concepts in their own classrooms and demonstrate them through a capstone presentation at the Faculty Conclave. Each capstone is built around a single topic and evaluated against a published rubric, with certification awarded on meeting the required performance threshold. This progression from training to classroom practice to evaluation turns faculty development into evidence-based teaching.',
    ],
  },
  {
    id: 'simulated-teaching-practice',
    title: 'Simulated Teaching Practice',
    subtitle: 'For teachers with less than 75% feedback score',
    body: [
      'In this Two-Tier Peer Assessment Process, faculty with low feedback score deliver a 30-minute simulated class every week before a panel of experienced colleagues allotted by the Head of the Department at department level. Each session follows a defined structure of opening, two teaching segments, a micro activity and closure, and is scored on an eight-criteria rubric.',
      'Scores and comments move to the TLC, which joins the assessment every fourth week and submits a consolidated monthly report to the Director/Principal. The practice gives faculty a low-risk setting for rehearsal, structured feedback and measurable improvement in classroom delivery.',
    ],
  },
  {
    id: 'sarathi',
    title: 'SARATHI',
    subtitle: 'Senior-Led Peer Mentoring for Innovation and Academic Growth',
    body: [
      "Sarathi is a peer-mentoring initiative in which selected senior students guide junior students on innovation, academics and related skills. Like a charioteer steering a team, the senior mentor helps juniors move with direction and confidence. Mentors receive a stipend from the management, so the practice also provides an earn-while-you-learn opportunity. Juniors gain approachable guidance on projects, ideas and coursework, while mentors build leadership, communication and teaching skills. The practice strengthens a learning culture in which students support each other's growth.",
    ],
  },
  {
    id: 'atal',
    title: 'ATAL',
    subtitle: 'Accelerating Teaching And Learning',
    body: [
      "ATAL is an innovative approach at MLR Institute of Technology that improves the effectiveness of teaching and the quality of student learning. It combines student-centric teaching, experiential and project-based learning, real-time examples and collaborative activities with digital tools, AI-enabled platforms and continuous assessment. Students are encouraged to think critically, solve problems and apply concepts in practice, which helps them grasp ideas faster, retain them longer and build industry-relevant skills. The approach is supported by continuous faculty development, personalised learning and outcome-based education, creating an engaging and inclusive learning environment.",
    ],
  },
];

// ── Distinctiveness ─────────────────────────────────────────────────────────

export const IQAC_DISTINCTIVENESS = {
  title: 'Service-Driven Learning: Community Engagement through the National Service Scheme',
  intro: [
    "MLR Institute of Technology treats service to society as part of a student's education, not an addition to it. Guided by the Institute's vision of graduates with human values and leadership qualities who serve the nation, the NSS unit takes students beyond the classroom into hospitals, government schools, underserved neighbourhoods and national youth platforms.",
    "Community engagement at MLRIT is sustained throughout the year and tied to the Sustainable Development Goals. The Institute's collaboration with Arundhati Hospital, which functions under the same management, gives students direct exposure to healthcare service. Further partnerships with a state enforcement agency, civic groups and the NSS Regional Directorate extend this work beyond the campus. MLRIT students serve at the campus, city, state and national levels, and the work has earned external recognition.",
    'During 2025–26, the unit carried out **43 activities** across **eight Sustainable Development Goals**, from campus plantation drives to week-long national camps.',
  ],
  groups: [
    {
      heading: 'Health and Life-Saving Service',
      paragraph: undefined as string | undefined,
      bullets: [
        'A blood donation camp at Arundhati Hospital for children with thalassemia drew 200 volunteers and about 80 donated units. Volunteers also donated blood on separate occasions through the year.',
        'A CPR training programme, held with Arundhati Institute of Medical Sciences, gave volunteers emergency-response skills.',
        'A week of hospital volunteering at Arundhati Hospital under the "Seva Se Seekhe" initiative involved 30 volunteers.',
        'An ABHA health-ID registration drive covered frontline workers such as bus drivers, ayahs and non-teaching staff.',
        'The 11th International Day of Yoga brought together 199 participants.',
      ],
    },
    {
      heading: 'Drug-Free Youth Campaign',
      paragraph:
        "In association with the Telangana State Anti-Narcotics Bureau, the unit held an on-campus anti-drug competition with 100 participants. The winners represented the Institute at the state-level observance of the International Day against Drug Abuse and Illicit Trafficking on 26 June 2025. Volunteers also attended the Bureau's awareness campaign at the Integrated Command Control Centre.",
      bullets: [] as string[],
    },
    {
      heading: 'Environmental Stewardship',
      paragraph: undefined,
      bullets: [
        'Plantation drives, World Environment Day, and Ek Ped Maa Ke Naam 2.0 with Vanamahotsavam (200 saplings planted) kept environmental work running through the year.',
        'Volunteers distributed eco-friendly rakhis and chemical-free clay Ganesh idols to promote sustainable festivals.',
        'The Institute received the **Van Mahotsav Award 2025** for green coverage at the CII Telangana State Annual Meeting.',
      ],
    },
    {
      heading: 'Social Welfare and Education Outreach',
      paragraph: undefined,
      bullets: [
        'About 1,000 pairs of clothes, collected over a four-day campus drive, were distributed in slum areas on Independence Day.',
        'Mattresses were provided to 100 government school hostel students at Dundigal Thanda, with Hyderabad Cyclist Group and Union Bank of India.',
        'Sessions at PM Shri ZPHS Dundigal covered girl-child development and national mentorship.',
        'An RTI Act 2005 awareness programme reached about 1,000 participants.',
        "First-year students were oriented on women's safety, drug abuse and cyber crime.",
      ],
    },
    {
      heading: 'National Integration and Youth Leadership',
      paragraph: undefined,
      bullets: [
        'The Institute hosted a seven-day **National Integration Camp** in December 2025, with the NSS Regional Directorate, Hyderabad.',
        'Volunteers represented the Institute at five national-level programmes, in Gujarat, Manali, New Delhi (Viksit Bharat Young Leaders Dialogue), Bihar and Tamil Nadu (Inter-State Youth Exchange), and Nagaland (North East Youth Festival).',
        'The NSS Programme Officer led the Telangana contingent at the National Adventure Camp and was invited as guest speaker at NSS Day celebrations in other institutions.',
        'Eight volunteers completed a week of Apada Mitra disaster-management training.',
      ],
    },
  ],
};

// ── Reports, feedback, contact ──────────────────────────────────────────────

export interface LinkItem {
  label: string;
  /** Empty until the document / form URL is supplied; the UI shows "Coming soon". */
  href: string;
  tag?: string;
}

export const IQAC_REPORTS: LinkItem[] = [
  { label: 'Annual Report', href: '' },
  { label: 'Audit Reports', href: '' },
  { label: 'Minutes and Action Taken Reports', href: '/iqac/minutes' },
  { label: 'Annual Quality Assurance Reports (AQAR)', href: '/iqac/aqar' },
  { label: 'NBA Accreditation', href: '/iqac/nba' },
];

export const IQAC_FEEDBACK_LINKS: LinkItem[] = [
  { label: 'Live link for Students feedback', href: '' },
  { label: 'Live link for Teachers feedback', href: '' },
  { label: 'Live link for Employers feedback', href: '' },
  { label: 'Live link for Alumni feedback', href: '' },
  { label: 'Student Satisfaction Survey', href: '' },
];

export const IQAC_CONTACT = {
  name: 'Dr. A Vivek Anand',
  designation: 'Dean – IQAC',
  phone: '+91 8056432427',
  email: 'deaniqac@mlrit.ac.in',
};

/** Split a string on `**` and bold every odd chunk. Returns [text, isBold] pairs. */
export const splitBold = (s: string): [string, boolean][] =>
  s.split('**').map((chunk, i) => [chunk, i % 2 === 1] as [string, boolean]);
