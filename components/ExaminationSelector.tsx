'use client';

import React, { useState } from 'react';
import { BookOpen, Calendar, FileText, ExternalLink, RotateCcw, CheckCircle2 } from 'lucide-react';

export type ExamCourse = 'B.Tech' | 'M.Tech' | 'MBA';

interface RegulationInfo {
  code: string;
  label: string;
  status: 'current' | 'active' | 'legacy';
  pdfUrl: string;
}

interface CourseConfig {
  name: ExamCourse;
  label: string;
  description: string;
  totalSemesters: number;
  regulations: RegulationInfo[];
}

const COURSES_DATA: Record<ExamCourse, CourseConfig> = {
  'B.Tech': {
    name: 'B.Tech',
    label: 'B.Tech (Undergraduate)',
    description: '4-Year Bachelor of Technology Programme',
    totalSemesters: 8,
    regulations: [
      {
        code: 'R25',
        label: 'R25 Regulation (2025 onwards)',
        status: 'current',
        pdfUrl: '/examinations/btech-regulations-r25.pdf',
      },
      {
        code: 'R22',
        label: 'R22 Regulation (2022–2024)',
        status: 'active',
        pdfUrl: '/examinations/btech-regulations-r22.pdf',
      },
      {
        code: 'MLR20',
        label: 'MLR20 Regulation (2020–2021)',
        status: 'active',
        pdfUrl: '/examinations/btech-regulations-mlr20.pdf',
      },
      {
        code: 'MLR18',
        label: 'MLR18 Regulation (Legacy)',
        status: 'legacy',
        pdfUrl: '/examinations/btech-regulations-mlr20.pdf',
      },
    ],
  },
  'M.Tech': {
    name: 'M.Tech',
    label: 'M.Tech (Postgraduate)',
    description: '2-Year Master of Technology Programme',
    totalSemesters: 4,
    regulations: [
      {
        code: 'R25',
        label: 'R25 Regulation (2025 onwards)',
        status: 'current',
        pdfUrl: '/examinations/mtech-regulations-r25.pdf',
      },
      {
        code: 'R22',
        label: 'R22 Regulation (2022–2024)',
        status: 'active',
        pdfUrl: '/examinations/mtech-regulations-r22.pdf',
      },
      {
        code: 'MLR20',
        label: 'MLR20 Regulation (2020–2021)',
        status: 'active',
        pdfUrl: '/examinations/mtech-regulations-mlr20.pdf',
      },
    ],
  },
  'MBA': {
    name: 'MBA',
    label: 'MBA (Management)',
    description: '2-Year Master of Business Administration',
    totalSemesters: 4,
    regulations: [
      {
        code: 'R25',
        label: 'R25 Regulation (2025 onwards)',
        status: 'current',
        pdfUrl: '/examinations/mba-regulations-r25.pdf',
      },
      {
        code: 'R22',
        label: 'R22 Regulation (2022–2024)',
        status: 'active',
        pdfUrl: '/examinations/mba-regulations-r22.pdf',
      },
      {
        code: 'MLR20',
        label: 'MLR20 Regulation (2020–2021)',
        status: 'active',
        pdfUrl: '/examinations/mba-regulations-mlr20.pdf',
      },
    ],
  },
};

function getSemesterLabel(semNum: number): string {
  const year = Math.ceil(semNum / 2);
  const semInYear = semNum % 2 === 1 ? 1 : 2;
  return `${year}-${semInYear}`;
}

