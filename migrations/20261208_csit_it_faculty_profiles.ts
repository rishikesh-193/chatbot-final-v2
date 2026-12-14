import { randomUUID } from 'node:crypto'

import { sql, type MigrateUpArgs, type MigrateDownArgs } from '@payloadcms/db-postgres'

/**
 * CSIT and IT faculty profiles, from the faculty details form (faculty data.xlsx)
 * and the department remarks sheet (MLRIT website Remarks - CSIT & IT).
 *
 * Those two departments were seeded as bare name cards (name, role, photo), so
 * cards had no profile page and the remarks listed "profile missing", "photo but
 * no details" and so on. This fills in each person's qualifications, specialization,
 * subjects, publications, patents, books, bio, contact and profile links, switches
 * them to their current portrait, and adds the five IT faculty who had no card at all.
 * Shruti Patil's name is also corrected (the card said "Shruthi Patel").
 *
 * Safe to re-run: rows are matched on `slug`; a field the sheet leaves empty is never
 * blanked on an existing row, and a list is only replaced when the sheet has entries.
 * `department`, `is_hod` and `order` of an existing row are left as they are.
 *
 * Not in the sheet, so unchanged: D. Rajeshwari, Rajkumar Bhookya, Shruti Patil's details.
 */

type Profile = {
  slug: string
  name: string
  department: 'csit' | 'it'
  designation: string
  photo: string
  imageAlt: string
  experience: string
  email?: string
  empId?: string
  qualifications?: string[]
  specialization?: string[]
  subjectsTaught?: string[]
  description?: string
  publications?: string[]
  patents?: string[]
  books?: string[]
  linkedin?: string
  googleScholar?: string
  scopus?: string
  orcid?: string
}

