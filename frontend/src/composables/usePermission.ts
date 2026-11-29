import { useAdminStore } from '@/stores/admin'

/** 权限点判断：只读 admin store，不自行请求快照。 */
export function usePermission() {
  const admin = useAdminStore()

  function can(perm: string | string[]): boolean {
    return admin.can(perm)
  }

  return { can }
}
