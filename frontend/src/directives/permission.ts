import type { Directive } from 'vue'

import { useAdminStore } from '@/stores/admin'

type PermissionValue = string | string[]

function applyPermission(el: HTMLElement, value: PermissionValue): void {
  el.style.display = useAdminStore().can(value) ? '' : 'none'
}

/** v-perm="'orders.ship_order'"：无权限时隐藏元素。 */
export const permission: Directive<HTMLElement, PermissionValue> = {
  mounted(el, binding) {
    applyPermission(el, binding.value)
  },
  updated(el, binding) {
    applyPermission(el, binding.value)
  },
}
