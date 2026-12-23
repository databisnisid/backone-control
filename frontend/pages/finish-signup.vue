<script setup lang="ts">
const { api } = useApi()
const { refresh } = useSession()
const plans = ref<{ id: number; name: string; display_price: string }[]>([])
const planId = ref<number | null>(null)
const orgName = ref('')
const error = ref('')

onMounted(async () => {
  const res = await api<{ plans: typeof plans.value }>('/api/plans/')
  plans.value = res.plans
  planId.value = res.plans[0]?.id ?? null
})

async function submit() {
  error.value = ''
  try {
    await api('/api/auth/complete-signup/', { method: 'POST', body: { org_name: orgName.value, plan_id: planId.value } })
    await refresh()
    await navigateTo('/')
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'complete_failed'
  }
}
</script>

<template>
  <div class="wrap" style="max-width:460px">
    <h1>Finish signup</h1>
    <form class="card" @submit.prevent="submit">
      <label>Organization name</label>
      <input v-model="orgName" required>
      <label>Plan</label>
      <select v-model="planId" required>
        <option v-for="p in plans" :key="p.id" :value="p.id">{{ p.name }} — {{ p.display_price }}</option>
      </select>
      <button type="submit">Create organization</button>
      <p v-if="error" class="err">{{ error }}</p>
    </form>
  </div>
</template>
