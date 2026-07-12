/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_PUSHRELAY_BASE_URL: string;
  readonly VITE_PUSHRELAY_PUBLISHABLE_KEY: string;
}
interface ImportMeta {
  readonly env: ImportMetaEnv;
}
