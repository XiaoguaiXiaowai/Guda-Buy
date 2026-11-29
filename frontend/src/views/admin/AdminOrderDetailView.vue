<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { fetchAdminOrder, refundAdminOrder, shipAdminOrder } from '@/api/admin/orders'
import AdminEmptyState from '@/components/admin/AdminEmptyState.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
import PermissionButton from '@/components/admin/PermissionButton.vue'
import type { AdminOrderDetail, OrderStatus } from '@/types/order'
import { resolveImageUrl } from '@/utils/catalog'
import { formatCurrency, formatDateTime } from '@/utils/format'
import { orderStatusLabel, orderStatusTone } from '@/utils/order'

const TRACKING_PATTERN = /^[A-Za-z0-9-]{5,40}$/
const REFUNDABLE_STATUSES: OrderStatus[] = ['PAID', 'SHIPPED', 'COMPLETED']

const route = useRoute()
const router = useRouter()
const orderNo = computed(() => String(route.params.orderNo ?? ''))

const order = ref<AdminOrderDetail | null>(null)
const loading = ref(true)
const failed = ref(false)
const acting = ref(false)

const canShip = computed(() => order.value?.status === 'PAID')
const canRefund = computed(
  () => !!order.value && REFUNDABLE_STATUSES.includes(order.value.status),
)

async function load(): Promise<void> {
  loading.value = true
  failed.value = false
  try {
    order.value = await fetchAdminOrder(orderNo.value)
  } catch {
    order.value = null
    failed.value = true
  } finally {
    loading.value = false
  }
}

async function ship(): Promise<void> {
  if (!order.value) {
    return
  }
  let trackingNo = ''
  try {
    const result = await ElMessageBox.prompt('请输入运单号（5–40 位字母、数字或短横线）。', '订单发货', {
      confirmButtonText: '发货',
      cancelButtonText: '取消',
      inputPlaceholder: '例如 SF1234567890',
      inputValidator: (value: string) => TRACKING_PATTERN.test((value || '').trim()) || '运单号格式不正确',
    })
    trackingNo = String(result.value || '').trim()
  } catch {
    return
  }
  acting.value = true
  try {
    order.value = await shipAdminOrder(order.value.order_no, trackingNo)
    ElMessage.success('订单已发货')
  } catch {
    ElMessage.error('发货失败，请刷新后重试')
  } finally {
    acting.value = false
  }
}

