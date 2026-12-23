<script setup lang="ts">
interface Plan { id: number; name: string; display_price: string; limits: Record<string, number> }
const { api } = useApi()
const { me, refresh } = useSession()
const plans = ref<Plan[]>([])
const error = ref('')
const okMsg = ref('')
const canChange = computed(() => !!me.value?.capabilities.can_change_plan)

async function load() {
  plans.value = (await api<{ plans: Plan[] }>('/api/plans/')).plans
}

async function change(planId: number) {
  error.value = ''; okMsg.value = ''
  try {
    await api('/api/organizations/plan/', { method: 'POST', body: { plan_id: planId } })
    await refresh()
    okMsg.value = 'Plan updated'
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'plan_failed'
  }
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Settings</h1>
    <div class="card">
      <p>Organization: <strong>{{ me?.org?.name }}</strong></p>
      <p>Current plan: <strong>{{ me?.plan?.name }}</strong> ({{ me?.plan?.display_price }})</p>
      <p v-if="!canChange" class="err">Only the owner can change the plan.</p>
    </div>
    <div class="card">
      <h2>Change plan</h2>
      <p>Self-serve changes are downgrades only; upgrades are assigned by an operator.</p>
      <table>
        <thead><tr><th>Plan</th><th>Price</th><th>Users</th><th>Networks</th><th>Devices</th><th>Admins</th><th></th></tr></thead>
        <tbody>
          <tr v-for="p in plans" :key="p.id">
            <td>{{ p.name }}<span v-if="p.id === me?.plan?.id"> (current)</span></td>
            <td>{{ p.display_price }}</td>
            <td>{{ p.limits.users }}</td><td>{{ p.limits.networks }}</td><td>{{ p.limits.devices }}</td><td>{{ p.limits.admins }}</td>
            <td>
              <button v-if="canChange && p.id !== me?.plan?.id" type="button" @click="change(p.id)">Switch</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="error" class="err">{{ error }}</p>
      <p v-if="okMsg" class="ok">{{ okMsg }}</p>
    </div>
  </div>
</template>
