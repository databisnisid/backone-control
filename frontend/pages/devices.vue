<script setup lang="ts">
const { api } = useApi()
const { me } = useSession()
interface Device { member_id: string; name: string; authorized: boolean; online: boolean; last_seen: string | null }
const devices = ref<Device[]>([])

onMounted(async () => {
  if (!me.value) return
})
</script>

<template>
  <div class="wrap">
    <h1>Devices</h1>
    <p>Open a network to see and authorize its devices.</p>
    <NuxtLink to="/networks">Go to networks</NuxtLink>
  </div>
</template>
