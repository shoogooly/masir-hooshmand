import { buildPlanPdf } from './utils/planPdf'
import { buildStudyReportPdf } from './utils/studyReportPdf'
import type { WeeklyPlan } from './types'
import type { StudyReports } from './pages/studyReportTypes'

declare global {
  const PdfHost: { ready(): void; complete(data: string): void; fail(): void }
}

Object.assign(window, {
  async renderAndroidPdf({plan, reports, student, advisor, colored}: {
    plan: WeeklyPlan; reports?: StudyReports; student: string; advisor: string; colored: boolean
  }) {
    try {
      const source = document.createElement('div')
      const header = document.createElement('div')
      header.className = 'pdf-reference-header'
      header.dataset.studentName = student
      header.dataset.advisorName = advisor
      source.append(header)
      const pdf = reports
        ? await buildStudyReportPdf(plan, reports, student, advisor)
        : await buildPlanPdf(source, plan, colored)
      PdfHost.complete(pdf.output('datauristring').split(',')[1])
    } catch {
      PdfHost.fail()
    }
  },
})
PdfHost.ready()
