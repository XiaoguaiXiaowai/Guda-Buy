import http from '@/api/http'
import type { AdminSnapshot } from '@/types/admin/console'

/** 管理端唯一能力发现入口：权限快照与菜单。 */
export async function fetchAdminSnapshot(): Promise<AdminSnapshot> {
  const { data } = await http.get<AdminSnapshot>('/admin/me/')
  return data
}
