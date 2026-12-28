// Shared TypeScript library without a framework.
export function formatDate(date: Date, locale = 'es-MX'): string {
  return date.toLocaleDateString(locale);
}

export const pad = (n: number, width = 2): string => String(n).padStart(width, '0');

export const currency = new Intl.NumberFormat('es-MX', { style: 'currency', currency: 'MXN' });
