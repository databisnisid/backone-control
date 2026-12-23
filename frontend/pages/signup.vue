<script setup lang="ts">
const { api } = useApi()
const { refresh } = useSession()
const plans = ref<{ id: number; name: string; display_price: string; limits: Record<string, number> }[]>([])
const email = ref('')
const password = ref('')
const name = ref('')
const orgName = ref('')
const planId = ref<number | null>(null)
const error = ref('')

onMounted(async () => {
  const res = await api<{ plans: typeof plans.value }>('/api/plans/')
  plans.value = res.plans
  planId.value = res.plans[0]?.id ?? null
})

async function submit() {
  error.value = ''
  try {
    await api('/api/auth/signup/', {
      method: 'POST',
      body: { email: email.value, password: password.value, name: name.value, org_name: orgName.value, plan_id: planId.value },
    })
    await refresh()
    await navigateTo('/')
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'signup_failed'
  }
}
</script>

<template>
  <div class="wrap" style="max-width:520px">
    <h1>Sign up</h1>
    <form class="card" @submit.prevent="submit">
      <label>Email</label>
      <input v-model="email" type="email" required>
      <label>Password</label>
      <input v-model="password" type="password" required>
      <label>Name</label>
      <input v-model="name">
      <label>Organization name</label>
      <input v-model="orgName" required>
      <label>Plan</label>
      <select v-model="planId" required>
        <option v-for="p in plans" :key="p.id" :value="p.id">{{ p.name }} — {{ p.display_price }}</option>
      </select>
      <button type="submit">Create account</button>
      <p v-if="error" class="err">{{ error }}</p>
      <p><NuxtLink to="/login">Already have an account</NuxtLink></p>
    </form>
    <SocialButtons />
  </div>
</template>
