<script setup lang="ts">
import { computed, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'

import FrontLayout from '@/layouts/FrontLayout.vue'

const AdminLayout = defineAsyncComponent(() => import('@/layouts/AdminLayout.vue'))

const route = useRoute()
const layout = computed(() => (route.meta.layout === 'admin' ? AdminLayout : FrontLayout))
</script>

<template>
  <component :is="layout" />
</template>
