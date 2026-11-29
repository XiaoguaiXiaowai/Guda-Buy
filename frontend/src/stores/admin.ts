import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { fetchAdminSnapshot } from '@/api/admin/console'
import type { AdminMenu, AdminSnapshotUser } from '@/types/admin/console'

/**
 * 管理端能力快照：只存内存，不写 localStorage。
 * 角色调整后重新进入管理端即可获得最新权限。
 */
export const useAdminStore = defineStore('admin', () => {
  const profile = ref<AdminSnapshotUser | null>(null)
  const roles = ref<string[]>([])
  const permissions = ref<Set<string>>(new Set())
  const menus = ref<AdminMenu[]>([])
  const loaded = ref(false)
  let pending: Promise<void> | null = null

  const isConsoleUser = computed(() => menus.value.length > 0 || permissions.value.size > 0)
  const firstMenuPath = computed(() => menus.value[0]?.path ?? '/admin/dashboard')

  async function ensureSnapshot(force = false): Promise<void> {
    if (loaded.value && !force) {
      return
    }
    if (pending) {
      return pending
    }
    pending = (async () => {
      try {
        const snapshot = await fetchAdminSnapshot()
        profile.value = snapshot.user
        roles.value = snapshot.user.roles
        permissions.value = new Set(snapshot.permissions)
        menus.value = snapshot.menus
        loaded.value = true
      } catch (error) {
        reset()
        throw error
      } finally {
        pending = null
      }
    })()
    return pending
  }

  function can(perm: string | string[]): boolean {
    const required = Array.isArray(perm) ? perm : [perm]
    return required.every((item) => permissions.value.has(item))
  }

  function reset(): void {
    profile.value = null
    roles.value = []
    permissions.value = new Set()
    menus.value = []
    loaded.value = false
  }

  return {
    profile,
    roles,
    permissions,
    menus,
    loaded,
    isConsoleUser,
    firstMenuPath,
    ensureSnapshot,
    can,
    reset,
  }
})