const PROFILES: Profile[] = [
  {
    "slug": "a-nirisha-csit",
    "name": "A. Nirisha",
    "department": "csit",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-a-nirisha.jpg",
    "imageAlt": "Portrait of A. Nirisha",
    "experience": "5",
    "email": "nirisha.a@mlrit.ac.in",
    "qualifications": [
      "B.Tech",
      "M.Tech",
      "Ph.D (Pursuing)"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "PPS",
      "Data Structure through Python"
    ],
    "description": "Anagandula Nirisha is a dedicated academic professional with over five years of teaching experience in Engineering and Technology education. Passionate about student-centered learning, Nirisha specializes in delivering concepts through interactive teaching methods, practical examples, and outcome-based education practices. Nirisha's areas of interest include Programming for Problem Solving (PPS), Artificial Intelligence, Data Structures, and emerging technologies. Nirisha is committed to enhancing students' academic performance, critical thinking, and problem-solving abilities. In addition to teaching, Nirisha actively contributes to curriculum development, question paper design, CO-PO mapping, and research activities. With a strong focus on continuous learning and professional growth, Nirisha strives to create an engaging classroom environment that motivates students to achieve academic excellence and career success.",
    "publications": [
      "Efficiency and Precision: Control Systems Empowered by Smart Image Processing - conference - 2023",
      "Cognitive Solutions: Implementation of AI for Fault Detection and Reduction in High-Voltage DC Transmission Systems - conference - 2024",
      "Exploring the Potential of Deep Learning in Parkinson's Disease Drug Discovery - conference - 2024",
      "Advanced Interactive Standalone System for Food Intake Recognition and Classification: Design, Development, and Application - conference - 2025",
      "PLACEMENTPREP:A Personalized Job Preparation Platform - conference - 2025",
      "Improving Wireless Sensor Network Security: Multifaceted 5G Protections Enhanced by Restoring Algorithm - Journal - 2024"
    ],
    "linkedin": "https://www.linkedin.com/in/anagandula-nirisha-406204413/",
    "orcid": "https://orcid.org/0009-0005-6255-3561"
  },
  {
    "slug": "ms-p-nishitha-csit",
    "name": "Ms. P. Nishitha",
    "department": "csit",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-p-nishitha.jpg",
    "imageAlt": "Portrait of Ms. P. Nishitha",
    "experience": "4 years 9 months",
    "email": "nishitha.p@mlrinstitutions.ac.in",
    "qualifications": [
      "Bachelor's degree in Computer Science and Engineering — SRCW",
      "Master's degree in Computer Science and Engineering — SRCW",
      "Ph.D (Pursuing)"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "BIT",
      "CC",
      "Python",
      "IAI",
      "IRS",
      "DWBI",
      "DMT",
      "DBMS",
      "OS",
      "BDA"
    ],
    "description": "As a highly motivated and passionate individual with a strong academic background, I have always been fascinated by the power of research and the potential it holds to make a positive impact on society.\nMy journey in academia began with a Bachelor’s degree in Computer Science and Engineering from SRCW. Following this, I pursued a Master’s degree in Computer Science and Engineering from SRCW, where I had the opportunity to work on various research projects and publications that significantly contributed to the field.\nThroughout my academic journey, I have developed a keen interest in MACHINE LEARNING. I believe that this field has the potential to address some of the most pressing societal challenges and create a better future for us all. My experience and expertise in developing the project and I have equipped me with the necessary tools to tackle these challenges and contribute to the ongoing research in this field.\nIn addition to my academic achievements, I have also been actively involved in various extracurricular activities. These experiences have taught me the importance of leadership, teamwork, and effective communication, skills that are essential for success in research and academia.",
    "publications": [
      "S. Navya, P. Nishitha, V. Hema, “Medical Image Segmentation using Deep Learning” Published in: 2022 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC),DOI: 10.1109/ASSIC55218.2022.10088359, https://ieeexplore.ieee.org/document/10088359",
      "P. Nishitha, T. Sarika, E. N. Vijayakumari, A. Vuyyuru, M. SilpaRaj and J. R. Mohanty, \"An Exploratory Assessment on Text Summarization,\" 2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2024, pp. 1-3, doi: 10.1109/ASSIC60049.2024.10507947.",
      "S. Navya, A. k. Gona, H. Mohammad, T. Sarika, T. Mounika and P. Nishitha, \"AI-Enhanced Chatbots: Transforming Human-System Interaction Through Advanced Technologies,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-5, doi: 10.1109/ASSIC64892.2025.11158661.",
      "M. Naidu Vadlamudi, N. Jayanthi, G. Swetha, P. Nishitha, G. A. Al-Salman and K. Saikumar, \"IoT Empowered GNSS Tracking in Real-time via Cloud Infrastructure,\" 2024 IEEE 9th International Conference for Convergence in Technology (I2CT), Pune, India, 2024, pp. 1-6, doi: 10.1109/I2CT61223.2024.10544102.",
      "S. Varalakshmi, R. R. Shobitha, B. Shamreen Ahamed, N. M, K. Alqawasmi and P. Nishitha, \"Deep Learning-Based Beamforming and Resource Allocation Techniques: Enhancing Massive MIMO Performance in 5G Networks,\" 2025 5th Asian Conference on Innovation in Technology (ASIANCON), PIMPRI, India, 2025, pp. 1-6, doi: 10.1109/ASIANCON66527.2025.11280948.",
      "G. D. Vignesh, A. Suliman Hussein, O. Prasad, KMuralibabu, P. Nishitha and S. Purushotham, \"An Optimized Key Distribution Protocol to Perform Secure Wireless Data Transmission in Heterogeneous WSN Environment,\" 2025 International Conference on Recent Innovation in Science Engineering and Technology (ICRISET), CHENNAI, India, 2025, pp. 1-10, doi: 10.1109/ICRISET64803.2025.11252516.",
      "P. Nishitha, T. Sarika, S. Navya, S. Peneti, D. Rajeshwari and E. N. Vijayakumari, \"Smart Agriculture: CNN-Based Systems for Early Detection and Diagnosis of Plant Diseases and Pests,\" 2024 Second International Conference on Intelligent Cyber Physical Systems and Internet of Things (ICoICI), Coimbatore, India, 2024, pp. 1427-1431, doi: 10.1109/ICoICI62503.2024.10696167",
      "P. Nishitha, T. Sarika, A. Ashwini, T. Mounika, J. S. Kumar and S. Navya, \"Design and Development of an E-Commerce Application for Direct Farmer-to-Consumer Agricultural Trade,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-6, doi: 10.1109/ASSIC64892.2025.11158210.",
      "S. Navya, H. Mohammad, S. Lakkakula, A. Gopi, P. S. Bharati and P. Nishitha, \"Improving Neonatal Care with NEONATALAI: A Comprehensive Deep Learning Framework for Early Prediction and Diagnosis of Neonatal Diseases in Intensive Care Units,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-6, doi: 10.1109/ASSIC64892.2025.11158619.",
      "P. G, R. Rekha, S. Ganga, M. Y. Al-Safarini, P. Nishitha and G. Karthikeyan, \"Enhance Predictive Maintenance with AI Models: Utilizing Real-Time Sensor Data with Industrial IoT to Prevent Equipment Failure,\" 2025 3rd International Conference on Advances in Computation, Communication and Information Technology (ICAICCIT), Faridabad, India, 2025, pp. 233-238, doi: 10.1109/ICAICCIT68829.2025.11434315.",
      "P. Krishnamoorthy, T. A. Abu-Saleem, D. Kalaiyarasi, H. Khafajeh, P. Nishitha and G. Karthikeyan, \"Integrate the Big Data Analytics and Biomedical Technology: A Scalable Pipeline for Identifying Patterns in Clinical and Multi-Omics Datasets,\" 2025 IEEE 5th International Conference on ICT in Business Industry & Government (ICTBIG), Indore, Madhya Pradesh, India, India, 2025, pp. 1-6, doi: 10.1109/ICTBIG68706.2025.11323644.",
      "V. Dharmapuri, J. Shivani, V. Sathvika and P. Nishitha, \"Organ Donation with Blockchain Integration,\" 2026 IEEE International Conference on Emerging Computing and Intelligent Technologies (ICoECIT), Hyderabad, India, 2026, pp. 1-4, doi: 10.1109/ICoECIT68303.2026.11497124.",
      "V. S. Pandi, K. R. S, P. K. Deepika, M. Y. Al-Safarini, P. Nishitha and G. Karthikeyan, \"Integrate the Vehicle-to-Grid (V2G) Technology and Intelligent BMS: Real-Time Control Approaches for Bidirectional Power Flow in Electric Vehicle Systems,\" 2025 International Conference on Future Technologies (ICFT), Sangli, India, 2025, pp. 1-6, doi: 10.1109/ICFT66708.2025.11336735.",
      "P. Nishitha, A. Gopi, S. Sree Hari Raju, P. Subhashini, N. Yaswanth and A. Ashwini, \"AI-Driven Biomedical Image Analysis: Advancements and Applications in Healthcare,\" 2025 3rd International Conference on Intelligent Cyber Physical Systems and Internet of Things (ICoICI), Coimbatore, India, 2025, pp. 1673-1678, doi: 10.1109/ICoICI65217.2025.11254353."
    ],
    "patents": [
      "SMART GARBAGE MONITORING SYSTEM FOR SMART CITIES USING IOT(Application No.202241025416 A) (Indian Patent).",
      "File Track: Smart Attendance Management System with facial Recognition (File No:202441049929)(Indian Patent)",
      "Sowing Safety: The Dawn of AI Enabled scarecrow solutions for sustainable Farming(File No:202441049928)(Indian Patent)",
      "System and Method for Real-Time Nutritional(Indian Patent)"
    ],
    "linkedin": "https://www.linkedin.com/in/nishitha-panchareddy-711972277/",
    "googleScholar": "https://scholar.google.com/citations?user=gl0jMEEAAAAJ&hl=en",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=58209555600",
    "orcid": "https://orcid.org/0009-0007-8707-2232"
  },
  {
    "slug": "s-navya-csit",
    "name": "S. Navya",
    "department": "csit",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-soleti-navya.jpg",
    "imageAlt": "Portrait of S. Navya",
    "experience": "9.5",
    "email": "navya.soleti@mlrinstitutions.ac.in",
    "qualifications": [
      "B.Tech (CSE)",
      "M.Tech (CSE)",
      "Ph.D (Pursuing) — CSE, NIT Warangal"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning",
      "Data Science",
      "Cyber Security",
      "Networks"
    ],
    "subjectsTaught": [
      "Programming for Problem Solving",
      "Data Structures through C, C++ and Python",
      "Advanced Data Structures",
      "Data Mining Techniques",
      "Design and Analysis of Algorithms",
      "Operating Systems",
      "Object-Oriented Programming through Java",
      "Automata & Compiler Design",
      "Linux Programming",
      "Cryptography and Network Security",
      "Information Security"
    ],
    "description": "I am Navya Soleti, currently working as an Assistant Professor in the Department of Computer Science and Engineering at MLR Institute of Technology. With over nine and half years of teaching experience, I am passionate about delivering quality education and mentoring students in both academics and innovation-driven activities. I am presently pursuing my Ph.D. in Computer Science and Engineering at the National Institute of Technology (NIT) Warangal, focusing on emerging technologies and research advancements.\n\nMy areas of interest include Cyber Security, Artificial Intelligence, Data Mining, Machine Learning, and Digital Twin Technology. I have published several research papers in reputed Scopus-indexed journals and international conferences and have contributed to patent publications in innovative domains. Along with teaching, I actively guide students in hackathons, research projects, and entrepreneurship initiatives, aiming to create a strong learning and research culture.",
    "publications": [
      "Sahoo, S.K., Nalinipriya, G., Srinivasan, P.S. et al. Development of a Virtual Reality Model Using Digital Twin for Real-Time Data Analysis. SN COMPUT. SCI. 4, 549 (2023). https://doi.org/10.1007/s42979-023-01928-5",
      "S. Navya, P. S. Bharati, S. S. H. Raju, A. K. G, J. S. Kumar and N. Yaswanth, \"Enhancing Digital Forensic Security: A Secure Storage Model with Authentication and Optimal Key Generation Based Encryption,\" 2025 2nd International Conference on Recent Trends in Electrical, Electronics and Computing Technologies (ICRTEECT), Warangal, India, 2025, pp. 1-7, doi: 10.1109/ICRTEECT67512.2025.11448873 .",
      "S. Navya, P. S. Bharati, S. S. H. Raju, A. K. G, J. S. Kumar and N. Yaswanth, \"AI in Blockchain Security: Detecting Anomalies in Smart Contracts,\" 2025 3rd International Conference on Intelligent Cyber Physical Systems and Internet of Things (ICoICI), Coimbatore, India, 2025, pp. 126-135, doi: 10.1109/ICoICI65217.2025.11254779.",
      "S. Navya, H. Mohammad, S. Lakkakula, A. Gopi, P. S. Bharati and P. Nishitha, \"Improving Neonatal Care with NEONATALAI: A Comprehensive Deep Learning Framework for Early Prediction and Diagnosis of Neonatal Diseases in Intensive Care Units,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-6, doi: 10.1109/ASSIC64892.2025.11158619.",
      "S. Navya, A. k. Gona, H. Mohammad, T. Sarika, T. Mounika and P. Nishitha, \"AI-Enhanced Chatbots: Transforming Human-System Interaction Through Advanced Technologies,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-5, doi: 10.1109/ASSIC64892.2025.11158661.",
      "S. Navya, T. Sarika, S. Parvathi, P. Chinnasamy, S. A. Nabi and A. Kiran, \"EDITH: Enhanced Disease Identification and Tracking Through Hybridization,\" 2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2024, pp. 1-4, doi: 10.1109/ASSIC60049.2024.10507917.",
      "S. Navya, J. Suresh, A. Sangeetha, G. Praveen, S. A. Nabi and D. Kumar, \"FACE UNLOCK SYSTEM FOR VEHICLES,\" 2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2024, pp. 01-03, doi: 10.1109/ASSIC60049.2024.10507977.",
      "S. Navya, V. Hema, A. Sangeetha, “Detection of Impersonators in Examination Centres”, AIP Conference Proceedings, ADVANCEMENTS IN AEROMECHANICAL MATERIALS FOR MANUFACTURING: ICAAMM-2021, Volume 2491, https://doi.org/10.1063/5.0114672, https://pubs.aip.org/aip/acp/article-abstract/2492/1/030066/2892111/Detection-of-impersonators-in-examination-centers?redirectedFrom=fulltext",
      "S. Navya, P. Nishitha, V. Hema, “Medical Image Segmentation using Deep Learning” Published in: 2022 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), DOI: 10.1109/ASSIC55218.2022.10088359, https://ieeexplore.ieee.org/document/10088359",
      "G. B, S. K. Kambala, S. Sathya, S. Navya, S. Bhuvana and D. Kalpana, \"Hybridizing Convolutional Efficiency and Transformer Attention for Enhanced Bone Marrow Cell Classification,\" 2025 IEEE International Conference on Advances in Computing Research On Science Engineering and Technology (ACROSET), INDORE, India, 2025, pp. 1-6, doi: 10.1109/ACROSET66531.2025.11280991.",
      "P. Nishitha, T. Sarika, S. Navya, S. Peneti, D. Rajeshwari and E. N. Vijayakumari, \"Smart Agriculture: CNN-Based Systems for Early Detection and Diagnosis of Plant Diseases and Pests,\" 2024 Second International Conference on Intelligent Cyber Physical Systems and Internet of Things (ICoICI), Coimbatore, India, 2024, pp. 1427-1431, doi: 10.1109/ICoICI62503.2024.10696167.",
      "P. Nishitha, T. Sarika, A. Ashwini, T. Mounika, J. S. Kumar and S. Navya, \"Design and Development of an E-Commerce Application for Direct Farmer-to-Consumer Agricultural Trade,\" 2025 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2025, pp. 1-6, doi: 10.1109/ASSIC64892.2025.11158210.",
      "B. Rajalakshmi, K. Indrani, Z. N. Salman, R. S. Raman, S. Navya and M. Gupta, \"Investigating the Role of Compact Neural Networks in Improving Near-Field Beamforming Techniques,\" 2024 International Conference on Communication, Computer Sciences and Engineering (IC3SE), Gautam Buddha Nagar, India, 2024, pp. 760-765, doi: 10.1109/IC3SE62002.2024.10593300.",
      "S. Parvathi, T. Mounika, S. Navya, V. Srikanth, D. N. Priyadrshini and S. Spandana, \"Micro Jr: An E-Commerce & E-Learning Platform,\" 2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2024, pp. 1-4, doi: 10.1109/ASSIC60049.2024.10507909.",
      "S. Allam, A. Balaram, Y. V. R. Rao, A. Kiran, H. Valpadasu and S. Navya, \"SIGN LANGUAGE RECOGNITION USING CNN,\" 2024 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2024, pp. 01-05, doi: 10.1109/ASSIC60049.2024.10507969.",
      "R. Poornima, S. Nagavarapu, S. Navva, A. K. Katkoori, K. S. Mohsen and K. Saikumar, \"Multi-Modal Meta Multi-Task Learning for Social Media Rumor Detection,\" 2024 2nd World Conference on Communication & Computing (WCONF), RAIPUR, India, 2024, pp. 1-6, doi: 10.1109/WCONF61366.2024.10692035.",
      "E. N. V. Kumari, K. Swetha and S. Navya, \"A Driving Decision Strategy (DDS) Based on Machine learning for an autonomous vehicle,\" 2022 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), Bhubaneswar, India, 2022, pp. 1-5, doi: 10.1109/ASSIC55218.2022.10088349.",
      "V. Hema,S. Navya, Srujan, Soumika Durga, ”Voice Based Email System”, AIP Conference Proceedings, ADVANCEMENTS IN AEROMECHANICAL MATERIALS FOR MANUFACTURING: ICAAMM-2021, Volume 2491, https://doi.org/10.1063/5.0114671, https://pubs.aip.org/aip/acp/article-abstract/2492/1/030067/2892112/Voice-based-email-system?redirectedFrom=fulltext",
      "T. Rajarajeshwari, P. Subhashini, S. Navya, “Clothes donation using mobile application development”, AIP Conference Proceedings, ADVANCEMENTS IN AEROMECHANICAL MATERIALS FOR MANUFACTURING: ICAAMM-2021, Volume 2492, https://doi.org/10.1063/5.0114568, https://pubs.aip.org/aip/acp/article-abstract/2492/1/030010/2892079/Clothes-donation-using-mobile-application?redirectedFrom=fulltext",
      "A. Sangeetha; V. Hema; S. Navya, Fake news Detection using machine learning algorithm, Published in: 2022 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), DOI: 10.1109/ASSIC55218.2022.10088320, https://ieeexplore.ieee.org/document/10088320",
      "Valpadasu Hema; Allam Sangeetha; Soleti Navya; Ch. Nimisha Chowdary, Smart Helmet and accident Identification, Published in: 2022 International Conference on Advancements in Smart, Secure and Intelligent Computing (ASSIC), DOI: 10.1109/ASSIC55218.2022.10088324, https://ieeexplore.ieee.org/document/10088324"
    ],
    "patents": [
      "METHOD FOR PRIVACY ENRICHMENT FRAMEWORK FOR E-HEALTH CARE SYSTEM, https://www.quickcompany.in/patents/method-for-privacy-enrichment-framework-for-e-health-care-system",
      "METHOD FOR IDENTIFYING CONFIDENTIAL DATA USING UNSUPERVISED MACHINE LEARNING IN DATA LEAKAGE PREVENTION, https://www.quickcompany.in/patents/method-for-identifying-confidential-data-using-unsupervised-machine-learning-in-data-leakage-prevention",
      "A SYSTEM/ MODEL FOR SMART IRRIGATION MONITORING CONTROLLING SYSTEM USING IOT",
      "SMART GARBAGE MONITORING SYSTEM FOR SMART CITIES USING IOT",
      "INTELLIGENT PET FEEDER SYSTEM"
    ],
    "googleScholar": "https://scholar.google.com/citations?user=0zqU8DMAAAAJ&hl=en",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=58145544200",
    "orcid": "https://orcid.org/0000-0002-2934-0864"
  },
  {
    "slug": "mrs-m-srividya-csit",
    "name": "Mrs. M. Srividya",
    "department": "csit",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-srividya-mudunuru.jpg",
    "imageAlt": "Portrait of Mrs. M. Srividya",
    "experience": "6",
    "email": "srividya.m@mlrinstitutions.ac.in",
    "qualifications": [
      "B.Tech",
      "M.Tech",
      "Ph.D (Pursuing)"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning",
      "Cloud Computing"
    ],
    "subjectsTaught": [
      "PPS",
      "DS",
      "Java"
    ],
    "description": "M. Srividya is a dedicated Computer Science faculty member with a strong interest in software engineering, artificial intelligence, cloud computing, and data structures. Passionate about technology and continuous learning, Srividya actively develops programming skills through hands-on coding, academic projects, and research-oriented activities. With proficiency in programming concepts and problem-solving techniques, Srividya is committed to building innovative and efficient software solutions. In addition to technical expertise, Srividya demonstrates strong analytical thinking, teamwork, and communication skills. A lifelong learner, Srividya continuously explores emerging technologies and industry trends to enhance professional growth. The goal is to contribute to impactful technological advancements while pursuing excellence in software development, research, and innovation within the computing field.",
    "publications": [
      "ML-Based Face Recognition System for marking Attendance in organizations",
      "The Frontier of Geospatial AI Deep Learning Applications in Data Mining and Spatial Analysis",
      "The Confluence of Stream Data and Quantum Mechanics in Modern Research",
      "Wavelet-RSF Method for Multimodal Skin Lesion Analysis and Early Skin Cancer Diagnosis Using Deep Learning",
      "Implementing Blockchain Based DApp for Secure Sharing of Students’ Credentials 2024 IEEE 9th International Conference for Convergence in Technology (I2CT)",
      "A Framework for Overloaded Host Detection and Scheduling Optimization in Cloud Environments (MRIE)"
    ],
    "patents": [
      "MediLearn: Medical recommendation system",
      "SECURE VOTING SYSTEM USING BLOCKCHAIN",
      "SYSTEM/METHOD TO ENHANCE TOURISM ENGAGEMENT"
    ],
    "googleScholar": "https://scholar.google.com/citations?user=y-m_1P0AAAAJ&hl=en",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=60422849700",
    "orcid": "https://orcid.org/0009-0009-1467-8799"
  },
  {
    "slug": "n-sandhya-csit",
    "name": "N. Sandhya Rani",
    "department": "csit",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-nallimilli-sandhya-rani.jpg",
    "imageAlt": "Portrait of N. Sandhya Rani",
    "experience": "5",
    "email": "sandhya.n@mlrinstitutions.ac.in",
    "qualifications": [
      "B.Tech (CSE)",
      "M.Tech (CS)",
      "Ph.D (Pursuing) — JNTUH"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning",
      "Quantum Computing"
    ],
    "subjectsTaught": [
      "PPS",
      "JAVA",
      "DSA",
      "DMS",
      "DAA"
    ],
    "description": "My research interests include Artificial Intelligence, Machine Learning, Image Processing, Internet of Things (IoT), Blockchain Technology, and Quantum Computing. I have published research papers in areas such as COVID-19 contact tracing, underwater image enhancement, smart gardening for smart cities, and Alzheimer’s disease detection. I am currently pursuing research in quantum algorithms and sparse linear systems with a focus on developing innovative and efficient computational solutions. I am passionate about teaching, research, and mentoring students while continuously exploring emerging technologies and their real-world applications.",
    "publications": [
      "COVID Contact Tracing Using DBSCAN Algorithm in Machine Learning. AIP Conference Proceedings, Volume 2492, 2023",
      "Under Water Image Enhancement Technique. AIP Conference Proceedings, Volume 2492, 2023",
      "IoT Based Smart Gardening for Smart Cities Using Blockchain Technology. 2022 International Conference on Computer Communication and Informatics (ICCCI 2022), 2022",
      "A Novel Approach for Alzheimer Detection Using SMLT. Proceedings of International Conference on Technological Advancements in Computational Sciences (ICTACS 2022), 2022"
    ],
    "linkedin": "https://www.linkedin.com/in/sandhya-rani-140819133/",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57612793400",
    "orcid": "https://orcid.org/0000-0002-1655-0117"
  },
  {
    "slug": "n-thulasi-chithra-csit",
    "name": "N. Thulasi Chitra",
    "department": "csit",
    "designation": "Associate Professor",
    "photo": "/faculty-new/cse/cse-n-thulasi-chitra.jpg",
    "imageAlt": "Portrait of N. Thulasi Chitra",
    "experience": "20",
    "email": "thulasichitra@mlrinstitutions.ac.in",
    "qualifications": [
      "Computer Science and Engineering (UG)",
      "Computer Science and Engineering (PG)",
      "Ph.D — CSE (Pursuing)"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning",
      "Data Mining",
      "Data Structures"
    ],
    "subjectsTaught": [
      "Machine Learning",
      "Full stack Development",
      "Programming for problem solving",
      "Data Structures",
      "Data Mining",
      "Theory of Computation",
      "Computer Organization"
    ],
    "description": "N. Thulasi Chitra is an accomplished academician and researcher specializing in Artificial Intelligence and Machine Learning. She has been serving at MLR Institute of Technology (MLRIT) since 15 March 2016, contributing significantly to teaching, research, and innovation. Her areas of expertise include Machine Learning, Full Stack Development, Data Structures, Data Mining, Theory of Computation, Computer Organization, and Programming for Problem Solving.\n\nWith an impressive research portfolio, she has published 22 research papers in reputed IEEE, Springer, AIP, and international journals and conferences, focusing on AI, deep learning, cybersecurity, healthcare analytics, and smart systems. She has also published 15 patents in emerging technologies, demonstrating her commitment to innovation and societal impact. Additionally, she is the author of the book Mastering Big Data with Python and Dask and has contributed a book chapter on malware detection using deep learning.",
    "publications": [
      "Traffic Congestion Detection from Surveillance Videos Using Deep Learning. International Conference on Computer Engineering and Related Applications (IEEE), 2023",
      "E-Certificate Verification Using Block Chain. International Conference on Advancements in Computing and Engineering (IEEE), 2024",
      "Cryptography Innovations for Securing Data in the Quantum Computing Era: Integrating Machine Learning for Enhanced Security. 2025 International Conference (IEEE), 2025",
      "A Survey of Advanced Algorithms and Experimental Approaches for Kidney Abnormality Detection in Ultrasound Imaging. International Conference on Emerging Technologies and Applications (IEEE), 2025",
      "Satellite Imagery for Deforestation Prediction Using Deep Learning. International Conference on Communication, Computing and Control Systems (IEEE), 2021",
      "Smart Production and Manufacturing System Using Digital Twin Technology and Machine Learning. SN Computer Science (Springer), 2023",
      "Visual Recognized Attendance System. International Conference on Advancements in Computing and Engineering (IEEE), 2024",
      "An Effective Approach for Preparation of News Summary Using Web Scraping Techniques. 2023 International Conference (IEEE), 2023",
      "RadiomixNet: Leveraging Radiomics and Feature Extraction for Enhanced Pneumonia Diagnosis. World Skills Conference (IEEE), 2025",
      "Deep Learning-Based Smart Surveillance System. Smart Trends in Computing and Communications (Springer), 2022",
      "IoT Based Effective Wearable Healthcare Monitoring System for Remote Areas. 2024 International Conference (IEEE), 2024",
      "Analysis of Women Safety in Indian Cities Using Machine Learning. Advancements in Smart Computing and Information Security (AIP Conference Proceedings), 2023",
      "Text Summarization Using Natural Language Processing. ICTCS 2020 – Information and Communication Technology for Competitive Strategies (Springer), 2021",
      "Image Forgery Detection System Using Convolution Neural Networks. International Conference on Intelligent Computing and Communication Technologies (Springer), 2022",
      "Efficient Trajectory Clustering of Movements of Moving Objects. International Conference on Multi-disciplinary Research and Applications (Springer), 2023",
      "Federated Learning for Privacy-Preserving Short-Term Load and EV Charging Forecasting. Conference on Innovations in Technology and Engineering (IEEE), 2026",
      "Model Predictive Control for Resilient Islanded Microgrids Under Cyber-Physical Attacks. Conference on Innovations in Technology and Engineering (IEEE), 2026",
      "An Enhanced Efficiency of Key Management Method for Wireless Sensor Networks Using Mobile Agents. International Conference on Artificial Intelligence and Smart Computing (Springer), 2018",
      "Stochastic Feedforward Neural Networks and Partial Derivatives for Range-Free Location-Based Agriculture Sensor Network Formation. Conference on Advances and Innovations in Engineering and Technology (IEEE), 2025",
      "Explainable AI Framework for Transparent EEG Artifact Detection and Removal. 2025 IEEE 1st International Conference, 2025",
      "Smart Healthcare Data Privacy Enhancement Using PSK-ECC, STh-RNN, Pseudonymization, and Data Diddling. Conference on Advances and Innovations in Engineering and Technology (IEEE), 2025",
      "Malware Detection Using Deep Learning. Artificial Intelligence in Machine Learning and Signal Processing (Springer), 2023",
      "A Credit Card Fake Detection System Using Image Cryptography. International Journal of Recent Technology and Engineering (IJRTE), 2019",
      "Security Improvement Malware Detection Using Impact of PCA Function Extraction. International Journal of Grid and Distributed Computing, 2020"
    ],
    "patents": [
      "Meet the Space: Interactive Platform for Space Science Education Using Live Astronomical Data, Patent Application No. 202641052925 A, Published on 08 May 2026.",
      "Speak and Sow: Transforming Farming Practices with Voice Commands, Patent Application No. 202541060949 A, Published on 11 July 2025.",
      "Sign Language Recognition Using Convolution Neural Network, Patent Application No. 202441032326 A, Published on 03 May 2024.",
      "Lung Cancer Prognosis Using Machine Learning Algorithms, Patent Application No. 202441032327 A, Published on 03 May 2024.",
      "System/Method for Voice Translation and Hand Gesture Recognition for the Deaf and Dumb, Patent Application No. 202341077575 A, Published on 15 December 2023.",
      "Voice-Based Email System for Enhanced Communication Accessibility, Patent Application No. 202341077574 A, Published on 15 December 2023.",
      "Smart Agriculture Automatic Monitoring System Using Artificial Intelligence, Patent Application No. 202341077570 A, Published on 15 December 2023.",
      "Smart Cradle System for Baby Monitoring Using IoT, Patent Application No. 202241025412, Published on 13 May 2022.",
      "Virtual Keyboard and Mouse Using Image Processing, Patent Application No. 202241025418, Published on 13 May 2022.",
      "System for Monitoring COVID Contact Tracing Using Deep Learning, Patent Application No. 202141057685, Published on 04 February 2022.",
      "Coin Counting Machine Using Deep Learning-Based Image Processing, Patent Application No. 202141057652, Published on 04 February 2022.",
      "Smart Wheelchair, Patent Application No. 202141057658, Published on 04 February 2022.",
      "Smart Gas Leakage and Usage Detection System, Patent Application No. 202141057657, Published on 04 February 2022.",
      "A Proficient Method for Categorical Data Clustering, Patent Application No. 202041035585, Published on 18 August 2020.",
      "System and Method for Automatically Summarizing Text, Patent Application No. 202041001299, Published on 11 January 2020."
    ],
    "books": [
      "Mastering Big Data with Python and Dask — Rest Publisher, ISBN: 978-81-984621-3-8",
      "Book chapter: Malware Detection Using Deep Learning"
    ],
    "linkedin": "https://www.linkedin.com/in/mrs-n-thulasi-chitra-98334933",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57204768167",
    "orcid": "https://orcid.org/0009-0008-0151-9521"
  },
  {
    "slug": "m-harshini-it",
    "name": "M. Harshini",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-m-harshini.jpg",
    "imageAlt": "Portrait of M. Harshini",
    "experience": "7",
    "email": "harshini.m@mlrinstitutions.ac.in",
    "qualifications": [
      "B.Tech (CSE) — JNTUH, 2012",
      "M.Tech (CSE) — JNTUH, 2014",
      "Ph.D (Pursuing) — Koneru Lakshmaiah University"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Operating Systems",
      "Mobile Application Development",
      "Database Management Systems",
      "Software Project Management",
      "Linux Programming",
      "Agile Software Development",
      "Machine Learning",
      "Introduction to Artificial Intelligence",
      "Data Mining Techniques"
    ],
    "description": "Mrs. M. Harshini is an accomplished academician and researcher, received a B.Tech. degree, in Computer Science and Engineering from JNTUH in 2012, M. Tech. degree, in Computer Science and Engineering from JNTUH in 2014 and is pursuing her Ph.D. in Computer Science and Engineering from Koneru Lakshmaiah University, Bowrampet, Hyderabad. Currently working as an Assistant Professor in the Department of Information Technology at MLR Institute of Technology. She has more than 7 years of experience in teaching. Her teaching and academic interests include operating systems, application development, web programming, machine learning, datamining. She has already Published more than 19 research articles in various reputed journals and conferences. She has published 9 patents and 4 text books and also completed few certifications. She has dedicated her career to research in Machine Learning, Natural Language Processing and Artificial Intelligence. Her academic journey includes innovation related activities from IIC, Ministry of Education and integrating ICT tools in teaching and learning practices. A dedicated educator, mentor, and lifelong learner, she combines technical expertise with a passion for shaping future innovators in the evolving modern landscape.",
    "publications": [
      "DeepPestNet: High-Accuracy Deep Learning for Crop Pest Detection and Classification in Precision Agriculture (Conference, 2026)",
      "Sparse Coding–Driven Deep Learning for Robust Emotional State Recognition from Multichannel Speech (2025)",
      "Mental Health Detection: Detection And Classifying Of Anxiety Using Machine Learning (Conference, 2025)",
      "A novel ensemble deep learning framework with spatial attention and high-order pooling for COPD detection (Journal, 2025)",
      "AI-Designed Microenvironment Scaffolds for Predictable Organoid Morphogenesis and Functional Reliability (Journal, 2025)",
      "Enhanced Bone Fracture Detection through Deep Learning-Based Multi-Scale Feature Fusion (Conference, 2025)",
      "Enhancing Glaucoma Detection in Fundus Images: A ResNet based Segmentation and Advanced ML Algorithms with Duck Pack Optimizer (Journal, 2025)",
      "Deep Learning for Web Intrusion Detection (Conference, 2024)",
      "A Deep Reinforcement Learning-Based RNN Model in a Traffic Control System for 5GEnvisioned Internet of Vehicles (Journal, 2024)",
      "A Graph Neural Networkbased Traffic Flow Prediction System with Enhanced Accuracy and Urban Efficiency (Journal, 2023)",
      "Decentralized Money Transaction Security System using HMBC algorithm (Conference, 2023)",
      "Automatic Music Player Based on the Facial Expression (Conference, 2023)",
      "Artificial intelligence based scarecrow prevention from crop destruction (Conference, 2023)",
      "A comparative study of text classification using selective machine learning algorithms (Conference, 2023)",
      "Deep learning framework-based chaotic hunger games search optimization algorithm for prediction of air quality index (Journal, 2023)",
      "Classification of Covid-19 Vaccines tweets using Naïve Bayes Classification (Conference, 2022)",
      "Real time object detection using yolo algorithm (Conference, 2022)",
      "Sewage pipeline fault detection using image processing (Conference, 2022)",
      "Stress Level Detection of IT Professionals Using Machine Learning (Conference, 2022)."
    ],
    "patents": [
      "Enhancing Secure Internet Financial Transactions Through Multi-Factor Authentication And Machine Learning",
      "Blockchain Integrated Computing System For Tamper Resistant Data Management",
      "A System/Method For Collaborative Intrusion Detection System Using Data Mining",
      "A System/Method For Recognition Of Content-Based Images Using Enhanced CNN Approach",
      "Key Management In Cryptographic Algorithms In Perspective Of Cyber Security",
      "Automatic Face Recognition Based On Local And Global Features Using Hybrid Machine Learning Algorithms.",
      "System Method To Diagnosis Cancer Using Optimized Deep Learning Algorithms",
      "System/Method For Automatic Sentiment Analysis For Summarization And Categorization Of Text Using NLP",
      "A system/method for Aspect based Sentiment Analysis using minimum spanning tree with Cuckoo search optimization."
    ],
    "books": [
      "Python Programming",
      "Java Programming",
      "Unleashing the Machine Learning: From Basics to Innovation",
      "SQL with MySQL"
    ],
    "linkedin": "https://www.linkedin.com/in/macherla-harshini-181a8437",
    "googleScholar": "https://scholar.google.com/citations?user=0-LQLgcAAAAJ&hl=en",
    "orcid": "https://orcid.org/0000-0002-4660-8930"
  },
  {
    "slug": "j-adilakshmi-it",
    "name": "J. Adilakshmi",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-jyothi-adilakshmi.jpg",
    "imageAlt": "Portrait of J. Adilakshmi",
    "experience": "8.5",
    "email": "jyothi.adilakshmi90@gmail.com",
    "qualifications": [
      "B.Tech",
      "M.Tech",
      "Ph.D (Pursuing)"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Computer Networks",
      "Data Communication and Computer Networks",
      "Big Data Analytics",
      "Linux Programming",
      "Python Programming",
      "Information Retrieval Systems",
      "Software Project Management",
      "Human Computer Networks"
    ],
    "description": "I am Adilakshmi Jyothi, an Assistant Professor with 8 years of experience at MLRIT. I am passionate about teaching, mentoring students, and simplifying technical concepts for effective learning. My expertise includes Python programming, Artificial Intelligence, Data Structures, and software development fundamentals. I enjoy interacting with people and have strong communication skills, which help me create an engaging learning environment. I am committed to continuous learning and professional development, keeping myself updated with emerging technologies and industry trends. My career goal is to become a skilled Python tutor and a successful technology entrepreneur by combining technical knowledge, teaching excellence, and innovative thinking. Through education and technology, I aspire to make a meaningful contribution to student development and the broader technology community.",
    "publications": [
      "Efficient Android Malware Detection Via Genetic Algorithm-Driven Feature Selection and Machine Learning. Proceedings of the 6th International Conference on Image Processing and Capsule Networks (ICIPCN-2026)",
      "A Deep Learning-based Predictive Approach for Early Detection of Chronic Kidney Disease using Machine Learning Technique. Proceedings of the 5th International Conference on Sentiment Analysis and Deep Learning (ICSADL-2026)",
      "Hybrid Machine Learning and NLP Framework for Automated Profile Identification in Social Networks. Proceedings of the International Conference on AI-Driven Smart Systems and Ubiquitous Computing (ICAUC-2026)",
      "AquaPredict: Deploying Data-Driven Aquatic Models for Optimizing Sustainable Agriculture Practices. SSRG International Journal of Electrical and Electronics Engineering, Volume 11, Issue 6, 76-90, June 2024",
      "A Medical Diagnosis System Based on Explainable Artificial Intelligence: Autism Spectrum Disorder Diagnosis. International Journal of Intelligent Systems and Applications in Engineering, 2023"
    ],
    "patents": [
      "Hybrid Classification Approach for Sentiment Analysis in Social Media Textual Data Stream (Published 2023)",
      "Hybrid Approach for Prediction of Heart Disease using Informative Entropy-Based Random Forest (Published 2025)",
      "Method to Public Sentiment Analysis using Gaining-Sharing Knowledge Optimization Technique with Double Path Transformer Network Approach (Published 2025)",
      "System/Method to Detect Tomato Leaf Disease using an Enhanced Xception Model with Deep Convolutional Neural Networks (Published 2025)"
    ],
    "books": [
      "Mastering Machine Learning with Python: Hands on Applications — Pencil BITZ, ISBN: 978-93-47785-34-4, 2026"
    ],
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=58546117400",
    "orcid": "https://orcid.org/0009-0006-3417-4481"
  },
  {
    "slug": "p-laxmaiah-it",
    "name": "P. Laxmaiah",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-puligilla-laxmaiah.jpg",
    "imageAlt": "Portrait of P. Laxmaiah",
    "experience": "6 years 7 months",
    "email": "laxmaiah@mlrinstitutions.ac.in",
    "empId": "MLRIT2643",
    "qualifications": [
      "B.Tech (CSE)",
      "M.Tech (Software Engineering) — JNTU Hyderabad"
    ],
    "specialization": [
      "Artificial Intelligence"
    ],
    "subjectsTaught": [
      "Testing automation (TA)",
      "Data warehousing and Business Intelligence (DWBI)",
      "Software project management (SPM)",
      "Operating systems (OS)",
      "Computer Networks(CN)",
      "Data mining technologies (DMT)",
      "E-commerce (EC)",
      "Data communications and computer Networking (DCCN)",
      "Agile and software Development (ASD)"
    ],
    "description": "Puligilla Laxmaiah is an Assistant Professor at MLR Institute of Technology, Hyderabad, with a strong academic and research background in Computer Science and Engineering. He holds an M.Tech in Software Engineering from JNTU Hyderabad with First Class distinction and has qualified the UGC-NET examination. He has extensive teaching experience in core Computer Science subjects, including Programming, Software Engineering, Databases, Operating Systems, Computer Networks, and Software Testing. He has published three research papers in reputed academic forums. His areas of interest include Artificial Intelligence (AI), Generative AI, Agentic AI, Large Language Models (LLMs), Machine Learning, Software Engineering, and emerging technologies. He is dedicated to academic excellence, innovative teaching, research, and fostering industry-relevant skills among students.",
    "publications": [
      "A modern Recommendation system to predict the optimal quantity of nutrients needed for various crops using Machine Learning (Journal, 2023)",
      "social media spammers using Machine Learning Techniques. (Journal, 2025)",
      "Audio to sign Gesture Generation using Machine Learning. (Journal, 2025)"
    ],
    "linkedin": "https://www.linkedin.com/in/laxmapuligilla",
    "googleScholar": "https://scholar.google.com/citations?user=nYPHzcwAAAAJ&hl=en",
    "orcid": "https://orcid.org/0000-0001-8694-4835"
  },
  {
    "slug": "mr-mohd-anwar-ali-it",
    "name": "Mr. Mohd Anwar Ali",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-mohd-anwar-ali.jpg",
    "imageAlt": "Portrait of Mr. Mohd Anwar Ali",
    "experience": "18",
    "email": "anwar@mlrinstitutions.ac.in",
    "qualifications": [
      "B.E (CSE)",
      "M.Tech (CS)",
      "Ph.D (Pursuing) — JNTU Kakinada"
    ],
    "specialization": [
      "Cloud Computing"
    ],
    "subjectsTaught": [
      "PPS",
      "DS",
      "ADS",
      "ACD",
      "CNS",
      "WT"
    ],
    "description": "Mr. Mohd Anwar Ali is Research Scholar of JNTU Kakinada and also working as Assistant Professor in the Department of Information Technology, MLR Institute of Technology, Hyderabad, Telangana, India. He has about 18 years of teaching experience and his areas of interests include Cloud Computing, Data Structures, Design and Analysis of Algorithm, Cryptography and Network Security, Formal Languages and Automata Theory, Data Communication and Computer Networks. He has published 9 research papers in National and International journals & conferences of repute. He has 2 patent granted to his credit.",
    "publications": [
      "A Hybrid Correlation-PSO Feature Selection Framework with Extreme Learning Machines for High-Accuracy Cancer Classification in Microarray Data-ICVADV-2026.",
      "InsightPress - Automated Insights for Strategic Decision-Making-ICSADL-2026.",
      "ANPR based Vehicle Violation Detection and Insurance Intelligence System-ICEARS -2026",
      "AI Driven Approach for Predicting and Preventing Employee Attrition Through Machine Leaning Models-ICSCN-2025.",
      "ESH:Patient Electronic Health Record Using Blockchain Security Framework-ICSC-2025",
      "An Efficient Integrity Based Multi-User Cloud Access Control Framework For Hetrogeneous Cloud Datasets-JATIT-2023",
      "Design of Mutual Authentication Method for Deep Learning Based Hybrid Cryptography to Secure Data in Cloud Computing.-IJSSE-2023",
      "Mobile Hybride Cloud Computing for Educational Institutions:MobileHybride EduCloud-ICIIECS-2015.",
      "Web Usage Mining:A Research Concept of Web Minig.-IJCSIT-2011."
    ],
    "patents": [
      "Data Security in Wireless network Security using the Modified Cryptography Algorithm-2021",
      "HYBRID WCID APPROACH FOR ENHANCEMENT OF UNDERWATER IMAGES FOR classification Images.-2023"
    ],
    "linkedin": "https://www.linkedin.com/in/mohd-anwar-ali-71147b58/",
    "googleScholar": "https://scholar.google.com/citations?user=vte69mwAAAAJ&hl=en",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=59128555600",
    "orcid": "https://orcid.org/0000-0001-8532-5776"
  },
  {
    "slug": "ch-upendar-rao-it",
    "name": "Ch. Upendar Rao",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-chaleendra-upendar-rao.jpg",
    "imageAlt": "Portrait of Ch. Upendar Rao",
    "experience": "14",
    "email": "upendar@mlrit.ac.in",
    "qualifications": [
      "B.Tech (IT) — JNTU Hyderabad, 2012",
      "M.Tech (CSE) — JNTU Hyderabad, 2014",
      "Ph.D (CSE, Pursuing) — NIT Goa"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning",
      "Data Science"
    ],
    "subjectsTaught": [
      "Automata and compiler design",
      "Operating systems",
      "Computer Networks",
      "Computer organisation and Architecture",
      "Software engineering",
      "Machine Learning",
      "Full Stack development",
      "DBMS",
      "Oops through Java"
    ],
    "description": "Mr. Chaleendra Upendar Rao is an Assistant Professor in the Department of Computer Science and Engineering with over 14 years of teaching experience. He possesses strong academic and research expertise in Machine Learning, Deep Learning, Artificial Intelligence, Compiler Design, and Automata Theory. He has guided numerous undergraduate students in innovative academic and research projects and actively contributes to curriculum development aligned with Outcome-Based Education. His research interests include multi-modal deep learning, high-dimensional data analysis, medical signal processing, and intelligent feature optimization techniques. He is particularly focused on lung sound analysis using spectral and temporal features for healthcare applications. Mr. Rao has presented and published research papers in reputed journals and conferences and is dedicated to fostering a strong research culture among students. He continuously engages in academic mentoring and contributes to the development of textbooks in core Computer Science and Engineering subjects.",
    "publications": [
      "ANPR Based Vehicle Violation Detection and Insurance Intelligence System- Proceedings of 4th International Conference on Electronics and Renewable Systems Icears 2026",
      "Empowering Farmers with AI-Powered Tools for Smart and Sustainable Farming-Proceedings of the 2026 International Conference on AI Driven Smart Systems and Ubiquitous Computing Icauc 2026",
      "SafeVision: A CNN-LSTM Deep Learning Model for Real-Time Suspicious Activity Recognition in CCTV Surveillance-Proceedings of the 2026 6th International Conference on Image Processing and Capsule Networks Icipcn 2026",
      "A Multi-Factor AI-Driven Framework for Detecting Fake and AI-Generated Online Reviews using Semantic, Behavioral, and Temporal Analysis-Proceedings of 6th International Conference on Expert Clouds and Applications Icoeca 2026",
      "InsightPress - Automated Insights for Strategic Decision-Making-Proceedings of the 5th International Conference on Sentiment Analysis and Deep Learning Icsadl 2026",
      "Enhancing access control in cloud storage through sanitizable access control system-Aip Conference Proceedings 3342(1) 2025",
      "Empowering Food Safety with Blockchain: A new Era of Organic Food Supply Chain Management-Proceedings 4th International Conference on Smart Technologies Communication and Robotics 2025 Stcr 2025",
      "Automated Building Damage Classification using Deep Learning for Efficient Disaster Response and Recovery-Proceedings of 8th International Conference on Computing Methodologies and Communication Iccmc 2025",
      "Leveraging Deep Learning Techniques for User and Entity Behavior Analysis-2024 2nd International Conference on Artificial Intelligence Trends and Pattern Recognition Icaitpr 2024",
      "Deep Learning based Abstractive text Summarization: A Survey-2024 Parul International Conference on Engineering and Technology Picet 2024"
    ],
    "patents": [
      "SYSTEM/METHOD FOR IMAGE SEGMENTATION OF LUNG TUMOR USING MORPHOLOGICAL WATERSHED SEGMENTATION ALGORITHM, Application No.202441032323 A, Publication Date : 03/05/2024",
      "SYSTEM/METHOD FOR DETECTION AND GRADING OF DIABETIC RETINOPATHY USING HYBRID MACHINE LEARNING TECHNIQUES, Application No.202441032324 A, Publication Date : 03/05/2024",
      "SYSTEM/METHOD TO ENHANCE INTRUSION DETECTION USING CORRELATION FEATURE SELECTION, No.202441032319 A, Publication Date : 03/05/2024"
    ],
    "books": [
      "Artificial Intelligence and Machine Learning: An Integrated Framework — ISBN: 978-93-47785-66-5, 2026",
      "Book chapter: NS-FRFO - Neuro-Symbolic Federated Reinforcement Forecasting and Optimization Framework (110426-0808816)"
    ],
    "linkedin": "https://www.linkedin.com/in/upendar-rao-5b711a112/",
    "googleScholar": "https://scholar.google.com/citations?user=AtvOmxkAAAAJ&hl=en",
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=59778317700",
    "orcid": "https://orcid.org/0009-0003-7139-4289"
  },
  {
    "slug": "p-zohanna-it",
    "name": "P. Zohanna",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-zohanna-pulipati.jpg",
    "imageAlt": "Portrait of P. Zohanna",
    "experience": "3",
    "email": "zohanna@mlrit.ac.in",
    "qualifications": [
      "B.Tech (CSE)",
      "M.Tech (CSE)"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Operating systems"
    ],
    "description": "I am a quick learner, a good team player, and committed to achieving excellence in both academic and professional environments. Through various projects and self-learning initiatives, I have gained experience in problem-solving, logical thinking, and effective communication. My goal is to build a successful career in the technology industry and contribute to innovative solutions that create a positive impact. I am always eager to explore new opportunities for learning, growth, and professional development.",
    "orcid": "https://orcid.org/0000-0002-1744-7015"
  },
  {
    "slug": "jeethu-philip-it",
    "name": "Jeethu Philip",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-jeethu-philip.jpg",
    "imageAlt": "Portrait of Jeethu Philip",
    "experience": "10",
    "email": "jeethuphilip@mlrinstitutions.ac.in",
    "qualifications": [
      "B.E (CSE)",
      "M.E (CSE)",
      "Ph.D (CSE, Pursuing) — KL University, Hyderabad"
    ],
    "specialization": [
      "Artificial Intelligence",
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Artificial intelligence",
      "Data Mining",
      "DCCN",
      "Pattern Recognition",
      "Discrete Mathematics",
      "Mobile Application Development",
      "Linux Programming",
      "Computer Graphics",
      "Java Programming",
      "Agile and DevOps",
      "DBMS",
      "Machine Learning"
    ],
    "description": "Mrs. Jeethu Philip, B.E(CSE), M.E(CSE), (Ph.D pursuing), is an accomplished academician and researcher with over 10 years of teaching and training in Data Mining, Artificial Intelligence, Machine Learning, Linux Programming, Computer Networks, Agile and DevOps and computer graphics, Currently working as Assistant Professor in the Department of Information Technology at MLR Institute of Technology, Hyderabad, Telangana. She is pursuing PhD at KL University Hyderabad. Her research focus on Machine Unlearning in LLMs. She has 22 research papers, 1 book chapter, 10 patents and 4 Books. Jeethu brings authenticity and clarity to her writing, aiming to educate, motivate and empower readers in their personal and professional growth.",
    "publications": [
      "Safe Descent: A Machine Learning Approach for Predicting Hard Landings in Aircraft Operations (Conference, 2025)",
      "Revolutionizing Brain Tumor Classification with Fusion-Driven Deep Learning Models (Conference, 2025)",
      "Smart Dining Insights using Automated Food Review Analysis and Visualization on Google Maps (Conference, 2025)",
      "Crop Disease Detection using Edge IoT Devices and YOLOv5-based Classification (Conference, 2025)",
      "Deep Learning for Web Intrusion Detection (Conference, 2024)",
      "Enhanced Plant Disease Detection in Precision Agriculture Using Autoencoder and Transfer Learning (Conference, 2024)",
      "A comparative study of text classification using selective machine learning algorithms (Conference, 2023)",
      "Prediction of Cardiac Illness using Machine Learning Algorithms with and without Feature Selection (Conference, 2023)",
      "Water quality monitoring system using IoT and cloud (Conference, 2023)",
      "An approach towards sentiment analysis in social media using machine learning (Conference, 2023)",
      "Smart Health Monitoring Using Deep Learning and Artificial Intelligence.(Journal, 2023)",
      "S2S translator using CNN (Conference, 2023)",
      "Speech emotion recognition for audio and text (Conference, 2023)",
      "Application gateway with web application firewall (Conference, 2023)",
      "Plant disease detection using machine learning (Conference, 2023)",
      "Cyber-attack detection in network using ML (Conference, 2023)",
      "Real time object detection using yolo algorithm (Conference, 2022)",
      "Classification of Covid-19 Vaccines tweets using Naïve Bayes Classification (Conference, 2022)",
      "Stress Level Detection of IT Professionals Using Machine Learning (Conference, 2022)",
      "Sewage pipeline fault detection using image processing (Conference, 2022)",
      "Decentralized Money Transaction Security System using HMBC algorithm (Conference, 2022)",
      "Food calorie estimation system using imageai with retinanet feature extraction (Conference, 2021)"
    ],
    "patents": [
      "AUTOMATIC FACE RECOGNITION BASED ON LOCAL AND GLOBAL FEATURES USING HYBRID MACHINE LEARNING ALGORITHMS",
      "Hybrid Deep Learning framework CocoNet for Identification of Coconut Farm",
      "KEY MANAGEMENT IN CRYPTOGRAPHIC ALGORITHMS IN PERSPECTrVE OF CYBER",
      "METHOD FOR SECURE BLOCKCHAIN TRANSACTION USING HOMOMORPHIC SERPENT",
      "System/Method to Automate Liver Cancer Classification using Enhanced Convolutional Neural Network Algorithm",
      "SMART HEALTH CARE MONITORING BASED ON ADABOOST REGRESSOR",
      "SYSTEM METHOD FOR AUTOMATIC SENTIMENT ANALYSIS FOR SUMMARIZATION AND",
      "SystemMethod for sentiment analysis using maximum entropy Discrimination latent dirichlet allocation with Support Vector Machine",
      "SYSTEM METHOD TO DIAGNOSIS CANCER USING OPTIMIZED DEEP LEARNING",
      "TRANSIT NODE IDENTIFICATION FOR IP PREFX HUACKING LOCATION IN NETWoRK"
    ],
    "books": [
      "Python Programming: A Beginners Guide",
      "SQL with MySQL",
      "Artificial Intelligence Essentials: A Comprehensive Guide",
      "Mastering Machine Learning with Python: Hands on Applications",
      "Book chapter: Smart Sustainability: Harnessing Artificial Intelligence for Energy Efficiency and Resource Management (2026), in Empowering Sustainable Business Education and Training Through AI"
    ],
    "linkedin": "https://www.linkedin.com/in/jeethu-samson-01a0793b4/",
    "googleScholar": "https://scholar.google.com/citations?user=nZLUp20AAAAJ&hl=en",
    "orcid": "https://orcid.org/0000-0002-5495-8957"
  },
  {
    "slug": "p-chandini-it",
    "name": "P. Chandini",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-paramati-chandini.jpg",
    "imageAlt": "Portrait of P. Chandini",
    "experience": "9",
    "email": "chandinip@mlrit.ac.in",
    "qualifications": [
      "B.Tech (CSE)",
      "M.Tech (CSE)",
      "Ph.D (CSE, Pursuing) — JNTUH"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Discrete Mathematics",
      "Information Retrieval Systems",
      "Cloud and DevOps",
      "Design and Analysis of Algorithms",
      "Operating Systems",
      "Formal Language Automata Theory"
    ],
    "description": "I am P. Chandini, currently working as an Assistant Professor in IT dept at MLRIT, with 9 years of experience in the teaching profession. Throughout my academic career, I have been dedicated to delivering high-quality education, mentoring students, and fostering an engaging learning environment that promotes both academic and personal growth. My passion lies in simplifying complex concepts, encouraging critical thinking, and helping students develop the skills and confidence needed to achieve their goals.\n\nI possess strong communication, leadership, and interpersonal skills, which enable me to connect effectively with students and colleagues. I continuously strive to enhance my knowledge by adopting innovative teaching methodologies and staying updated with emerging technologies. As an educator, my mission is to inspire lifelong learning, nurture future professionals, and make a meaningful contribution to the field of higher education through dedication, excellence, and continuous improvement.",
    "publications": [
      "Empowering Farmers with AI-Powered Tools for Smart and Sustainable Farming, Proceedings of the 2026 International Conference on AI Driven Smart Systems and Ubiquitous Computing Icauc 2026",
      "Data-Driven Machine Learning and Visualization for Solar PV System Fault Detection and Power Forecasting, Iccids 2026 9th International Conference on Computational Intelligence in Data Science, 2026",
      "Deep learning based Visual Diagnostics Tool for Detecting Malnutrition in Children from Pediatric Image Data, 4th International Conference on Automation Computing and Renewable Systems Icacrs 2025 Proceedings, 2025",
      "A Contactless Real-Time System for Heart and Breathing Rate Estimation using Phase-based Video Motion Processing and Deep Learning, Proceedings of 8th International Conference on Computing Methodologies and Communication Iccmc 2025",
      "From Traditional Models to Hybrid Deep Learning: A Review on Cotton Leaf Disease Detection, Proceedings of 5th International Conference on Ubiquitous Computing and Intelligent Information Systems Icuis 2025",
      "Knowledge Graphs And Explainable AI For Transparent, Accurate Employee Turnover Prediction, Proceedings of the International Conference on Research in Computational Intelligence and Communication Networks Icrcicn, 2025",
      "Object Detection using Unmanned Aerial Vehicles: Challenges and Opportunities, 2nd International Conference on Self Sustainable Artificial Intelligence Systems Icssas 2024 Proceedings, 2024"
    ],
    "patents": [
      "SYSTEM/METHOD FOR OBJECT IDENTIFICATION BY USING DEEP REINFORCEMENT MACHINE LEARNING, Publication Date : 03/05/2024",
      "REAL TIME VEHICLE DETECTION AND COUNTING FOR TRAFFIC MANAGEMENT APPLICATIONS, 20/10/2023"
    ],
    "orcid": "https://orcid.org/0009-0003-6479-2270"
  },
  {
    "slug": "j-pradeep-kumar-it",
    "name": "J. Pradeep Kumar",
    "department": "it",
    "designation": "Assistant Professor",
    "photo": "/faculty-new/cse/cse-j-pradeep-kumar.jpg",
    "imageAlt": "Portrait of J. Pradeep Kumar",
    "experience": "14",
    "email": "pradeep13@mlrinstitutions.ac.in",
    "qualifications": [
      "B.Tech (Information Technology)",
      "M.Tech (Information Technology)",
      "Ph.D (CSE, Pursuing) — JNTUH"
    ],
    "specialization": [
      "Machine Learning"
    ],
    "subjectsTaught": [
      "Machine Learning",
      "Software Engineering",
      "OOAD",
      "IRS",
      "HCI",
      "Cloud Essentials",
      "Cloud Computing",
      "Cloud & DevOps",
      "SPM",
      "Software Testing",
      "Soft Computing",
      "AngularJS"
    ],
    "description": "Dedicated and aspiring professional in the field of Computer Science and Engineering. With a strong academic foundation and a keen interest in emerging technologies, he has developed skills in programming, software development, and problem-solving.",
    "publications": [
      "Deep Learning Powered Malicious URL Detection Using Keyword Aware Character Embeddings-2026 8th International Conference on Intelligent Sustainable Systems (ICISS)-2026",
      "Smart Contracts for Real Estate Sales-A New Era of Efficiency and Transparency-2024 IEEE 6th International Conference on Cybernetics, Cognition and Machine Learning Applications (ICCCMLA)-2024",
      "Speech emotion recognition for audio and text-PROCEEDINGS OF THE 1ST INTERNATIONAL CONFERENCE ON FRONTIER OF DIGITAL TECHNOLOGY TOWARDS A SUSTAINABLE SOCIETY-2023",
      "Modelling and Implementation of Microcontroller System Robotic Devices Through Digital Twins with the Modernization of Complex Systems-SN Computer Science-2023",
      "Selection of Features Using Adaptive Tunicate Swarm Algorithm with Optimized Deep Learning Model for Thyroid Disease Classification-Ingénierie des systèmes d information-2023",
      "Secure Data Sharing in Images Using Cryptographic Approach-Advanced Techniques for IoT Applications-2022",
      "Word Sense Disambiguation System for Information Retrieval in Telugu Language-Advanced Techniques for IoT Applications-2022",
      "Migration of Big Data Analysis from Hadoop’s MapReduce to Spark-Advances in Intelligent Systems and Computing-2022",
      "Phantom Wall: A Dynamic Decoy-Based Intrusion Deception System- 2026 6th International Conference on Expert Clouds and Applications (ICOECA)-2026",
      "XPrize Meets Kickstarter-2025 International Conference on Computational Robotics, Testing and Engineering Evaluation (ICCRTEE)-2025",
      "Automated Change Detection from Multi-Spectral Satellite Data-2025 International Conference on Computational Robotics, Testing and Engineering Evaluation (ICCRTEE)-2025",
      "A Privacy-Preserving Blockchain Framework for Personal Data Sharing-2025 6th International Conference on Intelligent Communication Technologies and Virtual Mobile Networks (ICICV)-2025",
      "Weather Forecasting Using Datamining Techniques-International Journal for Research in Applied Science & Engineering Technology (IJRASET)-2024",
      "Advanced Deep Learning Architectures for Real-Time Human Emotion Recognition and Behavioral Prediction-Proceedings of International Conference on Communication Computer Sciences and Engineering Ic3se 2024-2024",
      "Secure Data Sharing in Images Using Cryptographic Approach-Lecture Notes in Networks and Systems-2022",
      "Enhanced Computerized Brain tumor Detection with the Features Extracted from SIFT-Proceedings of the International Conference on Intelligent Computing and Control Systems Iciccs 2020-2020"
    ],
    "patents": [
      "METHOD/STUDY TO MODELING THE SYNTACTIC NEGATION IN SENTIMENT ANALYSIS OF TWEETS ON DIFFERENT STREAMS-2024",
      "SYSTEM/METHOD FOR OBJECT IDENTIFICATION BY USING DEEP REINFORCEMENT MACHINE LEARNING-2024",
      "A SYSTEM/METHOD TO COMPUTE THE TEXTON PATTERNS USING WAVELET BASED HISTOGRAM-2023",
      "INTELLIGENT ATTACK DETECTION OF A SMART HOME NETWORK SECURITY BASED ON BLOCKCHAIN-2022"
    ],
    "books": [
      "C Programming",
      "Machine Learning with Python"
    ],
    "scopus": "https://www.scopus.com/authid/detail.uri?authorId=57204766394",
    "orcid": "https://orcid.org/0000-0002-9297-9679"
  }
]

