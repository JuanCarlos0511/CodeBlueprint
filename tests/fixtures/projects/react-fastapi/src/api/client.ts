export interface Metric {
  name: string;
  value: number;
}

const BASE_URL = import.meta.env.VITE_API_URL ?? '/api';

export async function fetchMetrics(): Promise<Metric[]> {
  const res = await fetch(`${BASE_URL}/metrics`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

export class TelemetryClient {
  constructor(private readonly baseUrl: string = BASE_URL) {}

  async send(event: string, payload: Record<string, unknown> = {}): Promise<void> {
    await fetch(`${this.baseUrl}/events`, {
      method: 'POST',
      body: JSON.stringify({ event, payload }),
    });
  }
}
