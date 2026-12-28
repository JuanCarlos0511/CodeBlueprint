// CommonJS exports of constants. Traps: an object that hangs from the exports
// does not export the names inside it, and a local variable can have the name of
// a module-level one.
const { Pool } = require('pg');

const pool = new Pool({ connectionString: process.env.DATABASE_URL });
const PAGE_SIZE = 50;
const statements = { users: 'SELECT * FROM users' };
const columns = ['id', 'name'];

function close() {
  const pool = 'local';
  return columns.concat(pool);
}

module.exports = pool;
module.exports.pageSize = PAGE_SIZE;
exports.statements = statements;
module.exports.helpers = { columns, close };
