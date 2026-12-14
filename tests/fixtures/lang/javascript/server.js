// Express-style CommonJS. Traps: a parenthesized expression assigned to a const
// (the v1 arrow regex crosses lines from there), class methods, and route
// callbacks that must not become symbols.
const express = require('express');

const app = express();
const PORT = (process.env.PORT || 3000) * 1;

function authMiddleware(req, res, next) {
  if (!req.headers.authorization) {
    return res.status(401).end();
  }
  next();
}

async function loadUser(id) {
  const rows = await db.query('SELECT * FROM users WHERE id = $1', [id]);
  return rows[0];
}

const formatUser = (user) => ({ id: user.id, name: user.name });

const listUsers = async (req, res) => {
  const users = await db.query('SELECT * FROM users');
  res.json(users.map((u) => formatUser(u)));
};

class UserCache {
  constructor(ttl) {
    this.ttl = ttl;
    this.items = new Map();
  }

  get(id) {
    return this.items.get(id);
  }

  set(id, user) {
    this.items.set(id, user);
  }
}

app.get('/users', authMiddleware, listUsers);
app.get('/users/:id', async (req, res) => {
  const user = await loadUser(req.params.id);
  res.json(formatUser(user));
});

app.listen(PORT, () => console.log(`listening on ${PORT}`));

module.exports = { app, loadUser, UserCache };
