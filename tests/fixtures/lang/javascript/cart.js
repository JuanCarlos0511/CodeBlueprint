// JavaScript without annotations. Traps: arrow functions with a bare parameter,
// class fields, private names, generators, a function inside a module-level
// block, and functions assigned to properties, which are not symbols.
'use strict';

const double = n => n * 2;

var legacy = function (a, b) {
  return a + b;
};

function* range(start, end) {
  for (let i = start; i < end; i++) yield i;
}

class Cart extends Map {
  static currency = 'EUR';
  #items = [];

  addItem = item => {
    this.#items.push(item);
  };

  get total() {
    return this.#items.length;
  }
}

const handlers = {
  open() {
    function focus() {}
    focus();
  },
  close: () => {},
};

if (process.env.DEBUG) {
  function debug(message) {
    console.log(message);
  }
}

exports.checkout = async function (cart) {
  return cart.total;
};

module.exports.helpers = { double, legacy, range, handlers };
