export default defineNuxtConfig({
  ssr: false,
  devtools: { enabled: false },
  compatibilityDate: '2025-01-01',
  css: ['~/assets/app.css'],
  runtimeConfig: {
    public: {
      apiBase: process.env.NUXT_PUBLIC_API_BASE || '',
      appVersion: process.env.APP_VERSION || 'dev',
      gitCommit: process.env.GIT_COMMIT || 'unknown',
    },
  },
})
