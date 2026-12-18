import type { ChroniclesCategory } from './chronicles/categories';

/**
 * Curated institutional fallback records & official newsletter editions for
 * MLRIT Chronicles. Every story strictly uses one of the six approved
 * categories and verified live destinations (zero legacy 404 WordPress URLs
 * or unapproved categories).
 */

export type Story = {
  section: ChroniclesCategory;
  title: string;
  titleItalic?: string;
  dek?: string;
  briefDek?: string;
  leadParagraphs?: string[];
  sourceName?: string;
  href: string;
  img?: string;
  imageSource?: string | null;
  meta?: string;
  publishedAt?: string;
  eventDate?: string | null;
  eventEndDate?: string | null;
  registrationDeadline?: string | null;
  collectedAt?: string | null;
  eventKind?: 'achievement' | 'upcoming_announcement';
  viewsCount?: number | null;
};

export type BriefItem = {
  date: string;
  category: ChroniclesCategory;
  lead: string;
  body: string;
  href: string;
};

export type PhotoEssayItem = {
  tag: string;
  category: ChroniclesCategory;
  title: string;
  href: string;
  img: string;
};

export const LEAD: Story = {
  section: 'Institutional Awards',
  title: 'MLRIT secures six laurels at GEMS Awards for academic and research excellence',
  dek: 'MLR Institute of Technology was honoured with six GEMS awards recognizing institutional governance, research output, and student innovation ecosystems.',
  href: 'https://telanganatoday.com/mlrit-wins-six-gems-awards',
  img: 'https://media.telanganatoday.com/wp-content/uploads/2026/12/mlrit-wins-six-gems-awards-e142c653.jpg',
  imageSource: 'Telangana Today',
  sourceName: 'Telangana Today',
  meta: 'Telangana Today · Published 05 Dec 2026',
  publishedAt: '2026-12-04T20:34:00.000Z',
  eventKind: 'achievement',
};

export const LEAD_BODY: string[] = [
  'The recognition highlights sustained multi-year investments by MLRIT across accreditation quality, industry-linked laboratories, and student competition mentorship.',
  'Live institutional coverage is automatically refreshed from verified journalism and official MLRIT channels via the Chronicles news pipeline.',
];

export const MID_STORIES: Story[] = [
  {
    section: 'Student Achievements',
    title: 'Cybage awards merit scholarships to 20 MLRIT students',
    dek: 'Twenty undergraduate scholars at MLRIT received Cybage Khushboo academic scholarships supporting their engineering studies.',
    href: 'https://telanganatoday.com/mlrit',
    meta: 'Telangana Today · 27 Nov 2026',
  },
  {
    section: 'Academic Conferences',
    title: 'IEEE Hyderabad hosts inaugural Prof Yash Pal Memorial Lecture with MLRIT',
    dek: 'Researchers, educators and IEEE student chapters convened for scholarly dialogue on emerging science and engineering challenges.',
    href: 'https://telanganatoday.com/inaugural-yash-pal-lecture-held',
    meta: 'Telangana Today · 26 Nov 2026',
  },
  {
    section: 'Hackathons',
    title: 'MLRIT student teams win second and third prizes at Capgemini Hackathon',
    dek: 'Engineering problem-solvers from MLRIT secured top podium finishes against competing teams in the industry-backed coding challenge.',
    href: 'https://telanganatoday.com/mlrit-students-win-second-third-prizes-at-capgemini-hackathon',
    meta: 'Telangana Today · 09 Sep 2026',
  },
];

export const MOST_READ: Story[] = [
  {
    section: 'Institutional Awards',
    title: 'MLRIT bags NIRF engineering ranking band for fifth time',
    href: 'https://www.thehindu.com/news/national/telangana/mlrit-bags-nirf-ranking-for-5th-time/article70019441.ece',
    meta: 'The Hindu · 06 Sep 2025',
  },
  {
    section: 'Institutional Awards',
    title: 'MLRIT wins six GEMS awards across institutional categories',
    href: 'https://telanganatoday.com/mlrit-wins-six-gems-awards',
    meta: 'Telangana Today · 05 Dec 2026',
  },
  {
    section: 'Student Achievements',
    title: 'MLRIT students bag 2nd prize in Chennai national drone challenge',
    href: 'https://www.thehindu.com/news/national/telangana/mlrit-students-bag-2nd-prize-in-drone-challenge-event/article70679650.ece',
    meta: 'The Hindu · 26 Feb 2026',
  },
  {
    section: 'Sports Achievements',
    title: 'MLRIT alumnus Gopal Yadav wins gold at South Asian Rockball Tournament',
    href: 'https://telanganatoday.com/mlrit-alumnus-gopal-yadav-wins-gold-for-india-at-south-asian-rockball-tournament',
    meta: 'Telangana Today · 09 Jul 2026',
  },
  {
    section: 'Hackathons',
    title: 'ZIGNASA 2K25: MLRIT hosts national-level 24-hour hackathon',
    href: 'https://telanganatoday.com/zignasa-2k25-mlrit-hosts-national-level-24-hour-hackathon',
    meta: 'Telangana Today · 29 Nov 2025',
  },
];

