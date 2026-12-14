import { randomUUID } from 'node:crypto'

import { sql, type MigrateUpArgs, type MigrateDownArgs } from '@payloadcms/db-postgres'

/**
 * Faculty details from the faculty form (faculty data.xlsx) for the other departments, after the
 * CSIT/IT migration. The site's faculty were first built from an earlier snapshot of the same form,
 * so only what is genuinely new or missing is applied here:
 *
 *   `set`  - the person re-submitted the form after the site was built: their newer answers replace the old.
 *   `fill` - the field is empty on the site and the sheet has it: written only if it is STILL empty
 *            when this runs, so an edit made in the admin in the meantime is never overwritten.
 *   `isNew` - not on the site yet: created at the end of their department.
 *
 * Deliberately left alone: designations, an existing institutional email, bios that are not biographies,
 * and any publication / patent / book list the newer submission would shorten.
 *
 * Safe to re-run: rows are matched on `slug`, `fill` fields are only written while empty, and a list is
 * replaced (`set`) or inserted only when empty (`fill`).
 */

type Fields = {
  experience?: string
  email?: string
  description?: string
  linkedin?: string
  googleScholar?: string
  scopus?: string
  orcid?: string
  photo?: string
  qualifications?: string[]
  specialization?: string[]
  subjectsTaught?: string[]
  publications?: string[]
  patents?: string[]
  books?: string[]
}

type Change = {
  slug: string
  name: string
  department: string
  designation: string
  isNew?: boolean
  set?: Fields
  fill?: Fields
}

