; TypeScript, TSX and JavaScript (parsed with the TSX grammar, ADR-0006).
; The captures are documented in engine.py; the rules, in tests/fixtures/README.md.

; ---------------------------------------------------------------- Types

(class_declaration
  "class" @signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  (class_heritage)? @signature) @definition.class

(abstract_class_declaration
  "class" @signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  (class_heritage)? @signature) @definition.class

(interface_declaration
  "interface" @signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  (extends_type_clause)? @signature) @definition.interface

(type_alias_declaration
  "type" @signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  "=" @signature
  value: (_) @signature) @definition.type

(enum_declaration
  "enum" @signature
  name: (_) @name @signature) @definition.enum

; ---------------------------------------------------------------- Functions

(function_declaration
  name: (_) @name @signature
  type_parameters: (_)? @signature
  parameters: (_) @signature
  return_type: (_)? @signature) @definition.function

(generator_function_declaration
  name: (_) @name @signature
  type_parameters: (_)? @signature
  parameters: (_) @signature
  return_type: (_)? @signature) @definition.function

; Overloads and "declare function".
(function_signature
  name: (_) @name @signature
  type_parameters: (_)? @signature
  parameters: (_) @signature
  return_type: (_)? @signature) @definition.function

; const f = (x) => ..., const f = x => ..., const f = function (x) { ... }
; Only function nodes have a "parameters" or "parameter" field here.
(variable_declarator
  name: (identifier) @name @signature
  value: (_
    type_parameters: (_)? @signature.tight
    [
      parameters: (formal_parameters) @signature.tight
      parameter: (_) @signature.parameter
    ]
    return_type: (_)? @signature)) @definition.function

; const Button = React.forwardRef((props, ref) => ...), memo(function Card() {}),
; memo(forwardRef(...)). Functions passed to any other call are callbacks.
((variable_declarator
  name: (identifier) @name @signature
  value: (call_expression
    function: [
      (identifier) @_wrapper
      (member_expression property: (_) @_wrapper)
    ]
    arguments: (arguments
      .
      [
        (_
          type_parameters: (_)? @signature.tight
          [
            parameters: (formal_parameters) @signature.tight
            parameter: (_) @signature.parameter
          ]
          return_type: (_)? @signature)
        (call_expression
          arguments: (arguments
            .
            (_
              type_parameters: (_)? @signature.tight
              [
                parameters: (formal_parameters) @signature.tight
                parameter: (_) @signature.parameter
              ]
              return_type: (_)? @signature)))
      ]))) @definition.function
  (#any-of? @_wrapper "forwardRef" "memo"))

; ---------------------------------------------------------------- Members

(class_body
  [
    (method_definition
      ["get" "set"]? @signature
      name: (_) @name @signature
      "?"? @signature
      type_parameters: (_)? @signature
      parameters: (_) @signature
      return_type: (_)? @signature)
    (method_signature
      ["get" "set"]? @signature
      name: (_) @name @signature
      "?"? @signature
      type_parameters: (_)? @signature
      parameters: (_) @signature
      return_type: (_)? @signature)
    (abstract_method_signature
      ["get" "set"]? @signature
      name: (_) @name @signature
      "?"? @signature
      type_parameters: (_)? @signature
      parameters: (_) @signature
      return_type: (_)? @signature)
  ] @definition.method)

(interface_body
  (method_signature
    ["get" "set"]? @signature
    name: (_) @name @signature
    "?"? @signature
    type_parameters: (_)? @signature
    parameters: (_) @signature
    return_type: (_)? @signature) @definition.method)

; save = async (request) => { ... }
(class_body
  (public_field_definition
    name: (_) @name @signature
    value: (_
      type_parameters: (_)? @signature.tight
      [
        parameters: (formal_parameters) @signature.tight
        parameter: (_) @signature.parameter
      ]
      return_type: (_)? @signature)) @definition.method)

(class_body
  (public_field_definition
    name: (_) @name @signature
    ["?" "!"]? @signature
    type: (_)? @signature) @definition.field)

(interface_body
  (property_signature
    name: (_) @name @signature
    "?"? @signature
    type: (_)? @signature) @definition.field)

(enum_body
  name: (_) @name @signature @definition.field)

(enum_body
  (enum_assignment
    name: (_) @name @signature) @definition.field)

; ---------------------------------------------------------------- Scopes

(internal_module
  name: (_) @name) @scope.namespace

; "module Foo {}", the old spelling; declare module "x" {} has a string name.
(module
  name: [(identifier) (nested_identifier)] @name) @scope.namespace

[
  (arrow_function)
  (function_expression)
  (generator_function)
  (class) ; class expressions
  (class_static_block)
] @scope.local

(object
  (method_definition) @scope.local)
