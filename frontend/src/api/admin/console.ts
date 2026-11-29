import http from '@/api/http'
import type {
  AdminSnapshot,
  AuditLogDetail,
  AuditLogItem,
  AuditLogQuery,
  DashboardSummary,
} from '@/types/admin/console'
import type { Paginated } from '@/types/catalog'

/** 管理端唯一能力发现入口：权限快照与菜单。 */
export async function fetchAdminSnapshot(): Promise<AdminSnapshot> {
  const { data } = await http.get<AdminSnapshot>('/admin/me/')
  return data
}

/** 仪表盘摘要：后端按角色缓存 60 秒。 */
export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const { data } = await http.get<DashboardSummary>('/admin/dashboard/summary/')
  return data
}

/** 审计日志列表：后端强制要求时间范围。 */
export async function fetchAuditLogs(
  query: AuditLogQuery,
): Promise<Paginated<AuditLogItem>> {
  const { data } = await http.get<Paginated<AuditLogItem>>('/admin/audit-logs/', { params: query })
  return data
}

export async function fetchAuditLog(publicId: string): Promise<AuditLogDetail> {
  const { data } = await http.get<AuditLogDetail>(`/admin/audit-logs/${publicId}/`)
  return data
}
