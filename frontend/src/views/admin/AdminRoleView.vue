<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, ref } from 'vue'

import { fetchAdminRoleCatalog, updateAdminRolePermissions } from '@/api/admin/accounts'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import { useAdminStore } from '@/stores/admin'
import type { AdminRoleCatalog } from '@/types/admin/accounts'

const admin = useAdminStore()

const catalog = ref<AdminRoleCatalog | null>(null)
const selectedRole = ref('')
const selectedCodes = ref<string[]>([])
const loading = ref(false)
const saving = ref(false)
const error = ref('')

const currentRole = computed(
  () => catalog.value?.roles.find((role) => role.name === selectedRole.value) ?? null,
)
const originalCodes = computed(() => new Set(currentRole.value?.permissions ?? []))
const dirty = computed(() => {
  const current = new Set(selectedCodes.value)
  if (current.size !== originalCodes.value.size) {
    return true
  }
  return [...current].some((code) => !originalCodes.value.has(code))
})
const canSave = computed(() => Boolean(currentRole.value?.editable) && dirty.value && !saving.value)

const permissionNames = computed(() => {
  const names = new Map<string, string>()
  catalog.value?.permission_groups.forEach((group) => {
    group.permissions.forEach((item) => names.set(item.code, item.name))
  })
  return names
})

function syncSelection(name?: string): void {
  if (!catalog.value) {
    return
  }
  const target =
    catalog.value.roles.find((role) => role.name === (name ?? selectedRole.value)) ??
    catalog.value.roles[0]
  selectedRole.value = target?.name ?? ''
  selectedCodes.value = [...(target?.permissions ?? [])]
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    catalog.value = await fetchAdminRoleCatalog()
    syncSelection()
  } catch {
    error.value = '角色权限加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

function selectRole(name: string): void {
  if (name === selectedRole.value) {
    return
  }
  syncSelection(name)
}

async function save(): Promise<void> {
  const role = currentRole.value
  if (!role || !canSave.value) {
    return
  }
  const before = originalCodes.value
  const after = new Set(selectedCodes.value)
  const added = [...after].filter((code) => !before.has(code))
  const removed = [...before].filter((code) => !after.has(code))
  const label = (code: string) => permissionNames.value.get(code) ?? code
  const lines = [
    added.length ? `新增（${added.length}）：${added.map(label).join('、')}` : '',
    removed.length ? `移除（${removed.length}）：${removed.map(label).join('、')}` : '',
  ].filter(Boolean)

  try {
    await ElMessageBox.confirm(lines.join('\n'), `调整「${role.label}」权限`, {
      confirmButtonText: '确认保存',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }

  saving.value = true
  try {
    catalog.value = await updateAdminRolePermissions(role.name, [...after])
    syncSelection(role.name)
    // 角色权限变化后重新拉取快照，保证菜单与按钮即时生效
    await admin.ensureSnapshot(true)
    ElMessage.success('角色权限已更新')
  } finally {
    saving.value = false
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
      title="角色权限"
      description="角色即权限集合；保存前展示新增与移除的权限点，管理员角色仅超级管理员可调整。"
    >
      <template #actions>
        <el-button type="primary" :disabled="!canSave" :loading="saving" @click="save">
          保存权限
        </el-button>
      </template>
    </AdminPageHeader>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
    <el-skeleton v-if="loading" :rows="8" animated />

    <div v-else-if="catalog" class="role-layout">
      <aside class="role-list">
        <button
          v-for="role in catalog.roles"
          :key="role.name"
          type="button"
          class="role-list__item"
          :class="{ 'role-list__item--active': role.name === selectedRole }"
          @click="selectRole(role.name)"
        >
          <strong>{{ role.label }}</strong>
          <span>{{ role.member_count }} 位成员 · {{ role.permissions.length }} 项权限</span>
        </button>
      </aside>

      <div class="role-detail">
        <el-alert
          v-if="currentRole && !currentRole.editable"
          title="管理员角色仅超级管理员可调整，当前账号仅可查看。"
          type="warning"
          show-icon
          :closable="false"
        />

        <div
          v-for="group in catalog.permission_groups"
          :key="group.app_label"
          class="permission-group"
        >
          <h3 class="permission-group__title">{{ group.label }}</h3>
          <el-checkbox-group
            v-model="selectedCodes"
            class="permission-group__items"
            :disabled="!currentRole?.editable"
          >
            <el-checkbox
              v-for="item in group.permissions"
              :key="item.code"
              :value="item.code"
              class="permission-group__item"
            >
              <span>{{ item.name }}</span>
              <code>{{ item.code }}</code>
            </el-checkbox>
          </el-checkbox-group>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped lang="scss">
.role-layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 16px;
  align-items: start;

  @media (max-width: 991px) {
    grid-template-columns: minmax(0, 1fr);
  }
}

.role-list {
  display: flex;
  flex-direction: column;
  gap: 8px;

  &__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 12px 14px;
    border: 1px solid var(--admin-border);
    border-radius: 10px;
    background: #fff;
    text-align: left;
    cursor: pointer;

    strong {
      color: #1f2937;
    }

    span {
      color: var(--admin-text-muted);
      font-size: 12px;
    }

    &--active {
      border-color: var(--guda-primary);
      box-shadow: 0 0 0 1px var(--guda-primary) inset;

      strong {
        color: var(--guda-primary);
      }
    }
  }
}

.role-detail {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 18px;
  border: 1px solid var(--admin-border);
  border-radius: 12px;
  background: #fff;
}

.permission-group {
  &__title {
    margin: 0 0 10px;
    font-size: 15px;
    color: #1f2937;
  }

  &__items {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
    gap: 8px;
    width: 100%;
  }

  &__item {
    margin-right: 0;

    code {
      margin-left: 6px;
      color: var(--admin-text-muted);
      font-size: 12px;
    }
  }
}
</style>
