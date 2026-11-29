import http from '@/api/http'
import type { Paginated } from '@/types/catalog'
import type {
  AdminConversationQuery,
  AdminSupportConversation,
  SupportMessage,
  SupportMessageList,
} from '@/types/support'

export async function fetchAdminConversations(
  query: AdminConversationQuery = {},
): Promise<Paginated<AdminSupportConversation>> {
  const { data } = await http.get<Paginated<AdminSupportConversation>>(
    '/admin/support/conversations/',
    { params: query },
  )
  return data
}

export async function fetchAdminConversationMessages(
  publicId: string,
  after?: string,
): Promise<SupportMessageList> {
  const { data } = await http.get<SupportMessageList>(
    `/admin/support/conversations/${publicId}/messages/`,
    { params: after ? { after } : {} },
  )
  return data
}

export async function replyAdminConversation(
  publicId: string,
  content: string,
): Promise<SupportMessage> {
  const { data } = await http.post<SupportMessage>(
    `/admin/support/conversations/${publicId}/messages/`,
    { content },
  )
  return data
}

export async function assignConversation(publicId: string): Promise<AdminSupportConversation> {
  const { data } = await http.post<AdminSupportConversation>(
    `/admin/support/conversations/${publicId}/assign/`,
  )
  return data
}

export async function closeConversation(publicId: string): Promise<AdminSupportConversation> {
  const { data } = await http.post<AdminSupportConversation>(
    `/admin/support/conversations/${publicId}/close/`,
  )
  return data
}
