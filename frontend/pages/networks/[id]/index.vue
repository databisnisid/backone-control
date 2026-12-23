<script setup lang="ts">
interface Net { id: number; network_id: string; name: string; description: string; join_commands: Record<string, string> }
const { api } = useApi()
const { me } = useSession()
const route = useRoute()
const id = String(route.params.id)
const net = ref<Net | null>(null)
const name = ref('')
const description = ref('')
const error = ref('')
const canWrite = computed(() => !!me.value?.capabilities.can_write)
const copied = ref('')

async function load() {
  const res = await api<{ network: Net }>(`/api/networks/${id}/`)
  net.value = res.network
  name.value = res.network.name
  description.value = res.network.description
}

async function copy(text: string) {
  await navigator.clipboard.writeText(text)
  copied.value = text
}

async function save() {
  error.value = ''
  try {
    await api(`/api/networks/${id}/`, { method: 'PUT', body: { name: name.value, description: description.value } })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'save_failed'
  }
}

async function remove() {
  if (!confirm('Delete this network and its controller entry?')) return
  try {
    await api(`/api/networks/${id}/`, { method: 'DELETE' })
    await navigateTo('/networks')
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'delete_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>{{ net?.name || 'Network' }} <small><code>{{ id }}</code></small></h1>
    <form v-if="canWrite && net" class="card" @submit.prevent="save">
      <label>Name</label><input v-model="name" required>
      <label>Description</label><input v-model="description">
      <button type="submit">Save</button>
      <button type="button" class="danger" style="margin-left:8px" @click="remove">Delete network</button>
      <p v-if="error" class="err">{{ error }}</p>
    </form>
    <div v-if="net" class="card">
      <h2>Join a device</h2>
      <p>Install and join with one command (network is private; authorize the device afterwards):</p>
      <template v-for="(cmd, os) in net.join_commands" :key="os">
        <strong>{{ os }}</strong>
        <code class="cmd">{{ cmd }}</code>
        <button class="ghost" type="button" @click="copy(cmd)">Copy {{ os }}</button>
        <span v-if="copied === cmd" class="ok">Copied</span>
      </template>
    </div>
    <NuxtLink :to="`/networks/${id}/devices`">Devices</NuxtLink>
  </div>
</template>
