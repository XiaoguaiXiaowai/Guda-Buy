import http from '@/api/http'
import type { CmsBanner, CmsHome, CmsPage } from '@/types/cms'

export async function fetchCmsPage(slug: string): Promise<CmsPage> {
  const { data } = await http.get<CmsPage>(`/cms/pages/${slug}/`)
  return data
}

export async function fetchCmsBanners(params: { position?: string } = {}): Promise<CmsBanner[]> {
  const { data } = await http.get<CmsBanner[]>('/cms/banners/', { params })
  return data
}

export async function fetchCmsHome(): Promise<CmsHome> {
  const { data } = await http.get<CmsHome>('/cms/home/')
  return data
}
