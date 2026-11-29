<script setup lang="ts">
withDefaults(
  defineProps<{
    modelValue: boolean
    title: string
    loading?: boolean
    width?: string
  }>(),
  {
    loading: false,
    width: '480px',
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  submit: []
}>()

function handleModel(value: boolean): void {
  emit('update:modelValue', value)
}

function close(): void {
  emit('update:modelValue', false)
}
</script>

<template>
  <el-drawer
    :model-value="modelValue"
    :title="title"
    :size="width"
    @update:model-value="handleModel"
  >
    <slot />
    <template #footer>
      <div class="admin-drawer__footer">
        <el-button @click="close">取消</el-button>
        <el-button type="primary" :loading="loading" @click="emit('submit')">保存</el-button>
      </div>
    </template>
  </el-drawer>
</template>
