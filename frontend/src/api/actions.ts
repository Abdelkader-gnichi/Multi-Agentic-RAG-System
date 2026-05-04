import { apiClient } from './client'
import type {
  ActionResult,
  ActionLogOut,
  EmailRequest,
  LeaveRequest,
  MeetingRequest,
  MaintenanceReportRequest,
} from '@/types'

export const actionsApi = {
  sendEmail(data: EmailRequest) {
    return apiClient.post<ActionResult>('/actions/email', data)
  },

  bookLeave(data: LeaveRequest) {
    return apiClient.post<ActionResult>('/actions/book-off', data)
  },

  scheduleMeeting(data: MeetingRequest) {
    return apiClient.post<ActionResult>('/actions/schedule-meeting', data)
  },

  reportFailure(data: MaintenanceReportRequest) {
    return apiClient.post<ActionResult>('/actions/report-failure', data)
  },

  getHistory(limit = 50) {
    return apiClient.get<ActionLogOut[]>('/actions/history', { params: { limit } })
  },
}
