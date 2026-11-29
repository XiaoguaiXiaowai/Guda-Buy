<script setup lang="ts">
withDefaults(
  defineProps<{
    data: unknown[]
    loading?: boolean
    emptyText?: string
  }>(),
  {
    loading: false,
    emptyText: '暂无数据',
  },
)
</script>

<template>
  <el-table v-loading="loading" :data="data" border stripe class="admin-table">
    <slot />
    <template #empty>
      <el-empty :description="emptyText" :image-size="80" />
    </template>
  </el-table>
</template>
