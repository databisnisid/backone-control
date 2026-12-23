<script setup lang="ts">
const { login } = useApi()
const { refresh } = useSession()
const route = useRoute()
const email = ref('')
const password = ref('')
const error = ref('')

async function submit() {
  error.value = ''
  try {
    await login(email.value, password.value)
    await refresh()
    await navigateTo(typeof route.query.next === 'string' ? route.query.next : '/')
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'login_failed'
  }
}
</script>

<template>
  <div class="wrap" style="max-width:420px">
    <h1>Log in</h1>
    <form class="card" @submit.prevent="submit">
      <label>Email</label>
      <input v-model="email" type="email" required autocomplete="username">
      <label>Password</label>
      <input v-model="password" type="password" required autocomplete="current-password">
      <button type="submit">Log in</button>
      <p v-if="error" class="err">{{ error }}</p>
      <p><NuxtLink to="/signup">Create an account</NuxtLink></p>
    </form>
    <SocialButtons />
  </div>
</template>
