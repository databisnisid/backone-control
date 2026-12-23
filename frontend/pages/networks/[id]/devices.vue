<script setup lang="ts">
interface Device { id: number; member_id: string; name: string; authorized: boolean; online: boolean; last_seen: string | null; version: string }
const { api } = useApi()
const { me } = useSession()
const route = useRoute()
const id = String(route.params.id)
const devices = ref<Device[]>([])
const error = ref('')
const loading = ref(false)
const canWrite = computed(() => !!me.value?.capabilities.can_write)

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api<{ devices: Device[] }>(`/api/networks/${id}/devices/`)
    devices.value = res.devices
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'load_failed'
  } finally {
    loading.value = false
  }
}

async function act(memberId: string, action: 'authorize' | 'revoke' | '') {
  error.value = ''
  try {
    if (action === '') {
      if (!confirm('Delete this device from the controller?')) return
      await api(`/api/networks/${id}/devices/${memberId}/`, { method: 'DELETE' })
    } else {
      await api(`/api/networks/${id}/devices/${memberId}/${action}/`, { method: 'POST' })
    }
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'action_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Devices <small><code>{{ id }}</code></small></h1>
    <p><NuxtLink :to="`/networks/${id}`">Back to network</NuxtLink></p>
    <button type="button" @click="load" :disabled="loading">Refresh</button>
    <p v-if="error" class="err">{{ error }}</p>
    <div class="card">
      <table>
        <thead><tr><th>Member ID</th><th>Name</th><th>Status</th><th>Last seen</th><th>Version</th><th v-if="canWrite"></th></tr></thead>
        <tbody>
          <tr v-for="d in devices" :key="d.id">
            <td><code>{{ d.member_id }}</code></td>
            <td>{{ d.name }}</td>
            <td>
              <span class="badge" :class="d.online ? 'on' : 'off'">{{ d.online ? 'online' : 'offline' }}</span>
              <span class="badge">{{ d.authorized ? 'authorized' : 'pending' }}</span>
            </td>
            <td>{{ d.last_seen || '—' }}</td>
            <td>{{ d.version || '—' }}</td>
            <td v-if="canWrite">
              <button v-if="!d.authorized" type="button" @click="act(d.member_id, 'authorize')">Authorize</button>
              <button v-else type="button" class="ghost" @click="act(d.member_id, 'revoke')">Revoke</button>
              <button type="button" class="danger" style="margin-left:6px" @click="act(d.member_id, '')">Delete</button>
            </td>
          </tr>
          <tr v-if="!devices.length"><td :colspan="canWrite ? 6 : 5">No devices yet. A node appears here after joining the network command.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