/** Existing name cards whose only change is the spelling of the name. */
const RENAMES = [{ slug: 'mrs-shruthi-patel-it', name: 'Mrs. Shruti Patil' }]

/** New people go after the people already listed in their department. */
const NEW_ORDER = 1000

const LISTS = [
  ['faculty_qualifications', 'qualifications'],
  ['faculty_specialization', 'specialization'],
  ['faculty_subjects_taught', 'subjectsTaught'],
  ['faculty_publications', 'publications'],
  ['faculty_patents', 'patents'],
  ['faculty_books', 'books'],
] as const

export async function up({ db, payload }: MigrateUpArgs): Promise<void> {
  let created = 0
  let updated = 0

  for (const f of PROFILES) {
    const res = await db.execute(sql`
      INSERT INTO "payload"."faculty" (
        "name", "designation", "department", "is_hod", "photo", "image_alt",
        "experience", "description", "email",
        "profile_links_linkedin", "profile_links_google_scholar",
        "profile_links_scopus", "profile_links_orcid",
        "emp_id", "order", "slug"
      )
      VALUES (
        ${f.name}, ${f.designation}, ${f.department}::"payload"."enum_faculty_department", ${false},
        ${f.photo}, ${f.imageAlt},
        ${f.experience}, ${f.description ?? null}, ${f.email ?? null},
        ${f.linkedin ?? null}, ${f.googleScholar ?? null}, ${f.scopus ?? null}, ${f.orcid ?? null},
        ${f.empId ?? null}, ${NEW_ORDER}, ${f.slug}
      )
      ON CONFLICT ("slug") DO UPDATE SET
        "name"                         = EXCLUDED."name",
        "designation"                  = EXCLUDED."designation",
        "photo"                        = EXCLUDED."photo",
        "image_alt"                    = EXCLUDED."image_alt",
        "experience"                   = EXCLUDED."experience",
        "description"                  = COALESCE(EXCLUDED."description", "payload"."faculty"."description"),
        "email"                        = COALESCE(EXCLUDED."email", "payload"."faculty"."email"),
        "profile_links_linkedin"       = COALESCE(EXCLUDED."profile_links_linkedin", "payload"."faculty"."profile_links_linkedin"),
        "profile_links_google_scholar" = COALESCE(EXCLUDED."profile_links_google_scholar", "payload"."faculty"."profile_links_google_scholar"),
        "profile_links_scopus"         = COALESCE(EXCLUDED."profile_links_scopus", "payload"."faculty"."profile_links_scopus"),
        "profile_links_orcid"          = COALESCE(EXCLUDED."profile_links_orcid", "payload"."faculty"."profile_links_orcid"),
        "emp_id"                       = COALESCE(EXCLUDED."emp_id", "payload"."faculty"."emp_id"),
        "updated_at"                   = now()
      RETURNING "id", ("xmax" = 0) AS "inserted"
    `)
    const row = res.rows[0] as { id: number; inserted: boolean }
    if (row.inserted) created += 1
    else updated += 1

    for (const [table, key] of LISTS) {
      const items = f[key] ?? []
      if (!items.length) continue // the sheet has nothing for this list: keep whatever is there
      await db.execute(sql`DELETE FROM ${sql.raw(`"payload"."${table}"`)} WHERE "_parent_id" = ${row.id}`)
      const values = items.map((value, i) => sql`(${i + 1}, ${row.id}, ${randomUUID()}, ${value})`)
      await db.execute(sql`
        INSERT INTO ${sql.raw(`"payload"."${table}"`)} ("_order", "_parent_id", "id", "value")
        VALUES ${sql.join(values, sql`, `)}
      `)
    }
  }

  for (const r of RENAMES) {
    await db.execute(sql`
      UPDATE "payload"."faculty"
      SET "name" = ${r.name}, "image_alt" = ${`Portrait of ${r.name}`}, "updated_at" = now()
      WHERE "slug" = ${r.slug}
    `)
  }

  payload.logger.info(`csit/it faculty profiles: created ${created}, updated ${updated}`)
}

export async function down(_: MigrateDownArgs): Promise<void> {
  // Intentionally left empty: a profile update is not meaningfully reversible.
  // To roll back, run a migration that sets the previous values.
}
