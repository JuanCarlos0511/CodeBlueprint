# CodeBlueprint v2: plan de trabajo

Objetivo: convertir CodeBlueprint en un **servidor MCP multilenguaje** que Claude Code, Codex y Gemini CLI puedan consultar para entender un repositorio sin leer todo el código, publicado en PyPI y con métricas que lo respalden.

---

## 1. Diagnóstico de la versión actual (v1)

### Cómo funciona hoy

1. `main.py` carga `syntax_rules.txt`.
2. `EnvironmentDetector` recorre los parsers ordenados por prioridad (frameworks 10–20, vanilla 1) y se queda con **el primero** que coincide en la raíz del proyecto.
3. `build_folder_tree()` arma el árbol completo de carpetas.
4. `collect_files()` junta los archivos con las extensiones de **ese único parser**, y `extract_functions()` aplica regex a cada uno.
5. Todo se serializa a JSON (`ProjectSkeleton`).

Los patrones Strategy (`BaseParser`), Registry (`@register_parser`) y Chain of Responsibility (`EnvironmentDetector`) están bien aplicados. El problema no es la arquitectura de clases, es el **modelo de detección** y el **motor de extracción**.

### Resultados medidos (13 dic 2026)

| Proyecto | Detectó | Archivos con funciones | Funciones | Realidad |
|---|---|---|---|---|
| presencia (monorepo) | JavaScript/vanilla | 10 (solo `.mjs`/`.js`) | 82 | 316 archivos `.ts`/`.tsx` y 132 `.dart` ignorados |
| presencia/frontend-coord (React) | unknown | 0 | 0 | proyecto React + TS completo |
| presencia/backend (Fastify) | unknown | 0 | 0 | backend Fastify + TS completo |
| tivotreact (React + FastAPI) | unknown | 0 | 0 | 144 `.ts`/`.tsx`, 47 `.py` |
| tivotreact/telemetry-backend | Python/FastAPI | 26 | 93 | ✅ funciona |
| CodeBlueprint | Python/vanilla | 20 | 103 | ✅ funciona |

### Problemas encontrados

| # | Problema | Dónde | Efecto |
|---|---|---|---|
| 1 | Un solo parser por proyecto, elegido en la raíz | `core/detector.py` | Los monorepos y los proyectos con varios lenguajes se analizan a medias o nada. |
| 2 | Detección por exclusión: el parser vanilla se descarta si hay React, Next, Vue, Fastify… pero no existe parser para ellos | `languages/javascript/vanilla_parser.py` (`_FRAMEWORK_INDICATORS`) | Cualquier framework no soportado da `unknown` y 0 funciones. |
| 3 | TypeScript solo se procesa con NestJS, y nunca `.tsx` | `nestjs_parser.py`, `vanilla_parser.py` | El stack más común del mercado no está cubierto. |
| 4 | Las regex usan `re.DOTALL` con `\(.*?\)`, que cruza líneas | `core/base_parser.py` (`apply_regex`) | Falsos positivos y negativos. Prueba con el regex de NestJS: detecta `if`, `for`, `doIt`, `tick` y **se salta** `findAll()`. |
| 5 | `syntax_rules.txt` se carga pero ningún parser lo usa; cada parser repite sus regex en código | `main.py:113`, parsers | La documentación (`EXTENDING.md`, paso 1) describe un mecanismo que no existe. |
| 6 | Código duplicado entre parsers (Express copia el de vanilla) | `express_parser.py` | Cada lenguaje nuevo cuesta ~150–200 líneas. |
| 7 | `collect_files()` usa `rglob("*")` y filtra después: entra a `node_modules` | `utils/file_system.py` | Lento en repos grandes. |
| 8 | El árbol de carpetas no respeta `.gitignore` y no tiene límite de profundidad | `utils/file_system.py` | En presencia son 1,550 nodos: el árbol pesa más que las firmas. |
| 9 | Número de línea calculado recorriendo todas las líneas por cada match | `apply_regex` | Cuadrático en archivos grandes (se arregla con `bisect`). |
| 10 | Solo nombre + tipo de retorno: sin parámetros, sin clase contenedora, sin clases/interfaces/tipos | `core/models.py` | El agente no sabe a qué clase pertenece un método ni cómo llamarlo. |
| 11 | Sin tests, sin CI, sin LICENSE; el paquete se llama `skeletonizer` y el repo CodeBlueprint; no hay comando instalable | raíz | No se puede publicar ni recibir contribuciones. |
| 12 | Números de línea corridos: con `MULTILINE \| DOTALL`, el `^\s*` (Python) y `^\s+` (NestJS) empiezan el match en la línea en blanco anterior; FastAPI reporta la línea del decorador | `apply_regex`, parsers | Encontrado al medir la línea base (F0): solo 47% de las líneas de Python y 0% de los métodos NestJS de los fixtures son exactas. |

