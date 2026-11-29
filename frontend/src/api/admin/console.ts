import http from '@/api/http'
import type { AdminSnapshot, DashboardSummary } from '@/types/admin/console'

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
