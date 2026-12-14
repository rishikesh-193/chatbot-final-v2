import { randomUUID } from 'node:crypto'

import { sql, type MigrateUpArgs, type MigrateDownArgs } from '@payloadcms/db-postgres'

/**
 * Upserts the full profile for Dr. Prameela Naga (slug: prameela-naga-cse)
 * from "Dr.Prameela Naga Profile.docx". Idempotent: the faculty row is upserted
 * on slug and every list table is cleared then re-inserted.
 */
const SLUG = 'prameela-naga-cse'

const DESCRIPTION =
  'Dr. Prameela Naga is a computer science educator and researcher with more than 20 years of teaching experience across engineering colleges in Andhra Pradesh and Telangana. She began her academic career in 2004 and has taught undergraduate and postgraduate courses in computer science, information technology, and related areas. She completed her Ph.D. in Computer Science & Engineering at Osmania University, Hyderabad.\n\nHer work combines classroom teaching with applied research. Her recent publications and patent focus on deep learning, computer vision, and intelligent learning systems, especially facial emotion recognition, student engagement analytics, and AI-supported online learning. She is interested in using these technologies to make teaching more responsive to individual students.'

const QUALIFICATIONS = [
  'Ph.D. (CSE), Osmania University, Hyderabad',
  'M.Tech (SE), JNTU Hyderabad',
  'B.Tech (CSE), JNTU Hyderabad',
]

const SPECIALIZATION = [
  'Deep Learning and Computer Vision',
  'Affective Computing and Facial Emotion Recognition',
  'Machine Learning and Artificial Intelligence',
  'Data Science, Data Mining and Visualization',
  'Pattern Recognition and Document Analysis',
]

const SUBJECTS = [
  'Operating Systems, Computer Networks, Database Management Systems, Compiler Design, Theory of Computation, Design and Analysis of Algorithms, Discrete Mathematics',
  'C Programming, Data Structures Using Python, Mobile Application Development',
  'Data Science, Data Visualization, Data Warehousing and Data Mining',
  'Advanced Compiler Design, Advanced Computer Networks, Computer System Design (postgraduate)',
]

const PUBLICATIONS = [
  '"Facial Emotion Recognition Methods, Datasets and Technologies: A Literature Survey" — Materials Today Proceedings, Science Direct, Vol. 80, Part 3, 2023.',
  '"Face Recognition and Emotion Classification for Classroom Monitoring Using a Hybrid Deep Network" — Signal Image and Video Processing.',
  '"Intelligent Multimodal Online Learning System with Face Recognition and Feedback Analysis" — Indonesian Journal of Electrical Engineering and Computer Science.',
  '"Multi-head Network Based Students Behaviour Prediction with Feedback Generation for Enhancing Classroom Engagement and Teaching Effectiveness" — IJITCS, Vol. 16, No. 5, Oct. 2024.',
  '"Off-line Telugu handwritten characters recognition using optical character recognition" — 2017 International Conference on Electronics, Communication and Aerospace Technology (ICECA).',
  '"Design and implementation of smart automation system" — International Journal of Mechanical Engineering and Technology (IJMET), Volume 8, Issue 5, May 2017, pp. 674–680, Article ID: IJMET_08_05_074.',
  '"Text Summarization using topic modeling and cluster-based MapReduce framework" — International Journal of Engineering and Computer Science, ISSN: 2319-7242, Volume 5, Issue 12, Dec. 2016, pp. 19432–19438.',
  '"RDCT Software Experts for Healthy Software Products" — IJRAET, Vol. 3, January 2015, ISSN (Online): 2347-2812.',
]

const PATENTS = [
  'Co-inventor of Deep Learning-Powered Image Recognition and Path Planning System for Autonomous Vehicles in 5G-Enabled Smart Cities (Application No. 202441087355 A, filed 2024, published in the Patent Office Journal No. 47/2024).',
]

export async function up({ db, payload }: MigrateUpArgs): Promise<void> {
  const res = await db.execute(sql`
    INSERT INTO "payload"."faculty" (
      "name", "designation", "department", "is_hod",
      "photo", "image_alt", "experience", "description", "order", "slug"
    )
    VALUES (
      ${'Dr Prameela Naga'},
      ${'Associate Professor'},
      ${'cse'}::"payload"."enum_faculty_department",
      ${false},
      ${'/faculty-new/cse/cse-prameela-naga.jpg'},
      ${'Portrait of Dr Prameela Naga'},
      ${'20+ years'},
      ${DESCRIPTION},
      ${1000},
      ${SLUG}
    )
    ON CONFLICT ("slug") DO UPDATE SET
      "name"        = EXCLUDED."name",
      "designation" = EXCLUDED."designation",
      "department"  = EXCLUDED."department",
      "photo"       = EXCLUDED."photo",
      "image_alt"   = EXCLUDED."image_alt",
      "experience"  = EXCLUDED."experience",
      "description" = EXCLUDED."description",
      "updated_at"  = now()
    RETURNING "id"
  `)
  const parentId = (res.rows[0] as { id: number }).id

  const repopulate = async (table: string, items: string[]) => {
    await db.execute(
      sql`DELETE FROM ${sql.raw(`"payload"."${table}"`)} WHERE "_parent_id" = ${parentId}`,
    )
    if (!items.length) return
    const values = items.map((v, i) => sql`(${i + 1}, ${parentId}, ${randomUUID()}, ${v})`)
    await db.execute(sql`
      INSERT INTO ${sql.raw(`"payload"."${table}"`)} ("_order", "_parent_id", "id", "value")
      VALUES ${sql.join(values, sql`, `)}
    `)
  }

  await repopulate('faculty_qualifications', QUALIFICATIONS)
  await repopulate('faculty_specialization', SPECIALIZATION)
  await repopulate('faculty_subjects_taught', SUBJECTS)
  await repopulate('faculty_publications', PUBLICATIONS)
  await repopulate('faculty_patents', PATENTS)

  payload.logger.info(`${SLUG}: full profile upserted (id=${parentId})`)
}

export async function down(_: MigrateDownArgs): Promise<void> {
  // Intentionally empty: reverting a profile update is not meaningful.
}
