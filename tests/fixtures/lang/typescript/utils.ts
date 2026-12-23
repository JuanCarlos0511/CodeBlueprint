// Plain TypeScript (no framework). Traps: overloads, generics with constraints,
// multi-line arrow functions, a default export, and callbacks or object-literal
// methods that must not become symbols.
export function parse(input: string): number;
export function parse(input: number): string;
export function parse(input: string | number): string | number {
  return typeof input === 'string' ? Number(input) : String(input);
}

export function groupBy<T, K extends keyof T>(
  items: readonly T[],
  key: K,
): Map<T[K], T[]> {
  const out = new Map<T[K], T[]>();
  items.forEach((item) => {
    const bucket = out.get(item[key]) ?? [];
    bucket.push(item);
    out.set(item[key], bucket);
  });
  return out;
}

export const sleep = (ms: number): Promise<void> =>
  new Promise((resolve) => setTimeout(resolve, ms));

export const retry = async <T>(
  fn: () => Promise<T>,
  attempts = 3,
): Promise<T> => {
  let lastError: unknown;
  for (let i = 0; i < attempts; i++) {
    try {
      return await fn();
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError;
};

export const config = {
  baseUrl: '/api',
  timeout(ms: number) {
    return ms * 2;
  },
};

export default function createClient(baseUrl: string = config.baseUrl) {
  return { baseUrl };
}
