/// <reference types="vite/client" />
interface ImportMetaEnv { readonly VITE_API_MODE?: 'fixture' | 'live' }
interface ImportMeta { readonly env: ImportMetaEnv }
