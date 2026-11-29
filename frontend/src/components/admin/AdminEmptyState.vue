<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string
    description?: string
  }>(),
  {
    title: '',
    description: '暂无数据',
  },
)
</script>

<template>
  <div class="admin-empty">
    <el-empty :description="description" :image-size="90">
      <template v-if="$slots.actions" #default>
        <slot name="actions" />
      </template>
    </el-empty>
  </div>
</template>
