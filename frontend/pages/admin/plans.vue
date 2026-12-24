<script setup lang="ts">
interface Plan { id: number; name: string; display_price: string; limits: Record<string, number> }
interface Org { id: number; name: string; plan: Plan; users: number }
const { api } = useApi()
const { me } = useSession()
const plans = ref<Plan[]>([])
const orgs = ref<Org[]>([])
const editingId = ref<number | null>(null)
const name = ref('')
const price = ref('Free')
const limits = reactive({ users: 1, networks: 1, devices: 1, admins: 1 })
const error = ref('')

function resetForm() {
  editingId.value = null
  name.value = ''
  price.value = 'Free'
  Object.assign(limits, { users: 1, networks: 1, devices: 1, admins: 1 })
}

function edit(p: Plan) {
  editingId.value = p.id
  name.value = p.name
  price.value = p.display_price
  Object.assign(limits, {
    users: p.limits.users,
    networks: p.limits.networks,
    devices: p.limits.devices,
    admins: p.limits.admins,
  })
  error.value = ''
}

async function load() {
  if (!me.value?.is_superuser) return
  plans.value = (await api<{ plans: Plan[] }>('/api/admin/plans/')).plans
  orgs.value = (await api<{ organizations: Org[] }>('/api/admin/organizations/')).organizations
}

async function save() {
  error.value = ''
  try {
    const path = editingId.value ? `/api/admin/plans/${editingId.value}/` : '/api/admin/plans/'
    await api(path, {
      method: editingId.value ? 'PUT' : 'POST',
      body: { name: name.value, display_price: price.value, limits: { ...limits } },
    })
    resetForm()
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || (editingId.value ? 'update_failed' : 'create_failed')
  }
}

async function remove(p: Plan) {
  if (!confirm(`Delete plan ${p.name}?`)) return
  try {
    await api(`/api/admin/plans/${p.id}/`, { method: 'DELETE' })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'delete_failed'
  }
}

async function assign(org: Org, planId: number) {
  error.value = ''
  try {
    await api(`/api/admin/organizations/${org.id}/plan/`, { method: 'POST', body: { plan_id: planId } })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'assign_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Admin: Plans</h1>
    <p v-if="!me?.is_superuser" class="err">Superuser only.</p>
    <template v-else>
      <form class="card" @submit.prevent="save">
        <h2>{{ editingId ? 'Edit plan' : 'New plan' }}</h2>
        <div class="row">
          <div><label>Name</label><input v-model="name" required></div>
          <div><label>Display price</label><input v-model="price"></div>
          <div><label>Users</label><input v-model.number="limits.users" type="number" min="1"></div>
          <div><label>Networks</label><input v-model.number="limits.networks" type="number" min="1"></div>
          <div><label>Devices</label><input v-model.number="limits.devices" type="number" min="1"></div>
          <div><label>Admins</label><input v-model.number="limits.admins" type="number" min="1"></div>
          <div><button type="submit">{{ editingId ? 'Save changes' : 'Create plan' }}</button></div>
          <div v-if="editingId"><button class="ghost" type="button" @click="resetForm">Cancel</button></div>
        </div>
        <p v-if="error" class="err">{{ error }}</p>
      </form>
      <div class="card">
        <h2>Catalog</h2>
        <table>
          <thead><tr><th>Name</th><th>Price</th><th>Users</th><th>Networks</th><th>Devices</th><th>Admins</th><th></th></tr></thead>
          <tbody>
            <tr v-for="p in plans" :key="p.id">
              <td>{{ p.name }}</td><td>{{ p.display_price }}</td>
              <td>{{ p.limits.users }}</td><td>{{ p.limits.networks }}</td><td>{{ p.limits.devices }}</td><td>{{ p.limits.admins }}</td>
              <td>
                <button class="ghost" type="button" @click="edit(p)">Edit</button>
                <button class="danger" type="button" @click="remove(p)">Delete</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <h2>Organizations</h2>
        <table>
          <thead><tr><th>Org</th><th>Users</th><th>Plan</th></tr></thead>
          <tbody>
            <tr v-for="o in orgs" :key="o.id">
              <td>{{ o.name }}</td><td>{{ o.users }}</td>
              <td>
                <select :value="o.plan.id" @change="assign(o, Number(($event.target as HTMLSelectElement).value))">
                  <option v-for="p in plans" :key="p.id" :value="p.id">{{ p.name }}</option>
                </select>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>
