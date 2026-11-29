<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  batchShipAdminOrders,
  fetchAdminOrders,
  refundAdminOrder,
  shipAdminOrder,
} from '@/api/admin/orders'
import AdminDataTable from '@/components/admin/AdminDataTable.vue'
import AdminExportPanel from '@/components/admin/AdminExportPanel.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import PermissionButton from '@/components/admin/PermissionButton.vue'
import type { AdminOrderBrief, OrderStatus } from '@/types/order'
import { formatCurrency, formatDateTime } from '@/utils/format'
import { orderStatusLabel, orderStatusTone } from '@/utils/order'

const TRACKING_PATTERN = /^[A-Za-z0-9-]{5,40}$/
const REFUNDABLE_STATUSES: OrderStatus[] = ['PAID', 'SHIPPED', 'COMPLETED']

const route = useRoute()
const router = useRouter()
const queryStatus = String(route.query.status ?? '').toUpperCase()
const initialStatus: OrderStatus | '' = [
  'PENDING_PAYMENT',
  'PAID',
  'SHIPPED',
  'COMPLETED',
  'CANCELLED',
  'REFUNDING',
  'REFUNDED',
].includes(queryStatus)
  ? (queryStatus as OrderStatus)
  : ''

const orders = ref<AdminOrderBrief[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')
const actingNo = ref('')
const selected = ref<AdminOrderBrief[]>([])
const batching = ref(false)

const filters = reactive({
  status: initialStatus,
  orderNo: '',
  email: '',
  range: [] as string[],
  page: 1,
  pageSize: 10,
})

const exportFilters = computed<Record<string, string | undefined>>(() => ({
  status: filters.status || undefined,
  order_no: filters.orderNo.trim() || undefined,
  email: filters.email.trim() || undefined,
  created_from: filters.range?.[0] || undefined,
  created_to: filters.range?.[1] || undefined,
}))

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const [createdFrom, createdTo] = filters.range ?? []
    const data = await fetchAdminOrders({
      status: filters.status,
      order_no: filters.orderNo.trim() || undefined,
      email: filters.email.trim() || undefined,
      created_from: createdFrom || undefined,
      created_to: createdTo || undefined,
      page: filters.page,
      page_size: filters.pageSize,
    })
    orders.value = data.results
    total.value = data.count
    selected.value = []
  } catch {
    error.value = '订单加载失败，请稍后重试'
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

function openDetail(order: AdminOrderBrief): void {
  void router.push({ name: 'admin-order-detail', params: { orderNo: order.order_no } })
}

function canRefund(order: AdminOrderBrief): boolean {
  return REFUNDABLE_STATUSES.includes(order.status)
}

async function ship(order: AdminOrderBrief): Promise<void> {
  let trackingNo = ''
  try {
    const result = await ElMessageBox.prompt(
      '请输入运单号（5–40 位字母、数字或短横线）。',
      '订单发货',
      {
        confirmButtonText: '发货',
        cancelButtonText: '取消',
        inputPlaceholder: '例如 SF1234567890',
        inputValidator: (value: string) =>
          TRACKING_PATTERN.test((value || '').trim()) || '运单号格式不正确',
      },
    )
    trackingNo = String(result.value || '').trim()
  } catch {
    return
  }
  actingNo.value = order.order_no
  try {
    await shipAdminOrder(order.order_no, trackingNo)
    ElMessage.success('订单已发货')
    await load()
  } catch {
    ElMessage.error('发货失败，请刷新后重试')
  } finally {
    actingNo.value = ''
  }
}

async function refund(order: AdminOrderBrief): Promise<void> {
  let reason = ''
  try {
    const result = await ElMessageBox.prompt(
      '请输入退款原因（1–100 字），将写入审计与状态流水。',
      '订单退款',
      {
        confirmButtonText: '确认退款',
        cancelButtonText: '取消',
        inputType: 'textarea',
        inputValidator: (value: string) => {
          const text = (value || '').trim()
          if (!text) {
            return '退款原因必填'
          }
          return text.length <= 100 || '退款原因不能超过 100 字'
        },
      },
    )
    reason = String(result.value || '').trim()
  } catch {
    return
  }
  actingNo.value = order.order_no
  try {
    await refundAdminOrder(order.order_no, reason)
    ElMessage.success('退款已完成')
    await load()
  } catch {
    ElMessage.error('退款失败，请刷新后重试')
  } finally {
    actingNo.value = ''
  }
}

function isPaidRow(row: AdminOrderBrief): boolean {
  return row.status === 'PAID'
}

function onSelectionChange(rows: AdminOrderBrief[]): void {
  selected.value = rows
}

async function batchShip(): Promise<void> {
  if (!selected.value.length) {
    ElMessage.warning('请先勾选待发货订单')
    return
  }
  let trackingNo = ''
  try {
    const result = await ElMessageBox.prompt(
      `将为 ${selected.value.length} 笔已支付订单发货，请输入运单号。`,
      '批量发货',
      {
        confirmButtonText: '批量发货',
        cancelButtonText: '取消',
        inputPlaceholder: '例如 SF1234567890',
        inputValidator: (value: string) =>
          TRACKING_PATTERN.test((value || '').trim()) || '运单号格式不正确',
      },
    )
    trackingNo = String(result.value || '').trim()
  } catch {
    return
  }
  batching.value = true
  try {
    const result = await batchShipAdminOrders(
      selected.value.map((order) => order.order_no),
      trackingNo,
    )
    const failedLines = result.failed.map((item) => `${item.id}：${item.message}`)
    ElMessage.success(`成功 ${result.succeeded.length} 单，失败 ${result.failed.length} 单`)
    if (failedLines.length) {
      await ElMessageBox.alert(failedLines.join('\n'), '部分订单发货失败', {
        confirmButtonText: '知道了',
      })
    }
    await load()
  } finally {
    batching.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader eyebrow="交易后台" title="订单管理">
      <template #actions>
        <AdminExportPanel resource="orders" :filters="exportFilters" />
        <PermissionButton
          perm="orders.ship_order"
          type="primary"
          :loading="batching"
          @click="batchShip"
        >
          批量发货（{{ selected.length }}）
        </PermissionButton>
      </template>
    </AdminPageHeader>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />

    <div class="admin-page__filters">
      <el-select v-model="filters.status" placeholder="全部状态" clearable @change="applyFilters">
        <el-option label="待支付" value="PENDING_PAYMENT" />
        <el-option label="已支付" value="PAID" />
        <el-option label="已发货" value="SHIPPED" />
        <el-option label="已完成" value="COMPLETED" />
        <el-option label="已取消" value="CANCELLED" />
        <el-option label="已退款" value="REFUNDED" />
      </el-select>
      <el-date-picker
        v-model="filters.range"
        type="daterange"
        value-format="YYYY-MM-DD"
        range-separator="至"
        start-placeholder="创建开始"
        end-placeholder="创建结束"
        @change="applyFilters"
      />
      <el-input
        v-model="filters.orderNo"
        placeholder="订单号"
        clearable
        class="admin-page__search"
        @keyup.enter="applyFilters"
      />
      <el-input
        v-model="filters.email"
        placeholder="用户邮箱"
        clearable
        class="admin-page__search"
        @keyup.enter="applyFilters"
      />
      <el-button type="primary" @click="applyFilters">查询</el-button>
    </div>

    <AdminDataTable :data="orders" :loading="loading" @selection-change="onSelectionChange">
      <el-table-column type="selection" width="46" :selectable="isPaidRow" />
      <el-table-column label="订单号 / 状态" min-width="200">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <strong>{{ row.order_no }}</strong>
            <el-tag :type="orderStatusTone(row.status)" size="small">
              {{ orderStatusLabel(row.status, row.status_text) }}
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="用户" min-width="180">
        <template #default="{ row }">
          <div class="admin-page__cell">
            <strong>{{ row.user.nickname || row.user.username }}</strong>
            <span>{{ row.user.email }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="应付金额" width="130" align="right">
        <template #default="{ row }">{{ formatCurrency(row.payable_amount) }}</template>
      </el-table-column>
      <el-table-column prop="total_quantity" label="件数" width="80" align="center" />
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          <PermissionButton
            v-if="row.status === 'PAID'"
            perm="orders.ship_order"
            link
            type="primary"
            :loading="actingNo === row.order_no"
            @click="ship(row)"
          >
            发货
          </PermissionButton>
          <PermissionButton
            v-if="canRefund(row)"
            perm="orders.refund_order"
            link
            type="danger"
            :loading="actingNo === row.order_no"
            @click="refund(row)"
          >
            退款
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
}
</style>
