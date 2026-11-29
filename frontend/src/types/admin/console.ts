export interface AdminMenu {
  key: string
  title: string
  path: string
  icon: string | null
  permission: string | null
  children: AdminMenu[]
}

export interface AdminSnapshotUser {
  public_id: string
  nickname: string
  email: string
  roles: string[]
}

export interface AdminSnapshot {
  user: AdminSnapshotUser
  permissions: string[]
  menus: AdminMenu[]
}

export interface DashboardMetrics {
  today_orders: number
  today_gmv: string
  pending_shipment: number
  pending_reviews: number
  open_conversations: number
  low_stock: number
  new_users: number
}

export interface DashboardTodo {
  key: string
  title: string
  count: number
  path: string
}

export interface DashboardSummary {
  generated_at: string
  metrics: DashboardMetrics
  todos: DashboardTodo[]
}

export interface AuditLogItem {
  public_id: string
  operator_name: string
  roles: string[]
  action: string
  target_type: string
  target_public_id: string
  summary: string
  result: string
  ip: string | null
  request_id: string
  created_at: string
}

export interface AuditLogChanges {
  before?: Record<string, unknown>
  after?: Record<string, unknown>
}

export interface AuditLogDetail extends AuditLogItem {
  changes: AuditLogChanges
  user_agent: string
}

export interface AuditLogQuery {
  start?: string
  end?: string
  operator?: string
  action?: string
  target_type?: string
  target_public_id?: string
  page?: number
  page_size?: number
}

export type ExportResource = 'orders' | 'products' | 'payments'

export type ExportStatus = 'PENDING' | 'RUNNING' | 'SUCCESS' | 'FAILED' | 'EXPIRED'

export interface ExportJob {
  public_id: string
  resource: ExportResource
  resource_label: string
  status: ExportStatus
  status_text: string
  row_count: number
  error_message: string
  filters: Record<string, string>
  expires_at: string
  created_at: string
  finished_at: string | null
  downloadable: boolean
}
