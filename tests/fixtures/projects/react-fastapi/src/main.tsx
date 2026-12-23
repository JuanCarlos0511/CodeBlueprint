// React + Vite entry point. The root package.json depends on React, so v1
// discards its vanilla JS parser and reports "unknown" for the whole repo.
import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { fetchMetrics, type Metric } from './api/client';

export function Dashboard(): JSX.Element {
  const [metrics, setMetrics] = useState<Metric[]>([]);
  useEffect(() => {
    fetchMetrics().then(setMetrics);
  }, []);
  return (
    <ul>
      {metrics.map((m) => (
        <li key={m.name}>
          {m.name}: {m.value}
        </li>
      ))}
    </ul>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Dashboard />
  </StrictMode>,
);
