<script setup lang="ts">
import AdminEmptyState from '@/components/admin/AdminEmptyState.vue'
import AdminPageHeader from '@/components/admin/AdminPageHeader.vue'
</script>

<template>
  <section class="admin-page">
    <AdminPageHeader
      eyebrow="控制台"
      title="仪表盘"
      description="今日经营指标与待办将在 C3 迭代接入，本页先行占位。"
    />
    <AdminEmptyState description="仪表盘指标卡与待办列表即将上线" />
  </section>
</template>
