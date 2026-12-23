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

; Class attributes. Module-level assignments match too; the engine drops them
; because a field needs a type around it.
(assignment
  left: (identifier) @name @signature
  ":"? @signature
  type: (_)? @signature) @definition.field

; a, b = 1, 2
(assignment
  left: [
    (pattern_list (identifier) @name @signature)
    (tuple_pattern (identifier) @name @signature)
    (list_pattern (identifier) @name @signature)
  ]) @definition.field
