import http from '@/api/http'
import type { Paginated } from '@/types/catalog'
import type { AdminCoupon, AdminCouponQuery, CouponWritePayload } from '@/types/coupon'

export async function fetchAdminCoupons(
  query: AdminCouponQuery = {},
): Promise<Paginated<AdminCoupon>> {
  const { data } = await http.get<Paginated<AdminCoupon>>('/admin/coupons/', { params: query })
  return data
}

export async function createCoupon(payload: CouponWritePayload): Promise<AdminCoupon> {
  const { data } = await http.post<AdminCoupon>('/admin/coupons/', payload)
  return data
}

export async function updateCoupon(
  publicId: string,
  payload: Partial<CouponWritePayload>,
): Promise<AdminCoupon> {
  const { data } = await http.patch<AdminCoupon>(`/admin/coupons/${publicId}/`, payload)
  return data
}
