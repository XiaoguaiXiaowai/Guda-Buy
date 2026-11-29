<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import { fetchAdminPayment, fetchAdminPayments } from '@/api/admin/payments'
import AdminDataTable from '@/components/admin/AdminDataTable.vue'
import AdminExportPanel from '@/components/admin/AdminExportPanel.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import type { AdminPayment, PaymentChannel, PaymentStatus } from '@/types/payment'
import { formatCurrency, formatDateTime } from '@/utils/format'

const payments = ref<AdminPayment[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref('')
const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<AdminPayment | null>(null)

const filters = reactive({
  orderNo: '',
  paymentNo: '',
  status: '' as PaymentStatus | '',
  channel: '' as PaymentChannel | '',
  page: 1,
  pageSize: 20,
})

const exportFilters = computed<Record<string, string | undefined>>(() => ({
  order_no: filters.orderNo.trim() || undefined,
  payment_no: filters.paymentNo.trim() || undefined,
  status: filters.status || undefined,
  channel: filters.channel || undefined,
}))

const STATUS_LABEL: Record<string, string> = {
  PENDING: '待支付',
  SUCCESS: '支付成功',
  FAILED: '支付失败',
  CLOSED: '已关闭',
}

const CHANNEL_LABEL: Record<string, string> = {
  ALIPAY_MOCK: '支付宝（模拟）',
  WECHAT_MOCK: '微信（模拟）',
  BALANCE_MOCK: '余额（模拟）',
}

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const data = await fetchAdminPayments({
      order_no: filters.orderNo.trim() || undefined,
      payment_no: filters.paymentNo.trim() || undefined,
      status: filters.status,
      channel: filters.channel,
      page: filters.page,
      page_size: filters.pageSize,
    })
    payments.value = data.results
    total.value = data.count
  } catch {
    error.value = '支付流水加载失败，请稍后重试'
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

async function openDetail(row: AdminPayment): Promise<void> {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await fetchAdminPayment(row.payment_no)
  } catch {
    error.value = '支付详情加载失败，请稍后重试'
    drawerVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

function statusTone(status: string): 'success' | 'warning' | 'danger' | 'info' {
  if (status === 'SUCCESS') {
    return 'success'
  }
  if (status === 'PENDING') {
    return 'warning'
  }
  if (status === 'FAILED') {
    return 'danger'
  }
  return 'info'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader eyebrow="交易后台" title="支付流水">
      <template #actions>
        <AdminExportPanel resource="payments" :filters="exportFilters" />
      </template>
    </AdminPageHeader>

    <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />

    <div class="admin-page__filters">
      <el-input
        v-model="filters.orderNo"
        placeholder="订单号"
        clearable
        class="admin-page__search"
        @keyup.enter="applyFilters"
      />
      <el-input
        v-model="filters.paymentNo"
        placeholder="支付单号"
        clearable
        class="admin-page__search"
        @keyup.enter="applyFilters"
      />
      <el-select v-model="filters.status" placeholder="全部状态" clearable @change="applyFilters">
        <el-option
          v-for="(label, value) in STATUS_LABEL"
          :key="value"
          :label="label"
          :value="value"
        />
      </el-select>
      <el-select v-model="filters.channel" placeholder="全部渠道" clearable @change="applyFilters">
        <el-option
          v-for="(label, value) in CHANNEL_LABEL"
          :key="value"
          :label="label"
          :value="value"
        />
      </el-select>
      <el-button type="primary" @click="applyFilters">查询</el-button>
    </div>

    <AdminDataTable :data="payments" :loading="loading">
      <el-table-column prop="payment_no" label="支付单号" min-width="210" />
      <el-table-column prop="order_no" label="订单号" min-width="190" />
      <el-table-column prop="username" label="用户" min-width="120" />
      <el-table-column prop="channel_text" label="渠道" width="130" />
      <el-table-column label="金额" width="130" align="right">
        <template #default="{ row }">{{ formatCurrency(row.amount) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="statusTone(row.status)" size="small">
            {{ row.status_text || STATUS_LABEL[row.status] || row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="支付时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.paid_at) }}</template>
      </el-table-column>
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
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

    <el-drawer v-model="drawerVisible" title="支付详情" size="480px">
      <el-skeleton v-if="detailLoading" :rows="6" animated />
      <el-descriptions v-else-if="detail" :column="1" border>
        <el-descriptions-item label="支付单号">{{ detail.payment_no }}</el-descriptions-item>
        <el-descriptions-item label="订单号">{{ detail.order_no }}</el-descriptions-item>
        <el-descriptions-item label="用户">{{ detail.username }}</el-descriptions-item>
        <el-descriptions-item label="渠道">{{ detail.channel_text }}</el-descriptions-item>
        <el-descriptions-item label="金额">
          {{ formatCurrency(detail.amount) }}
        </el-descriptions-item>
        <el-descriptions-item label="状态">{{ detail.status_text }}</el-descriptions-item>
        <el-descriptions-item label="订单状态">{{ detail.order_status_text }}</el-descriptions-item>
        <el-descriptions-item label="第三方流水号">
          {{ detail.transaction_ref || '—' }}
        </el-descriptions-item>
        <el-descriptions-item label="支付时间">
          {{ formatDateTime(detail.paid_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="创建时间">
          {{ formatDateTime(detail.created_at) }}
        </el-descriptions-item>
      </el-descriptions>
    </el-drawer>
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
}
</style>