export const IN_BRIEF: BriefItem[] = [
  {
    date: '05 Dec',
    category: 'Institutional Awards',
    lead: 'Six GEMS Awards',
    body: 'Six GEMS Awards — MLRIT recognized across multiple institutional quality benchmarks.',
    href: 'https://telanganatoday.com/mlrit-wins-six-gems-awards',
  },
  {
    date: '27 Nov',
    category: 'Student Achievements',
    lead: 'Cybage Scholarships',
    body: 'Cybage Scholarships — 20 MLRIT students selected for industry merit grants.',
    href: 'https://telanganatoday.com/mlrit',
  },
  {
    date: '11 Jul',
    category: 'Institutional Awards',
    lead: 'CSI Excellence 2026',
    body: 'CSI Excellence 2026 — MLRIT bags four honours at CSI Annual Excellence Awards.',
    href: 'https://telanganatoday.com/mlrit-bags-four-honours-at-csi-annual-excellence-awards-2026',
  },
  {
    date: '09 Jul',
    category: 'Sports Achievements',
    lead: 'South Asian Gold',
    body: 'South Asian Gold — Alumnus Gopal Yadav clinches rockball gold for India.',
    href: 'https://telanganatoday.com/mlrit-alumnus-gopal-yadav-wins-gold-for-india-at-south-asian-rockball-tournament',
  },
  {
    date: '15 Oct',
    category: 'Industry Partnerships',
    lead: 'Pullinam Aerospace MoU',
    body: 'Pullinam Aerospace MoU — Aerospace engineering collaboration formalized.',
    href: 'https://telanganatoday.com/mlrit-signs-mou-with-pullinam-aerospace',
  },
];

export const TIER_STORIES: Story[] = [
  {
    section: 'Institutional Awards',
    title: 'MLRIT bags four honours at CSI Annual Excellence Awards 2026',
    href: 'https://telanganatoday.com/mlrit-bags-four-honours-at-csi-annual-excellence-awards-2026',
    meta: 'Telangana Today · 11 Jul 2026',
  },
  {
    section: 'Academic Conferences',
    title: 'CSI MLRIT hosts AI Conclave 2026 on responsible enterprise AI',
    href: 'https://telanganatoday.com/csi-mlrit-hosts-ai-conclave-2026-on-responsible-enterprise-ai',
    meta: 'Telangana Today · 18 Jul 2026',
  },
  {
    section: 'Sports Achievements',
    title: 'MLRIT alumnus Gopal Yadav wins gold at South Asian Rockball Tournament',
    href: 'https://telanganatoday.com/mlrit-alumnus-gopal-yadav-wins-gold-for-india-at-south-asian-rockball-tournament',
    meta: 'Telangana Today · 09 Jul 2026',
  },
  {
    section: 'Institutional Awards',
    title: 'MLRIT Bags Van Mahotsav Award for 4th Consecutive Year',
    href: 'https://telanganatoday.com/mlrit-bags-van-mahotsav-award-for-the-4th-consecutive-year',
    meta: 'Telangana Today · 07 Mar 2026',
  },
  {
    section: 'Student Achievements',
    title: 'MLRIT students bag 2nd prize in Chennai drone challenge event',
    href: 'https://www.thehindu.com/news/national/telangana/mlrit-students-bag-2nd-prize-in-drone-challenge-event/article70679650.ece',
    meta: 'The Hindu · 26 Feb 2026',
  },
  {
    section: 'Institutional Awards',
    title: 'MLRIT wins multiple awards at ICTIEE 2026 in Bengaluru',
    href: 'https://telanganatoday.com/mlrit-wins-multiple-awards-at-ictiee-2026-in-bengaluru',
    meta: 'Telangana Today · 10 Jan 2026',
  },
  {
    section: 'Academic Conferences',
    title: 'TSFA–UNESCO workshop marks International Day of Light at MLRIT',
    href: 'https://telanganatoday.com/tsfa-unesco-workshop-marks-international-day-of-light-at-mlrit',
    meta: 'Telangana Today · 30 Dec 2025',
  },
  {
    section: 'Hackathons',
    title: 'ZIGNASA 2K25: MLRIT hosts national-level 24-hour hackathon',
    href: 'https://telanganatoday.com/zignasa-2k25-mlrit-hosts-national-level-24-hour-hackathon',
    meta: 'Telangana Today · 29 Nov 2025',
  },
];

