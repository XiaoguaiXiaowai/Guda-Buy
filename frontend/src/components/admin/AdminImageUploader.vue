<script setup lang="ts">
import { ElMessage, type UploadRequestOptions } from 'element-plus'
import { ref } from 'vue'

const props = withDefaults(
  defineProps<{
    modelValue: string
    uploader: (file: File) => Promise<string>
    maxSizeMb?: number
    accept?: string
    disabled?: boolean
  }>(),
  {
    maxSizeMb: 5,
    accept: 'image/jpeg,image/png,image/webp',
    disabled: false,
  },
)

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const uploading = ref(false)

function beforeUpload(file: File): boolean {
  const allowed = props.accept.split(',').map((item) => item.trim())
  if (allowed.length && !allowed.includes(file.type)) {
    ElMessage.warning('仅支持 JPG / PNG / WebP 图片')
    return false
  }
  if (file.size > props.maxSizeMb * 1024 * 1024) {
    ElMessage.warning(`图片不能超过 ${props.maxSizeMb}MB`)
    return false
  }
  return true
}

async function handleUpload(options: UploadRequestOptions): Promise<void> {
  uploading.value = true
  try {
    const url = await props.uploader(options.file as File)
    emit('update:modelValue', url)
  } finally {
    uploading.value = false
  }
}

function remove(): void {
  emit('update:modelValue', '')
}
</script>

<template>
  <div class="admin-uploader">
    <div v-if="modelValue" class="admin-uploader__preview">
      <img :src="modelValue" alt="已上传图片" />
      <el-button text type="danger" size="small" :disabled="disabled" @click="remove">移除</el-button>
    </div>
    <el-upload
      v-else
      :show-file-list="false"
      :accept="accept"
      :disabled="disabled"
      :before-upload="beforeUpload"
      :http-request="handleUpload"
    >
      <el-button :loading="uploading" :disabled="disabled">上传图片</el-button>
    </el-upload>
  </div>
</template>