const CHANGES: Change[] = [
  {
    "slug": "a-nagamani-cse",
    "name": "Mrs. A Nagamani",
    "department": "cse",
    "designation": "Assistant professor",
    "fill": {
      "experience": "16",
      "email": "nagamanik@mlrit.ac.in",
      "description": "I, K.Nagamani is a dedicated academician and professional with a strong commitment to teaching, research, and student development. With experience in higher education, i have been actively involved in delivering quality instruction, mentoring students, and contributing to institutional growth through academic and co-curricular initiatives. My areas of interest include research, curriculum development, and the effective integration of technology in education. I participated in various faculty development programs, workshops, conferences and scholarly activities to enhance my professional expertise and stay updated with emerging trends in my field. I passionate about fostering a positive learning environment that encourages innovation, critical thinking, and lifelong learning. Through my dedication, leadership, and continuous pursuit of excellence, i strive to make a meaningful impact on both students and the academic community.",
      "linkedin": "https://www.linkedin.com/in/astakala-nagamani-7b0a9661",
      "googleScholar": "https://scholar.google.com/citations?user=thWJzlYAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=59537896900",
      "orcid": "https://orcid.org/0009-0007-6914-1206",
      "qualifications": [
        "Bsc computer Science ,ACHARYA NAGARJUNA UNIVERSITY,GUNTUR,AP",
        "Msc (CS) RGR Siddanthi college,OU, Hyderabad,TELANGANA MTech (CSE),Avanthi Institute of Engineering and Technology,JNTUK,,Makavaari palem.AP",
        "PhD pursuing (CSE),Aditya University,surampalem, Kakinada,AP."
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "IoT",
        "Software Engineering",
        "Clod Computing"
      ],
      "subjectsTaught": [
        "STF",
        "DBMS",
        "PPS",
        "E-commerce",
        "JAVA",
        "Network Security",
        "OOAD.Automata Theory.COA"
      ],
      "publications": [
        "Natural Language Processing for Sentiment Analysis in Social media Techniquesand Case Studies.ITM Web ofConferences,2025.eISSN:2271-2097",
        "Deep Learning based Porosity Inversion from Seismic Attributes,IEEE Conference,1075-1079.",
        "Online Sports Slot Reservation System with Realtime Weather Based Pricing and Team Matching,3rd International Conference on Advancements in Smart Secure and Intelligent Computing Assic 2025.",
        "Predictive EQCi-Optimized Load Scheduling for Heterogeneous IoT-Data in Fog Computing Environments,Proceedings of the IEEE International Conference Image Information Processing",
        "A Scalable, Multilingual and Emotion‑Aware NLP Framework for Intelligent and Secure Automated Customer Support Systems",
        "Context-Aware Neural Translation Framework: Enhancing Multilingual Accuracy and Real-World Adaptability through Optimized Deep NLP Models",
        "An Explainable NLP‑Driven Framework for Automated Legal Document Review and Real‑Time Compliance Monitoring across Multi‑Jurisdictional Contracts.",
        "Adaptive Edge Intelligence for Real‑Time Healthcare Data Processing: A Hybrid Framework for Immediate Clinical Decision‑Making and System Optimization.",
        "Next‑Generation Smart Grid Optimization: Integrating Edge AI for Real‑Time and Decentralized Energy Management.SCITE PRESS SCIENE AND TECHNOLOGY",
        "AI- BASED CREDITWORTHINESS PREDICTION MODEL FOR FIRST- TIME BORROWERS:LENDNOVA",
        "PERSONALIZED SKILL LEARNING ASSISTANT USING MACHINE LEARNING"
      ],
      "patents": [
        "An Image Recognition System with Convolutional Neural Networks for Accurate Feature Extraction",
        "QUANTUM COMPUTING ALGORITHM FOR OPTIMIZED CRYPTOGRAPHIC KEY DISTRIBUTION"
      ],
      "books": [
        "ROBOTICS,International,NTL TECHNOLOGY,978-81- 19762- 05-7,AUGUST 2023"
      ]
    }
  },
  {
    "slug": "b-mamatha-aiml",
    "name": "Mrs. B Mamatha",
    "department": "aiml",
    "designation": "Assistant professor",
    "set": {
      "email": "badampudi@mlrit.ac.in",
      "description": "I am an Assistant Professor with 7.5 years of teaching experience in Computer Science and Artificial Intelligence, along with 1.5 years of industry experience in the software sector. My areas of interest include Artificial Intelligence, Machine Learning, Deep Learning, Data Science, and Natural Language Processing. I am passionate about delivering quality education, mentoring students, and bridging the gap between academia and industry. I have also published 6 research papers in reputed journals and conferences, reflecting my commitment to research and continuous learning.",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57203413468",
      "orcid": "https://orcid.org/0009-0001-2019-4477",
      "qualifications": [
        "B.Tech CSE",
        "M.Tech CSE",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Data Science",
        "Networks"
      ],
      "subjectsTaught": [
        "Artificial Intelligence",
        "Computer Network",
        "Software Engineering",
        "Data Mining Technique",
        "Web programming",
        "Computer Nertwork Security"
      ],
      "publications": [
        "Block Hunter:Cyber Threat Hunting in blockchain -based IIOT Networks",
        "Deep learning-Driven Autonomous Generation of descriptive Textual Annotations for Visual Data",
        "Feature optimized deep Hybrid Classifier for Accurate and Early Detection of Cardiac Anomalies"
      ]
    }
  },
  {
    "slug": "b-varija-it",
    "name": "B. Varija",
    "department": "it",
    "designation": "Assistant Professor",
    "set": {
      "photo": "/faculty-new/cse/cse-dr-banda-varija.jpg"
    },
    "fill": {
      "experience": "16",
      "email": "varija.vv@mlrinstitutions.ac.in",
      "description": "Dr. Varija is an Associate Professor in the Computer Science & Engineering (CSE) department at MLR Institute of Technology (MLRIT), Hyderabad, dedicated to academic excellence and quality education in CSE, I hold a Ph.D. in CSE from JNTUH (completed in 2024), an M. Tech in CSE from JNTUH. With approximately 15 years of experience, focuses on instilling effective problem-solving skills in students, enabling them to implement and rectify computer engineering challenges in their professional careers. Her mission is to nurture future engineers who can apply technical knowledge practically, contributing meaningfully to the evolving field of Computer Science & Engineering while upholding MLRIT's commitment to excellence in technical education.",
      "googleScholar": "https://scholar.google.com/citations?user=qH15tAUAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57226634845",
      "orcid": "https://orcid.org/0000-0002-3024-5725",
      "qualifications": [
        "M.Sc(cs)",
        "M.tech(cse)",
        "Ph.D(cse) jntuh"
      ],
      "specialization": [
        "Machine Learning"
      ],
      "subjectsTaught": [
        "Operating system",
        "DBMs.COA",
        "C Language",
        "Python",
        "Computer Networks",
        "Network Security",
        "Dataware Housing and Data Mining"
      ],
      "publications": [
        "Document Similarity Finding Approaches by using Dynamic Data Mining: An Extensive Survey. JXU-2023, and published in UGC-CARE approved group 2 Journal,2023",
        "Data mining concepts and methods implemented for knowledge discovery in Database. International conference on computer and communication technology, 2014",
        "SimIndx: A Novel Determinant of similarity index through machine learning paradigm based on Dynamic data mining. NeuroQuantology Journal,September 2022",
        "An effective comprehensive study optimization of arm using improved various advanced algorithms with multi-dimensional large dataset. Paideuma Journal published in UGC-CARE approved group 2 Journal,2019",
        "Data Mining and multiagent Integration. National conference on Emerging & Innovative Trends in Computer Space Science, March 2017",
        "Analysis of Stock Portfolio with Global Economic Factors using Dynamic Data Modelling. International Research Journal of Multidisciplinary Technovation,2024",
        "An Automated Analytics Framework for Stock Trend Analysis from Multi-Modal Data. International Journal of, INTELLIGENT SYSTEMS AND APPLICATIONS IN ENGINEERING,2024",
        "Topic Modeling-based Document Similarity Analysis for Textual Data. International Conference on Innovative Mechanisms for Industry Applications",
        "AN ASSOCIATION MINING RULES IMPLEMENTED IN DATA MINING. springers 2020"
      ],
      "patents": [
        "A Novel fraud detection technique using Data mining Reg. no. -202241025429A/Date: 30/04/2022",
        "Efficient and secured mobile cloud computing architecture Reg. no. -202241025430A/Date: 30/04/2022",
        "Method to generate high performance electronic health record using generative adversarial networks Reg. no. -202241025432A/Date: 30/04/2022",
        "System method to revocation and accountability of data access control in cloud storage Reg. no. -202241025433A/Date: 30/04/2022 5 : SYSTEM/METHOD TO DETECT DIABETES MELLITUS USING A NEIGHBORHOOD COMPONENT ANALYSIS WITH A HYBRID MACHINE LEARNING APPROACH The Patent Office Journal No. 30/2025 Dated 25/07/2025",
        "PERSONALIZED E- LEARNING SYSTEM BY USING ARTIFICIAL INTELLIGENT TECHNIQUES The Patent Office Journal No. 30/2025 Dated 25/07/2025 7 : SYSTEM/METHOD FOR PASSIVE BLIND IMAGE SPLICING FORENSICS DETECTION USING ADVANCED LEARNING TECHNIQUES The Patent Office Journal No. 30/2025 Dated 25/07/2025 8 : SYSTEM/METHOD FOR ANSWER SHEET EVALUATION USING OCR AND WORDNET GRAPHS WITH MACHINE LEARNING TECHNIQUES The Patent Office Journal No. 30/2025 Dated 25/07/2025"
      ]
    }
  },
  {
    "slug": "dr-d-b-k-kamesh-csit",
    "name": "Dr. D.B.K. Kamesh",
    "department": "csit",
    "designation": "Professor and HOD",
    "fill": {
      "experience": "17",
      "email": "kamesh.dk@mlrit.ac.in",
      "description": "A dedicated professional with over 25+ years of combined experience in industry (8+ years) and higher education (17+ years). Holds a Ph.D. in Computer Science and Engineering (SVU), an M. Tech in CSE (JNTUH), an MCA (IGNOU), and a B.Sc. (A.U.), complemented by 3 diplomas, 25 professional certifications, and more than 100 Coursera credentials.\nAn accomplished researcher with 109 published works, including 11 in SCI-indexed journals, 7 IEEE papers, 46 SCOPUS-indexed articles, 44 indexed in Google Scholar, 11 papers in Springer conferences, 7 Springer book chapters, and 2 non-indexed conference papers. Holds 6 patents and has authored 9 books, 4 of which were published by Lambert Academic Publishing. Under my guidance 4 scholar awarded.\nWith over 300 citations, an H-index of 12, and an i10-index of 6, recognized for strong contributions to academic research. Demonstrates deep expertise in quality assurance and accreditation processes such as NBA and NAAC and actively serves as a reviewer for SCOPUS-indexed journals.\nHonoured with the Lifetime Achievement Academic Excellence Award (2023) and certified in SAP HANA S/4.",
      "linkedin": "https://www.linkedin.com/in/dr-kamesh-duvvuri-a0a3602ba",
      "googleScholar": "https://scholar.google.com/citations?user=y9SOp6sAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=56429545300",
      "orcid": "https://orcid.org/0000-0002-6236-3339",
      "qualifications": [
        "B.Sc",
        "MCA, M.Tech",
        "Ph.D. in CSE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Data Science",
        "Cloud Computing",
        "Software Engineering",
        "Embedded Systems"
      ],
      "subjectsTaught": [
        "PSTP",
        "OOPS through Java",
        "NLP",
        "WMWS",
        "COA",
        "BigDATa etc"
      ]
    }
  },
  {
    "slug": "dr-k-nishanth-rao-ece",
    "name": "Dr.K Nishanth Rao",
    "department": "ece",
    "designation": "Associate Professor",
    "set": {
      "description": "Dr. K. Nishanth Rao is currently working as an Associate Professor in the Department of Electronics and Communication Engineering (ECE). He is committed to excellence in teaching, research, and academic development, with a focus on imparting strong theoretical knowledge and practical skills to students. His academic interests include emerging technologies and advancements in Electronics and Communication Engineering. He actively contributes to the academic environment through teaching, mentoring students, and encouraging innovative thinking and problem-solving skills. He strives to bridge the gap between theoretical concepts and practical applications, preparing students to meet the challenges of the rapidly evolving technological landscape. Through his professional commitment and dedication to education, Dr. Rao aims to contribute to quality technical education, research advancement, and the development of competent engineering professionals.",
      "googleScholar": "https://scholar.google.com/citations?user=KcyOWpgAAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0002-2041-5583",
      "qualifications": [
        "B.Tech",
        "M.Tech in RF &Microwave engineering",
        "Ph.D in Antennas with IOT applications"
      ],
      "specialization": [
        "IoT",
        "Communications"
      ],
      "subjectsTaught": [
        "EMTL",
        "AWP",
        "MWE",
        "IOT"
      ],
      "books": [
        "Published a Book in Electronic Devices and Circuits, In the year of 2016, with ISBN number of 978-81-298-0117-3.",
        "Book chapter: A Novel Low-Power Approach of 8-Bit Vedic Multiplier Using Reversible Logic Gates Handbook of Advanced Semiconductor Field Effect Transistors",
        "Book chapter: 2D Material-Based FETs for Next Generation Integrated Circuits Handbook of Advanced Semiconductor Field Effect Transistors"
      ]
    }
  },
  {
    "slug": "dr-mopur-vijaya-bhaskar-reddy-it",
    "name": "Dr. Mopur Vijaya Bhaskar Reddy",
    "department": "it",
    "designation": "Associate Professor",
    "fill": {
      "experience": "12",
      "email": "vijayabhaskarreddy@mlrit.ac.in",
      "linkedin": "https://www.linkedin.com/in/vijaya-bhaskar-reddy-mopur-64364642",
      "googleScholar": "https://scholar.google.com/citations?user=0S5kpDYAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=35577085400",
      "orcid": "https://orcid.org/0000-0002-5074-6164",
      "qualifications": [
        "BSc 1995",
        "MSc 1998",
        "Ph.D 2003"
      ],
      "specialization": [
        "Medicinal chemistry"
      ],
      "subjectsTaught": [
        "Engineering chemistry",
        "Environmental science",
        "Medicinal chemistry"
      ]
    }
  },
  {
    "slug": "harika-patnala-hs",
    "name": "Dr. Harika Patnala",
    "department": "hs",
    "designation": "Associate Professor",
    "set": {
      "experience": "18 years 5 months",
      "email": "p.harika@mlrinstitutions.ac.in",
      "description": "I am an analytical chemist and educator based in Hyderabad, India. I received my Ph.D. in Analytical Chemistry from Jawaharlal Nehru Technological University, Kakinada, in 2023. My doctoral research focused on the evaluation of antioxidant activities and toxic metal contents in Ayurvedic herbal formulations, along with research in synthetic organic chemistry. I have also collaborated with a research group at M. S. Ramaiah Institute of Technology, Bengaluru, Karnataka, and have authored research publications in peer-reviewed journals.\nI am a qualified candidate in the Graduate Aptitude Test in Engineering (GATE) and the Andhra Pradesh and Telangana State Eligibility Test (AP & TS SET). Currently, I teach Engineering Chemistry at MLR Institute of Technology, Hyderabad, and serve as the In-charge Head of Department (HOD) for Computer Science and Engineering (CSD) and Computer Science and Engineering (CSM) under the Department of Freshman Engineering.",
      "linkedin": "https://www.linkedin.com/in/harika-patnala-32a770303",
      "googleScholar": "https://scholar.google.com/citations?user=e2q2pv4AAAAJ&hl=en",
      "qualifications": [
        "BSc | Maths, Physics, Chemistry| 2003-2006 Acharya Nagarjuna University, Guntur",
        "MSc | Organic Chemistry | 2006-2008 AcharyaNagarjuna University,Guntur",
        "PhD| Analytical Chemistry|2023 Jawaharlal Nehru Technological University, Kakinada"
      ],
      "specialization": [
        "Analytical Chemistry"
      ],
      "subjectsTaught": [
        "Engineering Chemistry",
        "Applied Chemistry",
        "Spectroscopy",
        "Inorganic Chemistry and Environmental Science"
      ],
      "publications": [
        "Paper published on “Plant Products and Their Use in Cancer Therapy” Hayat, Vol 15(1), 2026, p.14-18",
        "Paper published on “Synthesis of Pyrimidine-Based Analogues: A Comprehensive Review” Journal of Chemical Reviews, Vol 7(4) 2025, p. 591-633",
        "Paper published on “Murraya Leaf and Moringa seed oils by I silico and Ex-vivo” Plasma Science and Technology, Vol. 25(1) 2024, p. 109-127",
        "Paper published on “Molecular docking study, and ADMET analysis for the synthesized novel Zn (II) complexes as potential SARS-CoV-2 inhibitors” Trukish Computational and Theoretical Chemistry, Vol. 8(3) 2024, p.122-128",
        "Paper published on “ Nonlinear optical coefficient of Samarium-activated lithium zinc borate glasses in femtosecond and nanosecond regimes” Optics and Laser Technology, Vol. 168(2024) 109859.",
        "Paper published on “ Annealing and intensity dependent femtosecond nonlinear optical studies of sodium zinc borate oxide glasses incorporated with gold nanoparticles “ Journal of Non-Crystalline Solids, 617(2023) 122484",
        "Published paper on “Evaluation of nutritive, non-nutritive contents and antioxidant activity of polyherbal formulations” Current Trends in Biotechnology and Pharmacy, Vol. 15 (2) 124-132, April 2021, ISSN 0973-8916 (Print), 2230-7303 (Online) DOI: 10.5530/ctbp.2021.2.14",
        "Paper published on “Comparative analysis of nutritive and non-nutritive content of Shatavari – A commercial Indian herbal medicine” Journal of the Indian Chemical society Vol. 97, No. 11a, November 2020, pp. 2329-2335",
        "Published a paper on Polyethylene glycol (PEG-400): An efficient one-pot green synthesis and anti-viral activity of novel α-diaminophosphonates. Phosphorus, Sulfur, and Silicon and the Related Elements- Taylor and Francis. 13 Apr 2019.",
        "Published a paper on Effect of solvent composition on total phenol and flavonoids content of Withaniasomnifera- Journal of Chemical and Pharmaceutical Sciences. Vol-10, Issue 1, Mar2017. P. 601-3.",
        "Published a paper on Green Synthesis and Antiviral Activity of triarylmethane derivatives via Friedel-Craft Alkylation by Polyethylene Glycol (PEG-400)- Asian Journal of Chemistry. Vol 28, issue 3, 2016. p. 473-8.",
        "Published a paper on Design, Green Synthesis, Anti-Microbial and Anti- Oxidant Activities of Novel α-AminophosphonatesViaKabachnik-Fields Reaction. Phosphorus, Sulfur, and Silicon and the Related Elements- Taylor and Francis. Jun 2016.",
        "Published a paper on An efficient green synthesis of novel α-diaminophosphonates. Phosphorus, Sulfur, and Silicon and the Related Elements- Taylor and Francis. 18 Apr 2015."
      ]
    }
  },
  {
    "slug": "j-chaitanya-cse",
    "name": "J.Chaitanya",
    "department": "cse",
    "designation": "Assistant professor",
    "set": {
      "email": "chaitanya@mlrit.ac.in",
      "description": "I am J. Chaitanya, an Assistant Professor in the Department of Computer Science and Engineering (CSE). With a strong commitment to academic excellence, I focus on delivering quality education and helping students develop technical knowledge, analytical thinking, and problem-solving skills. My teaching areas include Design and Analysis of Algorithms (DAA) and other core computer science subjects. I encourage student-centered learning through practical examples, assignments, and interactive teaching methodologies. I am dedicated to continuous professional development and interested in emerging technologies, innovative teaching practices, and improving students' academic and professional competencies. My primary goal is to create an engaging learning environment that supports students in achieving academic success and preparing for future industry challenges.",
      "linkedin": "https://www.linkedin.com/in/chaitanya-jonnalagadda-63a8032b2",
      "orcid": "https://orcid.org/0009-0005-0534-4595",
      "qualifications": [
        "B.Tech",
        "M.Tech"
      ],
      "specialization": [
        "Cloud Computing",
        "Networks"
      ],
      "subjectsTaught": [
        "DAA"
      ],
      "publications": [
        "DeepDerm:Intelligent Skin Disease Recognition,2026"
      ],
      "patents": [
        "System and method for adaptive energy management in internet of things (iot) devices using predictive scheduling Application No: 202641094595"
      ]
    }
  },
  {
    "slug": "jetti-sri-lakshmi-cse",
    "name": "jetti.sri lakshmi",
    "department": "cse",
    "designation": "Assistant professor",
    "set": {
      "description": "Sri Lakshmi is an Assistant Professor with two years of teaching experience in the field of Computer Science and Engineering. She is dedicated to creating an engaging and student-centered learning environment that encourages critical thinking and practical problem-solving skills. Her teaching interests include Java Programming, Database Management Systems, Data Structures, Python Programming, and emerging technologies such as Artificial Intelligence and Machine Learning.",
      "orcid": "https://orcid.org/0009-0004-6833-2274",
      "qualifications": [
        "B-Tech",
        "M-Tech"
      ],
      "specialization": [
        "Cyber Security",
        "IoT",
        "Networks"
      ],
      "subjectsTaught": [
        "Java",
        "Python"
      ]
    }
  },
  {
    "slug": "k-maniraj-ece",
    "name": "K MANIRAJ",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "email": "manirajk@mlrinstitutions.ac.in",
      "description": "An accomplished Assistant Professor in the Department of Electronics and Communication Engineering (ECE), with approximately 10 years of experience in engineering education, academic mentoring, and technical project development. Specializes in embedded systems, microcontrollers, processor architectures, and Internet of Things (IoT)-based applications. Actively engages in curriculum development, outcome-based education (OBE), student mentoring, and innovative teaching methodologies. Encourages students to develop practical, real-world engineering solutions through hands-on projects, research activities, and interdisciplinary learning. Has a keen interest in emerging technologies, particularly Generative Artificial Intelligence (GenAI), data analytics, and AI-driven automation for enhancing academic and administrative processes. Committed to continuous professional development, research innovation, and fostering technical skills among aspiring engineers. Strives to bridge the gap between theoretical knowledge and practical implementation while contributing to academic excellence and the overall development of students.",
      "googleScholar": "https://scholar.google.com/citations?user=ZiS_aCAAAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0002-6403-8820",
      "subjectsTaught": [
        "ESD",
        "CMC",
        "IOT"
      ]
    }
  },
  {
    "slug": "kanaka-durga-bella-aiml",
    "name": "Dr Kanaka Durga Bella",
    "department": "aiml",
    "designation": "Associate Professor",
    "set": {
      "experience": "14",
      "email": "kanakadurga@mlrit.ac.in",
      "description": "Dr. H. Kanakadurga Bella is an Associate Professor in the Department of Computer Science and Engineering - AIML in MLRIT with over 14 years of teaching and research experience. She holds a Ph.D. in Computer Science and Engineering from Jawaharlal Nehru Technological University Anantapur (JNTUA). Her research focuses on Artificial Intelligence, Deep Learning, Cloud Computing, Internet of Things (IoT), and Intrusion Detection Systems (IDS). She has published several SCIE and Scopus-indexed research papers, authored the book Fundamentals of Cyber Security, and holds multiple granted and published patents in AI-driven cybersecurity and wearable technologies. Dr. Kanakadurga has actively contributed to academic administration through NBA and IQAC initiatives and has attended numerous faculty development programs and workshops. Her dedication to teaching, research, and innovation reflects her commitment to advancing secure and intelligent computing technologies.",
      "linkedin": "https://www.linkedin.com/in/kanakadurga-bella-8a8902422",
      "googleScholar": "https://scholar.google.com/citations?user=yksDTLoAAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0001-6043-3164",
      "qualifications": [
        "BTECH - IT-ANDHRA UNIVERSIT",
        "MTECH-CSE-ANDHRAUNIVERSITY",
        "Ph.D — JNTUA-CSE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Cyber Security",
        "Cloud Computing",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "Machine Learning",
        "Cloud Computing",
        "Software Engineering",
        "Operating System",
        "Automata Compiler Design and Artificial Intelligence"
      ],
      "publications": [
        "Levy Flight Strategy-based Tasmanian Devil's Optimization and Autoencoder Approach for Intrusion Detection in Cloud Computing. International Journal of Intelligent Engineering Tools, 2025",
        "Healthcare Intrusion Detection using Hybrid Correlation-based Feature Selection-Bat Optimization Algorithm with Convolutional Neural Network. International Journal of Advanced Computer Science and Applications, 2024",
        "A Novel Framework Based on Extra Tree Regression Classifier and Grid Search LSTM for Intrusion Detection in IoT and Cloud Environment. International Journal of Intelligent Engineering & Systems, 2024",
        "Intrusion Detection Using Pareto Optimality Based Grasshopper Optimization Algorithm with Stacked Autoencoder in Cloud and IoT Networks. International Journal of Intelligent Engineering & Systems, 2024",
        "Intrusion Detection Using Bat Optimization Algorithm and DenseNet for IoT and Cloud-Based Systems.. International Journal on Artificial Intelligence Tools, 2024",
        "“Intrusion Detection Using Pareto Optimality Based Grasshopper Optimization Algorithm with Stacked Autoencoder in Cloud and IoT Networks”. International Journal of Intelligent Engineering Tools, 2023",
        "Enhancing Smart City Services with AI: A Field Experiment in the Context of Industry 5.0. BIO Web Conf. 2024, 2024",
        "Helmet and number plate detection.. MATEC Web Conf, 2024",
        "Developing a Sustainable IoT-based Smart Weather Station for Real Time Weather Monitoring and Forecasting. E3S web of conferences, 2024, INTERNATIONAL CONFERENCES:, 2025, [9] H. Kanakadurga Bella, Khurana, Preeti, et al. \"Creep and stress rupture analysis of high-temperature alloys: A thermo-mechanical testing approach.\" AIP Conference Proceedings. Vol. 3157. No. 1. AIP Publishing LLC, 2025., [10] H. Kanakadurga Bella, Singh, Navdeep & Rawat, Babita & Kamboj, Neha. (2025). Innovative material forming and joining methods in manufacturing. 110016. 10.1063/5.0262864., 2022, [11] H Kanakadurga Bella, Vasundra S,2022. A study of Security Threats and Attacks in Cloud Computing in the 4th International Conference on Smart Systems and Inventive Technology (ICSSIT), ISBN:978-1-6654-0118-0, DOI: 10.1109/ICSSIT53264.2022.9716317., 2019, [12] H Kanakadurga Bella, sure Mammatha, published a paper “Secured Data Sharing in Supply Chain of Food Safety using Blockchain, IJRTE, ISSN: 2277-3878, Volume-8 Issue-4S3, December 2019, DOI:10.35940/ijrte. D1105.1284S319., [13] H Kanakadurga Bella, M Srinivas Reddy, A Damodar, published a paper “Improving the Performance of the Prediction by Machine Learning Algorithms \" International Journal of Recent Technology and Engineering (IJRTE), IISSN: 2277-3878, Volume-8 Issue-4S3, December 2019."
      ],
      "patents": [
        "The department has secured two Design Patent Grants. The first, titled \"AI-Based Network Intrusion Detection Device,\" was granted under Patent No. 432517-001 in October 2024. The second, \"IoT-Based Rechargeable Buzzer for Malware Detection,\" received Design Patent Grant No. 431732-001 in September 2024. In addition, the department has published a Utility Patent titled \"An Approach of Integrating Machine Learning Methods for Developing a DNN-Based Intrusion Detection System for a Cloud,\" under Patent Application No. 202441018749 A, published in March 2024. Further strengthening its research portfolio, the department has another published patent application titled \"Context-Aware Wearable Device for Real-Time Multilingual Speech Conversion,\" filed under Application No. 202541110491 A on 13 November 2025 and officially published on 28 November 2025."
      ],
      "books": [
        "Fundamentals of Cyber security published - scientific international publishing house SBN:978-93-6132-602-8"
      ]
    }
  },
  {
    "slug": "kandrakunta-chinnaiah-cse",
    "name": "KANDRAKUNTA CHINNAIAH",
    "department": "cse",
    "designation": "Associate Professor",
    "set": {
      "description": "Dr. K. Chinnaiah is an Associate Professor in the Department of Computer Science and Engineering at Marri Lakshma Reddy Institute of Technology, Dundigal, Hyderabad (since Feb 2025). He holds a Ph.D. in CSE from Andhra University, M.Tech in CST with Bioinformatics (2009-11) from Andhra University, MBA (HR & Marketing) from VIPS, Vizag, and B.Tech (CSSE) from GITAM Engineering College, Vizag (1995-99). He qualified GATE-2008 and is ratified by JNTUK (2024) and JNTUH (2025).With 19+ years of experience, he has served as HOD and Associate Professor at Universal College of Engineering & Technology, Varaprasad Reddy Institute of Technology, JNTU College of Engineering Kakinada, and Avanthi Institute, and as Exam Cell In-charge at Sri Chaitanya Institutions (2005-09). His research focuses on energy-efficient routing in WSN, federated deep learning, quantum-deep learning, and IoT anomaly detection, with publications in IJEECS, IJRES, JATIT and IEEE conferences including DELCON and CI2A.",
      "orcid": "https://orcid.org/0009-0001-4582-1748",
      "qualifications": [
        "B.Tech CSSE",
        "M.Tech CST",
        "Ph.D — 2024 Awarded"
      ],
      "specialization": [
        "Machine Learning",
        "Cloud Computing",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "DAA",
        "Mc.flat",
        "DMML",
        "DBMS",
        "UML",
        "CNS",
        "DLD",
        "COA",
        "HCI",
        "ADS"
      ],
      "publications": [
        "Swarm Energy Efficient Power Efficient Gathering in Sensor information Systems Protocol in wireless sensor Networks,Indonasian journal of Electrical Engineering and Computer Scinece(IJEECS),Vol.31,No.1,July 2023, pp. 459-469. ISSN:2502-4752,DOI:10.11591/ijeecs.v31.i1.pp459-469",
        "Design of ant lion optimization-based PEGASIS routing protocol for energy efficiency in networks, International journal of Reconfigurable and Embedded Systems(IJRES), Vol.12,No.3 Nov 2023, pp.478-487. ISSN: 2089-4864, DOI: 10.11591/ijres.v12.i3pp478-487",
        "Efficient Bigdata storage solutions for Distributed cloudcomputing Systems.Journal Theoritical and Applied Information Technology, 15th August 2025. Vol.103. No.15, ISSN: 1992-8645",
        "A federated deep reinforcement learning framework for privacy-preserving real- Time anomaly detection in smart grid iot sensor networks. Journal of Theoretical and Applied Information Technology 30st June 2026. Vol.104. No.12, ISSN: 1992-8645.",
        "A Hybrid Variational Quantum-Deep learning Framework for Electrical load Forecasting Smart Grids. Journal of Theoretical and Applied Information Technology, 30th June 2026. Vol.104. No.12, ISSN: 1992-8645, E-ISSN: 1817- 3195",
        "Hybrid CNN–LSTM models for real time chemical plume recognition using drone mounted electronic nose systems, Journal of Theoretical and Applied Information Technology, 31st August 2026. Vol.104. No.16, ISSN: 1992-8645, E-ISSN: 1817-3195.",
        "A lightweight hybrid quantum classical federated learning model for anomaly detection In edge iot networks, Journal of Theoretical and Applied Information Technology.31st August 2026. Vol.104. No.16, ISSN: 1992-8645, E-ISSN: 1817-3195.",
        "Multi-Scale Attention CNN For Early Lung Nodule Detection In Chest X-Rays, Journal of Theoretical and Applied Information Technology.31st August 2026. Vol.104. No.16, ISSN: 1992-8645, E-ISSN: 1817-3195."
      ],
      "patents": [
        "Crop Guidance System Powered by Machine Learning"
      ]
    }
  },
  {
    "slug": "kashaveni-purushotham-ece",
    "name": "Kashaveni Purushotham",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "experience": "18",
      "description": "Mr. K. Purushotham is an Assistant Professor in the Department of Electronics and Communication Engineering at MLR Institute of Technology, Hyderabad, India, with 18 years of teaching and academic experience. He holds a B.Tech degree in Electronics and Communication Engineering from GRIET, Hyderabad, and an M.Tech degree in Systems and Signal Processing from JNTU College of Engineering, Hyderabad. He is currently pursuing a part-time Ph.D. at Osmania University, Hyderabad. His areas of interest include digital signal processing, wireless sensor networks, communication systems, IoT, and deep learning. He has published research papers in national and international journals and conferences and co-authored a book on Digital Signal Processing. He has also contributed to laboratory development, student project coordination, and academic administration. His achievements include Best Faculty and Best Head of Department awards, along with recognition for laboratory development.",
      "googleScholar": "https://scholar.google.com/citations?user=yPMPTTIAAAAJ&hl=en",
      "orcid": "https://orcid.org/0009-0000-8327-9390",
      "qualifications": [
        "B.Tech (ECE)",
        "M.Tech (SSP)",
        "Ph.D — Pursuing at Osmania University ,Hyderabad"
      ],
      "specialization": [
        "Systems and Signal Processing",
        "Communications"
      ],
      "subjectsTaught": [
        "LDICA",
        "ADC",
        "FOC",
        "MWE",
        "DSD and S and S"
      ],
      "publications": [
        "A Performance Study on Face Recognition Mechanism using Visible and Thermal Infrared Imagery International Journal of Engineering Trends and Technology (IJETT). ISSN: 2231-5381 (Published) 2013",
        "FIR AND IIR Filter Design for Transmission Systems International Journal of Engineering, Agriculture and Medicine (IJEAM) June 2013, Vol. 1.(Published) 2013",
        "Implementation of Wavelet transform, DPCM and Neural Network for Image Compression International Journal Of Engineering And Computer Science ISSN:2319-7242 Volume 2 Issue 8 August, 2013 Page No. 2468-2475. (Published) 2013",
        "Image Denoising Using Complex Ridgelet Trasform International Journal of Engineering Research & Technology (IJERT) ISSN: 2278-0181Vol. 2 Issue 10, October – 2013.(Published) 2013",
        "Device For Position Estimation of Surface Moving Vehicle IJMIE Volume 3, Issue 11 ISSN: 2249-0558. November 2013.(Published) 2013",
        "A Dynamic Hand Gesture Evaluation Model to Control Media Player Using IoT Based Elevated Deep Learning Scheme 1st International Conference on Pioneering Developments in Computer Science and Digital Technologies Ic2sdt 2024 Proceedings 2024",
        "Optimizing Node Coverage in WSNs with Circular LEACH Clustering for Energy Efficiency 4th Wireless Antenna and Microwave Symposium Wams 2025 2025",
        "Hybrid OMA/NOMA Allocation For Disaster-Resilient Communication Networks WAMS 2026 2026",
        "Smart man hole monitoring & tracking system using embedded system and mobile connectivity, Electronic Systems and Artificial Intelligence Applications 2026",
        "Recent Advances in Energy and Spectrum-Efficient in 5g and 6g,Electronic Systems and Artificial Intelligence Applications 2026"
      ],
      "patents": [
        "smart E-Vehicle wireless charging system using RFID and IOT"
      ],
      "books": [
        "V.Krishna Naik and K.Purushotham (2015), Digital Signal Processing, ISBN 978-3-659-68749-5."
      ]
    }
  },
  {
    "slug": "kashi-sai-prasad-aiml",
    "name": "Dr. Kashi Sai Prasad",
    "department": "aiml",
    "designation": "Head of Department",
    "set": {
      "experience": "11",
      "email": "saiprasad.kashi@mlrinstitutions.ac.in",
      "description": "Dr. Kashi Sai Prasad is an accomplished academician, researcher, mentor, and technology leader serving as the Head and Associate Professor of Computer Science and Engineering (Artificial Intelligence & Machine Learning) at MLR Institute of Technology, Hyderabad.\nWith more than a decade of rich academic, research, and leadership experience, Dr. Sai Prasad has been instrumental in advancing innovation, interdisciplinary learning, industry engagement, and applied research in Artificial Intelligence. His areas of expertise include Machine Learning, Deep Learning, Cybersecurity, Predictive Analytics, Data Mining, Artificial Intelligence, and Intelligent Systems.\nHis research focuses on applying AI and data-driven technologies to real-world challenges in healthcare, cybersecurity, smart cities, sustainable technologies, and secure digital ecosystems. He has authored and co-authored numerous research papers in reputed journals and international conferences, along with contributions to books and edited volumes. His research interests include AI-based medical diagnosis, multimodal medical image analysis, cybersecurity for IoT networks, predictive analytics, deep learning, intelligent traffic management, and student behaviour analysis.\nAs an academic leader at MLRIT, Dr. Sai Prasad has led transformative initiatives that foster collaboration between academia and industry while encouraging students to apply emerging technologies ethically and effectively. He is deeply committed to mentoring students, nurturing innovation, and creating opportunities for learners to engage with real-world technological challenges.\nIn recognition of his exemplary leadership and mentorship, he was honoured with the CSI Best Student Branch Counselor Award 2026 for his contribution to strengthening the CSI Student Branch and promoting professional society activities. He has also received Mentor Appreciation Recognition from St. Tribe during Tribe Meet 2026 – AI GIG Workforce Edition, acknowledging his role in guiding and supporting student talent.\nDr. Sai Prasad has also contributed to contemporary discussions on the role of technology in sustainability as a speaker/panelist at Tech Bash 2.0, sharing insights on “The Digital Nervous System: How Data & AI Power Sustainability.” His participation reflects his continued engagement with emerging technologies, responsible AI, data-driven innovation, and the future of sustainable digital ecosystems.\nA visionary educator, researcher, and mentor, Dr. Kashi Sai Prasad continues to inspire the next generation of engineers, researchers, and innovators. Through his academic leadership, research contributions, professional engagement, and commitment to mentorship, he remains dedicated to building an ecosystem where AI, innovation, ethics, and human potential converge to create meaningful societal impact.",
      "linkedin": "https://www.linkedin.com/in/dr-kashi-sai-prasad",
      "googleScholar": "https://scholar.google.com/citations?user=_up0-n0AAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=59250957200",
      "orcid": "https://orcid.org/0000-0001-5490-5030",
      "qualifications": [
        "B.Tech CSE",
        "M.Tech CSE",
        "PhD CSE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Cloud Computing"
      ],
      "subjectsTaught": [
        "Data Mining",
        "Machine Learning",
        "Deep Learning",
        "BigData Analytics",
        "NLP",
        "Artificial Intelligence",
        "Discrete Mathematics",
        "Associate Analytics",
        "R Programming",
        "Data Analytics",
        "Data Structures"
      ],
      "publications": [
        "Parigi, M.K., Sunitha, M., Venkatramulu, S. et al. Hybrid deep learning for predicting software defects in agile environments. Sci Rep (2026). https://doi.org/10.1038/s41598-026-69551-x",
        "Gopal, J. V., Subashini, T. S., Prasad, K. S., & Balaji, G. (2026). EYEROBOT: DESIGN AND SIMULATION OF A RESILIENT COMMUNICATION AND CONTROL SYSTEM FOR COOPERATIVE DRONES AND ROVER. ACTA INNOVATIONS, 63(1s), 1455–1491. https://doi.org/10.62441/actainnovations.v63i1s.1749",
        "Gopal, Jagadam Vijay. \"Eye Robot for Combat Surveillance: A Physics-Guided Deep Learning Framework for Thermal Drift Prediction in Autonomous Aerial Monitoring.\" Journal of Intelligent Decision Making and Information Science 3.8s (2026): 830-850.",
        "Ramalingam, K., Abdullah, M.Z., Elumalai, P.V. et al. An evaluation of maximizing production and usage of biofuel by machine learning and experimental approach. Sci Rep 15, 33265 (2025).",
        "Venkata Krishna Reddy, M., Raghavendar Raju, L., Sai Prasad, K. et al. Enhanced effective convolutional attention network with squeeze-and-excitation inception module for multi-label clinical document classification. Sci Rep 15, 16988 (2025). (SCI Q1)",
        "Ramalingam, K., Abdullah, M. Z., Elumalai, P. V., Xu, Y., Prasad, K. S., Chan, C. K., & Prabhakar, S. (2025). An evaluation of maximizing production and usage of biofuel by machine learning and experimental approach. Scientific Reports, 15, Article 33265. (SCI Q1)",
        "Prasad, K.S., Udayakumar, P., Laxmi Lydia, E. et al. A two-tier optimization strategy for feature selection in robust adversarial attack mitigation on internet of things network security. Sci Rep 15, 2235 (2025). https://doi.org/10.1038/s41598-025-85878-3 (SCI Q1)",
        "K.S., Prasad, E.L., Lydia, M.V., Rajesh, K., Radhika, J.V.N., Ramesh, N., Neelima, R., Pokuri, \"Augmenting cybersecurity through attention based stacked autoencoder with optimization algorithm for detection and mitigation of attacks on IoT assisted networks,\" Scientific Reports, vol. 14, no. 1, pp., 2024. (SCI Q1)",
        "K.S., Prasad, S., Pasupathy, \"DEEP CONVOLUTIONAL NEURAL NETWORK IMPLEMENTATIONS FOR EFFICIENT BRAIN STROKE DETECTION USING MRI SCANS,\" Journal of Theoretical and Applied Information Technology, vol. 100, no. 17, pp. 5467-5481, 2022. (Scopus)",
        "Kashi Sai Prasad, Dr S. Pasupathy. \"A Machine Learning Framework with Hybrid Feature Engineering for Leveraging Brain Stroke Detection Performance.\" Mathematical Statistician and Engineering Applications 71, no. 3s2 (2022): 1805-1824.",
        "K.S., Prasad, N.C.S., Reddy, B.N., Puneeth, \"A Framework for Diagnosing Kidney Disease in Diabetes Patients Using Classification Algorithms,\" SN Computer Science, vol. 1, no. 2, pp., 2020. (Scopus)",
        "K. Sai Prasad, Dr. S Pasupathy. (2020). A Theoretical Review on Data Mining and Machine Learning Techniques for Data Analysis. International Journal of Advanced Science and Technology, 29(11s), 1220 - 1226. (Scopus)",
        "K. Sai Prasad, Dr. S Pasupathy,” Deep Learning Concepts and Libraries Used in Image Analysis and Classification”, TEST Engineering & Management, Volume 82, Page Number: 7907-7913, January-February 2020",
        "K., Sai Prasad, R., Miryala, \"Histopathological image classification using deep learning techniques,\" International Journal on Emerging Technologies, vol. 10, no. 2, pp. 467-473, 2019. (Scopus)",
        "Alessa, N.; Sindhu, R.; Divya, S.; Eswaramoorthi, S.; Loganathan, K.; Prasad, K.S. Computational Analysis of Darcy–Forchheimer Flow of Cu/Al–Al2O3 Hybrid Nanofluid in Water over a Heated Stretchable Plate with Nonlinear Radiation. Micromachines 2023, 14, 338. https://doi.org/10.3390/mi14020338",
        "Özdemir, S., Dündar, A., Dizge, N., Kılınç, E., Balakrishnan, D., Prasad, K. S., & Senthilkumar, N. (2023). Preconcentrations of Pb(II), Ni(II) and Zn(II) by solid phase bio-extractor using thermophilic Bacillus subtilis loaded multiwalled carbon nanotube biosorbent. Chemosphere, 317, 137840.",
        "K. Sai Prasad, Dr. S Pasupathy,” A Study on Semi Structured and Unstructured Data formats using Hadoop for BigData Processing”, International Journal of Management, Technology And Engineering, Volume IX, Issue V, MAY/2019, pp:926-931",
        "B., Rama, K., Sai Prasad, P., Sreeja, \"Secure k-NN query on encrypted cloud data with multiple keys,\" International Journal of Advanced Trends in Computer Science and Engineering, vol. 8, no. 3, pp. 874-878, 2019. (Scopus)",
        "B., Madhuravani, N., Chandra Sekhar Reddy, K., Sai Prasad, B., Dhanalaxmi, V., Uma Maheswari, \"Strong and secure mechanism for data storage in cloud environment,\" International Journal of Advanced Trends in Computer Science and Engineering, vol. 8, no. 1.3 S1, pp. 29-33, 2019. (Scopus)",
        "B., Rama, K., Sai Prasad, A., Sultana, K., Shekar, \"A geographical factor of interest recommended strategies in location based social networks,\" International Journal of Engineering and Technology(UAE), vol. 7, no. 3.27 Special Issue 27, pp. 32-35, 2018. (Scopus)",
        "K., Sai Prasad, N., Chandra Sekhar Reddy, B., Rama, A., Soujanya, D., Ganesh, \"Analyzing and predicting academic performance of students using data mining techniques,\" Journal of Advanced Research in Dynamical and Control Systems, vol. 10, no. 7 Special Issue, pp. 259-266, 2018. (Scopus)",
        "G., Prabhakar Reddy, K., Sai Prasad, N., Chandra Shekar Reddy, R., Karthik, \"Privacy preserving and data publishing using tuple grouping algorithm,\" Journal of Engineering and Applied Sciences, vol. 13, no. 4, pp. 930-933, 2018. (Scopus)",
        "Kashi Sai Prasad, \"Real-time Data Streaming using Apache Spark on Fully Configured Hadoop Cluster,\" JOURNAL OF MECHANICS OF CONTINUA AND MATHEMATICAL SCIENCES, vol. 13, no., pp., 2018. doi: 10.26782/jmcms.2018.12.00013. (WOS)",
        "G. Arul, Dalton, G. Prabhakar, Reddy, K. Sai, Prasad, \"Fuzzy logics associated with neural networks in intelligent control for better world,\" International Journal of Reasoning-based Intelligent Systems, vol. 10, no. 3/4, pp. 322, 2018. (Scopus and WOS)",
        "K., Sai Prasad, G., Prabhakar Reddy, N., Chandra Sekhar Reddy, K., Sai Teja, \"An automated mechanism for smart packaging line management,\" International Journal of Mechanical Engineering and Technology, vol. 8, no. 6, pp. 813-821, 2017. (Scopus)",
        "N., Chandra Sekhar Reddy, P., Bhaskara Reddy, K., Sai Prasad, V., Srujan Kumar, N., Raja Sekhar, B., Suresh Kumar, \"Cooperative caching in remote P2P network frameworks,\" International Journal of Applied Engineering Research, vol. 12, no. 21, pp. 11404-11408, 2017. (Scopus)",
        "B., Rama, K., Sai Prasad, S., Prabha, B., Suresh Kumar, \"Fractals in 4-dimensions-A study,\" International Journal of Mechanical Engineering and Technology, vol. 8, no. 7, pp. 61-69, 2017. (Scopus)",
        "Reddy, N. C. S., Prasad, K. S., & Mounika, A. (2017). Classification algorithms on datamining: a study. vol, 13, 2135-2142.",
        "Dr. B. Rama, Mr. K. Sai Prasad, Mr. K. Madhukar Goud, \"A Novel approach to Relational Collaborative Topic Regression to Collaborative Topic Regression via Consistently Incorporating Client,\" International Journal of Computer Trends and Technology (IJCTT), vol. 44, no. 1, pp. 24-28, 2017.",
        "Kiran Kumar Ganipalli, K. Sai Prasad, Divya Jyothi G, Lakshman Kumar T G, \"A cost effective multi-cloud data hosting scheme using charm\", Volume 7 Issue 4 - November 2016, 95-101.",
        "K Sai Prasad “Diagnosing Venomous Facebook Applications”. 2018. International Journal of Engineering and Computer Science 5 (11).",
        "K. Sai Prasad, Ilaiah Kavati, C. H. Anil & G. Sai Prasad, published in International Journal of Current Research (IJCR), Vol. 8, Issue 11, November 2016.",
        "Kashi Sai Prasad, N. Chandra Sekhar Reddy, and G. Prabhakar Reddy. \"A Model for Traitor Detection with Appraising Approach.\" International Journal of Computer Applications 975 (2014): 8887. (UGC Care)",
        "Kashi, S., C. Reddy, and A. P. Reddy. \"Fit assist step count and calorie estimator using accelerometer.\" Int J Adv Res Computer Commu Eng 3 (2014): 7912-7. (UGC Care) Conference Publications:",
        "K. S. Prasad, T. Tejaswini, T. Yeshwanth, P. Manju, K. Abhiram and K. Sivakrishna, \"Voice Based Multi Agent for Real-Time Conversational Guidance and Decision Making,\" 2026 International Conference on Computational Robotics, Testing and Engineering Evaluation (ICCRTEE), Virudhunagar, India, 2026, pp. 1-6, doi: 10.1109/ICCRTEE68719.2026.11566597.",
        "K. S. Prasad, P. Kavya, R. Revanth, C. D. Sandeep, R. A. Naik and S. A. Jaffar, \"PathPilot AI: An LLM-Based System for Adaptive Career Planning and Skill Development,\" 2026 International Conference on Connected Intelligence for Industrial Applications (CI2A), Punjab, India, 2026, pp. 1-6, doi: 10.1109/CI2A69097.2026.11576866.",
        "K. S. Prasad, K. N. Chaitanya, M. R. Chowdary, S. Kondaveeti, Sumaiah and N. S. Kumar, \"Autonomous Robot for General Urban Surveillance,\" 2026 International Conference on Connected Intelligence for Industrial Applications (CI2A), Punjab, India, 2026, pp. 1-7, doi: 10.1109/CI2A69097.2026.11576880.",
        "S. Kondaveeti, L. Karthik, K. V. Vardhan, G. R. Reddy, J. R. Teja and K. S. Prasad, \"Real-Time Multimodal Human–Robot Interaction: A Vision–Speech Conversational Framework for Attendance Automation,\" 2026 IEEE International Conference on Emerging Computing and Intelligent Technologies (ICoECIT), Hyderabad, India, 2026, pp. 1-5, doi: 10.1109/ICoECIT68303.2026.11497345.",
        "Soundarya, S., Prasad, K.S., Ragini, N., Ashwini, S.R., Godavarthi, B. (2027). Hybrid Evolutionary Deep Learning Architectures for Medical Image Classification. In: Borah, S., Mishra, S.K., Tuba, M., Polkowski, Z. (eds) Advances in Data Science and Management.",
        "K. J, A. Jain, K. S. Prasad, T. A. A. U. Abedi, Y. Prasanna and K. Murugesan, \"Flood Prediction and Adaptive Farming Solutions Using IoT, Machine Learning, and Remote Sensing for Climate-Resilient Agriculture,\" 2025 International Conference on Intelligent Control, Computing and Communications (IC3), Mathura, India, 2025, pp. 777-782, doi: 10.1109/IC363308.2025.10957674.",
        "K. S. Prasad et al., \"Integrative Optimization Framework for Strategic Distributed Generation Placement and Sizing to Enhance Loss Minimization and Voltage Stability in Power Distribution Networks,\" 2025 International Conference on Intelligent Control, Computing and Communications (IC3), Mathura, India, 2025, pp. 567-572, doi: 10.1109/IC363308.2025.10956396.",
        "Jyothsna, Kandi, Srinivasulu Boggarapu, Sumanjali Namilakonda, Anil Kumar Potukanuma, Kashi Sai Prasad, and Srinivasa Rao Dhanikonda. \"Acceleration of the process of recognition and health management for Covid-19 detection by AI based platforms.\" In AIP Conference Proceedings, vol. 3342, no. 1, p. 030013. AIP Publishing LLC, 2025.",
        "J.V., Gopal, K.S., Prasad, D.K., Kumar, M.S., Prashanth, V.P., Kumar, I.N.S.S., Teja, \"A Deep Insight on Cricket Video to Text Summarization Using Neural Networks,\" 10th International Conference on Advanced Computing and Communication Systems, ICACCS 2024, vol., no., pp. 1865-1872, 2024. (Scopus)",
        "K.S., Prasad, C.S.L.V., Durga, A., Saxena, R., Read, S., Lakhanpal, K., Aravinda, \"Integrating Advanced Machine Learning for Stable Real-Time Electricity Pricing in Smart Grids,\" Proceedings of International Conference on Communication, Computer Sciences and Engineering, IC3SE 2024, vol., no., pp. 754-759, 2024. (Scopus)",
        "J.V., Gopal, N.S., Kumar, K.S., Prasad, V., Vamsi, M., Raviteja, G.A., Goud, \"Mindful Insights: Exploring an AI-Based Student Tracking System for In-Depth Analysis of Student behaviour,\" 10th International Conference on Advanced Computing and Communication Systems, ICACCS 2024, vol., no., pp. 1891-1897, 2024. (Scopus)",
        "K. Sai, Prasad, K., Shekar, P, Chinnasamy, Ajmeera, Kiran, Mohamed Junaid, K A, B, Rachana, \"2023 International Conference on Research Methodologies in Knowledge Management, Artificial Intelligence and Telecommunication Engineering (RMKMATE),\" in 2023 International Conference on Research Methodologies in Knowledge Management, Artificial Intelligence and Telecommunication Engineering (RMKMATE), 2023, pp. 1-5. doi: 10.1109/RMKMATE59243.2023.10369533. (Scopus)",
        "B., Madhuravani, K.S., Prasad, P., Srinivas Reddy, \"Student commentary using MAD and BigData,\" AIP Conference Proceedings, vol. 2492, no., pp., 2023. (Scopus)",
        "K.S., Prasad, S., Pasupathy, P., Chinnasamy, A., Kalaiarasi, \"An Approach to Detect COVID-19 Disease from CT Scan Images using CNN - VGG16 Model,\" 2022 International Conference on Computer Communication and Informatics, ICCCI 2022, vol., no., pp., 2022. (Scopus)",
        "K.S., Prasad, P., Subhashini, K.A., Reddy, P.S., Kumar, G.V., Siva Sai, K.V., Krishna Reddy, \"Mobile Recommendation System Using Mapreduce,\" Proceedings of the 6th International Conference on Communication and Electronics Systems, ICCES 2021, vol., no., pp., 2021. (Scopus)",
        "T., Raghunadha Reddy, M., Lakshminarayana, B., Vishnu Vardhan, K., Sai Prasad, E., Amarnath Reddy, \"A new document representation approach for gender prediction using author profiles,\" Advances in Intelligent Systems and Computing, vol. 815, no., pp. 39-47, 2019. (Scopus)",
        "P., Ram Mohan Rao, K.L., Chugh, K., Sai Prasad, K., Shekar, \"Impact of Active Learning in Engineering Education,\" Proceedings of the 6th IEEE International Conference on MOOCS Innovation and Technology In Education, MITE 2018, vol., no., pp. 107-114, 2018. (Scopus)",
        "K., Sai Prasad, O., Subhash Chander, G., Prabhakar Reddy, S., Gururaj, \"Artificial Intelligence approach for Classifying Molecular Dataset using Density based technique with appropriate Euclidean Distance measure,\" Materials Today: Proceedings, vol. 4, no. 8, pp. 8827-8836, 2017. (Scopus)",
        "G., Prabhakar Reddy, Y., Deepika, K., Sai Prasad, G., Kiran Kumar, \"Fuzzy Logics Associated with Neural Networks in the Real Time for Better World,\" Materials Today: Proceedings, vol. 4, no. 8, pp. 8507-8516, 2017. (Scopus)",
        "A., Soujanya, O., Subhash Chander Goud, K., Sai Prasad, G., Prabhakar Reddy, \"Featured Based Pattern Analysis using Machine Learning and Artificial Intelligence Techniques for Multiple Featured Dataset,\" Materials Today: Proceedings, vol. 4, no. 8, pp. 9039-9048, 2017. (Scopus)",
        "N. C. S. Reddy, K. S. Prasad and G. P. Reddy, \"An approach to enhance security using reversible texture synthesis process,\" 2017 International conference of Electronics, Communication and Aerospace Technology (ICECA), Coimbatore, India, 2017, pp. 189-192, doi: 10.1109/ICECA.2017.8212792."
      ],
      "patents": [
        "Mr. K. Sai Prasad Customized Zip File Input Format Using Mapreduce For Data Analysis 13/05/2022 202241025414 A",
        "Dr. K. Sai Prasad Integrated multi-modal image fusion and tumor classification application for enhanced diagnosis 22/12/2023 202341075643 A",
        "Dr. K. Sai Prasad System/method for Business Meeting Summary Generation (BMSG) 22/12/2023 202341076489 A",
        "Dr. K. Sai Prasad Crop monitoring with AI based autonomous farm rover 18/08/2023 202341038965 A",
        "Dr. K. Sai Prasad Women's safety application with parent-child chat, motion detection, and emergency voice recognition 24/11/2023 202341067749 A",
        "Dr. K. Sai Prasad Crop selection using Artificial Intelligence 24/11/2023 202341067755 A",
        "Dr. K. Sai Prasad AI based wildlife conservation monitoring 22/12/2023 202341075642 A",
        "Dr. K. Sai Prasad Prediction of Birds And Analysis of Endangered Bird Species 24/11/2023 202341067754 A",
        "Dr. K. Sai Prasad Eye robot for combat surveillance 24/11/2023 202341038966 A",
        "Dr. K. Sai Prasad Humanized voice assistant with NLP and emotion AI 07/03/2025 A20541014976 A",
        "Dr. K. Sai Prasad AI-powered pathole detection--navigating the future 07/03/2025 202541014972 A"
      ],
      "books": [
        "N Chandra Shekar Reddy, K Sai Prasad Cryptography and Network Security",
        "Book chapter: Prasad, Kashi Sai, et al. \"Enhancing Medical Diagnosis Through Multimodal Medical Image Fusion.\" Enhancing Medical Imaging with Emerging Technologies, edited by Avinash Kumar Sharma, et al., IGI Global Scientific Publishing, 2024, pp. 197-209. https://doi.org/10.4018/979-8-3693-5261-8.ch012 (IGI Global)",
        "Book chapter: Kashi Sai Prasad, S. Pasupathy, \"Video-Based Abnormal Driving Behavior Detection and Risk Control Using Machine Learning,\" in Algorithms for Intelligent Systems,, pp. 9--21. doi: 10.1007/978-981-19-1669-4_2. (Springer)",
        "Book chapter: K. Sai Prasad, S. Pasupathy, \"A Deep Learning Approach to Analyze Traffic Congestions for Effective Traffic Management,\" in Cybernetics, Cognition and Machine Learning Applications,, pp. 1--8. doi: 10.1007/978-981-19-1484-3_1. (Springer)",
        "Book chapter: Reddy, P.S., Keerthika, V., Prasad, K.S., Kumar, B.A. (2022). Monitoring Suspicious Discussion on Online Forum. In: Garcia Diaz, V., Rincón Aponte, G.J. (eds) Confidential Computing. Advanced Technologies and Societal Change. Springer, Singapore. https://doi.org/10.1007/978-981-19-3045-4_6 (Springer)",
        "Book chapter: Ajmeera Kiran, C. Vinothini, C. Sathya, M. Jayanthi, K. Sai Prasad, P. Chinnasamy, “An Efficient Prediction of Kidney Disease Using Machine Learning Algorithms,” Book – “Engineering, Science, and Sustainability” Advancements in Technology and Techniques, 1st Edition, 2023, CRC Press."
      ]
    }
  },
  {
    "slug": "khobragade-pithamber-ece",
    "name": "Khobragade Pithamber",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "experience": "19",
      "description": "I am an Assistant Professor with 19 years of teaching experience in engineering education, with a strong commitment to academic excellence, student mentoring, and professional development. My primary area of interest is Very Large-Scale Integration (VLSI) design, with a focus on digital system design, HDL-based design methodologies, and FPGA implementation.\nThroughout my academic career, I have been dedicated to delivering quality education, strengthening students’ conceptual understanding, and promoting practical, application-oriented learning. My technical interests include digital electronics, Linear and Digital Integrated Circuits, Verilog HDL programming, and FPGA-based design using Xilinx Vivado. I actively encourage students to develop analytical thinking, problem-solving abilities, and technical proficiency through laboratory exercises and project-based learning.\nI aspire to contribute to academic advancement through effective teaching practices, curriculum development, student guidance, and research-oriented activities. My professional objective is to nurture competent engineering graduates equipped with strong technical foundations and the skills necessary to meet the evolving demands of the semiconductor and VLSI industry.",
      "googleScholar": "https://scholar.google.com/citations?user=5daE6MoAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=59378287700",
      "orcid": "https://orcid.org/0009-0006-4816-8736",
      "qualifications": [
        "B.Tech. (ECE)"
      ],
      "subjectsTaught": [
        "VLSI",
        "Signal and systema",
        "Digital image processing",
        "LDIC",
        "MPMC",
        "EDC and EMTEL"
      ],
      "patents": [
        "Broad spectrum fixed station Antenna covering the 0.7-1 GHz Band"
      ]
    }
  },
  {
    "slug": "l-ratna-priya-hs",
    "name": "L RATNA PRIYA",
    "department": "hs",
    "designation": "Assistant professor",
    "set": {
      "description": "Over nearly two decades in higher education, I have focused on delivering high-impact instruction, developing comprehensive curricula, and mentoring students to unlock their full analytical potential. My teaching philosophy centers on bridging the gap between abstract mathematical concepts and practical, real-world applications to build strong critical-thinking skills. Beyond my daily classroom responsibilities, I actively contribute to departmental initiatives, academic committees, and continuous professional development to stay aligned with modern pedagogical strategies.",
      "qualifications": [
        "B.Sc",
        "M.Sc"
      ],
      "specialization": [
        "M.Sc maths"
      ]
    }
  },
  {
    "slug": "m-ramesh-naik-aiml",
    "name": "Mr. M Ramesh Naik",
    "department": "aiml",
    "designation": "Assistant professor",
    "set": {
      "email": "rameshnaik.maloth@mlrit.ac.in",
      "description": "Mr. Ramesh Naik serves as an Assistant Professor in the Department of Artificial Intelligence and Machine Learning (AI & ML), dedicated to delivering quality engineering education through innovative teaching and student-centered learning approaches. With expertise in Artificial Intelligence, Knowledge Representation and Reasoning, and Computer Networks, M Ramesh Naik strives to bridge theoretical concepts with practical applications, enabling students to develop strong analytical and problem-solving skills.",
      "linkedin": "https://www.linkedin.com/in/ramesh-naik-maloth-17b07b422",
      "qualifications": [
        "B Tech",
        "M Tech"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Networks"
      ],
      "subjectsTaught": [
        "Computer Networks",
        "IT Workshop",
        "HCI"
      ],
      "publications": [
        "EVALUATING CNN DEPTH AND WIDTH TRADE-OFFS FOR EFFICIENT IMAGE CLASSFICATION/CONFERENCE/2026",
        "STYLE TRANSFER AND IMAGE ENHANCEMENT USING GAN-INTEGRATED CNN ARCHITECURES/CONFERENCE/2026"
      ]
    }
  },
  {
    "slug": "m-s-sabitha-cse",
    "name": "M.S.Sabitha",
    "department": "cse",
    "designation": "Assistant professor",
    "set": {
      "description": "M.S. Sabitha is a dedicated educator in the Department of Computer Science and Engineering at MLR Institute of Technology, Hyderabad. She is passionate about teaching, technology, and continuous professional development. Her areas of interest include Computer Networks, Database Management Systems, Artificial Intelligence, and emerging technologies.\nShe actively incorporates innovative teaching methodologies, AI-powered learning tools, activity-based learning, and Outcome-Based Education (OBE) to enhance student engagement and academic performance.",
      "orcid": "https://orcid.org/0009-0002-7396-8066",
      "qualifications": [
        "BSC computers",
        "MSc computer science, MTech Computer Science"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Networks"
      ],
      "subjectsTaught": [
        "HCI",
        "STF",
        "DBMS",
        "Introduction to AI",
        "IRS"
      ]
    }
  },
  {
    "slug": "mrs-g-anitha-it",
    "name": "Mrs. G. Anitha",
    "department": "it",
    "designation": "Assistant Professor",
    "set": {
      "photo": "/faculty-new/cse/cse-gunti-anitha.jpg"
    },
    "fill": {
      "experience": "15",
      "email": "anitha.g@mlrinstitutions.ac.in",
      "description": "I am a passionate and dedicated academician in the field of Computer Science and Engineering, committed to continuous learning and professional excellence. With a strong interest in emerging technologies and digital transformation, I strive to equip students with the knowledge, skills, and innovative mindset required to succeed in a rapidly evolving technological landscape. My teaching philosophy emphasizes student-centered learning, critical thinking, and practical application of concepts. Alongside my academic responsibilities, I actively mentor and counsel students, guiding them in their academic, professional, and personal development to help them achieve their goals and become responsible technology professionals.",
      "googleScholar": "https://scholar.google.com/citations?user=WjiO7QkAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57213502273",
      "orcid": "https://orcid.org/0000-0002-0578-062X",
      "qualifications": [
        "B.E (IT) -2005",
        "M.Tech (CSE) -2010",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Machine Learning",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "COA",
        "BEA"
      ],
      "publications": [
        "Missing person identification system Aip Conference Proceedings/ conference 2023",
        "Automatic Classification of Plant Leaves along with Mean Filtering and Support Vector Machine 5th International Conference on Trends in Electronics and Informatics Icoei 2021",
        "Plant Disease Detection using Convolutional Neural Networks 5th International Conference on Trends in Electronics and Informatics Icoei 2021",
        "Machine learning based oozie workflow for hive query schedule mechanism Proceedings of the International Conference on Smart Systems and Inventive Technology Icssit 2018",
        "Analyzing geographical events map reduce International Journal of Engineering and Technology Uae 7(3.6 Special Issue 6) 2018",
        "Design and implementation of voice alert based notification android app Journal of Advanced Research in Dynamical and Control Systems 10(3 Special Issue) 2018",
        "Secured communication using modified Needham Schroeder Protocol Journal of Advanced Research in Dynamical and Control Systems 10(3 Special Issue) 2018"
      ],
      "patents": [
        "SYSTEM/METHOD TO REVOCATION AND ACCOUNTABILITY OF DATA ACCESS CONTROL IN CLOUD STORAGE (21) Application No.202241025433 A Publication Date : 13/05/2022 The Patent Office Journal No. 19/2022 Dated 13/05/2022 29867"
      ]
    }
  },
  {
    "slug": "ms-b-sushma-it",
    "name": "Ms. B. Sushma",
    "department": "it",
    "designation": "Assistant Professor",
    "set": {
      "photo": "/faculty-new/cse/cse-bhattiprolu-sushma.jpg"
    },
    "fill": {
      "experience": "10",
      "email": "sushmab@mlrinstitutions.ac.in",
      "description": "I am a dedicated and enthusiastic academic professional with an M.Tech in Software Engineering from JNTUH and over 10 years of teaching experience in the field of Computer Science and Engineering. I have worked as an Associate Professor at KIET College of Engineering, Kakinada, where I served as M.Tech Coordinator, Project Coordinator, and STTP Workshop Coordinator. My teaching expertise includes Computer Networks, Operating Systems, Software Engineering, Computer Organization and Architecture, and C++. I possess strong technical skills in Java, C++, databases, networking, web technologies, and software engineering tools. Throughout my career, I have guided numerous undergraduate and postgraduate projects and published research papers in areas such as web mining, cloud computing, machine learning, and deep learning. I am committed to continuous learning, quality education, research excellence, and effective teamwork.",
      "linkedin": "https://www.linkedin.com/in/b-sushma-7798a13a9",
      "qualifications": [
        "b.tech",
        "m.tech",
        "Ph.D — jntuh registered"
      ],
      "specialization": [
        "Cyber Security"
      ],
      "subjectsTaught": [
        "DBMS",
        "Data mining"
      ],
      "publications": [
        "AI-Driven Detection of Distracted Drivers to Prevent Road Accidents"
      ],
      "patents": [
        "A SYSTEM/METHOD TO DEFECT EXPOSURE IN VEGETABLES AND FRUITS USING MACHINE LEARNING ALGORITHMS"
      ]
    }
  },
  {
    "slug": "ms-madhavi-banala-csit",
    "name": "Ms. Madhavi Banala",
    "department": "csit",
    "designation": "Assistant Professor",
    "set": {
      "photo": "/faculty-new/cse/cse-madhavi.jpg"
    },
    "fill": {
      "email": "madhavibanala@mlrit.ac.in",
      "description": "Madhavi Banala is a faculty member at MLR Institute of Technology with over 3 years of teaching experience in the field of Computer Science. She is dedicated to teaching and mentoring students, helping them build strong technical and problem-solving skills. She strives to make learning engaging and effective through practical examples, real-world applications, and interactive teaching methods. Her areas of interest include programming, data structures, problem-solving, curriculum development, and technology-enabled learning. She is committed to fostering academic excellence and preparing students for successful careers in the ever-evolving technology industry.",
      "googleScholar": "https://scholar.google.com/citations?user=8bkmr9EAAAAJ&hl=en",
      "specialization": [
        "Machine Learning"
      ],
      "subjectsTaught": [
        "PPS and Data structures"
      ],
      "publications": [
        "Heart Disease Detection Using Machine Learning,IEEE,30 April 2024",
        "Digital security for securing private information,IEEE,5 June 2024",
        "Importance of block chain in managing it business,5 June 2024",
        "Artificial intelligence techniques for exploring the future teaching and learning with AI,AIP Conference Proceedings,2024/6/5"
      ]
    }
  },
  {
    "slug": "ms-n-vijayasri-csit",
    "name": "Ms. N. Vijayasri",
    "department": "csit",
    "designation": "Assistant Professor",
    "set": {
      "photo": "/faculty-new/cse/cse-vijayasri-nidadavolu.jpg"
    },
    "fill": {
      "experience": "4",
      "email": "vijayasrivedu@mlrinstitutions.ac.in",
      "description": "I am an Assistant Professor in the Department of Computer Science and Engineering (CSE), dedicated to teaching, research, and student development. I hold a postgraduate degree in Computer Science and Engineering and have experience in teaching various undergraduate courses. My academic interests include Artificial Intelligence, Machine Learning, Data Science, Software Engineering, and emerging computing technologies. I am passionate about guiding students in academic projects, research activities, and technical skill development to prepare them for successful careers in the IT industry. I actively participate in faculty development programs, workshops, seminars, and conferences to enhance my knowledge and teaching effectiveness. My goal is to create an interactive and innovative learning environment that promotes critical thinking, problem-solving skills, and lifelong learning while contributing to academic excellence and the overall growth of the institution.",
      "linkedin": "https://www.linkedin.com/in/vijaya-sri-n-1671b1413",
      "googleScholar": "https://scholar.google.com/citations?user=XPn8KhcAAAAJ&hl=en",
      "orcid": "https://orcid.org/0009-0000-4270-2623",
      "qualifications": [
        "Btech",
        "Mtech",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Cyber Security"
      ],
      "subjectsTaught": [
        "PPS"
      ],
      "publications": [
        "Heart Disease Detection Using Machine Learning,2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC) Year: 2024",
        "Farmease: Bridging the Gap for Farmers in the Digital Ages,2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC) Year: 2024",
        "ML-Based Face Recognition System for marking Attendance in organizations,2024 Global Conference on Communications and Information Technologies (GCCIT)/Year:2024.",
        "Optimizing Scheduling Problems in Cloud Computing Using a Multi-Objective Improved Genetic Algorithm,2025 2nd International Conference On Multidisciplinary Research and Innovations in Engineering (MRIE),Year: 2025",
        "Investigating the Potential of Self-Supervised Learning in Adversarial Machine Learning,2024 International Conference on Advances in Computing Research on Science Engineering and Technology (ACROSET),Year: 2024",
        "Modified Lightweight GIFT Cipher for Secure and Efficient Cryptographic Applications in IoT,2025 World Skills Conference on Universal Data Analytics and Sciences (WorldSUAS),Year: 2025"
      ],
      "patents": [
        "Invention Title:SYSTEM/METHOD TO ENHANCE TOURISM ENGAGEMENT Application Number: 202441074964",
        "Invention Title:SYSTEM/METHOD TO DETECT VIRUS USING CLASSIFICATION-BASED ALGORITHM Application Number: 202441049921",
        "Invention Title: SMART AGRICULTURE AUTOMATIC MONITORING SYSTEM USING ARTIFICIAL INTELLIGENCE Application Number: 202341077570",
        "Invention Title: SYSTEM/METHOD FOR THE FACE SPOOF DETECTION IN ARTIFICIAL NEURAL NETWORKS Application Number: 202341077573",
        "Invention Title: MACHINE LEARNING BASED APPROCHES FOR DETECTING COVID-19 USING CLINICAL TEXT DATA Application Number: 202341077576",
        "Invention Title: WEAPON DETECTION USING ARTIFICIAL INTELLIGENCE AND DEEP LEARNING Application Number: 202341077571",
        "MediLearn: Medical recommendation system Application Number 202541060943"
      ]
    }
  },
  {
    "slug": "n-yuganand-hs",
    "name": "Dr. N YUGANAND",
    "department": "hs",
    "designation": "Associate Professor",
    "set": {
      "description": "I completed my Ph.D. in Physics at BITS Pilani, Hyderabad Campus, in 2023. I have extensive teaching and research experience, with research interests in theoretical physics, optical metamaterials, evanescent waves, wave propagation, quantum mechanics, and computational physics. My research work focuses on metamaterials, mathematical methods in physics, and the application of Cesàro convergence in optical phenomena. I have published research papers in international journals, including Scientific Reports, Journal of Physics Communications, AIP Advances, and Radiation Physics and Chemistry. Apart from teaching and research, I actively participated in academic initiatives that promote innovation, scientific learning, and professional development.",
      "linkedin": "https://www.linkedin.com/in/yuganand-n",
      "qualifications": [
        "B.Sc.",
        "M.Sc,M.Tech CSE",
        "Ph.D in physics"
      ],
      "subjectsTaught": [
        "Applied physics",
        "Engineeing PhysicsAdvanced Engneering Physics",
        "Nanotechnology",
        "Electromagnetic Theory"
      ],
      "publications": [
        "Raman deconvolution, radiation shielding, TL effective and dielectric investigations of Dy³⁺ doped alumina lead borate glasses. Radiation Physics and Chemistry, 224, 112057, 2024",
        "Evanescent wave in multiple slit diffraction and n-array antennas in metamaterial using Cesàro convergence. Scientific Reports, 13(1), 9981, 2023",
        "Metamaterials and Cesàro convergence. AIP Advances, 10(4), 045127, 2020",
        "Rational extensions of non-central potentials: K Haritha et al.. Pramana, 97(4), 179, 2023",
        "Restoration of evanescent waves in lens obeys Cesàro convergence. Journal of Physics Communications, 5(2), 025010, 2021"
      ]
    }
  },
  {
    "slug": "nirmala-kumari-velpula-hs",
    "name": "Dr. Nirmala Kumari Velpula",
    "department": "hs",
    "designation": "Assistant professor",
    "set": {
      "description": "I am Dr. Nirmala Velpula, an English Professor with a Ph.D. in English, dedicated to academic excellence, effective communication, and student development. My professional interests include English language teaching, communication skills, literature, and innovative pedagogical practices. I am passionate about creating an engaging and inclusive learning environment that encourages critical thinking, creativity, and confidence among students. As an educator, I focus on enhancing students' linguistic proficiency, professional communication, and employability skills through interactive and outcome-based teaching methodologies. I strongly believe in integrating technology, active learning strategies, and student-centred approaches to make language learning meaningful and practical. My academic philosophy centres on continuous learning, professional growth, and empowering students with the communication competencies essential for academic success and professional excellence in today's competitive global environment.",
      "orcid": "https://orcid.org/0000-0003-0879-8080",
      "specialization": [
        "Inding Writing in English"
      ],
      "subjectsTaught": [
        "English(ESE)"
      ]
    }
  },
  {
    "slug": "p-v-keerthika-aiml",
    "name": "Mrs. P V Keerthika",
    "department": "aiml",
    "designation": "Assistant professor",
    "set": {
      "experience": "10",
      "email": "vijaykeerthika@mlrinstitutions.ac.in",
      "description": "Mrs. Vijay Keerthika is an Assistant Professor in the Department of Computer Science and Engineering (Artificial Intelligence & Machine Learning) with 10 years of professional experience in teaching, research, and academic administration. She holds a B.Tech. in Computer Science and Engineering and a Master of Engineering (M.E.) in Computer Science and Engineering and is currently pursuing a Ph.D. Her research interests include Artificial Intelligence, Machine Learning, Deep Learning, Network Security, Cyber Security, Intrusion Detection Systems, Cloud Computing, Data Analytics, Explainable Artificial Intelligence (XAI), Intelligent Decision Support Systems, and Sustainable AI Applications. She has published research papers in reputed national and international journals and conference proceedings, including Scientific Reports (Nature Portfolio), and holds a published National Patent. She is committed to academic excellence, quality teaching, student mentoring, and interdisciplinary research, with a focus on developing innovative AI-driven solutions to address real-world challenges.",
      "linkedin": "https://www.linkedin.com/in/mrs-vijay-keerthika-836960422",
      "googleScholar": "https://scholar.google.com/citations?user=OmXIFoQAAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0002-1052-417X",
      "qualifications": [
        "B.Tech-CSE",
        "Master of Engineering-CSE",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Cloud Computing",
        "IoT",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "Java",
        "Full Stack Development",
        "Web programming",
        "Web technologies",
        "Software Engineering",
        "Software Testing",
        "Data mining",
        "Cloud computing"
      ],
      "publications": [
        "Big data Analytics based Tourist Behaviour Analysis International Conference on Communication and Electronics Systems (ICCES) 2021",
        "Rural ecosystem monitoring in food security analysis based on sustainable agriculture: Artificial intelligence application Remote Sensing in Earth Systems Sciences 2021",
        "Biohybrid–AI Marine Sensors for Ocean Health Monitoring under Climate Stress: A Systematic Review Synthesis: A Multidisciplinary Research Journal 2025",
        "Sparse Coding–Driven Deep Learning for Robust Emotional State Recognition from Multichannel Speech Synthesis: A Multidisciplinary Research Journal 2025",
        "Monitoring suspicious discussion on online forum Confidential Computing: Hardware Based Memory Protection 2021",
        "An Intelligent Decision Support Architecture for Clinical Environment based on Artificial Intelligence International Conference on Intelligent Cyber Physical Systems 2025",
        "Multi-linguistic optical character recognition Advances in Aeromechanical Materials for Manufacturing (ICAAMM-2021) 2021",
        "Kissan mart using mobile application Advances in Aeromechanical Materials for Manufacturing (ICAAMM-2021) 2021",
        "Adaptive image watermarking techniques using DTCWT International Journal of Grid and Distributed Computing 2020"
      ],
      "patents": [
        "A System and Method of Deep-Learning-Based Intrusion Detection for Web Applications in a Cloud Environment – National Patent – Published"
      ],
      "books": [
        "Book chapter: Monitoring Suspicious Discussion on Online Forum, Book: Confidential Computing: Hardware Based Memory Protection, Springer, 2022."
      ]
    }
  },
  {
    "slug": "pullela-sravani-ece",
    "name": "Pullela Sravani",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "experience": "1.5",
      "email": "sravanireddy@mlrit.ac.in",
      "orcid": "https://orcid.org/0009-0002-7563-3171"
    }
  },
  {
    "slug": "raghunath-rao-hs",
    "name": "Dr. Raghunath Rao",
    "department": "hs",
    "designation": "Professor",
    "set": {
      "experience": "21",
      "email": "raghunathrao.y@mlrinstitutions.ac.in",
      "description": "Dr. Raghunatha Rao is an educated and dedicated professional who holds a Ph.D. in English and works as a professor in Hyderabad. He is passionate about teaching, improving students’ communication skills, and motivating young learners to achieve academic success. He values knowledge, continuous learning, and personal development.\nHe is a family-oriented person who cares deeply about his wife and two sons. He believes in making thoughtful decisions regarding his family’s well-being, education, and future. As a vegetarian, he is also interested in maintaining a healthy lifestyle through balanced nutrition, regular walking, and practical wellness habits.\nDr. Raghunath Rao appreciates evidence-based information and prefers clear, reliable guidance before making decisions, particularly about health, medicines, and supplements. He is actively interested in improving his English communication and pronunciation while exploring useful ideas from books and personal development resources.",
      "qualifications": [
        "B. com",
        "Ph. D ,English Literature"
      ],
      "specialization": [
        "English Language Teaching"
      ],
      "subjectsTaught": [
        "English",
        "ELCS",
        "AECS",
        "Bcs(mba)"
      ]
    }
  },
  {
    "slug": "rajya-lakshmi-hs",
    "name": "Dr. Rajya Lakshmi",
    "department": "hs",
    "designation": "Assistant professor",
    "set": {
      "experience": "15",
      "email": "rajyalaxmi@mlrit.ac.in",
      "description": "Dr. K. Rajya Lakshmi is an Assistant Professor of English and Soft Skills Trainer at Marri Laxman Reddy Institute of Technology (MLRIT), with over 15 years of experience in teaching, training, and mentoring students. She holds an M.A. and M.Phil. from the English and Foreign Languages University (EFLU), Hyderabad, a PGDELT from Osmania University, and a Ph.D. in English from Anurag University.\nHer expertise includes English language pedagogy, professional communication, soft skills development, interview preparation, and corporate placement training. She has trained thousands of students in communication proficiency, confidence-building, and career readiness, helping them prepare for recruitment processes and workplace challenges. Her academic contributions include curriculum design, syllabus development, interactive teaching methodologies, and faculty development programs. She has presented and published research papers at national and international levels, with research interests in postcolonialism, identity, and gender studies. She is committed to bridging the gap between academic learning and industry expectations through effective teaching, research, student mentorship, and placement-oriented training.",
      "linkedin": "https://www.linkedin.com/in/dr-rajya-lakshmi-kannem-8aa7512ab",
      "googleScholar": "https://scholar.google.com/citations?user=yFzBZ1UAAAAJ&hl=en",
      "qualifications": [
        "B.A. English, Andhra University",
        "M.A. English, Andhra University, 2001",
        "Ph.D — English, Anurag University, 2025"
      ],
      "specialization": [
        "English Language Teaching"
      ],
      "subjectsTaught": [
        "English",
        "Soft Skills"
      ],
      "publications": [
        "“The Theme of Power Dynamics in the Novel The Lives of Others by Neel Mukherjee with Reference to the Theory of Marxism.” International Journal of English and Studies, Vol. 5, No. 7, 2023, pp. 1–5.",
        "“A Study of Vikas Swarup's Q&A as Bildungsroman.” International Research Journal of Engineering and Technology, Vol. 9, No. 9, 2022, pp. 1677–1681.",
        "“Contemporary Realities of Urban Women and the Standard Patterns of Indian Society: A Study from the Novels of Shashi Deshpande and Shobha De.” International Journal of Scientific Research and Engineering Development, Vol. 4, No. 4, 2021, pp. 960–963. ________________________________________"
      ],
      "patents": [
        "A System and Method for Improving English Speaking Skills forJobSeekers using InteractiveDigital Learning Modules"
      ],
      "books": [
        "Book chapter: IGI Global, Scientific Publishing, Newyork,London Digital Pragmatemes in Email, Online Classrooms, Messaging Apps, and Social Media: Contextual Communication in Contemporary Digital Discourse Status: Review is done"
      ]
    }
  },
  {
    "slug": "rayala-sateesh-ece",
    "name": "RAYALA SATEESH",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "description": "Mr. R. Sateesh is an Assistant Professor in the Department of Electronics and Communication Engineering (ECE), with over 12 years of teaching experience in engineering education. He holds an M.Tech. in Signal Processing and specializes in Digital Signal Processing, MATLAB programming, and LabVIEW applications. His teaching expertise includes Signals and Systems, Microprocessors and Microcontrollers, Digital Logic Design, and Electronic Devices. He actively contributes to academic administration as the Department Coordinator for Training and Placements and the Department Coordinator for Alumni and Internships, along with responsibilities in NBA/NAAC activities and student mentoring. He is a Certified LabVIEW Associate Developer (CLAD) and has earned several NPTEL certifications, including recognition as an NPTEL topper in Computer Networks and Internet Protocols. He has qualified the GATE examination in Electronics and Communication Engineering in 2011, 2013, and 2019. His research interests include signal processing and emerging engineering applications.",
      "googleScholar": "https://scholar.google.com/citations?user=qTgfBJMAAAAJ&hl=en",
      "qualifications": [
        "BTECH-Electronics and Communication Engineering",
        "MTECH-Systems and Signal Processing"
      ],
      "specialization": [
        "VLSI",
        "Embedded Systems",
        "Signal Processing"
      ],
      "subjectsTaught": [
        "Digital Signal Processing",
        "Signals and Systems",
        "Microprocessors and Microcontrollers",
        "Digital Electronics",
        "Electronic Devices",
        "Digital Electronics and Computer Organization"
      ],
      "books": [
        "Book chapter: 2024-Brain Tumor Detection Using MATLAB and Image Processing"
      ]
    }
  },
  {
    "slug": "s-naveen-kumar-ece",
    "name": "S. Naveen Kumar",
    "department": "ece",
    "designation": "Assistant professor",
    "set": {
      "email": "naveenkumarsarva@mlrit.ac.in",
      "description": "S. Naveen Kumar is an Assistant Professor in the Department of Electronics and Communication Engineering (ECE) at MLR Institute of Technology, Hyderabad, Telangana, India. With 23 years of teaching experience, I am currently pursuing a Ph.D. I have 3 journals & 16 conferences publications. My academic and research interests include Image Processing, Signal Processing, and Communication Systems. I am dedicated to delivering quality technical education and fostering a strong foundation in engineering principles among students. My professional interests include exploring emerging technologies, encouraging analytical thinking, and promoting research-oriented learning. I strive to contribute to academic excellence through effective teaching, continuous learning, and student mentoring.",
      "specialization": [
        "Image & Signal Processing"
      ],
      "subjectsTaught": [
        "DSP",
        "FIP",
        "LDICA",
        "EMI",
        "POC",
        "DECO",
        "EDA"
      ],
      "publications": [
        "A Hybrid Deep Feature Extraction Framework with Quantum Grey Wolf Optimization for Enhanced Content-Based Image Retrieval – Journal – 2026",
        "Enhancement of 5G's Aerial Coverage with Unmanned Aerial Vehicles (UAVs): Apply AI-Based Path Planning and Interference Mitigation – Conference – 2025",
        "MAC Scheduling and Traffic Control Prioritization with Object Detection Using Artificial Intelligence in IoT-SDN based Smart Agriculture – Conference – 2025",
        "Multi-Scale Contextual Feature Fusion Network for Robust Skin Lesion Recognition – Conference – 2025",
        "Energy-Efficient Deep Learning Framework for Skin Lesion Analysis on Wearable and Mobile Devices – Conference – 2025",
        "Dorsal Hand Vein Pattern Recognition Using SIFT and SURF for Scalable Feature Extraction – Conference – 2025",
        "Efficient Decision-Making with Real-Time Equipment Health Forecasting: Machine Learning-Based Condition Monitoring in IIoT – Conference – 2025",
        "Intelligent Energy Prediction Mechanism for Smart Buildings Using CNN-BiLSTM and Occupant Count Data – Conference – 2025",
        "Integrating Trust-Based Hybrid Recommendation Systems with Soft Computing Techniques for Effective Recommendations – Conference – 2025",
        "Detection of Credit Card Fraud: An Analytical Accounting Perspective Using Classification Algorithms – Conference – 2025",
        "Implementing RNN and LSTM Models to Electrical Load Predictions – Conference – 2024",
        "Machine Learning in Economic Forecasting: A Comprehensive Review – Conference – 2024",
        "Design and Development of a Touch Free Smart Home Controlling System Based on Virtual Reality (VR) Technology – Conference – 2024",
        "A Novel Python Based Fake Jobs Post Identification And Analysis Methodology Using Elevated Learning Strategy – Conference – 2024",
        "A Critical Analysis of Genetic Algorithms for Optimized Solutions – Conference – 2024",
        "Utilization of Dynamic Spectrum for Cognitive Radio Systems Enabled by Smart Sensing – Conference – 2024",
        "QWO-IRV2 Deep Learning Model for Performing Retrieval of Multi Object Images– Journal – 2024",
        "Fusion of CNN-QCSO for Content Based Image Retrieval – Journal - 2023"
      ],
      "patents": [
        "FPGA Accelerator for High-Speed Computational Single MAC Architecture"
      ]
    }
  },
  {
    "slug": "s-sandhya-rani-cse-ds",
    "name": "Dr. S. Sandhya Rani",
    "department": "cse-ds",
    "designation": "Associate Professor",
    "set": {
      "experience": "16",
      "email": "ssandhyaranicse@mlrit.ac.in",
      "description": "Dr Sandhya Rani Sarlana working as Associate Professor in MLRIT in CSE-DS\nShe had total 18years of experience and she published 14 journal papers, 13bpatents published ,3bboks and 2 book chapters she had ISTE, CSI life time memberships and also had another memberships like IAEEEE, IAENG she completed PhD from JNTUH in CSE Department in the Year 2022 January, she completed her PDF from Singapore Institute of technology in the year 2026",
      "googleScholar": "https://scholar.google.com/citations?user=ISEI17oAAAAJ&hl=en",
      "qualifications": [
        "B.Tech CSE",
        "MTECH CSE",
        "Ph.D — JNTUH CSE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Networks",
        "Deep Learning"
      ],
      "subjectsTaught": [
        "OOAD",
        "STM",
        "WAD",
        "SPM",
        "DAA",
        "JAVA"
      ]
    }
  },
  {
    "slug": "sasmita-kumari-pradhan-cse",
    "name": "sasmita kumari pradhan",
    "department": "cse",
    "designation": "Assistant professor",
    "set": {
      "googleScholar": "https://scholar.google.com/citations?user=2gm84qAAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57311407800",
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "IoT"
      ],
      "subjectsTaught": [
        "Python",
        "ACD",
        "MAD",
        "DBMS"
      ],
      "publications": [
        "Building a Community Safety Alert System using Twilio for Rapid Emergency Communication. 2026 International Conference on Connected Intelligence for Industrial Applications (CI2A)",
        "CyberBERT: An Intelligent Transformer-Based NLP Framework for High-Accuracy Cyber Threat Classification 2026 1st International Conference on Emerging Trends in Advancements and Applications of Computational Intelligence Techniques (ETAACT)",
        "Attention-Driven Convolutional Neural Network for Real-Time Driver Drowsiness and Inattention Awareness 2026 9th International Conference on Intelligent Computing and Control Systems (ICICCS)",
        "Temporal Fusion Transformer–Based Early Prediction of Sepsis in ICU Patients Using Multivariate Vital Signs and Laboratory Time-Series Data 2025 1st International Conference on Advancement in Futuristic Technologies (ICAFT)",
        "Fake Currency Detection Using Convolutional Neural Network and Image Processing 2024 15th International Conference on Computing Communication and Networking Technologies (ICCCNT)",
        "Credit Card Fraud Detection Using Artificial Neural Networks and Random Forest Algorithms 2021 5th International Conference on Electronics, Communication and Aerospace Technology (ICECA)"
      ],
      "books": [
        "Big Data Analytics: Statistical, Machine Learning, and Deep Learning Approaches by Kalpana Gotlur (Author), Dr.Anusha Kollu Gotlur (Author), M. Sravani (Author), Dr. P. Madhuri Paul (Author), Mrs Gotlur Kalpana (Author), Mrs Sasmita Kumari Pradhan (Author) Format: Kindle Edition",
        "Product details ASIN : B0GLJMG95L Accessibility : Learn more Publication date : 4 February 2026 Language : English File size : 3.9 MB Screen Reader : Supported Enhanced typesetting : Enabled X-Ray : Not Enabled Word Wise : Not Enabled Print length : 189 pages Page Flip : Enabled Reading age : 11 - 18 years"
      ]
    }
  },
  {
    "slug": "sridhar-mourya-cse-ds",
    "name": "Dr. Sridhar Mourya",
    "department": "cse-ds",
    "designation": "Associate Professor",
    "set": {
      "experience": "20",
      "email": "sridharmourya@mlrit.ac.in",
      "description": "I completed BE from Osmania University in year 2004 and M.Tech from Osmania University in year 2010. I was completed PhD from JNTUH in 2025. My research interests are Data Mining, Machine Learning and Cloud Computing. I am currently working as an Assistant Professor in MLRIT Hyderabad and has around 20 years of experience in teaching.",
      "linkedin": "https://www.linkedin.com/in/sridhar-mourya-5a96278a",
      "googleScholar": "https://scholar.google.com/citations?user=Pc5kFcAAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57205318086",
      "orcid": "https://orcid.org/0009-0002-8751-9632",
      "qualifications": [
        "M.Tech"
      ],
      "specialization": [
        "Machine Learning",
        "Cloud Computing",
        "Data Mining"
      ],
      "subjectsTaught": [
        "DWDM",
        "C programming",
        "SPM"
      ]
    }
  },
  {
    "slug": "sudhakar-hs",
    "name": "Dr. Sudhakar",
    "department": "hs",
    "designation": "Assistant professor",
    "set": {
      "experience": "4 years 2 months",
      "email": "drsudhakar@mlrit.ac.in",
      "description": "Dr. M. Sudhakar, is currently working as a Asst. Professor in the chemistry department. His research area is heterogeneous catalysis on the effective utilization of biomass derived compounds into fuel and fine chemicals. His expertise in identifying active sites through in-situ characterization techniques indicates a deep understanding of catalysis mechanisms and surface interactions. His role as an assistant professor in chemistry, combined with his research focus, likely makes him a valuable mentor for students and a key contributor to advancements in sustainable chemical processes.",
      "linkedin": "https://www.linkedin.com/in/dr-m-sudhakar-b132a040",
      "googleScholar": "https://scholar.google.com/citations?user=hLSSe-oAAAAJ&hl=en",
      "orcid": "https://orcid.org/0009-0008-4886-1367",
      "qualifications": [
        "Ph.D — Osmania University, Telangana"
      ],
      "subjectsTaught": [
        "Engineering Chemistry",
        "Environmental science"
      ],
      "publications": [
        "Vapour phase hydrogenation of aqueous levulinic acid over hydroxyapatite supported metal (M = Pd, Pt, Ru, Cu, Ni) catalysts. Applied Catalysis B: Environmental 180 (2016) 113-120.",
        "Crude bio-glycerol as a hydrogen source for the selective hydrogenation of aromatic nitro compounds over Ru/MgLaO catalyst. Catalysis Communications 74 (2016) 91–94.",
        "Synthesis of 2-Methylpyrazine Using Crude Glycerol over Zn-Cr-O Catalyst: A Value Addition Process for the Utilization of Biodiesel By-Product. Catalysts, 13(2), (2023), 318",
        "Elucidation of surface-active sites by formic acid adsorbed IR studies in the hydrogenation of levulinic acid to valeric acid over rare earth metal doped titania supported nickel catalysts. Catalysis Today 375 (2021) 112-119.",
        "Influence of surface Lewis acid sites for the selective hydrogenation of levulinic acid to γ-valerolactone over Ni–Cu–Al mixed oxide catalyst. Reaction Kinetics, Mechanisms and Catalysis 127 (2) (2019) 601-616."
      ]
    }
  },
  {
    "slug": "v-sravan-kumar-cse-ds",
    "name": "Dr. V. Sravan Kumar",
    "department": "cse-ds",
    "designation": "Associate Professor",
    "set": {
      "experience": "22",
      "email": "sravan.vanam@mlrit.ac.in",
      "description": "Dr V Sravan Kumar was born in Hanumakonda; Warangal District on 04th Aug 1982.He completed his Ph. D in Computer Science and Engineering in 2019. He is currently working as an Associate Professor in the Department of CSE (Data Science) at MLRIT, Hyderabad, Previously worked as a HoD & Associate Professor in the department of Computer Engineering (Software Engineering) at Balaji Institute of Technology &Sciences, Narsampet and Warangal, Worked as TPO for 8 Years at Jayamukhi Institute of Technology and Science. He is having total 22 years of teaching experience. His areas of specializations are Data Mining Applications, Cloud Computing and Artificial Intelligence, Big Data. He was organized 2 international conferences. He is Life Member of ISTE. He has three books in ML and Soft Computing. He has 5 patents and with 1 grant also. He has reviewer for various Scopus journals. He delivered different guest lecturers in various engineering colleges. He is IIC President & ARIIA Nodal officer. He published more than 19 international journals like SCI, Scopus, and UGC Care etc. He received NPTEL certificates in various fields. He has attended more than 20 faculty development programs in various colleges. He many certifications like IBM Blue Mix, PHP & My SQL, IBM SEED program and IBM Certified Associate system Administrator Lotus Notes and Domino8. He has so far guided twenty undergraduate projects and ten postgraduate projects in the area of Data mining, Database Management System, Cloud Computing, Information Security and Cryptography, Artificial Intelligence, ML.",
      "linkedin": "https://www.linkedin.com/in/dr-sravan-kumar-v-93787b8b",
      "googleScholar": "https://scholar.google.com/citations?user=UclYw4kAAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0001-6282-7327",
      "qualifications": [
        "B. Tech- CSE",
        "M. Tech- SE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Data Science",
        "Cloud Computing",
        "IoT",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "ACD",
        "DBMS",
        "IoT",
        "Data Mining",
        "Agile Software",
        "Devops",
        "SPPM",
        "SPM"
      ],
      "publications": [
        "Automated cervical cancer classification using stacked BI-LSTM and optimized spiking neural network with deer hunting optimization algorithm, International Journal of Information Technology, /doi.org/10.1007/s41870-025-02579-w, Accepted: 7 May 2025.",
        "S. K. Vanam, \"Feasibility and Challenges of Utilizing the Terahertz Frequency Band for High-Capacity and Ultra-Fast Wireless Communications in 6G Networks,\", doi: 10.1109/ICRTEECT67512.2025.11448722.",
        "Fake News Disinformation and Deep fakes Leveraging Distributed Ledger Technologies and Block-chain to Combat Digital Deception and Counterfeit Reality, The International journal of analytical and experimental modal analysis, Volume XV, Issue VIII, August/2023 ISSN NO: 0886-9367.",
        "Dr V Sravan Kumar et al / A Comprehensive Survey on Applications, Security Concerns, Attack Mitigation and Secure Routing in IoT, International Research Journal of Multidisciplinary Scope (IRJMS), DOI: 10.47857/irjms.2024.v05i03.0885.",
        "Dr V Sravan Kumar et al / A Comprehensive Survey of Machine Learning in Healthcare: Predicting Heart and Liver Disease, Tuberculosis Detection in Chest X-Ray Images, SSRG International Journal of Electronics and Communication Engineering Volume 11 Issue 5, 155-169, May 2024. Scopus Journal.",
        "Dr V Sravan Kumar et al / Wild Life Animals Image Classification for Photographers using VGG19, International Conference on Research in Sciences, Engineering, and Technology",
        "Dr V Sravan Kumar et al / BCSDNCC: A Secure Block chain SDN framework for IoT and Cloud Computing, International Research Journal of Multidisciplinary Technovation. Vol 6 Iss 3 Year 2024. Scopus Journal.",
        "Dr V Sravan Kumar et al / BANKING CLOUD WITH BLOCKCHAIN SECURITY AND ERROR RECOVERY PROCESS, NEUROQUANTOLOGY | SEPTEMBER 2022 | VOLUME 20 | ISSUE 11 |PAGE 5348-5357|DOI: 10.14704/NQ.2022.20.11.NQ66537. Scopus Journal.",
        "Dr V Sravan Kumar et al / Computer Networks IMPROVING IoT ROUTING PERFORMANCE IN MULTI REGION GEOCASTING, October 2022, Computer Networks, Volume 211, May 2022. SCI Journal. DOI:10.5281/zenodo.6956365"
      ],
      "patents": [
        "International Patent: IOT Based Management and Prediction of Currency Flow through UPI Transaction. 1196409.",
        "International Patent with Grant: AN INTERNET OF THINGS BASED CIVIL ENGINEERING WATER PUMP WITH EMBEDDED SOLAR SYSTEM. Application No: 2021103839",
        "Title of the invention: COMPUTING WIRELESS SENSOR NETWORKS WITH RECONFIGURABLE TECHNOLOGY, Application No.202041004823.",
        "Title of the invention: BASED ON INTERNET OF THINGS RESIDENTIAL ROBBERY COLLUDING METHOD ADOPTING MACHINE LEARNING SYSTEM, Application No. 202041044312.",
        "Title of the invention: ARTIFICIAL INTELLIGENCE BASED GARBAGE CLEARING SYSTEM BASED ON INTERNET OF THINGS, Application No. 202041044302."
      ],
      "books": [
        "Research Opportunities in Artificial Intelligence, ISBN: 9798699491575, kindle Amazon, it was published in 8 countries.",
        "Machine Learning for Beginners, Winkly Publishers, ISBN: 978-39-86317-73-9.",
        "Soft Computing, Winkly Publishers, ISBN: 978-93-7848-68-5.",
        "Book chapter: Impacts of User Acceptance and Behavioral Intention on Electric Ride-Hailing Services, IGI Global Scientific Publishing"
      ]
    }
  },
  {
    "slug": "vishal-nakka-hs",
    "name": "Vishal Nakka",
    "department": "hs",
    "designation": "Assistant professor",
    "set": {
      "experience": "18",
      "description": "English Language Educator with experience in teaching and mentoring engineering students in communication skills, professional English, academic writing, and presentation skills. Skilled in developing engaging classroom activities, guiding students in effective verbal and written communication, and supporting learners in building confidence for academic and professional contexts. Experienced in conducting interactive language-learning sessions and mentoring students to improve their English proficiency and employability skills.",
      "specialization": [
        "Egnlish"
      ]
    }
  },
  {
    "slug": "y-naveen-aiml",
    "name": "Mr. Y Naveen",
    "department": "aiml",
    "designation": "Assistant professor",
    "set": {
      "experience": "3 years 10 months",
      "email": "naveen.y@mlrinstitutions.ac.in",
      "orcid": "https://orcid.org/0009-0006-9431-7368",
      "qualifications": [
        "B. Tech CSE",
        "M.Tech CSE"
      ],
      "specialization": [
        "Artificial Intelligence",
        "Machine Learning",
        "Cloud Computing",
        "IoT",
        "Networks",
        "Software Engineering"
      ],
      "subjectsTaught": [
        "HCI",
        "COI"
      ]
    }
  },
  {
    "slug": "krishna-prasad-jsvr-hs",
    "name": "Krishna Prasad JSVR",
    "department": "hs",
    "designation": "Professor",
    "isNew": true,
    "set": {
      "experience": "36",
      "email": "drkrishna@mlrinstitutions.ac.in",
      "description": "I am a Professor of Mathematics with over 35 years of experience in teaching, research, and academic mentoring at undergraduate and postgraduate levels. I hold a Ph.D. in Mathematics from IIT Kanpur. My teaching expertise includes Engineering Mathematics, Advanced Calculus, Differential Equations, Numerical Analysis, Statistics and Probability, Operations Research, and Fluid Mechanics. My primary research interest is Fluid Mechanics, and I have published approximately 40 research papers in reputed journals. I have successfully guided five Ph.D. scholars and actively contributed to student development, research activities, curriculum delivery, and academic excellence. I am committed to quality education and continuous academic advancement.",
      "linkedin": "https://www.linkedin.com/in/dr-jsvr-krishna-prasad-7369b9314",
      "googleScholar": "https://scholar.google.com/citations?user=ZCmAqw8AAAAJ&hl=en",
      "orcid": "https://orcid.org/0000-0002-9815-3376",
      "qualifications": [
        "B.Sc( Maths)",
        "M.Sc ( Applied Mathematics)",
        "Ph. D ( Maths)"
      ],
      "specialization": [
        "Fluid Mechanics"
      ],
      "subjectsTaught": [
        "Statistics",
        "Probability",
        "Calculus",
        "Matrices",
        "Differential equations"
      ]
    }
  },
  {
    "slug": "banothu-somanna-eee",
    "name": "Banothu Somanna",
    "department": "eee",
    "designation": "Assistant Professor",
    "isNew": true,
    "set": {
      "experience": "2",
      "email": "banothu.somanna@mlrit.ac.in",
      "description": "Dr. Banothu Somanna is an Assistant Professor in the Department of Electrical & Electronics Engineering at MLR Institute of Technology, Hyderabad. He completed his Ph.D. in Electrical Engineering from Maulana Azad National Institute of Technology (MANIT), Bhopal, with research focused on AI-based enhancement of hybrid grid performance. His research interests include renewable energy integration, DC and hybrid AC/DC microgrids, power electronics, EV charging systems, battery energy storage, power quality, and AI-enabled fault detection and adaptive control. He has published research articles in reputed international journals, including Scientific Reports, Renewable Energy Focus, and Science and Technology for Energy Transition, and has contributed to international conferences and book chapters. His teaching interests encompass Power Electronics, Power Systems, Renewable Energy Systems, Microgrids, and Smart Grid Technologies. His current research focuses on developing intelligent, resilient, and sustainable power and energy systems.",
      "linkedin": "https://www.linkedin.com/in/banothu-somanna-608a5b282",
      "googleScholar": "https://scholar.google.com/citations?user=kCOOhbcAAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57219970923",
      "orcid": "https://orcid.org/0009-0005-6439-7507",
      "qualifications": [
        "B.tech, 2014, JNTU HYDERABAD",
        "M.Tech, NIT Patna, 2020",
        "MANIT Bhopal, PhD Thesis Submitted on 24/07/2026"
      ],
      "specialization": [
        "Power Systems"
      ],
      "subjectsTaught": [
        "Power Electronics",
        "High Voltage Engineering",
        "Pss Lab",
        "AUTOCAD Electrical LAB",
        "Bee Lab",
        "Seminar",
        "Research Paper write up"
      ],
      "publications": [
        "Banothu Somanna, Sushma Gupta (2026), Intelligent optimization and adaptive fault management framework for resilient and high-performance DC microgrids, Renewable Energy Focus: 58: 100851, DOI: 10.1016/j.ref.2026.100851.",
        "Banothu Somanna, Sushma Gupta (2026), Adaptive Control-Based Fault Detection Framework for Stable DC Microgrid Operation, Renewable Energy Focus: 58: 100859, DOI: 10.1016/j.ref.2026.100859.",
        "Somanna, B., Sushma Gupta (2026), Advanced algorithm for fault detection and localization in DC microgrids utilizing capacitor current transient analysis for enhanced reliability in DER-integrated systems, Science and Technology for Energy Transition: 81: 3, DOI: 10.2516/stet/2026010.",
        "Somanna, B., Sushma Gupta, et al. (2025), Optimized fault detection and control for enhanced reliability and efficiency in DC microgrids, Scientific Reports: 15: 31161, DOI: 10.1038/s41598-025-98006-y.",
        "Rajender, J., Dubey, M., Kumar, Y., Somanna, B., et al. (2024), Design and analysis of a high-efficiency bi-directional DAB converter for EV charging, Scientific Reports: 14: 23764, DOI: 10.1038/s41598-024-71982-3.",
        "Somanna, B., Sushma Gupta (2025), Enhancing Reliability and Resilience in AC/DC Hybrid Microgrids: A Unified Fault Detection and Control Approach with Optimized-Tuned PI Controller for UPQC, SN Computer Science: 6: 247, DOI: 10.1007/s42979-025-03754-3.",
        "B. Somanna, S. Gupta, B. Linganna, (2025, September 19), High-Efficiency Non-Isolated Dual-Port DC-DC Converter for Solar-Powered EV Charging and Auxiliary Systems, 2025 International Conference on Electrical and Electronics Engineering (ICE3), Gorakhpur, Uttar Pradesh, India.",
        "P. Mandre, B. Somanna, S. Gupta, S. Nema, (2023, February 18), ANN-based Solar MPPT for BLDC Motor Load Using Bidirectional Converter, 2023 IEEE. International Students' Conference on Electrical, Electronics and Computer Science (SCEECS), Bhopal, Madhya Pradesh, India.",
        "B. Somanna, S. Gupta, (2021, December 10), Review of Optimized FSFCL Effects on the Transient Recovery Voltage of a Circuit Breaker at 550 kV, 2021 IEEE 2nd International Conference on Electrical Power and Energy Systems (ICEPES), Bhopal, Madhya Pradesh, India.",
        "B. Somanna, (2020, July 10), Effect of Parameter Optimization on the Performance of FSFCL and CB, 2020 IEEE Students' Conference on Engineering & Systems (SCES), Prayagraj, Uttar Pradesh, India."
      ],
      "books": [
        "Book chapter: B. Somanna, S. Gupta, D. Kumar, Modified Grid-Connected Winds Photovoltaic Cogeneration Using Back-to-Back System, in Renewable Resources and Energy Management, eBook ISBN: 9781003361312.",
        "Book chapter: B. Somanna, S. Gupta, (2025), Brushless DC Motor Driving System Design for an Electric Vehicle, in A.K. Bohre, P.S. Bhowmik, M. Dubey, M.L. Kolhe, S.N. Singh (eds.), Application of Smart Technologies in Power System and Smart Grid, ESDA 2022, Lecture Notes in Electrical Engineering, Vol. 1296, Springer, Singapore, DOI: 10.1007/978-981-97-9916-9_4."
      ]
    }
  },
  {
    "slug": "vinaya-sagar-kommukuri-eee",
    "name": "Vinaya Sagar Kommukuri",
    "department": "eee",
    "designation": "Assistant Professor",
    "isNew": true,
    "set": {
      "email": "vinaysagar@mlrit.ac.in",
      "description": "Dr. Vinay Sagar Kommukuri is an academic and researcher in the field of Electrical and Electronics Engineering, currently associated with MLR Institute of Technology, Hyderabad, India. He holds M.Tech. and Ph.D. degrees in Electrical and Electronics Engineering from NIT Rourkela. His research expertise encompasses power electronic converters, machine drives, power factor correction, multilevel inverter topologies, and renewable energy systems.\nHis research interests include advanced power electronic converters, renewable energy integration, multilevel converter topologies, power quality improvement, and intelligent control techniques. He has contributed to research publications in these areas, with his work receiving citations in the international research community. His academic and research activities focus on the development of efficient power conversion and control technologies for sustainable and renewable energy applications",
      "googleScholar": "https://scholar.google.com/citations?user=_eAvvl4AAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57192915928",
      "orcid": "https://orcid.org/0000-0001-7541-2083",
      "qualifications": [
        "B.Tech , KLCE",
        "M.Tech, NIT Rourkela",
        "Ph.D — Power Electronics , NIT Rourkela"
      ],
      "specialization": [
        "Power Electronics"
      ],
      "subjectsTaught": [
        "Power Electronics",
        "Electrical Drives",
        "Advanced Electrical drives",
        "Control Systems",
        "Switch Gear and Protection",
        "Flexible AC Transmission Systems (FACTS)",
        "Utilization Of Electrical Energy (UEE)"
      ],
      "publications": [
        "Kishor Thakre, Shashikant Soni, Vinaya Sagar Kommukuri & Aditi Chaterjee \"Modular three phase asymmetrical cascaded multilevel inverter with lower number of switches\", International Journal of Modelling and Simulation,27 March 2025, Print ISSN: 0228-6203 Online ISSN: 1925-7082 (ESCI, SCOPUS).",
        "Kishor Thakre, Kanungo Barada Mohanty, Vinaya Sagar Kommukuri, Aditi Chatterjee, Prateek Nigam, Sanjeev Kumar Gupta, \"Modified cascaded multilevel inverter for renewable energy systems with less number of unidirectional switches\", Energy Reports, Volume 8, 2022, Pages 5296-5304, ISSN 2352-4847. (SCIE, SCOPUS).",
        "KB Mohanty, Kishor Thakre, Aditi Chatterjee, Ashwini Kumar Nayak, Vinaya Sagar Kommukuri, (2019) \"Reduction in components using modified topology for asymmetrical multilevel inverter\", World Journal of Engineering, Vol. 16 Issue: 1, pp.71- 77",
        "Thakre, K, Mohanty, KB, Chatterjee, A, Kommukuri, VS. A modified circuit for symmetric and asymmetric multilevel inverter with reduced components counts. Int Trans Electr Energ Syst. 2019",
        "VS Kommukuri, KB Mohanty, A Chatterjee and K Thakre “Modified Bridgeless SEPIC Rectifier for Power factor correction with reduced switch stress operating in Continuous Conduction Mode” JCSC Vol. 27, No. 8 (July 2018). (Web of Science, SCI)",
        "VS Kommukuri, KB Mohanty, K Thakre, A Chatterjee, AK Nayak, “Modified Bridgeless Rectifier for PFC with Minimized Stress”, Jour. of Engg. Tech. (American Society of Eng. Education), 6(1) pg. 72-89, 2017 (Web of Science, SCI)",
        "Thakre, K., Barada Mohanty, VS Kommukuri., & Chatterjee, A. Optimal configuration for cascaded voltage source multilevel inverter based on series connection sub-multilevel inverter. Cogent engineering, 3(1),1261470.2016 (Web of Science, ESCI)",
        "Thakre, K., Barada Mohanty, VS Kommukuri. & Chatterjee, A. “A Topology for Voltage Source Multilevel Inverter with Lower Number of Switches” Jour. of Engg. Tech. (American Society of Eng. Education), 6(1) pg. 1-16, 2017 (Web of Science,SCI)",
        "A Chatterjee, K Mohanty, VS Kommukuri, K Thakre, “Power quality enhancement of single phase grid tied inverters with model predictive current controller” Journal of Renewable and Sustainable Energy 9 (1), pp. 1-18, 2017 (Web of Science,SCI)",
        "A Chatterjee, K Mohanty, VS Kommukuri, K Thakre, “Model predictive current controller for performance enhancement of grid-integrated single-phase photovoltaic distributed generation plants”, Transactions of the Institute of Measurement and Control, 0142331216665686, 2016 (Web of Science,SCI)",
        "A Chatterjee, K Mohanty, VS Kommukuri, K Thakre, “Design and experimental investigation of digital model predictive current controller for single phase grid integratedphotovoltaic systems” Renewable Energy, 108 (438-448), 2017 (Web of Science,SCI) 2",
        "K. Thakre, K. B. Mohanty, VS Kommukuri, & A. Chatterjee “New Topology for Asymmetrical Multilevel Inverter: An Effort to Reduced Device Count” Journal of Circuits, Systems and Computers, 27(4), 2018 (Web of Science,SCI)",
        "Ashwini Kumar Nayak, Kanungo Barada Mohanty, Vinaya Sagar Kommukuri “Adequacy assessment of a 2 area system with renewable integration” 2017 (Web of Science,SCI)",
        "Ashwini Kumar Nayak, Kanungo Barada Mohanty, Vinaya Sagar Kommukuri, KishorThakre, Capacity value estimation of wind power incorporating hourly wind speed, World Journal of Engineering, Vol. 14 Issue: 6, pp.497-502, (2017) (Web of Science, ESCI)"
      ]
    }
  },
  {
    "slug": "reddi-rajesh-kumar-cse",
    "name": "Reddi Rajesh Kumar",
    "department": "cse",
    "designation": "Assistant Professor",
    "isNew": true,
    "set": {
      "experience": "10",
      "email": "rrajesh1808@mlrit.ac.in",
      "description": "Mr.R.Rajesh Kumar is a Asst. Prof. in the Department of CSE at MLR Institute of Technology. He hold a M.Tech. in CSE. HIs areas of interest include Cloud Computing and Networks. He is actively involved in teaching, academic activities, student mentoring, and research initiatives. Their professional interests focus on enhancing academic excellence, promoting innovative learning practices, and contributing to advancements in their field. He aim to support students in developing strong technical knowledge, practical skills, and professional competencies. Through their academic and professional activities, he strive to contribute to institutional development and continuous learning.",
      "linkedin": "https://www.linkedin.com/in/rajesh-kumar-29408a6b",
      "qualifications": [
        "B.Tech. in Computer Science and Engineering",
        "M.Tech. in Computer Science and Engineering"
      ],
      "specialization": [
        "Cloud Computing",
        "Networks"
      ],
      "subjectsTaught": [
        "Software Testing Fundamentals",
        "Human Computer Interaction"
      ]
    }
  },
  {
    "slug": "oruganti-ramesh-cse",
    "name": "Oruganti Ramesh",
    "department": "cse",
    "designation": "Assistant Professor",
    "isNew": true,
    "set": {
      "experience": "10",
      "email": "rameshoruganti@mlrinstitutions.ac.in",
      "description": "Myself Oruganti Ramesh working as Assistant Professor for CSE & Additional Controller of Examinations for Examination Branch since 20th June 2016.",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57200437617",
      "orcid": "https://orcid.org/0000-0002-1463-3904",
      "qualifications": [
        "B Tech(CSE)",
        "M Tech(CSE)"
      ],
      "specialization": [
        "Machine Learning"
      ],
      "subjectsTaught": [
        "OOP through JAVA",
        "STF",
        "COA",
        "STM",
        "DBMS",
        "STMF",
        "IRS"
      ],
      "patents": [
        "Intelligent Federated Learning Framework for Secure and Privacy-Preserving AI Applications"
      ]
    }
  },
  {
    "slug": "guntaka-prabhakara-reddy-cse",
    "name": "Guntaka Prabhakara Reddy",
    "department": "cse",
    "designation": "Associate Professor",
    "isNew": true,
    "set": {
      "experience": "21",
      "email": "guntakap@mlrinstitutions.ac.in",
      "description": "Mr. G. Prabhakara Reddy is an Associate Professor in the Department of Computer Science and Engineering at MLR Institute of Technology. He has 21 years of teaching experience in computer science and information technology. His academic expertise encompasses Operating Systems, Linux Programming, Computer Networks, Database Management Systems, Distributed Computing, Mobile Computing, and Information Retrieval Systems. He holds a Master of Science degree in Information Technology and an M.Tech. in Computer Science, and is currently pursuing a Ph.D. His research interests include network security, quantum-safe cryptography, sentiment analysis, web analytics, wireless networks, biometric authentication, and electronic voting systems. He has published research papers in various journals and conference proceedings, including work on quantum-safe cryptography and sentiment analysis. He is also the author of Concepts of Operating Systems, published by Hi-Tech Publishers in 2017. His professional interests focus on teaching, research, and advancing knowledge in emerging computing technologies.",
      "linkedin": "https://www.linkedin.com/in/prabhakara-reddy-g-65583b74",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=60577608860",
      "orcid": "https://orcid.org/0000-0002-7079-8586",
      "qualifications": [
        "MASTER OF SCIENCE INFORMATION TECHNOLOGY",
        "M.Tech Computer Science",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Cloud Computing",
        "Networks"
      ],
      "subjectsTaught": [
        "Linux Programming",
        "Unix and Networking Programming",
        "Database Management Systems",
        "Operating Systems",
        "Computer Networks",
        "C Programming",
        "Information Retrieval Systems",
        "Mobile Computing. Distributed Computing"
      ],
      "publications": [
        "A paper published in IJCA on Human Body Area Networks, Issue 2, Volume 6,ISSN:2250-1797.",
        "A paper published in IJETED on Biometric Ballot Voting System in General Elections in India, Issue 4, Col. 1,ISSN 2249-6149.",
        "A Paper published on A PC-Based Open Source Voting Machine with an Accessible Voter-Verifiable Paper Ballot., Issue 3,Vol 6, ISSN 2249-6149.",
        "A Paper published on An Introduction of WUBA(Web User Behavior Analysis), issue 11,Volume 2, ISSN: 2321-7782.",
        "A paper published on Multi model Sparse Code for Reranking Of web Image Prediction, Issue 4,Vol. 3,ISSN 2321-7702.",
        "A Paper published in IJITEE on Sentiment Analysis, Issue 9,Vol. 3,ISSN 2278-3075.",
        "Sentiment Analysis On Tweets, International Journal of Innovative Technology and Exploring Engineering, International Journal of Innovative Technology and Exploring Engineering (IJITEE)",
        "Clustering and Summarization with Timelines on tweet streams International Journal of Engineering and Technical Research (IJETR) ISSN: 2321-0869 (O) 2454-4698 (P), Volume-6, Issue-3, November 2016",
        "Quantum-Safe Cryptography for Future-Proof Network Security, 2025 Global Conference on Information Technology and Communication Networks (GITCON) Belagavi, India. Aug 29-31, 2025",
        "Multimodel Sparse code for Reranking of web image prediction, (IJARCSMS) ISSN:2321-7782(online)"
      ],
      "books": [
        "Concepts of Operating Systems, Hi-Tech Publishers- ISBN978-81-298-0126-5, 1st Edition 2017."
      ]
    }
  },
  {
    "slug": "tatipamula-arun-kumar-hs",
    "name": "Tatipamula Arun Kumar",
    "department": "hs",
    "designation": "Professor",
    "isNew": true,
    "set": {
      "experience": "10",
      "email": "arunk_tp@mlrinstitutions.ac.in",
      "description": "Dr. T. Arun Kumar is a Professor of Physics and In-charge of Research and Development at MLR Institute of Technology, Hyderabad, with extensive experience in teaching, research, and academic leadership. His research expertise encompasses liquid crystal technology, electro-optics, photonics, InGaAs-based spatial light modulators (SLMs) for night vision applications, tunable liquid crystal lenses, and photoalignment techniques on chalcogenide glasses. He has pursued postdoctoral research at Ben-Gurion University of the Negev, Israel, and Chonbuk National University, South Korea, and conducted research at the Tokyo Institute of Technology, Japan. He has published 24 research papers, contributed to three patent applications, and received prestigious fellowships, including the PBC Fellowship in Israel and the JSPS G-COE Fellowship in Japan. As an OPTICA-certified reviewer, he contributes to peer review in optics and photonics. He has also convened and co-convened international conferences and Faculty Development Programmes (FDPs), promoting research collaboration and academic excellence",
      "linkedin": "https://www.linkedin.com/in/arun-kumar-tatipamula-8509905b",
      "googleScholar": "https://scholar.google.com/citations?user=4KAq0K0AAAAJ&hl=en",
      "scopus": "https://www.scopus.com/authid/detail.uri?authorId=36182302800",
      "orcid": "https://orcid.org/0000-0001-9202-6010",
      "qualifications": [
        "BSc (MPC)",
        "MSc (Physics)",
        "PhD in Physics from University of Hyderabad"
      ],
      "specialization": [
        "Softmatter and Nanomaterials"
      ],
      "subjectsTaught": [
        "Advanced Engineering Physics"
      ],
      "publications": [
        "Srinivas Pagidi, Surjya Sarathi Bhattacharya, Arun Kumar T, Dan Luo, Surajit Dhara, and Ramesh Manda ”Reconstructing Complex Geometries with High Spatial Resolution Using Far-Field Holographic Technique”, Under Review, Optics and Laser Technology (2026), Impact factor: 5.2, Q1- Journal, SCIE, ISSN NO. 00303992",
        "Ramadevi Sagaru Pathinti, Arun Kumar Tatipamula, Jayalakshmi Vallamkondu, “ZnO nanoparticles dispersed Cholesteric liquid crystal based smart window for energy saving Applications”, J. Alloys Compd, 963, 171198 (2023), Impact factor: 6.2, Q1- Journal, SCIE, ISSN NO. 09258388 https://doi.org/10.1016/j.jallcom.2023.171198",
        "Buchaiah Gollapelli, Seeta Rama Raju Ganji, Arun Kumar Tatipamula, Jayalakshmi Vallamkondu, “Bio-derived chlorophyll dye doped cholesteric liquid crystal films and microdroplets for advanced anti-counterfeiting security labels”, J. Mol. Liq. 363, 119952 (2022), Impact factor: 6.0, Q1- Journal, SCIE, ISSN NO. 18733166 https://doi.org/10.1016/j.molliq.2022.119952",
        "Tatipamula Arun Kumar, Miri Gelbaor Kirzhner, Ashok Chaudhary, Matvey Klebanov and Abdulhalim, “Electro-Optical properties of photoaligned Liquid Crystal cells prepared with obliquely irradiated Chalcogenide glasses”, J. Mol. Liq. 349, 118087 (2022), Impact factor: 6.0, Q1- Journal, SCIE, ISSN NO. 18733166 https://doi.org/10.1016/j.molliq.2021.118087",
        "Buchaiah Gollapalli, Arun Kumar Tatipamula, Ramadevi Suguru Pathinti, Jayalakshmi Vallamkondu, “Detection of Bile acids using Optical Biosensors based on Cholesteric Liquid Crystal Droplets” J. Mater. Chem. C, 9, 13991-14002 (2021), Impact factor: 6.4, Q1- Journal, SCIE, ISSN NO. 20507534 https://doi.org/10.1039/D1TC02801D",
        "Emusani Ramya, Dushyant Kushavah, M. Veeramohan Rao, T. Arun Kumar, and D. Narayana Rao, “Nonlinear Optical Properties of CdSe Quantum Dots Having Different Sizes”, J. Nanosci. Nanotechnol. 20, 1-6, (2020), Impact factor: 1.3, ESCI, ISSN NO. 1533-4880 https://doi.org/10.1166/jnn.2020.18610",
        "Ramesh Manda, Pagidi Srinivas, Surjya Sarathi Bhattacharyya, Hye Sun Yoo, Arun Kumar T, Young Jin Lim, and Seung Hee Lee “Ultrafast switching blue phase liquid crystals diffraction grating stabilized by chiral monomer”, J. Phys. D: Appl. Phys. 51, 185103 (2018), Impact factor: 3.4, Q1- Journal, SCI, ISSN NO. 00223727 https://doi.org/10.1088/1361-6463/aab83f",
        "Chang Suk Lee, Tatipamula Arun Kumar‡, Jin Ho Kim, Joong Hee Lee, Jin Seog Gwag, Gi-Dong Lee and Seung Hee Lee, “Electrically switchable visible to infra-red dual frequency cholesteric liquid crystal light shutter”, J. Mater. Chem. C, 6, 4243-4249 (2018), Impact factor: 6.4, Q1- Journal, SCIE, ISSN NO. 20507534 ‡ Co-first author http://dx.doi.org/10.1039/C8TC00368H",
        "Miri Gelbaor Kirzhner, Tatipamula Arun Kumar, Ashok Chaudhary, Matvey Klebanov, and I. Abdulhalim, “Polar Anchoring Energy Measurement of Photoaligned Nematic Liquid Crystal on Nanodimensional Chalcogenide Glass Films”, J. Mol. Liq. 267, 182-186 (2018), Impact factor: 6.0, Q1- Journal, SCIE, ISSN NO. 18733166 https://doi.org/10.1016/j.molliq.2018.02.088",
        "Lewis Sharpnack, Miri Kirzhner, Dena Agra-Kooijman, Ashok Chaudhary, T. Arun Kumar, Matvey Klebanov, Nina Sheremet, Yuri Reznicov, Ibrahim Abdulhalim, and Satyendra Kumar, “Morphological Anisotropy of Nano-Dimensional Arsenic triSulfide Films”, Mol. Cryst. Liq. Cryst, 647, 307-319 (2017), Impact factor: 0.7, Q3- Journal SCIE, ISSN NO. 15421406 http://dx.doi.org/10.1080/15421406.2017.1289619",
        "N V Sheremet, L Sharpnack, M Gelbaor-Kirzhner, D M Agra-Kooijman, A Chaudhary, T A Kumar, M Klebanov, I Abdulhalim, S Kumar and Yu A Reznikov, “Liquid crystal photoalignment on As2S3 chalcogenide thin films”, J. Phys. D: Appl. Phys. 50, 065306 (2017), Impact factor: 3.4, Q1- Journal, SCI, ISSN NO. 00223727 http://dx.doi.org/10.1088/1361-6463/50/6/065306",
        "Solodar, T. Arun Kumar, G. Sarusi, and I. Abdulhalim,” Infrared to visible image up-conversion using optically addressed spatial light modulator utilizing liquid crystal and InGaAs photodiodes”, Appl. Phys. Lett. 108, 021103 (2016), Impact factor: 4.0, Q1- Journal, SCIE, ISSN NO. 10773118 http://dx.doi.org/10.1063/1.4939903",
        "T. Arun Kumar, M. A. Mohiddon, N. Dutta, Nirmal K. Viswanathan, and Surajit Dhara,” Detection of phase transitions from the study of whispering gallery mode resonance in liquid crystal droplets”, Appl. Phys. Lett. 106, 051101 (2015), Impact factor: 4.0 Q1- Journal, SCIE, ISSN NO. 10773118 http://dx.doi.org/10.1063/1.4906615 (i) Cover page http://scitation.aip.org/content/aip/journal/apl/106/5/section?pageSize =20&page=1 (ii) Best of the featured articles of 2015",
        "Tsofnat Safrani, Tatipamula Arun Kumar, Matvey Klebanov, Neta Arad-Vosk, Rotem Beach, Amir Sa'ar, Ibrahim Abdulhalim, Gabby Sarusi and Yuval Golan,” Chemically deposited PbS thin film photoconducting layers for optically addressed spatial light modulators”, J. Mater. Chem. C, 2, 9132 (2014), Impact factor: 6.4, Q1- Journal, SCIE, ISSN NO. 20507534 http://dx.doi.org/10.1039/c4tc01571a",
        "D. Venkata Sai, T. Arun Kumar, W. Haase, Arun Roy and Surajit Dhara, “Effect of smectic short-range order on the discontinuous anchoring transition in nematic liquid crystals”, J. Chem. Phys. 141, 044706 (2014), Impact factor: 4.4, Q1- Journal, SCIE, ISSN NO. 10897690 http://dx.doi.org/10.1063/1.4890532",
        "T. Arun Kumar, K. V. Le, S. Aya, K. Fukuda, F. Araoka, K. Ishikawa, J. Watanabe, S. Dhara, and H. Takezoe, “Anchoring transition in a nematic liquid crystal doped with chiral agents”, Phase Trans. 85, 888 (2012), Impact factor: 1.6, Q1- Journal, ESCI, ISSN NO. 10290338 http://dx.doi.org/10.1080/01411594.2012.692092",
        "T. Arun Kumar, V. S. S. Sastry, K. Ishikawa, H. Takezoe, N. V. Madhusudana and S. Dhara, “Effect of Electric Field on Defects in a Nematic Liquid Crystal with Variable Surface Anchoring”, Liq. Cryst. 38, 971 (2011), Impact factor: 2.2, Q2- Journal, SCI, ISSN NO. 02678292 http://dx.doi.org/10.1080/02678292.2011.587962",
        "T. Arun Kumar, K. V. Le, J. K. Kim, H. Takezoe and S. Dhara, “Alignment of Unconventional Nematic Liquid Crystals”, Liq. Cryst. 38, 917 (2011), Impact factor: 2.2 Q2- Journal, SCI, ISSN NO. 2678292 http://dx.doi.org/10.1080/02678292.2011.585522",
        "T. Arun Kumar, H. Takezoe and S. Dhara, “Perfluoropolymer as Planar Alignment Layer for Liquid Crystal Mixtures”, Jpn. J. Appl. Phys. 50 040203 (2011), Impact factor: 1.5, Q2- Journal, SCI, ISSN NO. 13474065 http://dx.doi.org/10.1143/JJAP.50.040203",
        "P. Sathyanarayana, T. Arun Kumar, V. S. S. Sastry, M. Mathews, Q. Li, H. Takezoe and S. Dhara, “Rotational Viscosity of a Bent-Core Nematic Liquid Crystal”, Appl. Phys. Exp. 3, 091702 (2010), Impact factor: 2.3, Q1- Journal, SCI, ISSN NO. 18820786 http://dx.doi.org/10.1143/APEX.3.091702",
        "T. Arun Kumar, P. Sathyanarayana, V. S. S. Sastry, H. Takezoe, N. V. Madhusudana and S. Dhara, “Temperature and electric-field-induced inverse Freedericksz transition in a nematogen with weak surface anchoring”, Phys. Rev. E 82, 011701 (2010) Impact factor: 2.4, Q1- Journal, SCIE, ISSN NO. 24700045 http://dx.doi.org/10.1103/PhysRevE.82.011701",
        "S. Dhara, T. Arun Kumar, K. Ishikawa and H. Takezoe, “Thermotropic uniaxial nematic liquid crystal with ±1/2 strength disclinations: defect-antidefect production and correlation”, J. Phys.: Condens. Matter., 21, 505103 (2009), Impact factor: 2.7 Q1- Journal, SCI, ISSN NO. 9538984 http://dx.doi.org/10.1088/0953-8984/21/50/505103 Conference papers",
        "Venkata Sai Dasari, Tatipamula Arun Kumar, E. Ramya, “Optical, dielectric and elastic studies of high birefringent ambient temperature nematic liquid crystal mixtures having similar molecular cores” Materials Today Proceedings: 64, 1, 900-2 (2022), SCOPUS, ISSN NO. 22147853 Name of the Conference: International Conference on Advanced Materials for Innovation and Sustainability (ICAMIS-2022) https://doi.org/10.1016/j.matpr.2022.06.049",
        "Arun Kumar Tatipamula, Jayalakshmi Vallamkond, Ramya Emusani, Srinivas Rao Koppula, “Coumarin based Photoalignment Material and its Application to Liquid Crystal Devices”, AIP Conference Proceedings 2492, 050015 (2023) SCOPUS, ISSN NO. 0094243X"
      ],
      "patents": [
        "Micropatterned Surface for Controlling Corrosion on Steel Surface Authors: A Vivek Anand, Muhammed Anaz Khan, T Arun Kumar Application No. 202441079798 A; Publication date: 25/10/2024",
        "Intelligent IOT Network Architecture for Indoor Plantation Authors: Dr. Mahendra Vucha, Dr. Koppula Srinivas Rao, Mr. Kaleru Sai Kiran, Mrs. Boddireddy Madhuri, Mr. B. Bhaskar, Mr. Dontham Laxma Reddy, Dr. Tatipamula Arun Kumar, Mr. Y. Raghunatha Rao Application No. 202141059769 A; Publication date: 04/02/2022",
        "Method To Evaluate Display Device Parameters Using Image Analysis Technique Authors: Dr. Sailaja Mattaparthi, Dr. I. V. Shankar, Dr. Roshan Jose, Dr. Tatipamula Arun Kumar, Dr Amrita Saha, Dr. Parameswari Akshinthala, Dr. Periyakaruppan Pradeep Kumar, Mr. Sri Ram Shiva Kumar Application No. 202141059986 A; Publication date: 31/12/2021"
      ]
    }
  },
  {
    "slug": "m-vijaya-lakshmi-hs",
    "name": "M. Vijaya Lakshmi",
    "department": "hs",
    "designation": "Assistant Professor",
    "isNew": true,
    "set": {
      "experience": "21",
      "email": "vijaya@mlrit.ac.in",
      "qualifications": [
        "B. Sc",
        "M. Sc",
        "Ph.D (Pursuing)"
      ],
      "specialization": [
        "Mathematics"
      ],
      "subjectsTaught": [
        "COSM",
        "Ltnmcv",
        "ODEVC"
      ]
    }
  }
]

