import type { ApiError } from '~/composables/useApi'

export interface Capabilities {
  is_superuser: boolean
  can_write: boolean
  can_manage_admins: boolean
  can_change_plan: boolean
  can_delete_org: boolean
  can_manage_plans: boolean
  can_manage_controllers: boolean
  denials: Record<string, string>
  limits?: Record<string, { used: number; limit: number; reached: boolean }>
}

export interface Me {
  user: { id: number; email: string; name: string; role: string; is_superuser: boolean; org_id: number | null; email_verified: boolean }
  org: { id: number; name: string } | null
  role: string
  is_superuser: boolean
  capabilities: Capabilities
  plan?: { id: number; name: string; display_price: string; limits: Record<string, number> }
  usage?: Record<string, { used: number; limit: number; reached: boolean }>
}

export function useSession() {
  const me = useState<Me | null>('me', () => null)
  const loading = useState<boolean>('me-loading', () => false)
  const { api } = useApi()

  async function refresh(): Promise<Me | null> {
    loading.value = true
    try {
      me.value = await api<Me>('/api/me/')
    } catch (e: unknown) {
      const err = e as ApiError
      if (err.status === 401) me.value = null
    } finally {
      loading.value = false
    }
    return me.value
  }

  async function logout() {
    await api('/logout/', { method: 'POST' })
    me.value = null
    await navigateTo('/login')
  }

  return { me, loading, refresh, logout }
}

export function errorText(e: unknown): string {
  const err = e as ApiError
  return err?.code || err?.message || 'request_failed'
}
