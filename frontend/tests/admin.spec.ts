import { mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as consoleApi from '@/api/admin/console'
import AdminStatusTag from '@/components/admin/AdminStatusTag.vue'
import PermissionButton from '@/components/admin/PermissionButton.vue'
import { usePermission } from '@/composables/usePermission'
import { useAdminStore } from '@/stores/admin'
import type { AdminSnapshot } from '@/types/admin/console'

vi.mock('@/api/admin/console', () => ({
  fetchAdminSnapshot: vi.fn(),
}))

const snapshot: AdminSnapshot = {
  user: {
    public_id: 'ops-public-id',
    nickname: '运营小张',
    email: 'ops@guda.example.com',
    roles: ['operator'],
  },
  permissions: ['console.view_dashboard', 'catalog.view_product', 'catalog.change_product'],
  menus: [
    {
      key: 'dashboard',
      title: '仪表盘',
      path: '/admin/dashboard',
      icon: 'Odometer',
      permission: 'console.view_dashboard',
      children: [],
    },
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

describe('admin store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    vi.clearAllMocks()
  })

  it('加载快照后提供权限判断且不持久化到 localStorage', async () => {
    vi.mocked(consoleApi.fetchAdminSnapshot).mockResolvedValue(snapshot)
    const admin = useAdminStore()

    await admin.ensureSnapshot()

    expect(admin.profile?.nickname).toBe('运营小张')
    expect(admin.roles).toEqual(['operator'])
    expect(admin.isConsoleUser).toBe(true)
    expect(admin.can('catalog.view_product')).toBe(true)
    expect(admin.can(['catalog.view_product', 'catalog.change_product'])).toBe(true)
    expect(admin.can('console.view_auditlog')).toBe(false)
    expect(admin.firstMenuPath).toBe('/admin/dashboard')
    expect(JSON.stringify(localStorage)).not.toContain('catalog.view_product')
  })

  it('已加载时复用快照，reset 后重新拉取', async () => {
    vi.mocked(consoleApi.fetchAdminSnapshot).mockResolvedValue(snapshot)
    const admin = useAdminStore()

    await admin.ensureSnapshot()
    await admin.ensureSnapshot()
    expect(consoleApi.fetchAdminSnapshot).toHaveBeenCalledTimes(1)

    admin.reset()
    expect(admin.loaded).toBe(false)
    expect(admin.isConsoleUser).toBe(false)

    await admin.ensureSnapshot()
    expect(consoleApi.fetchAdminSnapshot).toHaveBeenCalledTimes(2)
  })

  it('快照请求失败时清空状态', async () => {
    vi.mocked(consoleApi.fetchAdminSnapshot).mockRejectedValue(new Error('forbidden'))
    const admin = useAdminStore()

    await expect(admin.ensureSnapshot()).rejects.toThrow('forbidden')
    expect(admin.loaded).toBe(false)
    expect(admin.profile).toBeNull()
  })
})

describe('usePermission', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('直接读取 admin store 权限点', () => {
    const admin = useAdminStore()
    admin.permissions = new Set(['orders.ship_order'])
    const { can } = usePermission()

    expect(can('orders.ship_order')).toBe(true)
    expect(can('orders.refund_order')).toBe(false)
  })
})

describe('PermissionButton', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('无权限时隐藏，有权限时渲染', () => {
    const pinia = createPinia()
    setActivePinia(pinia)
    const admin = useAdminStore()

    const hidden = mount(PermissionButton, {
      props: { perm: 'orders.ship_order' },
      slots: { default: '发货' },
      global: { plugins: [pinia, ElementPlus] },
    })
    expect(hidden.find('button').exists()).toBe(false)

    admin.permissions = new Set(['orders.ship_order'])
    const visible = mount(PermissionButton, {
      props: { perm: 'orders.ship_order' },
      slots: { default: '发货' },
      global: { plugins: [pinia, ElementPlus] },
    })
    expect(visible.text()).toContain('发货')
    expect(visible.find('button').attributes('disabled')).toBeUndefined()
  })

  it('hide=false 时渲染禁用按钮', () => {
    const pinia = createPinia()
    setActivePinia(pinia)

    const wrapper = mount(PermissionButton, {
      props: { perm: 'orders.ship_order', hide: false },
      slots: { default: '发货' },
      global: { plugins: [pinia, ElementPlus] },
    })

    expect(wrapper.find('button').exists()).toBe(true)
    expect(wrapper.find('button').attributes('disabled')).toBeDefined()
  })
})

describe('AdminStatusTag', () => {
  it('优先展示后端文案并应用状态色', () => {
    const wrapper = mount(AdminStatusTag, {
      props: { value: 'ON_SALE', label: '在售', tone: 'success' },
      global: { plugins: [ElementPlus] },
    })

    expect(wrapper.text()).toBe('在售')
    expect(wrapper.html()).toContain('el-tag--success')
  })
})
