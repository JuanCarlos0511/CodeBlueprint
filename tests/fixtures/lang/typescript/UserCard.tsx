// TSX: v1 never reads .tsx files. Traps: function and arrow components, a
// custom hook, a class component, and JSX callbacks that are not symbols.
import { Component, type FC, type ReactNode, useEffect, useState } from 'react';
import type { User } from './user.entity';

export interface UserCardProps {
  user: User;
  onSelect?: (id: string) => void;
}

type Status = 'idle' | 'loading' | 'error';

export function UserCard({ user, onSelect }: UserCardProps): JSX.Element {
  const handleClick = () => onSelect?.(user.id);
  return (
    <div className="card" onClick={handleClick}>
      {user.name}
    </div>
  );
}

export const UserList: FC<{ users: User[] }> = ({ users }) => {
  if (users.length === 0) {
    return <p>No users</p>;
  }
  return (
    <ul>
      {users.map((u) => (
        <li key={u.id}>
          <UserCard user={u} />
        </li>
      ))}
    </ul>
  );
};

export function useUsers(url: string): { users: User[]; status: Status } {
  const [users, setUsers] = useState<User[]>([]);
  const [status, setStatus] = useState<Status>('idle');
  useEffect(() => {
    setStatus('loading');
    fetch(url)
      .then((res) => res.json())
      .then(setUsers)
      .catch(() => setStatus('error'));
  }, [url]);
  return { users, status };
}

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true };
  }

  render(): ReactNode {
    return this.state.failed ? <p>Something went wrong</p> : this.props.children;
  }
}
