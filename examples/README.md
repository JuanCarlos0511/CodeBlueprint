# Ejemplos de Salida Generados

Esta carpeta contiene ejemplos de la salida JSON generada por **Code Skeletonizer** sobre diferentes proyectos. Estas salidas son producidas analizando proyectos completos y condensan la firma de funciones y estructura del código.

### 1. `express_skeleton.json`
Este ejemplo se generó analizando un proyecto de pruebas con Node.js y la dependencia de Express.
**Destacado:**
- El parser detectó correctamente **JavaScript** y el framework **Express**.
- Extrajo funciones estándar de JavaScript así como *Arrow Functions*.
- Automáticamente catalogó los tipos de retorno como `unknown` debido a la naturaleza dinámica de JS.

### 2. `python_skeleton.json`
Este ejemplo fue producto del análisis de una aplicación construida con **FastAPI**.
**Destacado:**
- El parser detectó el entorno **Python** con el framework **FastAPI**.
- Extrajo exitosamente métodos decorados (`@app.get`) y métodos estándar y asíncronos (`def`, `async def`).
- Logró aislar los tipos de retorno explícitos (Type Hints) como `Dict[str, str]` o `List[UserModel]`.

### ¿Por qué usar este formato?
Este esquema comprimido es ideal para proveer contexto en el prompt principal a LLMs avanzados en tareas que requieran entender y proponer cambios transversales en arquitecturas completas sin desbordar su límite de tokens o costo con el contenido en crudo de los scripts.
