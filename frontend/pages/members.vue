<script setup lang="ts">
interface Member { id: number; email: string; name: string; role: string; email_verified: boolean }
interface Invite { id: number; email: string; role: string; expires_at: string }
const { api } = useApi()
const { me } = useSession()
const members = ref<Member[]>([])
const invites = ref<Invite[]>([])
const email = ref('')
const role = ref('member')
const error = ref('')
const canWrite = computed(() => !!me.value?.capabilities.can_write)
const canManageAdmins = computed(() => !!me.value?.capabilities.can_manage_admins)

async function load() {
  members.value = (await api<{ members: Member[] }>('/api/members/')).members
  if (canWrite.value) invites.value = (await api<{ invites: Invite[] }>('/api/members/invites/')).invites
}

async function setRole(m: Member, newRole: string) {
  error.value = ''
  try {
    await api(`/api/members/${m.id}/role/`, { method: 'PUT', body: { role: newRole } })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'role_failed'
  }
}

async function removeMember(m: Member) {
  if (!confirm(`Remove ${m.email} from the organization?`)) return
  try {
    await api(`/api/members/${m.id}/`, { method: 'DELETE' })
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'delete_failed'
  }
}

async function invite() {
  error.value = ''
  try {
    await api('/api/members/invites/', { method: 'POST', body: { email: email.value, role: role.value } })
    email.value = ''
    await load()
  } catch (e: unknown) {
    error.value = (e as { code?: string }).code || 'invite_failed'
  }
}

async function revokeInvite(i: Invite) {
  await api(`/api/members/invites/${i.id}/`, { method: 'DELETE' })
  await load()
}

onMounted(load)
</script>

<template>
  <div class="wrap">
    <h1>Members</h1>
    <p v-if="error" class="err">{{ error }}</p>
    <div class="card">
      <table>
        <thead><tr><th>Email</th><th>Name</th><th>Role</th><th>Verified</th><th v-if="canManageAdmins"></th></tr></thead>
        <tbody>
          <tr v-for="m in members" :key="m.id">
            <td>{{ m.email }}</td>
            <td>{{ m.name }}</td>
            <td>
              <select v-if="canManageAdmins" :value="m.role" @change="setRole(m, ($event.target as HTMLSelectElement).value)">
                <option value="member">member</option>
                <option value="admin">admin</option>
                <option value="owner">owner</option>
              </select>
              <span v-else>{{ m.role }}</span>
            </td>
            <td>{{ m.email_verified ? 'yes' : 'no' }}</td>
            <td v-if="canManageAdmins"><button class="danger" type="button" @click="removeMember(m)">Remove</button></td>
          </tr>
        </tbody>
      </table>
    </div>
    <form v-if="canWrite" class="card" @submit.prevent="invite">
      <h2>Invite</h2>
      <div class="row">
        <div><label>Email</label><input v-model="email" type="email" required></div>
        <div><label>Role</label>
          <select v-model="role"><option value="member">member</option><option value="admin">admin</option></select>
        </div>
        <div><button type="submit" :disabled="!!me?.capabilities.limits?.users.reached">Send invite</button></div>
      </div>
      <p v-if="me?.capabilities.limits?.users.reached" class="err">limit reached ({{ me.capabilities.limits.users.used }}/{{ me.capabilities.limits.users.limit }})</p>
    </form>
    <div v-if="invites.length" class="card">
      <h2>Pending invites</h2>
      <table>
        <tbody>
          <tr v-for="i in invites" :key="i.id">
            <td>{{ i.email }}</td><td>{{ i.role }}</td><td>expires {{ i.expires_at }}</td>
            <td><button class="ghost" type="button" @click="revokeInvite(i)">Revoke</button></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>
