import { createPinia, setActivePinia } from 'pinia'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

import * as consoleApi from '@/api/admin/console'
import router from '@/router'
import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import type { AdminSnapshot } from '@/types/admin/console'
import type { UserProfile } from '@/types/user'

vi.mock('@/api/admin/console', () => ({
  fetchAdminSnapshot: vi.fn(),
}))

const profile: UserProfile = {
  public_id: 'ops-public-id',
  username: 'console_operator',
  email: 'operator@guda.example.com',
  nickname: '运营小张',
  gender: 'UNKNOWN',
  gender_label: '保密',
  birthday: null,
  avatar: null,
  roles: ['operator'],
  created_at: '2026-11-28T10:00:00+08:00',
}

const snapshot: AdminSnapshot = {
  user: {
    public_id: profile.public_id,
    nickname: profile.nickname,
    email: profile.email,
    roles: profile.roles,
  },
  permissions: ['console.view_dashboard', 'catalog.view_product'],
  menus: [
    {
      key: 'catalog',
      title: '商品',
      path: '/admin/products',
      icon: 'Goods',
      permission: null,
      children: [
        {
          key: 'products',
          title: '商品管理',
          path: '/admin/products',
          icon: 'Goods',
          permission: 'catalog.view_product',
          children: [],
        },
      ],
    },
  ],
}

describe('admin route guard', () => {
  beforeAll(() => {
    vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
  })

  beforeEach(() => {
    setActivePinia(createPinia())
    const auth = useAuthStore()
    auth.user = profile
    useAdminStore().reset()
    vi.clearAllMocks()
    vi.mocked(consoleApi.fetchAdminSnapshot).mockResolvedValue(snapshot)
  })

  it('有权限时放行管理端路由', async () => {
    await router.push('/admin/products')

    expect(router.currentRoute.value.name).toBe('admin-products')
  })

  it('无权限时跳转 403，且 403 页不重复拉取快照', async () => {
    await router.push('/admin/products')
    await router.push('/admin/support')

    expect(router.currentRoute.value.name).toBe('admin-forbidden')
    expect(consoleApi.fetchAdminSnapshot).toHaveBeenCalledTimes(1)
  })

  it('界面未声明的 /admin 子路径回落到仪表盘', async () => {
    await router.push('/admin/products')
    await router.push('/admin/not-exists')

    expect(router.currentRoute.value.name).toBe('admin-dashboard')
  })
})
