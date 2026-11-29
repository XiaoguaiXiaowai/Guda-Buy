<script setup lang="ts">
withDefaults(
  defineProps<{
    total: number
    page: number
    pageSize: number
    pageSizes?: number[]
  }>(),
  {
    pageSizes: () => [10, 20, 50, 100],
  },
)

const emit = defineEmits<{
  'update:page': [value: number]
  'update:pageSize': [value: number]
}>()

function handlePage(value: number): void {
  emit('update:page', value)
}

function handleSize(value: number): void {
  emit('update:pageSize', value)
}
</script>

<template>
  <el-pagination
    v-if="total > 0"
    class="admin-pagination"
    layout="total, sizes, prev, pager, next"
    :total="total"
    :current-page="page"
    :page-size="pageSize"
    :page-sizes="pageSizes"
    @current-change="handlePage"
    @size-change="handleSize"
  />
</template>
