<script setup lang="ts">
interface Controller { id: number; name: string; uri: string; has_token: boolean; networks?: number }
const { api } = useApi()
const { me } = useSession()
const controllers = ref<Controller[]>([])
const name = ref('')
const uri = ref('')
const token = ref('')
const error = ref('')

async function load() {
  if (!me.value?.is_superuser) return
  controllers.value = (await api<{ controllers: Controller[] }>('/api/controllers/')).controllers
}

async function create() {
  error.value = ''
  try {
    await api('/api/controllers/', { method: 'POST', body: { name: name.value, uri: uri.value, token: token.value } })
    name.value = ''; uri.value = ''; token.value = ''
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'create_failed'
  }
}

async function remove(c: Controller) {
  if (!confirm(`Delete controller ${c.name}?`)) return
  try {
    await api(`/api/controllers/${c.id}/`, { method: 'DELETE' })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'delete_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Admin: Controllers</h1>
    <p v-if="!me?.is_superuser" class="err">Superuser only.</p>
    <template v-else>
      <form class="card" @submit.prevent="create">
        <h2>Add controller</h2>
        <div class="row">
          <div><label>Name</label><input v-model="name" required></div>
          <div><label>URI</label><input v-model="uri" placeholder="http://controller:9993" required></div>
          <div><label>API token</label><input v-model="token" type="password" required autocomplete="off"></div>
          <div><button type="submit">Save controller</button></div>
        </div>
        <p>Token is stored server-side and never returned by the API.</p>
        <p v-if="error" class="err">{{ error }}</p>
      </form>
      <div class="card">
        <table>
          <thead><tr><th>Name</th><th>URI</th><th>Networks</th><th>Token</th><th></th></tr></thead>
          <tbody>
            <tr v-for="c in controllers" :key="c.id">
              <td>{{ c.name }}</td><td>{{ c.uri }}</td><td>{{ c.networks ?? 0 }}</td>
              <td>{{ c.has_token ? 'configured' : 'missing' }}</td>
              <td><button class="danger" type="button" @click="remove(c)">Delete</button></td>
            </tr>
            <tr v-if="!controllers.length"><td colspan="5">No controllers configured.</td></tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
