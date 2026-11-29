<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { useRouter } from 'vue-router'

import { useAdminStore } from '@/stores/admin'

const router = useRouter()
const admin = useAdminStore()

function goHome(): void {
  void router.replace(admin.isConsoleUser ? admin.firstMenuPath : '/')
}

async function reload(): Promise<void> {
  admin.reset()
  try {
    await admin.ensureSnapshot(true)
    await router.replace(admin.firstMenuPath)
  } catch {
    ElMessage.error('仍无管理端权限，请联系管理员分配角色')
  }
}
</script>

<template>
  <section class="admin-page admin-forbidden">
    <el-result
      icon="warning"
      title="403"
      sub-title="当前账号没有访问该页面的权限，请联系管理员分配角色。"
    >
      <template #extra>
        <el-button type="primary" @click="goHome">返回有权限的首页</el-button>
        <el-button @click="reload">重新加载权限</el-button>
        <el-button text @click="router.push('/')">返回商城</el-button>
      </template>
    </el-result>
  </section>
</template>

<style scoped lang="scss">
.admin-forbidden {
  min-height: 60vh;
  justify-content: center;
  align-items: center;
}
</style>
