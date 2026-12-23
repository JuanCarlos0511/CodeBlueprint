// Symbols of TypeScript and JavaScript files according to the TypeScript
// compiler: the rules of tests/fixtures/README.md applied to its own syntax tree.
//
// This is the referee of the engine (benchmark B1), so it must stay independent
// of src/codeblueprint: no shared code, no tree-sitter.
//
// stdin: one file path per line.
// stdout: for each file, one line of JSON: an array of symbols
//   {kind, name, container, line, signature}, or null if it has syntax errors.
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const Kind = ts.SyntaxKind;
const REACT_WRAPPERS = new Set(['forwardRef', 'memo']);
const SCRIPT_KINDS = {
  '.ts': ts.ScriptKind.TS,
  '.mts': ts.ScriptKind.TS,
  '.cts': ts.ScriptKind.TS,
  '.tsx': ts.ScriptKind.TSX,
};

function symbolsOf(fileName) {
  const text = fs.readFileSync(fileName, 'utf8');
  const scriptKind = SCRIPT_KINDS[path.extname(fileName)] ?? ts.ScriptKind.JSX;
  const file = ts.createSourceFile(fileName, text, ts.ScriptTarget.ESNext, true, scriptKind);
  if (file.parseDiagnostics.length > 0) return null;

  const symbols = [];
  const start = (node) => node.getStart(file);
  const textOf = (node) => node.getText(file);
  const isFunction = (node) =>
    node?.kind === Kind.ArrowFunction || node?.kind === Kind.FunctionExpression;

  function add(kind, name, position, container, signature) {
    const line = file.getLineAndCharacterOfPosition(position).line + 1;
    symbols.push({ kind, name, container, line, signature });
  }

  /** Tokens under a node, in order. JSDoc comments are nodes too: skip them. */
  function tokens(node, found = []) {
    if (node.kind >= Kind.FirstJSDocNode && node.kind <= Kind.LastJSDocNode) return found;
    const children = node.getChildren(file);
    if (children.length > 0) {
      for (const child of children) tokens(child, found);
    } else if (node.getEnd() > start(node)) {
      found.push(node);
    }
    return found;
  }

  /** Where the first token of this kind starts, such as the "class" keyword. */
  function tokenStart(node, kind) {
    return start(tokens(node).find((token) => token.kind === kind));
  }

  /** The tokens of a node between two positions, as one normalised line. */
  function signature(node, from, until) {
    const kept = tokens(node).filter((t) => start(t) >= from && t.getEnd() <= until);
    let line = '';
    kept.forEach((token, i) => {
      const value = textOf(token);
      const next = kept[i + 1] && textOf(kept[i + 1]);
      if (value === ',' && (next === ')' || next === ']')) return;
      const spaced = i > 0 && kept[i - 1].getEnd() !== start(token);
      if (spaced && !/[(\[]$/.test(line) && ![')', ']', ','].includes(value)) line += ' ';
      line += value.includes('\n') ? value.split(/\s+/).join(' ') : value;
    });
    return line.replace(/[;,\s]+$/, '');
  }

  const header = (node, from) => signature(node, from, node.body ? start(node.body) : node.getEnd());

  /** name(params): type, for a function stored under that name. */
  function storedFunction(name, fn) {
    const open = fn
      .getChildren(file)
      .find((child) => child.kind === Kind.LessThanToken || child.kind === Kind.OpenParenToken);
    if (!open) return `${textOf(name)}(${textOf(fn.parameters[0])})`; // x => ...
    const end = fn.equalsGreaterThanToken ?? fn.body;
    return textOf(name) + signature(fn, start(open), start(end));
  }

  function addMember(member, container) {
    const { kind, name } = member;
    if (kind === Kind.Constructor) {
      const from = tokenStart(member, Kind.ConstructorKeyword);
      add('method', 'constructor', from, container, header(member, from));
    } else if (kind === Kind.MethodDeclaration || kind === Kind.MethodSignature) {
      add('method', textOf(name), start(name), container, header(member, start(name)));
    } else if (kind === Kind.GetAccessor || kind === Kind.SetAccessor) {
      const prefix = kind === Kind.GetAccessor ? 'get ' : 'set ';
      add('method', textOf(name), start(name), container, prefix + header(member, start(name)));
    } else if (kind === Kind.EnumMember) {
      add('field', textOf(name), start(name), container, textOf(name));
    } else if (kind === Kind.PropertyDeclaration || kind === Kind.PropertySignature) {
      if (isFunction(member.initializer)) {
        const line = storedFunction(name, member.initializer);
        add('method', textOf(name), start(name), container, line);
      } else {
        const last = member.type ?? member.exclamationToken ?? member.questionToken ?? name;
        const line = signature(member, start(name), last.getEnd());
        add('field', textOf(name), start(name), container, line);
      }
    }
  }

  function addType(kind, keyword, node, container) {
    const from = tokenStart(node, keyword);
    const until = node.members && kind !== 'enum' ? node.members.pos - 1 : node.getEnd();
    const line = kind === 'enum' ? `enum ${textOf(node.name)}` : signature(node, from, until);
    add(kind, textOf(node.name), start(node.name), container, line);
    for (const member of node.members ?? []) addMember(member, dotted(container, node.name));
  }

  const dotted = (container, name) => (container ? `${container}.${textOf(name)}` : textOf(name));

  /** The function a top-level variable holds, looking through forwardRef and memo. */
  function heldFunction(value) {
    if (value?.kind === Kind.CallExpression) {
      const callee = value.expression.name ?? value.expression;
      if (!REACT_WRAPPERS.has(textOf(callee))) return undefined;
      const [first] = value.arguments;
      value = first?.kind === Kind.CallExpression ? first.arguments[0] : first;
    }
    return isFunction(value) ? value : undefined;
  }

  function visit(node, container) {
    switch (node.kind) {
      case Kind.ClassDeclaration:
        if (node.name) addType('class', Kind.ClassKeyword, node, container);
        return;
      case Kind.InterfaceDeclaration:
        addType('interface', Kind.InterfaceKeyword, node, container);
        return;
      case Kind.EnumDeclaration:
        addType('enum', Kind.EnumKeyword, node, container);
        return;
      case Kind.TypeAliasDeclaration:
        addType('type', Kind.TypeKeyword, node, container);
        return;
      case Kind.FunctionDeclaration:
        if (node.name) {
          const from = start(node.name);
          add('function', textOf(node.name), from, container, header(node, from));
        }
        return;
      case Kind.VariableDeclaration: {
        const fn = heldFunction(node.initializer);
        if (fn && node.name.kind === Kind.Identifier) {
          const line = storedFunction(node.name, fn);
          add('function', textOf(node.name), start(node.name), container, line);
        }
        return;
      }
      case Kind.ModuleDeclaration: {
        const transparent =
          node.name.kind === Kind.StringLiteral ||
          (node.flags & ts.NodeFlags.GlobalAugmentation) !== 0;
        if (node.body) visit(node.body, transparent ? container : dotted(container, node.name));
        return;
      }
      default:
        // Blocks, if, try...: look inside. Expressions only hold callbacks.
        if (!ts.isExpression(node)) ts.forEachChild(node, (child) => void visit(child, container));
    }
  }

  visit(file, null);
  return symbols.sort((a, b) => a.line - b.line);
}

for (const fileName of fs.readFileSync(0, 'utf8').split('\n').filter(Boolean)) {
  console.log(JSON.stringify(symbolsOf(fileName)));
}
