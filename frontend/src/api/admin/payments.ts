import http from '@/api/http'
import type { Paginated } from '@/types/catalog'
import type { AdminPayment, AdminPaymentQuery } from '@/types/payment'

export async function fetchAdminPayments(
  query: AdminPaymentQuery,
): Promise<Paginated<AdminPayment>> {
  const { data } = await http.get<Paginated<AdminPayment>>('/admin/payments/', { params: query })
  return data
}

export async function fetchAdminPayment(paymentNo: string): Promise<AdminPayment> {
  const { data } = await http.get<AdminPayment>(`/admin/payments/${paymentNo}/`)
  return data
}
