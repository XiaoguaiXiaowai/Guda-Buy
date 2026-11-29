import http from '@/api/http'
import type {
  AdminPasswordResetResult,
  AdminRoleCatalog,
  AdminUserDetail,
  AdminUserItem,
  AdminUserQuery,
} from '@/types/admin/accounts'
import type { Paginated } from '@/types/catalog'

export async function fetchAdminUsers(
  query: AdminUserQuery,
  signal?: AbortSignal,
): Promise<Paginated<AdminUserItem>> {
  const { data } = await http.get<Paginated<AdminUserItem>>('/admin/users/', {
    params: query,
    signal,
  })
  return data
}

export async function fetchAdminUser(publicId: string): Promise<AdminUserDetail> {
  const { data } = await http.get<AdminUserDetail>(`/admin/users/${publicId}/`)
  return data
}

export async function updateAdminUserStatus(
  publicId: string,
  isActive: boolean,
): Promise<AdminUserDetail> {
  const { data } = await http.patch<AdminUserDetail>(`/admin/users/${publicId}/status/`, {
    is_active: isActive,
  })
  return data
}

export async function resetAdminUserPassword(
  publicId: string,
): Promise<AdminPasswordResetResult> {
  const { data } = await http.post<AdminPasswordResetResult>(
    `/admin/users/${publicId}/password-reset/`,
  )
  return data
}

export async function updateAdminUserRoles(
  publicId: string,
  roles: string[],
): Promise<AdminUserDetail> {
  const { data } = await http.put<AdminUserDetail>(`/admin/users/${publicId}/roles/`, { roles })
  return data
}

export async function fetchAdminRoleCatalog(): Promise<AdminRoleCatalog> {
  const { data } = await http.get<AdminRoleCatalog>('/admin/roles/')
  return data
}

export async function updateAdminRolePermissions(
  roleName: string,
  permissions: string[],
): Promise<AdminRoleCatalog> {
  const { data } = await http.put<AdminRoleCatalog>(`/admin/roles/${roleName}/permissions/`, {
    permissions,
  })
  return data
}
