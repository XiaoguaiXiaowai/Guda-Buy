<script setup lang="ts">
import { computed } from 'vue'

export type AdminStatusTone = 'primary' | 'success' | 'info' | 'warning' | 'danger'

const props = withDefaults(
  defineProps<{
    value: string
    label?: string
    tone?: AdminStatusTone
  }>(),
  {
    label: '',
    tone: 'info',
  },
)

const text = computed(() => props.label || props.value)
</script>

<template>
  <el-tag :type="tone" size="small">{{ text }}</el-tag>
</template>
