import http from '@/api/http'
import type {
  AvailableCoupon,
  MyCoupons,
  OrderCouponTrial,
  UserCoupon,
} from '@/types/coupon'

export async function fetchAvailableCoupons(): Promise<AvailableCoupon[]> {
  const { data } = await http.get<AvailableCoupon[]>('/coupons/available/')
  return data
}

export async function claimCoupon(publicId: string): Promise<UserCoupon> {
  const { data } = await http.post<UserCoupon>(`/coupons/${publicId}/claim/`)
  return data
}

export async function fetchMyCoupons(): Promise<MyCoupons> {
  const { data } = await http.get<MyCoupons>('/users/me/coupons/')
  return data
}

export async function fetchOrderCoupons(orderNo: string): Promise<OrderCouponTrial> {
  const { data } = await http.get<OrderCouponTrial>(`/orders/${orderNo}/coupons/`)
  return data
}
