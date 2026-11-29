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
