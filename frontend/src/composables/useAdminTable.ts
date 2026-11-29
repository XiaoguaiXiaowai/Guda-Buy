import { onBeforeUnmount, reactive, ref } from 'vue'

export interface AdminTablePage<T> {
  results: T[]
  count: number
}

export type AdminTableFetcher<T> = (
  params: Record<string, unknown>,
  signal: AbortSignal,
) => Promise<AdminTablePage<T>>

export interface UseAdminTableOptions<T> {
  fetcher: AdminTableFetcher<T>
  filters?: Record<string, unknown>
  pageSize?: number
  searchKey?: string
  debounceMs?: number
}

/** 管理端列表通用状态：服务端分页、筛选、搜索防抖与请求取消。 */
export function useAdminTable<T>(options: UseAdminTableOptions<T>) {
  const initialFilters = { ...(options.filters ?? {}) }
  const rows = ref<T[]>([])
  const total = ref(0)
  const loading = ref(false)
  const error = ref<Error | null>(null)
  const page = ref(1)
  const pageSize = ref(options.pageSize ?? 20)
  const filters = reactive<Record<string, unknown>>({ ...initialFilters })

  let controller: AbortController | null = null
  let searchTimer: ReturnType<typeof setTimeout> | null = null
  let requestSeq = 0

  function buildParams(): Record<string, unknown> {
    return { ...filters, page: page.value, page_size: pageSize.value }
  }

  function isCanceled(value: unknown): boolean {
    const candidate = value as { code?: string; name?: string }
    return candidate?.code === 'ERR_CANCELED' || candidate?.name === 'CanceledError'
  }

  async function load(): Promise<void> {
    controller?.abort()
    controller = new AbortController()
    const seq = ++requestSeq
    loading.value = true
    error.value = null
    try {
      const data = await options.fetcher(buildParams(), controller.signal)
      if (seq !== requestSeq) {
        return
      }
      rows.value = data.results
      total.value = data.count
    } catch (err) {
      if (isCanceled(err)) {
        return
      }
      error.value = err instanceof Error ? err : new Error('加载失败')
    } finally {
      if (seq === requestSeq) {
        loading.value = false
      }
    }
  }

  function applyFilters(): void {
    page.value = 1
    void load()
  }

  function changePage(value: number): void {
    page.value = value
    void load()
  }

  function changePageSize(value: number): void {
    pageSize.value = value
    page.value = 1
    void load()
  }

  function resetFilters(): void {
    Object.keys(filters).forEach((key) => {
      delete filters[key]
    })
    Object.assign(filters, initialFilters)
    applyFilters()
  }

  function setFilter(key: string, value: unknown): void {
    filters[key] = value
    applyFilters()
  }

  function setSearch(value: unknown): void {
    if (!options.searchKey) {
      return
    }
    filters[options.searchKey] = value
    if (searchTimer) {
      clearTimeout(searchTimer)
    }
    searchTimer = setTimeout(() => {
      applyFilters()
    }, options.debounceMs ?? 300)
  }

  function dispose(): void {
    controller?.abort()
    if (searchTimer) {
      clearTimeout(searchTimer)
      searchTimer = null
    }
  }

  onBeforeUnmount(dispose)

  return {
    rows,
    total,
    loading,
    error,
    page,
    pageSize,
    filters,
    load,
    applyFilters,
    changePage,
    changePageSize,
    resetFilters,
    setFilter,
    setSearch,
    dispose,
  }
}
