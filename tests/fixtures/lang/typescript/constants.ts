// Exported constants. Traps: every way to export a name, values that are never
// shown, call chains cut by line breaks, destructuring, a name that is only
// re-exported, and variables that stay private.
import { z } from 'zod';
import { createClient, createRouter, createStore, type Session } from './lib';

export const MAX_RETRIES = 3;
export const API_KEY = 'not-a-real-key';
export const LOCALES = ['es', 'en'] as const;
export const defaults: RequestInit = { headers: { token: 'not-a-real-token' } };

export const userSchema = z
  .object({ email: z.string().email(), password: z.string() }) // comment
  .strict();
export const sessions = new Map<string, Session>();
export const started = Date.now();
export const greeting = ['hello', 'world'].join(' ');
export const client = globalThis.client ?? createClient({ key: API_KEY });

export const { parse, safeParse: check, ...others } = userSchema;
export const [first, second = 'en'] = LOCALES;
export const { data: { user }, pages: [page, { size = total }] = [] } = client;

export let attempts: number,
  total = 0;
export declare const VERSION: string;

const router = createRouter();
const store = createStore<Session>()({ persist: true });
const limits = { upload: 10 };
const cache = new Map();

if (limits.upload > 5) {
  const store = 'local to this block';
  cache.set('store', store);
}

export default router;
export { store, limits as quotas };
export { cache } from './cache';
