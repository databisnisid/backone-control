<script setup lang="ts">
interface Net { id: number; network_id: string; name: string; description: string; controller_id: number }
const { api } = useApi()
const { me } = useSession()
const nets = ref<Net[]>([])
const name = ref('')
const description = ref('')
const error = ref('')
const canWrite = computed(() => !!me.value?.capabilities.can_write)
const atLimit = computed(() => !!me.value?.capabilities.limits?.networks.reached)

async function load() {
  const res = await api<{ networks: Net[] }>('/api/networks/')
  nets.value = res.networks
}

async function create() {
  error.value = ''
  try {
    await api('/api/networks/', { method: 'POST', body: { name: name.value, description: description.value } })
    name.value = ''; description.value = ''
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'create_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Networks</h1>
    <form v-if="canWrite" class="card" @submit.prevent="create">
      <div class="row">
        <div><label>Name</label><input v-model="name" required></div>
        <div><label>Description</label><input v-model="description"></div>
        <div><button type="submit" :disabled="atLimit">Create network</button></div>
      </div>
      <p v-if="atLimit" class="err">limit reached ({{ me?.capabilities.limits?.networks.used }}/{{ me?.capabilities.limits?.networks.limit }})</p>
      <p v-if="error" class="err">{{ error }}</p>
    </form>
    <div class="card">
      <table>
        <thead><tr><th>Name</th><th>Network ID</th><th>Description</th><th></th></tr></thead>
        <tbody>
          <tr v-for="n in nets" :key="n.id">
            <td>{{ n.name }}</td>
            <td><code>{{ n.network_id }}</code></td>
            <td>{{ n.description }}</td>
            <td><NuxtLink :to="`/networks/${n.network_id}`">Open</NuxtLink></td>
          </tr>
          <tr v-if="!nets.length"><td colspan="4">No networks yet.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
