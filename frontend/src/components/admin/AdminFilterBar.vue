<script setup lang="ts">
withDefaults(defineProps<{ showReset?: boolean }>(), { showReset: true })

const emit = defineEmits<{ reset: [] }>()
</script>

<template>
  <div class="admin-toolbar">
    <div class="admin-toolbar__fields">
      <slot />
    </div>
    <div class="admin-toolbar__actions">
      <slot name="actions" />
      <el-button v-if="showReset" text @click="emit('reset')">重置</el-button>
    </div>
  </div>
</template>
