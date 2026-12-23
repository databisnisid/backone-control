<script setup lang="ts">
const { api } = useApi()
const route = useRoute()
const status = ref('')

onMounted(async () => {
  const token = String(route.query.token || '')
  if (!token) { status.value = 'invalid_token'; return }
  try {
    await api('/api/auth/verify-email/', { method: 'POST', body: { token } })
    status.value = 'Email verified. You can log in.'
  } catch {
    status.value = 'invalid_token'
  }
})
</script>

<template>
  <div class="wrap">
    <h1>Email verification</h1>
    <div class="card">{{ status || 'Checking token…' }}</div>
    <NuxtLink to="/login">Go to login</NuxtLink>
  </div>
</template>
