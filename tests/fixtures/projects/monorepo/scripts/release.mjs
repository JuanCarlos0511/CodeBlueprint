// Release helper (ES module). The only file v1 reads in this monorepo, because
// the root package.json has no framework and v1 picks one parser for the repo.
import { execSync } from 'node:child_process';

export function currentVersion() {
  return execSync('git describe --tags').toString().trim();
}

export const bump = (version, part = 'patch') => {
  const [major, minor, patch] = version.split('.').map(Number);
  if (part === 'major') return `${major + 1}.0.0`;
  if (part === 'minor') return `${major}.${minor + 1}.0`;
  return `${major}.${minor}.${patch + 1}`;
};
