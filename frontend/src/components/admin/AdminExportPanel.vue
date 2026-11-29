<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onUnmounted, ref } from 'vue'

import { createExport, downloadExport, fetchExports } from '@/api/admin/console'
import AdminDataTable from '@/components/admin/AdminDataTable.vue'
import AdminPagination from '@/components/admin/AdminPagination.vue'
import PermissionButton from '@/components/admin/PermissionButton.vue'
import type { ExportJob, ExportResource, ExportStatus } from '@/types/admin/console'
import { formatDateTime } from '@/utils/format'

const props = defineProps<{
  resource: ExportResource
  filters: Record<string, string | undefined>
}>()

const POLL_INTERVAL = 3000

const creating = ref(false)
const drawerVisible = ref(false)
const jobs = ref<ExportJob[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const jobsLoading = ref(false)
const downloadingId = ref('')
let timer: ReturnType<typeof setInterval> | null = null

const STATUS_TONE: Record<ExportStatus, 'success' | 'info' | 'warning' | 'danger'> = {
  PENDING: 'warning',
  RUNNING: 'info',
  SUCCESS: 'success',
  FAILED: 'danger',
  EXPIRED: 'info',
}

function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

function hasActiveJob(): boolean {
  return jobs.value.some((job) => job.status === 'PENDING' || job.status === 'RUNNING')
}

function stopPolling(): void {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

function startPolling(): void {
  stopPolling()
  if (drawerVisible.value && hasActiveJob()) {
    timer = setInterval(() => {
      void loadJobs()
    }, POLL_INTERVAL)
  }
}

async function loadJobs(): Promise<void> {
  jobsLoading.value = true
  try {
    const data = await fetchExports({ page: page.value, page_size: pageSize.value })
    jobs.value = data.results
    total.value = data.count
    startPolling()
  } finally {
    jobsLoading.value = false
  }
}

async function startExport(): Promise<void> {
  creating.value = true
  try {
    const result = await createExport(props.resource, props.filters)
    if (result.mode === 'file') {
      saveBlob(result.blob, result.filename)
      ElMessage.success('导出完成，文件已开始下载')
      return
    }
    ElMessage.success('已创建导出任务，可在“导出任务”中查看进度')
    drawerVisible.value = true
    page.value = 1
    await loadJobs()
  } finally {
    creating.value = false
  }
}

function openDrawer(): void {
  drawerVisible.value = true
  page.value = 1
  void loadJobs()
}

function changePage(next: number): void {
  page.value = next
  void loadJobs()
}

async function download(job: ExportJob): Promise<void> {
  downloadingId.value = job.public_id
  try {
    const result = await downloadExport(job.public_id)
    saveBlob(result.blob, result.filename)
  } finally {
    downloadingId.value = ''
  }
}

onUnmounted(stopPolling)
</script>

<template>
  <PermissionButton perm="console.export_data" :loading="creating" @click="startExport">
    导出 CSV
  </PermissionButton>
  <PermissionButton perm="console.export_data" link type="primary" @click="openDrawer">
    导出任务
  </PermissionButton>

  <el-drawer v-model="drawerVisible" title="导出任务" size="680px" @closed="stopPolling">
    <AdminDataTable :data="jobs" :loading="jobsLoading">
      <el-table-column prop="resource_label" label="资源" width="100" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="STATUS_TONE[row.status as ExportStatus]" size="small">
            {{ row.status_text }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="row_count" label="行数" width="90" align="right" />
      <el-table-column label="创建时间" min-width="160">
        <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="有效期至" min-width="160">
        <template #default="{ row }">{{ formatDateTime(row.expires_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="row.downloadable"
            link
            type="primary"
            :loading="downloadingId === row.public_id"
            @click="download(row)"
          >
            下载
          </el-button>
          <el-tooltip
            v-else-if="row.status === 'FAILED'"
            :content="row.error_message || '导出失败'"
            placement="top"
          >
            <span class="admin-export__failed">失败原因</span>
          </el-tooltip>
          <span v-else class="admin-export__muted">—</span>
        </template>
      </el-table-column>
    </AdminDataTable>

    <AdminPagination :total="total" :page="page" :page-size="pageSize" @update:page="changePage" />
  </el-drawer>
</template>

<style scoped lang="scss">
.admin-export {
  &__failed {
    color: var(--el-color-danger);
    cursor: help;
    font-size: 12px;
  }

  &__muted {
    color: var(--admin-text-muted);
  }
}
</style>