export default function ExaminationSelector() {
  const [selectedCourse, setSelectedCourse] = useState<ExamCourse | null>(null);
  const [selectedReg, setSelectedReg] = useState<string | null>(null);
  const [selectedSem, setSelectedSem] = useState<number | null>(null);

  const resetAll = () => {
    setSelectedCourse(null);
    setSelectedReg(null);
    setSelectedSem(null);
  };

  const currentCourseConfig = selectedCourse ? COURSES_DATA[selectedCourse] : null;
  const currentRegConfig = currentCourseConfig?.regulations.find((r) => r.code === selectedReg);

  return (
    <div data-testid="examination-selector" className="mt-3 p-3 bg-green-50/70 border border-green-200/80 rounded-xl text-foreground text-xs shadow-sm transition-all duration-200">
      {/* Header & Breadcrumb */}
      <div className="flex items-center justify-between gap-2 border-b border-green-200/60 pb-2 mb-2.5">
        <div className="flex items-center gap-1.5 font-semibold text-green-900 text-[11.5px]">
          <BookOpen className="w-3.5 h-3.5 text-green-700" />
          <span>Examination Navigator</span>
        </div>
        {(selectedCourse || selectedReg || selectedSem) && (
          <button
            onClick={resetAll}
            className="flex items-center gap-1 text-[10.5px] text-green-700 hover:text-green-900 font-medium px-2 py-0.5 rounded-full hover:bg-green-100 transition-colors"
          >
            <RotateCcw className="w-2.5 h-2.5" />
            <span>Reset</span>
          </button>
        )}
      </div>

      {/* Breadcrumb Steps */}
      <div className="flex items-center gap-1 text-[10.5px] text-muted-foreground mb-3 font-mono flex-wrap">
        <button
          onClick={() => {
            setSelectedCourse(null);
            setSelectedReg(null);
            setSelectedSem(null);
          }}
          className={`hover:underline ${!selectedCourse ? 'font-bold text-green-800' : 'text-muted-foreground'}`}
        >
          1. Course
        </button>
        <span>›</span>
        <button
          disabled={!selectedCourse}
          onClick={() => {
            setSelectedReg(null);
            setSelectedSem(null);
          }}
          className={`hover:underline ${selectedCourse && !selectedReg ? 'font-bold text-green-800' : 'text-muted-foreground'}`}
        >
          2. Regulation
        </button>
        <span>›</span>
        <span className={selectedReg && !selectedSem ? 'font-bold text-green-800' : 'text-muted-foreground'}>
          3. Semester
        </span>
      </div>

      {/* STEP 1: Select Course */}
      {!selectedCourse && (
        <div className="space-y-1.5">
          <p className="text-[11px] font-medium text-green-950 mb-1.5">Select Course:</p>
          <div className="grid grid-cols-3 gap-1.5">
            {(['B.Tech', 'M.Tech', 'MBA'] as ExamCourse[]).map((course) => (
              <button
                key={course}
                onClick={() => {
                  setSelectedCourse(course);
                  setSelectedReg(null);
                  setSelectedSem(null);
                }}
                className="py-1.5 px-2 bg-white hover:bg-green-100 active:scale-[0.98] border border-green-200 text-green-800 font-semibold rounded-lg text-center transition-all duration-150 shadow-2xs hover:shadow-sm"
              >
                {course}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* STEP 2: Select Regulation */}
      {selectedCourse && !selectedReg && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-medium text-green-950">
              Select Regulation for <span className="font-bold text-green-800">{selectedCourse}</span>:
            </p>
            <button
              onClick={() => setSelectedCourse(null)}
              className="text-[10px] text-green-700 underline"
            >
              Change Course
            </button>
          </div>
          <div className="grid grid-cols-2 gap-1.5 mt-1">
            {currentCourseConfig?.regulations.map((reg) => (
              <button
                key={reg.code}
                onClick={() => {
                  setSelectedReg(reg.code);
                  setSelectedSem(null);
                }}
                className="py-1.5 px-2.5 bg-white hover:bg-green-100 active:scale-[0.98] border border-green-200 text-green-800 font-medium rounded-lg text-left flex items-center justify-between transition-all duration-150"
              >
                <span className="font-semibold">{reg.code}</span>
                <span className="text-[9px] px-1.5 py-0.5 rounded-full bg-green-50 text-green-700 border border-green-200 uppercase tracking-tight">
                  {reg.status}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* STEP 3: Select Semester */}
      {selectedCourse && selectedReg && !selectedSem && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <p className="text-[11px] font-medium text-green-950">
              Select Semester (<span className="font-semibold text-green-800">{selectedCourse} — {selectedReg}</span>):
            </p>
            <button
              onClick={() => setSelectedReg(null)}
              className="text-[10px] text-green-700 underline"
            >
              Change Regulation
            </button>
          </div>
          <div className="grid grid-cols-4 gap-1.5 mt-1">
            {Array.from({ length: currentCourseConfig?.totalSemesters || 0 }).map((_, i) => {
              const semNum = i + 1;
              const label = getSemesterLabel(semNum);
              return (
                <button
                  key={semNum}
                  onClick={() => setSelectedSem(semNum)}
                  className="py-1.5 px-1 bg-white hover:bg-green-100 active:scale-[0.98] border border-green-200 text-green-800 font-semibold rounded-lg text-center transition-all duration-150"
                >
                  {label}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* STEP 4: Selected Examination Details Card */}
      {selectedCourse && selectedReg && selectedSem && (
        <div className="space-y-2 mt-1">
          <div className="p-2.5 bg-white rounded-lg border border-green-200 shadow-2xs">
            <div className="flex items-start justify-between gap-1.5 border-b border-border pb-1.5 mb-2">
              <div>
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-green-700">
                  {selectedCourse} · {selectedReg}
                </span>
                <h4 className="text-[12.5px] font-bold text-foreground leading-snug">
                  Semester {getSemesterLabel(selectedSem)} Examination Info
                </h4>
              </div>
              <span className="text-green-700 flex-shrink-0 mt-0.5">
                <CheckCircle2 className="w-4 h-4" />
              </span>
            </div>

            <div className="space-y-1.5 text-[11px]">
              {/* Regulations PDF Link */}
              {currentRegConfig && (
                <a
                  href={currentRegConfig.pdfUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center justify-between p-1.5 rounded-md bg-green-50/60 hover:bg-green-100/80 text-green-900 border border-green-200/60 transition-colors"
                >
                  <span className="flex items-center gap-1.5">
                    <FileText className="w-3 h-3 text-green-700 flex-shrink-0" />
                    <span>{selectedCourse} {selectedReg} Regulations (PDF)</span>
                  </span>
                  <ExternalLink className="w-2.5 h-2.5 text-green-600" />
                </a>
              )}

              {/* SEE External Timetables */}
              <a
                href="/examinations/timetable/external"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between p-1.5 rounded-md bg-green-50/60 hover:bg-green-100/80 text-green-900 border border-green-200/60 transition-colors"
              >
                <span className="flex items-center gap-1.5">
                  <Calendar className="w-3 h-3 text-green-700 flex-shrink-0" />
                  <span>External (SEE) Timetable</span>
                </span>
                <ExternalLink className="w-2.5 h-2.5 text-green-600" />
              </a>

              {/* CIE Internal Timetables */}
              <a
                href="/examinations/timetable/internal"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between p-1.5 rounded-md bg-green-50/60 hover:bg-green-100/80 text-green-900 border border-green-200/60 transition-colors"
              >
                <span className="flex items-center gap-1.5">
                  <Calendar className="w-3 h-3 text-green-700 flex-shrink-0" />
                  <span>Internal (CIE / Mid) Timetable</span>
                </span>
                <ExternalLink className="w-2.5 h-2.5 text-green-600" />
              </a>

              {/* Fee Results Portal */}
              <a
                href="/examinations/fee-results"
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between p-1.5 rounded-md bg-green-50/60 hover:bg-green-100/80 text-green-900 border border-green-200/60 transition-colors"
              >
                <span className="flex items-center gap-1.5">
                  <FileText className="w-3 h-3 text-green-700 flex-shrink-0" />
                  <span>Exam Fee & Results Portal</span>
                </span>
                <ExternalLink className="w-2.5 h-2.5 text-green-600" />
              </a>
            </div>

            <div className="flex items-center justify-between pt-2 mt-2 border-t border-border">
              <button
                onClick={() => setSelectedSem(null)}
                className="text-[10px] text-green-700 hover:text-green-900 font-medium underline"
              >
                ← Pick another semester
              </button>
              <a
                href="/examinations"
                target="_blank"
                rel="noopener noreferrer"
                className="text-[10px] font-semibold text-green-800 hover:text-green-950 flex items-center gap-1"
              >
                <span>Examinations Hub</span>
                <span>→</span>
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
