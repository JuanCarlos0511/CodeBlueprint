// React + TSX frontend: v1 never reads .tsx files.
import { useState } from 'react';
import { formatDate } from '@acme/shared';

type Tab = 'today' | 'history';

export default function App(): JSX.Element {
  const [tab, setTab] = useState<Tab>('today');
  return <Header tab={tab} onChange={setTab} />;
}

function Header({ tab, onChange }: { tab: Tab; onChange: (t: Tab) => void }) {
  return (
    <header>
      <button onClick={() => onChange('today')}>Today</button>
      <span>
        {tab} · {formatDate(new Date())}
      </span>
    </header>
  );
}
