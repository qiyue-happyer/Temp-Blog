<script setup lang="ts">
import { RouterView } from 'vue-router'

import AppToast from '@/components/AppToast.vue'
</script>

<template>
  <RouterView v-slot="{ Component, route }">
    <component :is="Component" :key="route.path" />
  </RouterView>
  <AppToast />
</template>
