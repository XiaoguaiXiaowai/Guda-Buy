<script setup lang="ts">
import { ElMessageBox } from 'element-plus'

const props = withDefaults(
  defineProps<{
    title?: string
    message?: string
    confirmText?: string
    cancelText?: string
    danger?: boolean
    disabled?: boolean
    requireReason?: boolean
    reasonLabel?: string
  }>(),
  {
    title: '确认操作',
    message: '确定执行该操作吗？',
    confirmText: '确认',
    cancelText: '取消',
    danger: false,
    disabled: false,
    requireReason: false,
    reasonLabel: '操作原因',
  },
)

const emit = defineEmits<{ confirm: [reason?: string] }>()

async function handle(): Promise<void> {
  const options = {
    confirmButtonText: props.confirmText,
    cancelButtonText: props.cancelText,
    type: props.danger ? ('warning' as const) : ('info' as const),
  }

  if (props.requireReason) {
    const result = await ElMessageBox.prompt(props.message, props.title, {
      ...options,
      inputPlaceholder: props.reasonLabel,
      inputValidator: (value: string) => (value.trim() ? true : `请填写${props.reasonLabel}`),
    }).catch(() => null)
    if (!result) {
      return
    }
    emit('confirm', result.value.trim())
    return
  }

  const confirmed = await ElMessageBox.confirm(props.message, props.title, options).catch(
    () => false,
  )
  if (confirmed) {
    emit('confirm')
  }
}
</script>

<template>
  <el-button :type="danger ? 'danger' : 'primary'" :disabled="disabled" @click="handle">
    <slot>{{ confirmText }}</slot>
  </el-button>
</template>
