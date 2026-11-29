<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    eyebrow?: string
    description?: string
  }>(),
  {
    eyebrow: '',
    description: '',
  },
)
</script>

<template>
  <header class="admin-page__header">
    <div>
      <p v-if="eyebrow" class="admin-page__eyebrow">{{ eyebrow }}</p>
      <h1>{{ title }}</h1>
      <p v-if="description" class="admin-page__desc">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="admin-page__actions">
      <slot name="actions" />
    </div>
  </header>
</template>