---

## 2. Arquitectura propuesta

### Decisión principal: regex → tree-sitter

| Opción | Precisión | Lenguajes | Costo de agregar uno | Veredicto |
|---|---|---|---|---|
| Regex (v1) | Baja (ver #4) | 6 | Clase de ~150 líneas | Descartar |
| `ast` de Python por lenguaje | Exacta | Solo Python | Un parser distinto por lenguaje | Descartar |
| LSP (language servers) | Exacta, con tipos | Muchos | Instalar un servidor por lenguaje; arranque lento | Futuro, opcional |
| universal-ctags | Media | 100+ | Ninguno | Binario externo; firmas pobres |
| **tree-sitter + queries** | **Alta** | 100+ gramáticas | **Un archivo `.scm` de ~20–40 líneas + fixtures** | ✅ **Elegida** |

Prueba hecha el 13 dic 2026 con `tree-sitter` 0.27 y `tree-sitter-typescript` 0.23.2 sobre el mismo fragmento que rompe la regex de NestJS: extrajo exactamente `UsersService`, `findAll(): Promise<User[]>`, `findOne(id: string): User | undefined` y `getUser(id: string): Promise<User>`, sin falsos positivos.

**Gramáticas:** usar los paquetes oficiales por lenguaje en PyPI (`tree-sitter-typescript`, `tree-sitter-python`, `tree-sitter-dart`…), que traen binarios precompilados. **No** usar `tree-sitter-language-pack` 2.x: descarga gramáticas en tiempo de ejecución (riesgo de cadena de suministro y no funciona sin internet).

**Costo:** se pierde "cero dependencias". A cambio, el servidor MCP ya requiere dependencias, y la propiedad que importa al usuario se mantiene: **solo lectura, sin red, sin ejecutar código del repo.**

### Tres capas

```
            ┌──────────────────────────────────────────────┐
 archivos → │ 1. Descubrimiento                            │  git ls-files / os.walk con poda,
            │    lenguaje POR ARCHIVO (extensión, shebang) │  .gitignore, límites de tamaño
            └──────────────────────────────────────────────┘
                              │
            ┌──────────────────────────────────────────────┐
            │ 2. Language packs (datos, no código)         │  gramática + queries/<lang>.scm
            │    → Symbol uniforme                         │  + normalizador común
            └──────────────────────────────────────────────┘
                              │
            ┌──────────────────────────────────────────────┐
            │ 3. Framework enrichers (aditivos)            │  detección POR PAQUETE (manifest
            │    rutas HTTP, componentes, controladores    │  más cercano); varios a la vez
            └──────────────────────────────────────────────┘
                              │
                 Índice en memoria (cache por mtime) → CLI (texto/JSON) y servidor MCP
```

Cambios de fondo respecto a v1:
- El lenguaje se decide **por archivo**, no por proyecto. Un monorepo con TS, Python y Dart se analiza completo.
- Los frameworks se detectan **por paquete** (el `package.json`/`pyproject.toml`/`go.mod`/`pubspec.yaml` más cercano) y **se suman**: un archivo TS puede ser de Fastify y además tener funciones normales.
- Agregar un lenguaje = dependencia de gramática + `queries/<lang>.scm` + fixtures. Es lo que `syntax_rules.txt` intentaba ser, pero bien hecho.

### Modelo de datos

> **Actualizado en F1 (contrato):** el modelo vigente está en `src/codeblueprint/models.py` y sus razones en `docs/adr/0004-symbol-model.md`: kinds normalizados más `field` y `constant` (ADR-0009), firma en todos los símbolos (los tipos conservan su palabra clave: `type Server struct`, `trait Shape`), `start_line` pasa a ser `line`, y `exported`/`doc` se posponen. El boceto de abajo queda como referencia histórica.

```python
@dataclass(frozen=True)
class Symbol:
    kind: str          # class | interface | type | enum | function | method | component | route
    name: str
    signature: str     # "findOne(id: string): User | undefined"
    container: str | None   # "UsersService"
    file: str          # ruta relativa
    start_line: int
    end_line: int
    exported: bool | None
    doc: str | None    # primera línea del docstring/JSDoc

@dataclass(frozen=True)
class Route:
    method: str        # GET, POST…
    path: str          # "/users/:id"
    handler: str       # nombre del símbolo
    framework: str
    file: str
    line: int

@dataclass(frozen=True)
class Package:
    path: str          # "presencia/backend"
    languages: list[str]
    frameworks: list[tuple[str, str]]   # [("Fastify", "4.28")]
```

### Formatos de salida

- **Texto compacto (por defecto para LLMs).** Mucho menos tokens que JSON, porque no repite claves:

  ```
  ## backend (TypeScript · Fastify 4.28)
  src/modules/sync/sync.routes.ts
    GET /sync/progress/:professorId → getProgress            :18
    fn registerSyncRoutes(app: FastifyInstance): void        :12
  src/users/users.service.ts
    class UsersService
      findAll(): Promise<User[]>                             :6
  ```
- **JSON** (`--format json`) para integraciones.
- Árbol de carpetas condensado: solo directorios con código, profundidad configurable.

### Niveles de soporte

| Nivel | Lenguajes | Qué incluye |
|---|---|---|
| **1** (queries propias, firmas completas, tests dorados) | TypeScript, TSX, JavaScript/JSX, Python, Go, Java, Rust, C#, Dart | Clases, interfaces, tipos, funciones, métodos con contenedor, parámetros y retorno |
| **2** (extra opcional `codeblueprint[extra]`) | Ruby, PHP, Kotlin, Swift, C, C++… | Nombre, tipo y línea usando la query `tags.scm` que trae cada gramática |

### Frameworks (enrichers)

| Fase | Framework | Cómo se detectan las rutas |
|---|---|---|
| 2a | Express, Fastify | `app.get('/x', handler)`, `router.post(...)`, `fastify.route({...})` |
| 2a | NestJS | `@Controller('users')` + `@Get(':id')` combinados |
| 2a | Next.js App Router | Por ruta de archivo: `app/**/page.tsx`, `app/**/route.ts` con `GET`/`POST` exportados |
| 2a | FastAPI | `@app.get`, `@router.post` (+ prefijo de `APIRouter` cuando sea estático) |
| 2a | React, Flutter | `kind=component`: funciones PascalCase que devuelven JSX; clases que extienden `StatelessWidget`/`StatefulWidget` |
| 2b | Spring, Gin, Django, Actix | `@GetMapping`, `r.GET(...)`, `path()` en `urls.py`, `#[get("/")]` (paridad con v1) |

---

## 3. Servidor MCP

### Herramientas

> **Actualizado en F3.1 (contrato):** el contrato vigente está en `docs/mcp-tools.md` y sus razones en `docs/adr/0010-index-and-parts.md`: `get_overview` no tiene parámetros y devuelve un índice de partes, `get_outline` devuelve una parte (o su índice si no cabe), no hay globs salvo `/*` al final, `find_symbol` no corrige errores de escritura, y se empieza sin cache. Lo de abajo queda como referencia histórica.

Pocas, con salidas pequeñas y un presupuesto de tokens:

| Herramienta | Parámetros | Devuelve |
|---|---|---|
| `get_overview` | `path=".", depth=2` | Paquetes, lenguajes, frameworks y versiones, conteo de archivos y árbol condensado |
| `get_outline` | `target` (archivo, carpeta o glob), `max_tokens=4000` | Símbolos con firmas. Si no cabe, recorta y dice qué omitió. |
| `find_symbol` | `query, kind=None, limit=20` | Definiciones que coinciden (búsqueda difusa) con firma y `archivo:línea` |
| `list_routes` | `path=".", framework=None` | Endpoints HTTP: método, ruta, handler y `archivo:línea` |

### Comportamiento

- **Índice en memoria:** se construye al primer uso y se actualiza por `mtime`/tamaño en cada llamada (solo vuelve a parsear lo que cambió). Opcional: persistir en `~/.cache/codeblueprint/`.
- **Seguridad:** solo lectura, sin red, sin ejecutar código del repo, y **no sale de la raíz permitida** (rechazar `..` y symlinks que apunten fuera). Documentarlo en el README: es lo primero que revisa quien instala un MCP.
- **Transporte:** stdio, con el SDK oficial de MCP para Python. Instalación: `uvx codeblueprint mcp`.
- **Clientes:** documentar el registro en Claude Code, Codex y Gemini CLI, y probar en los tres.

---

## 4. Calidad y métricas

### Tests

- **Tests dorados por lenguaje:** `tests/fixtures/<lang>/` con código de ejemplo y su salida esperada (texto y JSON). Un lenguaje solo pasa a nivel 1 si su suite pasa.
- **Casos trampa:** los que rompen la v1 (`if`/`for` como funciones, firmas multilínea, genéricos, decoradores, arrow functions, overloads, clases anidadas).
- **Tests del servidor MCP** con un cliente en proceso, más pruebas manuales con MCP Inspector.

### Benchmark (lo que va en el README)

| ID | Qué mide | Cómo |
|---|---|---|
| B1 | Precisión y cobertura de símbolos, v1 vs v2 | Fixtures + 5 repos open source. Para Python, el oráculo es `ast` de la stdlib; para los demás, una muestra etiquetada a mano. |
| B2 | Ahorro de tokens | Código completo vs JSON v1 vs texto v2 por repo. Tokenizador `tiktoken` (o200k) como aproximación, declarado como tal. |
| B3 (extra) | Impacto en un agente real | 10 preguntas de navegación en un repo mediano, con y sin el MCP: tokens consumidos, llamadas a herramientas y respuestas correctas. |

Repos candidatos (se eligen en la Fase 0): uno por stack, por ejemplo una plantilla FastAPI, un ejemplo NestJS, una app Express, spring-petclinic, un servicio Gin y una app Next.js. Presencia y TiVot se miden también, publicando solo los números. **Elegidos y fijados por commit en `benchmarks/repos.json`; línea base de la v1 en `benchmarks/results/v1_baseline.md`.**

---

## 5. CI/CD y publicación

- **`ci.yml` (cada PR):** ruff, tipos con pyright (nivel `standard`, sin `legacy/`), pytest en matriz Python 3.11–3.14 × Ubuntu/macOS/Windows (3.11 mínimo: ADR-0002) y cobertura.
- **`release.yml` (tag `v*`):** `uv build`, publicación en PyPI con **Trusted Publishing** (OIDC, sin tokens guardados en el repo) y GitHub Release con changelog.
- **Nombre:** `codeblueprint` (libre en PyPI al 13 dic 2026; registrarlo pronto). Comando único: `codeblueprint scan` y `codeblueprint mcp`.
- **Estructura:** `src/codeblueprint/`, `pyproject.toml` con entry point, `uv.lock`, **LICENSE (MIT)**, `CHANGELOG.md` y `CONTRIBUTING.md` ("cómo agregar un lenguaje").
- **README en inglés:** qué es, demo en GIF, instalación en los 3 clientes, tabla de lenguajes, resultados del benchmark y la sección "How I built this with AI".
- Listarlo en el registro oficial de MCP y en directorios de servidores MCP.

### "How I built this with AI"

Dejar en el repo la evidencia del flujo de trabajo:
- `CLAUDE.md` con las reglas del proyecto.
- Los contratos escritos **antes** del código: modelo `Symbol`, esquemas de entrada y salida de cada herramienta MCP.
- ADRs cortos en `docs/adr/`:
  - 001: regex → tree-sitter.
  - 002: wheels oficiales vs language-pack.
  - 003: salida en texto vs JSON.
  - 004: modelo de símbolos (kinds normalizados, firmas, campos).
  - 005: ajustes del contrato con código real (funciones en valores, `partial`, namespaces).
  - 006: JavaScript con la gramática TSX.
  - 007: firmas armadas con las capturas de la query; un solo motor.
  - 008: paquetes y frameworks a partir de los manifests.
  - 009: constantes exportadas, sin su valor.
  - 010: respuestas del MCP: primero un índice, luego las partes.
- PRs pequeños por fase con CI en verde.

---

## 6. Fases

> **Orden de trabajo acordado el 22 dic 2026, después de F1.4:**
> 1. ✅ **CI en cada PR** (adelantado de F4): ruff, pyright y pytest.
> 2. ✅ **F1.4b** Constantes exportadas.
> 3. **F3** Servidor MCP con `get_overview`, `get_outline` y `find_symbol`. `list_routes` llega con F2.
> 4. **Evaluación:** F1.6 (v2 vs v1, B1 y B2) y B3 con un agente real (adelantado de F5).
> 5. **Release 0.1** (resto de F4).
>
> Después, F1.5 (más lenguajes) y F2 (rutas). La v2 pasa a `main` en cuanto se fusiona F1.4, y desde ahí cada rama sale de `main`. La v1 queda en el tag `legacy-v1`.

Estimación con 10–15 horas por semana. **El MVP publicable (F0 + F1 con TS/Python + F3 + F4 mínimo) sale en ~2.5 semanas**; el resto es iterativo.

### F0. Preparación y línea base (3–4 días)
- [x] Rama `v2`. Migrar a `src/codeblueprint/`, `pyproject.toml` con entry point, uv, ruff y pytest. (La v1 vive en `src/codeblueprint/legacy/` hasta que se borre en F1.)
- [x] LICENSE MIT.
- [ ] Registrar `codeblueprint` en PyPI (release 0.0.1 vacío o TestPyPI).
- [x] Fixtures de los 6 lenguajes actuales con los casos trampa (`tests/fixtures/`, formato y preguntas abiertas en su README).
- [x] Medir la v1 (B1 y B2) y guardar la tabla: es el "antes" del README (`benchmarks/results/`).
- [x] Confirmar la versión mínima de Python que exigen las gramáticas: **3.11** (tree-sitter 0.27). ADR-001 y ADR-002 (hechos al arrancar F1).

**Sale cuando:** `pytest` corre y la línea base de la v1 está en el repo.

### F1. Motor tree-sitter multilenguaje (1–1.5 semanas)
Pasos (un PR cada uno, ramas `f1/...` hacia `v2`):
- [x] **F1.1 Contrato:** `models.py`, `docs/output-format.md`, ADR-001 a 004, fixtures reetiquetados con firmas de tipos y campos, línea base regenerada.
- [x] **F1.2 Descubrimiento y registro:** `git ls-files` y, si no hay git, `os.walk` con poda. Límites de tamaño, binarios y generados (`*.min.js`, lockfiles). Registro extensión → lenguaje → (gramática, query); lenguajes sin gramática a `unsupported`. git corre con `core.fsmonitor=false`: un `git ls-files` normal ejecuta el hook del repo (comprobado y cubierto por un test).
- [x] **F1.3 Motor + queries TS/TSX/JS y Python:** `engine.py` (único módulo que toca tree-sitter) y `queries/<lang>.scm`. La query marca las piezas de la firma y el motor las une (ADR-007); JavaScript usa la gramática TSX (ADR-006); los archivos dudosos llevan `partial` (ADR-005). Pasa sus fixtures y coincide con `ast` en 27,515 de 27,515 símbolos de la biblioteca estándar, y con el compilador de TypeScript en 8,044 de 8,045 en ocho repos.
- [x] **F1.4 Paquetes y salida:** detección por manifest (ADR-008), renderers de texto y JSON, `codeblueprint scan` pasa a la v2. Los lenguajes con gramática pero sin query (Go, Java, Rust y C# hasta F1.5) cuentan como `unsupported`, y los paquetes sin outline se muestran con su conteo. Presencia sale completa (337 archivos, 20 paquetes) en 0.26 s. El compilador de TypeScript queda como árbitro de B1 (`benchmarks/accuracy.py`).
- [x] **F1.4b Constantes exportadas:** nuevo kind `constant`, con su tipo (`const authOptions: NextAuthOptions`) o, si no lo tiene escrito, con quién la crea (`const loginSchema = z.object(...)`), y nunca con su valor, porque puede ser una clave (ADR-0009). En TS/JS cuenta toda forma de exportar; en Python, todo nombre sin `_` inicial. Son 667 en ocho repos: +4.6% de tokens, y 45 archivos dejan de salir vacíos. Coincide con los árbitros en las 663 que ellos leen y en las 3,416 de la biblioteca estándar.
- [x] **F1.4c Nombres anidados y árbitros:** salen todos los nombres de una desestructuración, a cualquier profundidad (`fig, (a1, a2) = ...`, `{ a: { b } }`), y los `*resto` de Python. El árbitro de Python ya no se cae con texto no ASCII antes de un `;`, y los dos árbitros ocultan también los argumentos dentro de un índice (`a[f(...)].b()`). Salió de probar 18 proyectos: coinciden 12,197 de 12,198 símbolos, y el que falta está en un archivo marcado `partial`.
- [ ] **F1.5 Go, Java, Rust y C#** (C# sin `tags.scm` de base). Dart después, cuando se resuelva su gramática (ADR-0002).
- [ ] **F1.6 Cierre:** benchmark v2 vs v1 y borrar `src/codeblueprint/legacy/`. Volver a medir la v1 sobre los fixtures finales (F1.3, F1.4b y F1.5 añaden casos; la línea base publicada es la de `429241e`). Corregir antes el árbitro de Python: cuenta como cierre un paréntesis suelto dentro de un f-string (`f"a ({b})"`), y falla en 2 de 3,883 archivos.

**Sale cuando:** presencia y tivotreact generan outlines completos y la v2 supera a la v1 en todos los fixtures.

### F2. Frameworks y rutas (4–5 días)
- [ ] 2a: Express, Fastify, NestJS, Next.js App Router, FastAPI y componentes de React y Flutter.
- [ ] 2b: Spring, Gin, Django y Actix.

**Sale cuando:** las rutas del backend de Presencia y del backend FastAPI de TiVot salen completas y correctas.

### F3. Servidor MCP (4–5 días)
Pasos (un PR cada uno):
- [x] **F3.1 Contrato:** `docs/mcp-tools.md` y ADR-0010. Un índice barato y luego las partes: en Presencia, 1,672 tokens en vez de 64,889.
- [x] **F3.2 Lógica:** las tres herramientas como funciones normales en `tools.py`, sin MCP. Los ejemplos del contrato son tests. El costo que anuncia cada línea del índice es el de la respuesta completa, encabezados incluidos.
- [x] **F3.3 Servidor:** `codeblueprint mcp` con el SDK oficial (`mcp>=2.4,<3`, dependencia obligatoria para que `uvx codeblueprint mcp` funcione sin extras) y tests con cliente en proceso y con el programa real por stdio. Las definiciones de las tres herramientas cuestan unos 600 tokens.
- [ ] **F3.4 Prueba real:** Claude Code (hecho el 28 dic 2026 en Presencia: respuesta correcta con `get_overview` y `find_symbol`; usó `grep` para los usos, y de ahí sale que `find_symbol` avise siempre de los lenguajes que no busca), Codex y Gemini CLI. Comprobar que cada uno arranca el servidor en la carpeta del proyecto.

**Sale cuando:** los tres clientes responden "¿dónde se maneja X?" sobre Presencia usando el MCP.

### F4. CI/CD y release 0.1 (2–3 días)
- [ ] Completar `ci.yml` (matriz de versiones y sistemas, cobertura) y añadir `release.yml` con Trusted Publishing.
- [ ] README en inglés con GIF y la tabla de benchmark. Publicar v0.1.0 y listarlo en el registro de MCP.

**Sale cuando:** `uvx codeblueprint mcp` funciona en una máquina limpia.

### F5. Benchmark de agente y difusión (continuo)
- [ ] B3.
- [ ] Publicación en LinkedIn y en comunidades de Claude Code, Codex y MCP, con los números.
- [ ] Seguir descargas, estrellas e issues: es la prueba de "lo usan otras personas".

---

## 7. Riesgos

| Riesgo | Mitigación |
|---|---|
| Cambios de API entre versiones de py-tree-sitter (ya pasó entre 0.21 y 0.25) | Fijar versiones mínimas, aislar el uso en un solo módulo (`engine.py`) y que la CI lo detecte. |
| Firmas que dependen de inferencia de tipos (JS sin anotaciones) | Mostrar la firma tal como está escrita; no inventar tipos. |
| Repos enormes | Límites de archivos y tamaño, índice incremental y `max_tokens` en cada herramienta. |
| Querer cubrir demasiado | MVP con TS y Python; el resto de los lenguajes y frameworks entra por fases. |

## 8. Línea para el CV, al publicar

> **CodeBlueprint**: MCP server for AI coding agents (Python, tree-sitter). Outlines 8 languages and HTTP routes for 9 frameworks; published on PyPI (N downloads). Cut repository context by X% vs raw source on 5 open-source repos.
