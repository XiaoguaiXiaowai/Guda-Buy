<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { fetchAuditLog, fetchAuditLogs } from '@/api/admin/console'
import AdminDataTable from '@/components/admin/AdminDataTable.vue'
import AdminEmptyState from '@/components/admin/AdminEmptyState.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import type { AuditLogDetail, AuditLogItem } from '@/types/admin/console'
import { formatDateTime } from '@/utils/format'

const DEFAULT_RANGE_DAYS = 7

function toDateString(date: Date): string {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function defaultRange(): [string, string] {
  const end = new Date()
  const start = new Date()
  start.setDate(end.getDate() - (DEFAULT_RANGE_DAYS - 1))
  return [toDateString(start), toDateString(end)]
}

const logs = ref<AuditLogItem[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')
const detail = ref<AuditLogDetail | null>(null)
const detailLoading = ref(false)
const drawerVisible = ref(false)

const filters = reactive({
  range: defaultRange() as [string, string] | [],
  operator: '',
  action: '',
  targetType: '',
  page: 1,
  pageSize: 20,
})

function rangeParams(): { start?: string; end?: string } {
  const [start, end] = filters.range ?? []
  return start && end ? { start, end } : {}
}

async function load(): Promise<void> {
  const range = rangeParams()
  if (!range.start || !range.end) {
    error.value = '请选择查询时间范围'
    return
  }
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAuditLogs({
      ...range,
      operator: filters.operator.trim() || undefined,
      action: filters.action.trim() || undefined,
      target_type: filters.targetType.trim() || undefined,
      page: filters.page,
      page_size: filters.pageSize,
    })
    logs.value = data.results
    total.value = data.count
  } catch {
    error.value = '审计日志加载失败，请稍后重试'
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

async function openDetail(row: AuditLogItem): Promise<void> {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await fetchAuditLog(row.public_id)
  } catch {
    error.value = '审计详情加载失败，请稍后重试'
    drawerVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return '—'
  }
  if (typeof value === 'object') {
    return JSON.stringify(value)
  }
  return String(value)
}

const changeRows = computed(() => {
  const before = detail.value?.changes.before ?? {}
  const after = detail.value?.changes.after ?? {}
  const fields = Array.from(new Set([...Object.keys(before), ...Object.keys(after)]))
  return fields.map((field) => ({
    field,
    before: formatValue(before[field]),
    after: formatValue(after[field]),
  }))
})

function resultTone(result: string): 'success' | 'danger' {
  return result === 'SUCCESS' ? 'success' : 'danger'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader
      eyebrow="控制台"
      title="审计日志"
      description="管理端写操作只增不改，默认展示近 7 天记录，可按操作者、动作与对象追溯。"
    />

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />

    <div class="admin-page__filters">
      <el-date-picker
        v-model="filters.range"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        :clearable="false"
        @change="applyFilters"
      />
      <el-input v-model="filters.operator" placeholder="操作者 public_id" clearable />
      <el-input v-model="filters.action" placeholder="动作，如 catalog.product.publish" clearable />
      <el-input v-model="filters.targetType" placeholder="对象类型，如 product" clearable />
      <el-button type="primary" @click="applyFilters">查询</el-button>
    </div>

    <AdminDataTable :data="logs" :loading="loading">
      <el-table-column label="时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作者" min-width="140">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <strong>{{ row.operator_name || 'system' }}</strong>
            <span>{{ row.roles.length ? row.roles.join(' / ') : '无角色' }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="action" label="动作" min-width="200" />
      <el-table-column label="对象" min-width="180">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <strong>{{ row.target_type || '—' }}</strong>
            <span>{{ row.target_public_id || '—' }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="summary" label="摘要" min-width="200" show-overflow-tooltip />
      <el-table-column prop="ip" label="来源 IP" width="140">
        <template #default="{ row }">{{ row.ip || '—' }}</template>
      </el-table-column>
      <el-table-column label="结果" width="100">
        <template #default="{ row }">
          <el-tag :type="resultTone(row.result)" size="small">
            {{ row.result === 'SUCCESS' ? '成功' : '失败' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
        </template>
      </el-table-column>
    </AdminDataTable>

    <AdminPagination
      :total="total"
      :page="filters.page"
      :page-size="filters.pageSize"
      @update:page="changePage"
    />

    <el-drawer v-model="drawerVisible" title="审计详情" size="560px">
      <el-skeleton v-if="detailLoading" :rows="6" animated />
      <template v-else-if="detail">
        <el-descriptions :column="1" border>
          <el-descriptions-item label="审计编号">{{ detail.public_id }}</el-descriptions-item>
          <el-descriptions-item label="动作">{{ detail.action }}</el-descriptions-item>
          <el-descriptions-item label="操作者">
            {{ detail.operator_name || 'system' }}
            <span v-if="detail.roles.length">（{{ detail.roles.join(' / ') }}）</span>
          </el-descriptions-item>
          <el-descriptions-item label="对象">
            {{ detail.target_type || '—' }} · {{ detail.target_public_id || '—' }}
          </el-descriptions-item>
          <el-descriptions-item label="摘要">{{ detail.summary || '—' }}</el-descriptions-item>
          <el-descriptions-item label="时间">
            {{ formatDateTime(detail.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="来源 IP">{{ detail.ip || '—' }}</el-descriptions-item>
          <el-descriptions-item label="请求标识">{{ detail.request_id || '—' }}</el-descriptions-item>
          <el-descriptions-item label="User-Agent">
            {{ detail.user_agent || '—' }}
          </el-descriptions-item>
        </el-descriptions>

        <h3 class="audit-detail__title">变更前后</h3>
        <AdminEmptyState v-if="!changeRows.length" description="本次操作未记录字段变更" />
        <el-table v-else :data="changeRows" border stripe size="small">
          <el-table-column prop="field" label="字段" width="150" />
          <el-table-column prop="before" label="变更前" min-width="160" />
          <el-table-column prop="after" label="变更后" min-width="160" />
        </el-table>
      </template>
    </el-drawer>
  </section>
</template>

<style scoped lang="scss">
.admin-page {
  &__filters {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 16px;

    :deep(.el-input) {
      width: 220px;
    }
  }

  &__cell {
    display: flex;
    flex-direction: column;
    gap: 2px;

    strong {
      color: var(--guda-primary);
    }

    span {
      color: var(--guda-text-muted);
      font-size: 12px;
    }
  }
}

.audit-detail__title {
  margin: 20px 0 12px;
  font-size: 15px;
}
</style>
