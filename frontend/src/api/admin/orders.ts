import http from '@/api/http'
import type { Paginated } from '@/types/catalog'
import type {
  AdminOrderBatchResult,
  AdminOrderBrief,
  AdminOrderDetail,
  AdminOrderQuery,
} from '@/types/order'

export async function fetchAdminOrders(
  query: AdminOrderQuery,
  signal?: AbortSignal,
): Promise<Paginated<AdminOrderBrief>> {
  const { data } = await http.get<Paginated<AdminOrderBrief>>('/admin/orders/', {
    params: query,
    signal,
  })
  return data
}

export async function fetchAdminOrder(orderNo: string): Promise<AdminOrderDetail> {
  const { data } = await http.get<AdminOrderDetail>(`/admin/orders/${orderNo}/`)
  return data
}

export async function shipAdminOrder(
  orderNo: string,
  trackingNo: string,
): Promise<AdminOrderDetail> {
  const { data } = await http.post<AdminOrderDetail>(`/admin/orders/${orderNo}/ship/`, {
    tracking_no: trackingNo,
  })
  return data
}

export async function refundAdminOrder(
  orderNo: string,
  reason: string,
): Promise<AdminOrderDetail> {
  const { data } = await http.post<AdminOrderDetail>(`/admin/orders/${orderNo}/refund/`, {
    reason,
  })
  return data
}

export async function batchShipAdminOrders(
  ids: string[],
  trackingNo: string,
): Promise<AdminOrderBatchResult> {
  const { data } = await http.post<AdminOrderBatchResult>('/admin/orders/batch/', {
    action: 'ship',
    ids,
    params: { tracking_no: trackingNo },
  })
  return data
}
