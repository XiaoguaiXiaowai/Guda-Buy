<script setup lang="ts">
import { computed } from 'vue'

import { usePermission } from '@/composables/usePermission'

const props = withDefaults(
  defineProps<{
    perm: string | string[]
    hide?: boolean
  }>(),
  {
    hide: true,
  },
)

const { can } = usePermission()
const allowed = computed(() => can(props.perm))
</script>

<template>
  <el-button v-if="allowed || !hide" :disabled="!allowed">
    <slot />
  </el-button>
</template>
