import http from '@/api/http'
import type { Paginated } from '@/types/catalog'
import type { AdminReview, AdminReviewQuery } from '@/types/review'

export async function fetchAdminReviews(
  query: AdminReviewQuery = {},
): Promise<Paginated<AdminReview>> {
  const { data } = await http.get<Paginated<AdminReview>>('/admin/reviews/', { params: query })
  return data
}

export async function approveReview(publicId: string): Promise<AdminReview> {
  const { data } = await http.post<AdminReview>(`/admin/reviews/${publicId}/approve/`)
  return data
}

export async function rejectReview(publicId: string, rejectReason: string): Promise<AdminReview> {
  const { data } = await http.post<AdminReview>(`/admin/reviews/${publicId}/reject/`, {
    reject_reason: rejectReason,
  })
  return data
}
