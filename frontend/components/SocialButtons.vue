<script setup lang="ts">
interface Provider { id: string; name: string; login_url: string }
const { base } = useApi()
const providers = ref<Provider[]>([])

onMounted(async () => {
  try {
    const res = await $fetch<{ providers: Provider[] }>(`${base}/api/auth/providers/`)
    providers.value = res.providers
  } catch {
    providers.value = []
  }
})
</script>

<template>
  <div v-if="providers.length" class="card">
    <p>Or continue with</p>
    <a v-for="p in providers" :key="p.id" :href="`${base}${p.login_url}?next=/`">
      <button class="ghost" type="button">{{ p.name }}</button>
    </a>
  </div>
</template>
