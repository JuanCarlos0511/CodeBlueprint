; Python. The captures are documented in engine.py; the rules, in
; tests/fixtures/README.md.

(class_definition
  "class" @signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  superclasses: (_)? @signature) @definition.class

; type Pair[T] = tuple[T, T]
(type_alias_statement
  "type" @signature
  left: (type
    [
      (identifier) @name
      (generic_type . (identifier) @name)
    ]) @signature
  "=" @signature
  right: (_) @signature) @definition.type

(function_definition
  name: (_) @name @signature
  type_parameters: (_)? @signature
  parameters: (_) @signature
  "->"? @signature
  return_type: (_)? @signature) @definition.function

; ---------------------------------------------------------------- Variables

; a: A = 1, b = c(...)
(expression_statement
  (assignment
    left: (identifier) @name @signature
    ":"? @signature
    type: (_)? @signature
    right: [
      (call) @signature.call
      (parenthesized_expression (call) @signature.call)
    ]?) @definition.variable)

; Names that share a value: a = b = 1 and a, (b, *c) = d
(assignment
  left: (identifier) @name @signature) @definition.variable

(assignment
  left: [
    (pattern_list)
    (tuple_pattern)
    (list_pattern)
  ] @names) @definition.variable

; Python has no "export": by convention, only names that start with "_" are private.
; Targets nest, so these match at any depth. Other names that they reach, such as the
; ones of a loop, do no harm: an export only counts if a variable has that name.
((assignment left: (identifier) @export)
  (#not-match? @export "^_"))

([
  (pattern_list (identifier) @export)
  (tuple_pattern (identifier) @export)
  (list_pattern (identifier) @export)
  (list_splat_pattern (identifier) @export)
]
  (#not-match? @export "^_"))

; if __name__ == "__main__": what it assigns does not exist on import.
((_
  condition: (comparison_operator
    (identifier) @_name
    "=="
    (string) @_main)
  consequence: (block) @scope.block)
  (#eq? @_name "__name__")
  (#any-of? @_main "\"__main__\"" "'__main__'"))
