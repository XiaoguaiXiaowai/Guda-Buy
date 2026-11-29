/** 管理端用户与角色（C5）类型定义。 */

export interface AdminUserItem {
  public_id: string
  username: string
  nickname: string
  email: string
  phone: string
  roles: string[]
  is_active: boolean
  last_login_at: string | null
  created_at: string
}

export interface AdminUserDetail extends AdminUserItem {
  gender_label: string
  is_superuser: boolean
}

export interface AdminUserQuery {
  search?: string
  status?: 'active' | 'inactive' | ''
  role?: string
  page?: number
  page_size?: number
}

export interface AdminRole {
  name: string
  label: string
  member_count: number
  permissions: string[]
  editable: boolean
}

export interface AdminPermissionItem {
  code: string
  name: string
}

export interface AdminPermissionGroup {
  app_label: string
  label: string
  permissions: AdminPermissionItem[]
}

export interface AdminRoleCatalog {
  roles: AdminRole[]
  permission_groups: AdminPermissionGroup[]
}

export interface AdminPasswordResetResult {
  sent: boolean
}
