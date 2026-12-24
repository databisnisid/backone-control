<script setup lang="ts">
const config = useRuntimeConfig()
const version = String(config.public.appVersion || 'dev')
const commit = String(config.public.gitCommit || 'unknown')
</script>

<template>
  <span class="version" :title="`${version} (${commit})`">{{ commit === 'unknown' ? version : `${version} · ${commit}` }}</span>
</template>
