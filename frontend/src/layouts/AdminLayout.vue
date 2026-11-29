<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import { useAdminStore } from '@/stores/admin'
import { useAuthStore } from '@/stores/auth'
import { useCartStore } from '@/stores/cart'
import { useNotificationStore } from '@/stores/notification'
import type { AdminMenu } from '@/types/admin/console'

const COLLAPSE_KEY = 'guda.admin.sidebar'
const IDLE_TIMEOUT_MS = 30 * 60 * 1000
const ACTIVITY_EVENTS = ['mousemove', 'keydown', 'click', 'scroll', 'touchstart'] as const
const ROLE_LABELS: Record<string, string> = {
  admin: '管理员',
  operator: '运营',
  support: '客服',
  customer: '会员',
}

const route = useRoute()
const router = useRouter()
const admin = useAdminStore()
const auth = useAuthStore()
const cart = useCartStore()
const notifications = useNotificationStore()

const collapsed = ref(sessionStorage.getItem(COLLAPSE_KEY) === '1')
const mobile = ref(false)
const drawerOpen = ref(false)
let idleTimer: number | null = null
let lastActivityAt = 0
const media = window.matchMedia('(max-width: 991px)')

const pageTitle = computed(() => String(route.meta.title ?? '管理后台'))
const roleLabel = computed(() => {
  const labels = admin.roles.map((role) => ROLE_LABELS[role] ?? role)
  return labels.length ? labels.join(' / ') : '管理端'
})

function isActive(path: string): boolean {
  return route.path === path || route.path.startsWith(`${path}/`)
}

function flatten(nodes: AdminMenu[], depth = 0): Array<{ menu: AdminMenu; depth: number }> {
  return nodes.flatMap((menu) => [
    { menu, depth },
    ...flatten(menu.children, depth + 1),
  ])
}

const breadcrumb = computed(() => {
  const matched = flatten(admin.menus).filter(({ menu }) => isActive(menu.path))
  const titles = matched.map(({ menu }) => menu.title)
  return titles.length ? titles.join(' / ') : pageTitle.value
})

function toggleCollapse(): void {
  collapsed.value = !collapsed.value
}

function syncMobile(): void {
  mobile.value = media.matches
  if (!media.matches) {
    drawerOpen.value = false
  }
}

function resetIdleTimer(): void {
  if (idleTimer !== null) {
    window.clearTimeout(idleTimer)
  }
  idleTimer = window.setTimeout(() => {
    void handleIdleTimeout()
  }, IDLE_TIMEOUT_MS)
}

function handleActivity(): void {
  const now = Date.now()
  if (now - lastActivityAt < 5000) {
    return
  }
  lastActivityAt = now
  resetIdleTimer()
}

async function handleIdleTimeout(): Promise<void> {
  ElMessage.warning('长时间未操作，已自动退出管理端')
  await logout()
}

async function logout(): Promise<void> {
  await auth.logout()
  admin.reset()
  cart.reset()
  notifications.reset()
  notifications.stopPolling()
  await router.replace({ name: 'login' })
}

async function handleCommand(command: string): Promise<void> {
  if (command === 'logout') {
    await logout()
    return
  }
  await router.push(command)
}

watch(collapsed, (value) => {
  sessionStorage.setItem(COLLAPSE_KEY, value ? '1' : '0')
})

watch(
  () => route.fullPath,
  () => {
    drawerOpen.value = false
  },
)

onMounted(() => {
  syncMobile()
  media.addEventListener('change', syncMobile)
  ACTIVITY_EVENTS.forEach((event) =>
    window.addEventListener(event, handleActivity, { passive: true }),
  )
  lastActivityAt = Date.now()
  resetIdleTimer()
})

onBeforeUnmount(() => {
  media.removeEventListener('change', syncMobile)
  ACTIVITY_EVENTS.forEach((event) => window.removeEventListener(event, handleActivity))
  if (idleTimer !== null) {
    window.clearTimeout(idleTimer)
  }
  notifications.stopPolling()
})
</script>

