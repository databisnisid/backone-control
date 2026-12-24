<script setup lang="ts">
const { me, refresh, logout } = useSession()
const route = useRoute()
const nav = computed(() => {
  const items: { to: string; label: string }[] = []
  if (me.value?.org) {
    items.push(
      { to: '/', label: 'Dashboard' },
      { to: '/networks', label: 'Networks' },
      { to: '/devices', label: 'Devices' },
      { to: '/members', label: 'Members' },
      { to: '/settings', label: 'Settings' },
    )
  }
  if (me.value?.is_superuser) {
    items.push({ to: '/admin/plans', label: 'Admin: Plans' }, { to: '/admin/controllers', label: 'Admin: Controllers' })
  }
  if (me.value && !me.value.org && !me.value.is_superuser) {
    items.push({ to: '/finish-signup', label: 'Finish signup' })
  }
  return items
})

const isPublic = computed(() => ['/login', '/signup', '/invite'].some(p => route.path.startsWith(p)))
const isVerify = computed(() => route.path.startsWith('/verify-email'))

onMounted(async () => {
  if (isPublic.value || isVerify.value) return
  const m = await refresh()
  if (!m) {
    await navigateTo(`/login?next=${encodeURIComponent(route.fullPath)}`)
  }
})
</script>

<template>
  <div v-if="!isPublic && !isVerify">
    <nav v-if="me" class="top">
      <strong>BackOne Retail</strong>
      <NuxtLink v-for="n in nav" :key="n.to" :to="n.to">{{ n.label }}</NuxtLink>
      <span style="margin-left:auto;font-size:14px">{{ me.user.email }}</span>
      <VersionTag />
      <button class="ghost" @click="logout">Log out</button>
    </nav>
    <div v-if="me && me.org" class="wrap" style="padding-top:0">
      <small v-for="(limit, key) in me.usage" :key="key" class="badge" style="margin-right:8px">
        {{ key }} {{ limit.used }}/{{ limit.limit }}<template v-if="limit.reached"> (limit reached)</template>
      </small>
    </div>
  </div>
  <NuxtPage />
  <footer class="foot"><VersionTag /></footer>
</template>
