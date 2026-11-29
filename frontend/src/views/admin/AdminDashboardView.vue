<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { fetchDashboardSummary } from '@/api/admin/console'
import AdminEmptyState from '@/components/admin/AdminEmptyState.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import { useAdminStore } from '@/stores/admin'
import type { DashboardSummary } from '@/types/admin/console'
import { formatCurrency, formatDateTime } from '@/utils/format'

const REFRESH_INTERVAL_MS = 60 * 1000

type DashboardCache = { owner: string; fetchedAt: number; data: DashboardSummary }
let cache: DashboardCache | null = null

const router = useRouter()
const admin = useAdminStore()
const summary = ref<DashboardSummary | null>(null)
const loading = ref(true)
const error = ref('')

const cards = computed(() => {
  const metrics = summary.value?.metrics
  if (!metrics) {
    return []
  }
  return [
    {
      key: 'today_orders',
      label: '今日订单',
      value: metrics.today_orders,
      suffix: '单',
      hint: '今日创建的全部订单',
    },
    {
      key: 'today_gmv',
      label: '今日 GMV',
      value: formatCurrency(metrics.today_gmv),
      suffix: '',
      hint: '今日支付成功订单金额',
    },
    {
      key: 'pending_shipment',
      label: '待发货',
      value: metrics.pending_shipment,
      suffix: '单',
      hint: '已支付待发货订单',
    },
    {
      key: 'pending_reviews',
      label: '待审核评价',
      value: metrics.pending_reviews,
      suffix: '条',
      hint: '等待审核的商品评价',
    },
    {
      key: 'open_conversations',
      label: '未处理会话',
      value: metrics.open_conversations,
      suffix: '个',
      hint: '待接入与进行中会话',
    },
    {
      key: 'low_stock',
      label: '低库存 SKU',
      value: metrics.low_stock,
      suffix: '个',
      hint: '在售且库存偏低',
    },
    {
      key: 'new_users',
      label: '新增用户',
      value: metrics.new_users,
      suffix: '人',
      hint: '今日注册会员',
    },
  ]
})

const todos = computed(() => summary.value?.todos ?? [])
const owner = computed(() => admin.profile?.public_id ?? '')

async function load(): Promise<void> {
  if (cache && cache.owner === owner.value && Date.now() - cache.fetchedAt < REFRESH_INTERVAL_MS) {
    summary.value = cache.data
    loading.value = false
    return
  }

  loading.value = true
  error.value = ''
  try {
    const data = await fetchDashboardSummary()
    summary.value = data
    cache = { owner: owner.value, fetchedAt: Date.now(), data }
  } catch {
    error.value = '仪表盘数据加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

function openTodo(path: string): void {
  void router.push(path)
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader
      eyebrow="控制台"
      title="仪表盘"
      description="今日经营指标与待处理事项，数据每 60 秒更新一次。"
    />

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />

    <el-skeleton v-if="loading && !summary" :rows="4" animated />

    <template v-else-if="summary">
      <div class="dashboard-grid">
        <article v-for="card in cards" :key="card.key" class="dashboard-card">
          <p class="dashboard-card__label">{{ card.label }}</p>
          <p class="dashboard-card__value">
            {{ card.value }}
            <span v-if="card.suffix" class="dashboard-card__suffix">{{ card.suffix }}</span>
          </p>
          <p class="dashboard-card__hint">{{ card.hint }}</p>
        </article>
      </div>

      <section class="dashboard-panel">
        <header class="dashboard-panel__header">
          <div>
            <h2>待处理事项</h2>
            <p class="dashboard-panel__desc">点击查看会跳转到对应列表并带上筛选条件。</p>
          </div>
          <span class="dashboard-panel__meta">数据生成于 {{ formatDateTime(summary.generated_at) }}</span>
        </header>

        <AdminEmptyState v-if="!todos.length" description="暂无待处理事项" />
        <el-table v-else :data="todos" border stripe>
          <el-table-column prop="title" label="事项" min-width="180" />
          <el-table-column prop="count" label="数量" width="120" />
          <el-table-column label="操作" width="120" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openTodo(row.path)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </template>
  </section>
</template>

<style scoped lang="scss">
.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}

.dashboard-card {
  background: var(--admin-surface);
  border: 1px solid var(--admin-border);
  border-radius: var(--guda-radius, 12px);
  padding: 18px 20px;

  &__label {
    color: var(--admin-text-muted);
    font-size: 13px;
  }

  &__value {
    margin-top: 10px;
    font-size: 28px;
    font-weight: 700;
    color: var(--guda-text);
    line-height: 1.2;
  }

  &__suffix {
    margin-left: 4px;
    font-size: 13px;
    font-weight: 400;
    color: var(--admin-text-muted);
  }

  &__hint {
    margin-top: 8px;
    font-size: 12px;
    color: var(--admin-text-muted);
  }
}

.dashboard-panel {
  background: var(--admin-surface);
  border: 1px solid var(--admin-border);
  border-radius: var(--guda-radius, 12px);
  padding: 18px 20px;

  &__header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 14px;

    h2 {
      font-size: 18px;
    }
  }

  &__desc {
    margin-top: 4px;
    font-size: 12px;
    color: var(--admin-text-muted);
  }

  &__meta {
    font-size: 12px;
    color: var(--admin-text-muted);
    white-space: nowrap;
  }
}

@media (max-width: 767px) {
  .dashboard-panel__header {
    flex-direction: column;
  }

  .dashboard-panel__meta {
    white-space: normal;
  }
}
</style>
