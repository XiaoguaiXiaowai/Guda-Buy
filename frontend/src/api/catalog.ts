import http from '@/api/http'
import type {
  CategoryNode,
  Paginated,
  ProductDetail,
  ProductListItem,
  ProductQuery,
  ProductSuggestion,
} from '@/types/catalog'

export async function fetchCategoryTree(): Promise<CategoryNode[]> {
  const { data } = await http.get<CategoryNode[]>('/categories/tree/')
  return data
}

export async function fetchProducts(
  params: ProductQuery = {},
): Promise<Paginated<ProductListItem>> {
  const { data } = await http.get<Paginated<ProductListItem>>('/products/', { params })
  return data
}

export async function fetchProduct(publicId: string): Promise<ProductDetail> {
  const { data } = await http.get<ProductDetail>(`/products/${publicId}/`)
  return data
}

export async function fetchRelatedProducts(publicId: string): Promise<ProductListItem[]> {
  const { data } = await http.get<ProductListItem[]>(`/products/${publicId}/related/`)
  return data
}

export async function suggestProducts(keyword: string): Promise<ProductSuggestion[]> {
  const { data } = await http.get<ProductSuggestion[]>('/products/suggest/', {
    params: { keyword },
  })
  return data
}