export const ARCHIVE: Story[] = [
  {
    section: 'Industry Partnerships',
    title: 'MLRIT signs MoU with Pullinam Aerospace',
    href: 'https://telanganatoday.com/mlrit-signs-mou-with-pullinam-aerospace',
    meta: 'Telangana Today · 15 Oct 2024',
  },
  {
    section: 'Hackathons',
    title: 'MLRIT hosts Smart India Internal Hackathon',
    href: 'https://telanganatoday.com/hyderabad-mlrit-hosts-smart-india-internal-hackathon',
    meta: 'Telangana Today · 03 Sep 2024',
  },
  {
    section: 'Academic Conferences',
    title: 'MLRIT wins laurels at ICTIEE 2024 and IASF 2024 conferences',
    href: 'https://www.edexlive.com/news/mlritwins-big-at-international-conferencesictiee-2024-and-iasf-2024-39770.html',
    meta: 'EdexLive · 11 Jan 2024',
  },
  {
    section: 'Hackathons',
    title: 'MLRIT students bag Rs 1 lakh cash prize in Google hackathon',
    href: 'https://telanganatoday.com/mlrit-students-bag-rs-1-lakh-cash-prize-in-hackathon-hosted-by-google',
    meta: 'Telangana Today · 05 Sep 2023',
  },
  {
    section: 'Industry Partnerships',
    title: 'MLRIT signs MoU with SattvaQ IT Solutions for student upskilling',
    href: 'https://telanganatoday.com/mlrit-signs-mou-with-sattvaq-it-solutions-for-upskilling-students',
    meta: 'Telangana Today · 26 Oct 2022',
  },
  {
    section: 'Sports Achievements',
    title: 'MLRIT felicitates Commonwealth Boxing Champion Nikhat Zareen',
    href: 'https://www.thehansindia.com/news/cities/hyderabad/felicitation-to-commonwealth-boxing-champion-nikhat-zareen-765247',
    meta: 'The Hans India · 13 Oct 2022',
  },
  {
    section: 'Industry Partnerships',
    title: 'MLRIT signs MoU with TSCOST for research & innovation',
    href: 'https://telanganatoday.com/mlrit-signs-mou-with-tscost',
    meta: 'Telangana Today · 27 Jan 2021',
  },
  {
    section: 'Institutional Awards',
    title: 'MLRIT awarded for community service excellence',
    href: 'https://www.thehindu.com/news/cities/Hyderabad/mlrit-awarded-for-service-amid-the-pandemic/article32767916.ece',
    meta: 'The Hindu · 04 Oct 2020',
  },
];

export type Newsletter = {
  label: string;
  vol: string;
  href: string;
};

export const NEWSLETTERS: Newsletter[] = [
  { label: 'Vol. 2 · Issue 3', vol: 'VOL. 2  NO. 3', href: 'http://files.mlrit.ac.in/News_Lettters/MLRIT_NEWSLETTER_Vol.2.Issue_3.pdf' },
  { label: 'Vol. 2 · Issue 2', vol: 'VOL. 2  NO. 2', href: 'http://files.mlrit.ac.in/News_Lettters/MLRIT_NEWSLETTER_Vol.2.Issue_2.pdf' },
  { label: 'Vol. 2 · Issue 1', vol: 'VOL. 2  NO. 1', href: 'http://files.mlrit.ac.in/News_Lettters/MLRIT_NEWSLETTER_Vol.2.Issue_1.pdf' },
  { label: 'Vol. 1 · Issue 2', vol: 'VOL. 1  NO. 2', href: 'http://files.mlrit.ac.in/News_Lettters/MLRIT_NEWSLETTER_Vol.Issue_2.pdf' },
  { label: 'Vol. 1 · Issue 1', vol: 'VOL. 1  NO. 1', href: 'http://files.mlrit.ac.in/News_Lettters/MLRIT_NEWSLETTER_Vol.1_Issue_1.pdf' },
];

// Genuine event photography strictly matched to the photographed campus events.
export const PHOTO_ESSAY: PhotoEssayItem[] = [
  {
    tag: 'Hackathons · SCOPE Club Zenith Event Archive',
    category: 'Hackathons',
    title: 'Zenith Hackathon finalists receiving awards at MLRIT',
    href: '/campus/clubs/scope',
    img: '/images/clubs/memory/zenith-25-award-ceremony.jpg',
  },
  {
    tag: 'Hackathons · Prototype Building Round',
    category: 'Hackathons',
    title: 'Engineering teams prototyping inside the Zenith hackathon lab',
    href: '/campus/clubs/scope',
    img: '/images/clubs/memory/zenith-25-hackathon-lab.jpg',
  },
  {
    tag: 'Sports Achievements · Trophy Showcase',
    category: 'Sports Achievements',
    title: 'Inter-university and national championship trophies at MLRIT',
    href: '/student-life/sports',
    img: '/images/sports/trophy-cabinet.png',
  },
];
