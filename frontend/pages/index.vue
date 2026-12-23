<script setup lang="ts">
interface Summary { members: number; networks: number; devices: number; online: number; offline: number; pending: number }
const { api } = useApi()
const { me } = useSession()
const summary = ref<Summary | null>(null)

onMounted(async () => {
  if (!me.value?.org) return
  summary.value = await api<Summary>('/api/summary/')
})
</script>

<template>
  <div class="wrap">
    <h1>Dashboard</h1>
    <div class="card">
      <p><strong>{{ me?.org?.name }}</strong> — {{ me?.plan?.name }} ({{ me?.plan?.display_price }})</p>
    </div>
    <div v-if="summary" class="card">
      <table>
        <tbody>
          <tr><th>Members</th><td>{{ summary.members }}</td></tr>
          <tr><th>Networks</th><td>{{ summary.networks }}</td></tr>
          <tr><th>Devices</th><td>{{ summary.devices }}</td></tr>
          <tr><th>Online</th><td>{{ summary.online }}</td></tr>
          <tr><th>Offline</th><td>{{ summary.offline }}</td></tr>
          <tr><th>Pending authorization</th><td>{{ summary.pending }}</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
