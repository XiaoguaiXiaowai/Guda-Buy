import http from '@/api/http'
import type {
  AdminSnapshot,
  AuditLogDetail,
  AuditLogItem,
  AuditLogQuery,
  DashboardSummary,
  ExportJob,
  ExportResource,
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
export async function fetchAuditLogs(query: AuditLogQuery): Promise<Paginated<AuditLogItem>> {
  const { data } = await http.get<Paginated<AuditLogItem>>('/admin/audit-logs/', { params: query })
  return data
}

export async function fetchAuditLog(publicId: string): Promise<AuditLogDetail> {
  const { data } = await http.get<AuditLogDetail>(`/admin/audit-logs/${publicId}/`)
  return data
}

export type ExportResult =
  | { mode: 'file'; blob: Blob; filename: string }
  | { mode: 'job'; job: ExportJob }

function filenameFromDisposition(disposition?: string): string {
  if (!disposition) {
    return '导出文件.csv'
  }
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8?.[1]) {
    try {
      return decodeURIComponent(utf8[1])
    } catch {
      return utf8[1]
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain?.[1] || '导出文件.csv'
}

/** 创建导出：小数据量直接得到文件，大数据量得到异步任务。 */
export async function createExport(
  resource: ExportResource,
  filters: Record<string, string | undefined>,
): Promise<ExportResult> {
  const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => Boolean(value)))
  const response = await http.post<Blob>(
    '/admin/exports/',
    { resource, filters: params },
    { responseType: 'blob' },
  )
  const contentType = String(response.headers['content-type'] ?? '')
  if (contentType.includes('application/json')) {
    const job = JSON.parse(await (response.data as Blob).text()) as ExportJob
    return { mode: 'job', job }
  }
  return {
    mode: 'file',
    blob: response.data as Blob,
    filename: filenameFromDisposition(
      response.headers['content-disposition'] as string | undefined,
    ),
  }
}

export async function fetchExports(params?: {
  page?: number
  page_size?: number
}): Promise<Paginated<ExportJob>> {
  const { data } = await http.get<Paginated<ExportJob>>('/admin/exports/', { params })
  return data
}

export async function fetchExport(publicId: string): Promise<ExportJob> {
  const { data } = await http.get<ExportJob>(`/admin/exports/${publicId}/`)
  return data
}

export async function downloadExport(publicId: string): Promise<{ blob: Blob; filename: string }> {
  const response = await http.get<Blob>(`/admin/exports/${publicId}/download/`, {
    responseType: 'blob',
  })
  return {
    blob: response.data as Blob,
    filename: filenameFromDisposition(
      response.headers['content-disposition'] as string | undefined,
    ),
  }
}