const COLUMN = {
  experience: 'experience',
  email: 'email',
  description: 'description',
  linkedin: 'profile_links_linkedin',
  googleScholar: 'profile_links_google_scholar',
  scopus: 'profile_links_scopus',
  orcid: 'profile_links_orcid',
  photo: 'photo',
} as const

const LISTS = [
  ['faculty_qualifications', 'qualifications'],
  ['faculty_specialization', 'specialization'],
  ['faculty_subjects_taught', 'subjectsTaught'],
  ['faculty_publications', 'publications'],
  ['faculty_patents', 'patents'],
  ['faculty_books', 'books'],
] as const

const NEW_ORDER = 1000

export async function up({ db, payload }: MigrateUpArgs): Promise<void> {
  let created = 0
  let updated = 0

  for (const c of CHANGES) {
    const scalars: { key: keyof typeof COLUMN; value: string; mode: 'set' | 'fill' }[] = []
    for (const mode of ['fill', 'set'] as const) {
      for (const key of Object.keys(COLUMN) as (keyof typeof COLUMN)[]) {
        const value = c[mode]?.[key]
        if (value) scalars.push({ key, value, mode })
      }
    }
    // `set` wins if a key is in both
    const byKey = new Map(scalars.map((s) => [s.key, s]))
    const chosen = [...byKey.values()]

    const columns = ['name', 'designation', 'department', 'is_hod', 'image_alt', 'order', 'slug', ...chosen.map((s) => COLUMN[s.key])]
    const values = [
      sql`${c.name}`,
      sql`${c.designation}`,
      sql`${c.department}::"payload"."enum_faculty_department"`,
      sql`${false}`,
      sql`${`Portrait of ${c.name}`}`,
      sql`${NEW_ORDER}`,
      sql`${c.slug}`,
      ...chosen.map((s) => sql`${s.value}`),
    ]
    const updates = chosen.map((s) => {
      const col = COLUMN[s.key]
      return s.mode === 'fill'
        ? sql.raw(`"${col}" = COALESCE(NULLIF("payload"."faculty"."${col}", ''), EXCLUDED."${col}")`)
        : sql.raw(`"${col}" = EXCLUDED."${col}"`)
    })
    updates.push(sql.raw(`"updated_at" = now()`))

    const res = await db.execute(sql`
      INSERT INTO "payload"."faculty" (${sql.join(columns.map((col) => sql.raw(`"${col}"`)), sql`, `)})
      VALUES (${sql.join(values, sql`, `)})
      ON CONFLICT ("slug") DO UPDATE SET ${sql.join(updates, sql`, `)}
      RETURNING "id", ("xmax" = 0) AS "inserted"
    `)
    const row = res.rows[0] as { id: number; inserted: boolean }
    if (row.inserted) created += 1
    else updated += 1

    for (const [table, key] of LISTS) {
      const setItems = c.set?.[key] ?? []
      const fillItems = c.fill?.[key] ?? []
      let items = setItems
      if (setItems.length) {
        await db.execute(sql`DELETE FROM ${sql.raw(`"payload"."${table}"`)} WHERE "_parent_id" = ${row.id}`)
      } else if (fillItems.length) {
        const existing = await db.execute(sql`SELECT 1 FROM ${sql.raw(`"payload"."${table}"`)} WHERE "_parent_id" = ${row.id} LIMIT 1`)
        if (existing.rows.length) continue // filled in the meantime: leave it
        items = fillItems
      }
      if (!items.length) continue
      const rows = items.map((value, i) => sql`(${i + 1}, ${row.id}, ${randomUUID()}, ${value})`)
      await db.execute(sql`
        INSERT INTO ${sql.raw(`"payload"."${table}"`)} ("_order", "_parent_id", "id", "value")
        VALUES ${sql.join(rows, sql`, `)}
      `)
    }
  }

  payload.logger.info(`faculty sheet sync: created ${created}, updated ${updated}`)
}

export async function down(_: MigrateDownArgs): Promise<void> {
  // Intentionally left empty: a profile update is not meaningfully reversible.
  // To roll back, run a migration that sets the previous values.
}
