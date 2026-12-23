<script setup lang="ts">
const { api } = useApi()
const { refresh, me } = useSession()
const route = useRoute()
const token = String(route.params.token || '')
const info = ref<{ org_name: string; email: string; role: string } | null>(null)
const password = ref('')
const name = ref('')
const error = ref('')
const loadError = ref('')

onMounted(async () => {
  try {
    info.value = await api(`/api/invites/${token}/`)
  } catch {
    loadError.value = 'invalid_invite'
  }
})

async function accept() {
  error.value = ''
  try {
    await api(`/api/invites/${token}/accept/`, {
      method: 'POST',
      body: { password: password.value, name: name.value },
    })
    await refresh()
    await navigateTo(me.value?.is_superuser ? '/' : '/')
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'accept_failed'
  }
}
</script>

<template>
  <div class="wrap" style="max-width:460px">
    <h1>Accept invite</h1>
    <div v-if="loadError" class="card err">Invite invalid or expired</div>
    <form v-else-if="info" class="card" @submit.prevent="accept">
      <p>Join <strong>{{ info.org_name }}</strong> as {{ info.role }} ({{ info.email }})</p>
      <label>Name</label>
      <input v-model="name">
      <label>Set password</label>
      <input v-model="password" type="password" required>
      <button type="submit">Accept invite</button>
      <p v-if="error" class="err">{{ error }}</p>
    </form>
    <p v-else>Loading…</p>
  </div>
</template>