async function refund(): Promise<void> {
  if (!order.value) {
    return
  }
  let reason = ''
  try {
    const result = await ElMessageBox.prompt('请输入退款原因（1–100 字），将写入审计与状态流水。', '订单退款', {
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
    })
    reason = String(result.value || '').trim()
  } catch {
    return
  }
  acting.value = true
  try {
    order.value = await refundAdminOrder(order.value.order_no, reason)
    ElMessage.success('退款已完成')
  } catch {
    ElMessage.error('退款失败，请刷新后重试')
  } finally {
    acting.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader eyebrow="交易后台" title="订单详情">
      <template #actions>
        <el-button @click="router.push({ name: 'admin-orders' })">返回列表</el-button>
        <PermissionButton
          v-if="canShip"
          perm="orders.ship_order"
          type="primary"
          :loading="acting"
          @click="ship"
        >
          发货
        </PermissionButton>
        <PermissionButton
          v-if="canRefund"
          perm="orders.refund_order"
          type="danger"
          :loading="acting"
          @click="refund"
        >
          退款
        </PermissionButton>
      </template>
    </AdminPageHeader>

    <el-skeleton v-if="loading" :rows="8" animated />
    <AdminEmptyState v-else-if="failed || !order" description="订单不存在或加载失败" />

    <template v-else>
      <el-descriptions title="订单摘要" :column="3" border>
        <el-descriptions-item label="订单号">{{ order.order_no }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="orderStatusTone(order.status)" size="small">
            {{ orderStatusLabel(order.status, order.status_text) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="下单用户">
          {{ order.user.nickname || order.user.username }}（{{ order.user.email }}）
        </el-descriptions-item>
        <el-descriptions-item label="商品小计">
          {{ formatCurrency(order.items_amount) }}
        </el-descriptions-item>
        <el-descriptions-item label="优惠金额">
          {{ formatCurrency(order.discount_amount) }}
        </el-descriptions-item>
        <el-descriptions-item label="运费">
          {{ formatCurrency(order.shipping_amount) }}
        </el-descriptions-item>
        <el-descriptions-item label="应付金额">
          <strong>{{ formatCurrency(order.payable_amount) }}</strong>
        </el-descriptions-item>
        <el-descriptions-item label="运单号">{{ order.tracking_no || '—' }}</el-descriptions-item>
        <el-descriptions-item label="用户备注">{{ order.remark || '—' }}</el-descriptions-item>
        <el-descriptions-item label="创建时间">
          {{ formatDateTime(order.created_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="支付截止">
          {{ formatDateTime(order.pay_expires_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="支付时间">
          {{ formatDateTime(order.paid_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="发货时间">
          {{ formatDateTime(order.shipped_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="完成时间">
          {{ formatDateTime(order.completed_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="取消时间">
          {{ formatDateTime(order.cancelled_at) }}
        </el-descriptions-item>
      </el-descriptions>

      <section class="order-block">
        <h3>商品明细</h3>
        <el-table :data="order.items" border stripe size="small">
          <el-table-column label="商品" min-width="240">
            <template #default="{ row }">
              <div class="order-item">
                <img v-if="row.main_image" :src="resolveImageUrl(row.main_image)" :alt="row.product_name" />
                <div>
                  <strong>{{ row.product_name }}</strong>
                  <p>{{ row.sku_spec }}</p>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="单价" width="120" align="right">
            <template #default="{ row }">{{ formatCurrency(row.unit_price) }}</template>
          </el-table-column>
          <el-table-column prop="quantity" label="数量" width="80" align="center" />
          <el-table-column label="小计" width="130" align="right">
            <template #default="{ row }">{{ formatCurrency(row.item_amount) }}</template>
          </el-table-column>
        </el-table>
      </section>

      <el-row :gutter="16">
        <el-col :xs="24" :lg="10">
          <section class="order-block">
            <h3>收货信息</h3>
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="收件人">
                {{ order.address.receiver_name }}
              </el-descriptions-item>
              <el-descriptions-item label="手机号">{{ order.address.phone }}</el-descriptions-item>
              <el-descriptions-item label="区域">
                {{ order.address.province }} {{ order.address.city }} {{ order.address.district }}
              </el-descriptions-item>
              <el-descriptions-item label="详细地址">{{ order.address.detail }}</el-descriptions-item>
              <el-descriptions-item label="邮编">
                {{ order.address.postal_code || '—' }}
              </el-descriptions-item>
            </el-descriptions>
          </section>
        </el-col>
        <el-col :xs="24" :lg="14">
          <section class="order-block">
            <h3>支付流水</h3>
            <AdminEmptyState v-if="!order.payments.length" description="暂无支付记录" />
            <el-table v-else :data="order.payments" border stripe size="small">
              <el-table-column prop="payment_no" label="支付单号" min-width="200" />
              <el-table-column prop="channel_text" label="渠道" width="120" />
              <el-table-column label="金额" width="110" align="right">
                <template #default="{ row }">{{ formatCurrency(row.amount) }}</template>
              </el-table-column>
              <el-table-column prop="status_text" label="状态" width="100" />
              <el-table-column label="支付时间" width="160">
                <template #default="{ row }">{{ formatDateTime(row.paid_at) }}</template>
              </el-table-column>
            </el-table>
          </section>
        </el-col>
      </el-row>

      <section class="order-block">
        <h3>操作日志</h3>
        <AdminEmptyState v-if="!order.status_logs.length" description="暂无状态流水" />
        <el-timeline v-else>
          <el-timeline-item
            v-for="(log, index) in order.status_logs"
            :key="index"
            :timestamp="formatDateTime(log.created_at)"
          >
            <strong>{{ log.from_status_text || '创建' }} → {{ log.to_status_text }}</strong>
            <span v-if="log.remark" class="order-log__remark">{{ log.remark }}</span>
          </el-timeline-item>
        </el-timeline>
      </section>
    </template>
  </section>
</template>

<style scoped lang="scss">
.order-block {
  background: var(--admin-surface);
  border: 1px solid var(--admin-border);
  border-radius: var(--guda-radius, 12px);
  padding: 16px;

  h3 {
    margin-bottom: 12px;
    font-size: 15px;
  }
}

.order-item {
  display: flex;
  align-items: center;
  gap: 10px;

  img {
    width: 44px;
    height: 44px;
    border-radius: 6px;
    object-fit: cover;
  }

  p {
    color: var(--admin-text-muted);
    font-size: 12px;
  }
}

.order-log__remark {
  margin-left: 8px;
  color: var(--admin-text-muted);
  font-size: 12px;
}
</style>
