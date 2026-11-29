<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  fetchAdminUser,
  fetchAdminUsers,
  resetAdminUserPassword,
  updateAdminUserRoles,
  updateAdminUserStatus,
} from '@/api/admin/accounts'
import AdminDataTable from '@/components/admin/AdminDataTable.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import PermissionButton from '@/components/admin/PermissionButton.vue'
import type { AdminUserDetail, AdminUserItem } from '@/types/admin/accounts'
import { formatDateTime } from '@/utils/format'

const ROLE_OPTIONS = [
  { value: 'customer', label: '会员' },
  { value: 'operator', label: '运营' },
  { value: 'support', label: '客服' },
  { value: 'admin', label: '管理员' },
]

function roleLabel(value: string): string {
  return ROLE_OPTIONS.find((item) => item.value === value)?.label ?? value
}

const users = ref<AdminUserItem[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')
const actingId = ref('')

const detail = ref<AdminUserDetail | null>(null)
const detailLoading = ref(false)
const drawerVisible = ref(false)

const roleVisible = ref(false)
const roleTarget = ref<AdminUserItem | null>(null)
const roleSelection = ref<string[]>([])
const savingRoles = ref(false)

const filters = reactive({
  search: '',
  status: '' as '' | 'active' | 'inactive',
  role: '',
  page: 1,
  pageSize: 10,
})

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAdminUsers({
      search: filters.search.trim() || undefined,
      status: filters.status || undefined,
      role: filters.role || undefined,
      page: filters.page,
      page_size: filters.pageSize,
    })
    users.value = data.results
    total.value = data.count
  } catch {
    error.value = '用户加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

function applyFilters(): void {
  filters.page = 1
  void load()
}

function changePage(page: number): void {
  filters.page = page
  void load()
}

async function openDetail(row: AdminUserItem): Promise<void> {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await fetchAdminUser(row.public_id)
  } catch {
    drawerVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

async function toggleStatus(row: AdminUserItem): Promise<void> {
  const target = !row.is_active
  const actionText = target ? '启用' : '停用'
  try {
    await ElMessageBox.confirm(
      `确认${actionText}用户「${row.nickname || row.username}」？${
        target ? '' : '停用后该账号的登录状态会立即失效。'
      }`,
      `${actionText}用户`,
      { confirmButtonText: actionText, cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }
  actingId.value = row.public_id
  try {
    await updateAdminUserStatus(row.public_id, target)
    ElMessage.success(`已${actionText}用户`)
    await load()
  } finally {
    actingId.value = ''
  }
}

async function resetPassword(row: AdminUserItem): Promise<void> {
  try {
    await ElMessageBox.confirm(
      `将向「${row.email}」发送重置密码邮件，链接 30 分钟内有效。`,
      '重置密码',
      { confirmButtonText: '发送邮件', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  actingId.value = row.public_id
  try {
    await resetAdminUserPassword(row.public_id)
    ElMessage.success('重置密码邮件已发送')
  } finally {
    actingId.value = ''
  }
}

function openRoles(row: AdminUserItem): void {
  roleTarget.value = row
  roleSelection.value = [...row.roles]
  roleVisible.value = true
}

async function saveRoles(): Promise<void> {
  const target = roleTarget.value
  if (!target) {
    return
  }
  const before = new Set(target.roles)
  const after = new Set(roleSelection.value)
  const added = [...after].filter((role) => !before.has(role)).map(roleLabel)
  const removed = [...before].filter((role) => !after.has(role)).map(roleLabel)
  if (!added.length && !removed.length) {
    roleVisible.value = false
    return
  }
  const lines = [
    added.length ? `新增：${added.join('、')}` : '',
    removed.length ? `移除：${removed.join('、')}` : '',
  ].filter(Boolean)
  try {
    await ElMessageBox.confirm(lines.join('\n'), `调整「${target.nickname || target.username}」角色`, {
      confirmButtonText: '保存',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  savingRoles.value = true
  try {
    await updateAdminUserRoles(target.public_id, [...after])
    ElMessage.success('角色已更新')
    roleVisible.value = false
    await load()
  } finally {
    savingRoles.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader
      eyebrow="账号与权限"
      title="用户管理"
      description="手机号与邮箱默认脱敏；停用账号会立即失效登录状态，重置密码仅发送邮件不展示临时密码。"
    />

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />

    <div class="admin-page__filters">
      <el-input
        v-model="filters.search"
        placeholder="昵称 / 邮箱 / 用户名"
        clearable
        class="admin-page__search"
        @keyup.enter="applyFilters"
      />
      <el-select v-model="filters.status" placeholder="全部状态" clearable @change="applyFilters">
        <el-option label="启用" value="active" />
        <el-option label="停用" value="inactive" />
      </el-select>
      <el-select v-model="filters.role" placeholder="全部角色" clearable @change="applyFilters">
        <el-option
          v-for="item in ROLE_OPTIONS"
          :key="item.value"
          :label="item.label"
          :value="item.value"
        />
      </el-select>
      <el-button type="primary" @click="applyFilters">查询</el-button>
    </div>

    <AdminDataTable :data="users" :loading="loading">
      <el-table-column label="用户" min-width="180">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <strong>{{ row.nickname || row.username }}</strong>
            <span>{{ row.username }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="联系方式" min-width="200">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <span>{{ row.email }}</span>
            <span>{{ row.phone || '未绑定手机号' }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="角色" min-width="150">
        <template #default="{ row }">
          <el-tag v-for="role in row.roles" :key="role" size="small" class="admin-page__tag">
            {{ roleLabel(role) }}
          </el-tag>
          <span v-if="!row.roles.length">—</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="最近登录" width="170">
        <template #default="{ row }">
          {{ row.last_login_at ? formatDateTime(row.last_login_at) : '—' }}
        </template>
      </el-table-column>
      <el-table-column label="注册时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          <PermissionButton
            perm="accounts.change_user"
            link
            :type="row.is_active ? 'danger' : 'success'"
            :loading="actingId === row.public_id"
            @click="toggleStatus(row)"
          >
            {{ row.is_active ? '停用' : '启用' }}
          </PermissionButton>
          <PermissionButton
            perm="accounts.change_user"
            link
            type="primary"
            :loading="actingId === row.public_id"
            @click="resetPassword(row)"
          >
            重置密码
          </PermissionButton>
          <PermissionButton
            perm="accounts.change_user_role"
            link
            type="primary"
            @click="openRoles(row)"
          >
            角色
          </PermissionButton>
        </template>
      </el-table-column>
    </AdminDataTable>

    <AdminPagination
      :total="total"
      :page="filters.page"
      :page-size="filters.pageSize"
      @update:page="changePage"
    />

    <el-drawer v-model="drawerVisible" title="用户详情" size="480px">
      <el-skeleton v-if="detailLoading" :rows="6" animated />
      <el-descriptions v-else-if="detail" :column="1" border>
        <el-descriptions-item label="用户编号">{{ detail.public_id }}</el-descriptions-item>
        <el-descriptions-item label="昵称">{{ detail.nickname || '—' }}</el-descriptions-item>
        <el-descriptions-item label="用户名">{{ detail.username }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ detail.email }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ detail.phone || '—' }}</el-descriptions-item>
        <el-descriptions-item label="性别">{{ detail.gender_label }}</el-descriptions-item>
        <el-descriptions-item label="角色">
          {{ detail.roles.map(roleLabel).join(' / ') || '—' }}
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          {{ detail.is_active ? '启用' : '停用' }}
          <el-tag v-if="detail.is_superuser" size="small" type="warning">超级管理员</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="最近登录">
          {{ detail.last_login_at ? formatDateTime(detail.last_login_at) : '—' }}
        </el-descriptions-item>
        <el-descriptions-item label="注册时间">
          {{ formatDateTime(detail.created_at) }}
        </el-descriptions-item>
      </el-descriptions>
    </el-drawer>

    <el-dialog v-model="roleVisible" title="调整用户角色" width="420px">
      <p v-if="roleTarget" class="admin-page__hint">
        {{ roleTarget.nickname || roleTarget.username }}（{{ roleTarget.email }}）
      </p>
      <el-checkbox-group v-model="roleSelection" class="admin-page__roles">
        <el-checkbox v-for="item in ROLE_OPTIONS" :key="item.value" :value="item.value">
          {{ item.label }}
        </el-checkbox>
      </el-checkbox-group>
      <template #footer>
        <el-button @click="roleVisible = false">取消</el-button>
        <el-button type="primary" :loading="savingRoles" @click="saveRoles">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped lang="scss">
.admin-page {
  &__filters {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;

    :deep(.el-select) {
      width: 150px;
    }
  }

  &__search {
    width: 240px;
  }

  &__cell {
    display: flex;
    flex-direction: column;
    gap: 4px;

    strong {
      color: var(--guda-primary);
    }

    span {
      color: var(--admin-text-muted);
      font-size: 12px;
    }
  }

  &__tag {
    margin-right: 6px;
  }

  &__hint {
    margin: 0 0 12px;
    color: var(--admin-text-muted);
  }

  &__roles {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
}
</style>