<template>
  <div class="admin-layout">
    <aside
      v-if="!mobile"
      class="admin-layout__aside"
      :class="{ 'admin-layout__aside--collapsed': collapsed }"
    >
      <RouterLink class="admin-layout__brand" to="/admin/dashboard">
        <span v-if="!collapsed">GUDA 管理台</span>
        <span v-else>G</span>
      </RouterLink>
      <nav class="admin-nav" aria-label="管理端导航">
        <template v-for="menu in admin.menus" :key="menu.key">
          <div v-if="menu.children.length" class="admin-nav__group">
            <p v-if="!collapsed" class="admin-nav__group-title">{{ menu.title }}</p>
            <RouterLink
              v-for="child in menu.children"
              :key="child.key"
              :to="child.path"
              class="admin-nav__item"
              :class="{ 'admin-nav__item--active': isActive(child.path) }"
              :title="child.title"
            >
              <span class="admin-nav__dot" />
              <span v-if="!collapsed" class="admin-nav__label">{{ child.title }}</span>
            </RouterLink>
          </div>
          <RouterLink
            v-else
            :to="menu.path"
            class="admin-nav__item"
            :class="{ 'admin-nav__item--active': isActive(menu.path) }"
            :title="menu.title"
          >
            <span class="admin-nav__dot" />
            <span v-if="!collapsed" class="admin-nav__label">{{ menu.title }}</span>
          </RouterLink>
        </template>
      </nav>
    </aside>

    <el-drawer
      v-if="mobile"
      v-model="drawerOpen"
      direction="ltr"
      :with-header="false"
      size="240px"
    >
      <RouterLink class="admin-layout__brand" to="/admin/dashboard">GUDA 管理台</RouterLink>
      <nav class="admin-nav" aria-label="管理端导航">
        <template v-for="menu in admin.menus" :key="menu.key">
          <div v-if="menu.children.length" class="admin-nav__group">
            <p class="admin-nav__group-title">{{ menu.title }}</p>
            <RouterLink
              v-for="child in menu.children"
              :key="child.key"
              :to="child.path"
              class="admin-nav__item"
              :class="{ 'admin-nav__item--active': isActive(child.path) }"
            >
              <span class="admin-nav__dot" />
              <span class="admin-nav__label">{{ child.title }}</span>
            </RouterLink>
          </div>
          <RouterLink
            v-else
            :to="menu.path"
            class="admin-nav__item"
            :class="{ 'admin-nav__item--active': isActive(menu.path) }"
          >
            <span class="admin-nav__dot" />
            <span class="admin-nav__label">{{ menu.title }}</span>
          </RouterLink>
        </template>
      </nav>
    </el-drawer>

    <div class="admin-layout__body">
      <header class="admin-layout__topbar">
        <div class="admin-layout__topbar-left">
          <el-button v-if="mobile" text @click="drawerOpen = true">菜单</el-button>
          <el-button v-else text @click="toggleCollapse">
            {{ collapsed ? '展开' : '收起' }}
          </el-button>
          <span class="admin-layout__breadcrumb">{{ breadcrumb }}</span>
        </div>
        <div class="admin-layout__topbar-right">
          <el-tag size="small" type="info">{{ roleLabel }}</el-tag>
          <el-dropdown @command="handleCommand">
            <span class="admin-layout__account">
              <el-avatar :size="28">{{ admin.profile?.nickname?.slice(0, 1) ?? 'G' }}</el-avatar>
              <span class="admin-layout__nickname">{{ admin.profile?.nickname || '管理端账号' }}</span>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="/">返回商城</el-dropdown-item>
                <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="admin-layout__content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style lang="scss" src="../styles/admin.scss"></style>

<style scoped lang="scss">
.admin-layout {
  display: flex;
  min-height: 100vh;
  background: var(--admin-bg);
  color: var(--guda-text);

  &__aside {
    width: var(--admin-aside-width);
    flex-shrink: 0;
    background: #0f1b2d;
    color: #e5e9f0;
    padding: 16px 12px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    transition: width 0.2s ease;

    &--collapsed {
      width: var(--admin-aside-collapsed-width);
      padding: 16px 8px;

      .admin-layout__brand {
        text-align: center;
      }
    }
  }

  &__brand {
    display: block;
    color: #ffffff;
    font-weight: 700;
    letter-spacing: 1px;
    text-decoration: none;
    padding: 4px 8px 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.12);
  }

  &__body {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  &__topbar {
    height: var(--admin-header-height);
    background: var(--admin-surface);
    border-bottom: 1px solid var(--admin-border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 0 20px;
    position: sticky;
    top: 0;
    z-index: 5;
  }

  &__topbar-left {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
  }

  &__breadcrumb {
    font-size: 14px;
    color: var(--admin-text-muted);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__topbar-right {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  &__account {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    outline: none;
  }

  &__nickname {
    font-size: 14px;
    max-width: 120px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  &__content {
    flex: 1;
    padding: 24px;
    overflow-x: auto;
  }
}

.admin-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;

  &__group {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding-top: 8px;
  }

  &__group-title {
    font-size: 12px;
    color: rgba(229, 233, 240, 0.55);
    padding: 4px 10px;
    letter-spacing: 1px;
  }

  &__item {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 10px;
    border-radius: 8px;
    color: #cbd5e1;
    text-decoration: none;
    font-size: 14px;
    transition: background 0.15s ease;

    &:hover {
      background: rgba(255, 255, 255, 0.08);
      color: #ffffff;
    }

    &--active {
      background: var(--guda-primary);
      color: #ffffff;
    }
  }

  &__dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
    flex-shrink: 0;
    opacity: 0.75;
  }

  &__label {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
}

.admin-layout__aside--collapsed .admin-nav__item {
  justify-content: center;
}

@media (max-width: 767px) {
  .admin-layout__content {
    padding: 16px;
  }

  .admin-layout__nickname {
    display: none;
  }
}
</style>
