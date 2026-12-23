# Extender Code Skeletonizer 🧩

La arquitectura basada en **Registry Pattern** y **Strategy Pattern** permite agregar lenguajes y frameworks adicionales sin modificar **ninguna** de las clases Core ni el Orquestador principal.

## Pasos para Agregar un Nuevo Parser

Supongamos que deseamos agregar soporte para el lenguaje **Ruby**.

### Paso 1: Configurar la Expresión Regular
Abre el archivo `syntax_rules.txt` en la raíz y añade un bloque para el nuevo lenguaje:

```ini
# ----- Ruby -------------------------------------------------------

[ruby:vanilla]
INDICATORS: Gemfile
FUNCTION_REGEX: ^\s*def\s+([a-zA-Z0-9_!?]+)(?:\s*\(.*?\))?
RETURN_TYPE: unknown
```
*Nota: Ruby no tiene tipos de retorno explícitos tradicionales en el vanilla definition, por lo que usaremos `unknown`.*

### Paso 2: Crear el Archivo del Parser
Crea un directorio para el lenguaje si no existe: `src/codeblueprint/legacy/languages/ruby/`.
Crea el archivo `vanilla_parser.py`:

```python
"""
src/codeblueprint/legacy/languages/ruby/vanilla_parser.py
Parser para proyectos Ruby vainilla.
"""
from typing import List
from codeblueprint.legacy.core.base_parser import BaseParser
from codeblueprint.legacy.core.models import FunctionModel
from codeblueprint.legacy.core.registry import register_parser
import re

@register_parser
class RubyVanillaParser(BaseParser):
    language: str = "Ruby"
    framework: str = "vanilla"
    priority: int = 1  # Prioridad baja porque es vanilla

    def get_indicators(self) -> List[str]:
        # Si encuentra un Gemfile en la raíz, es Ruby.
        return ["Gemfile"]

    def get_file_extensions(self) -> List[str]:
        return [".rb"]

    def detect_version(self, project_path: str) -> str:
        import pathlib
        gemfile_path = pathlib.Path(project_path) / "Gemfile"
        if not gemfile_path.exists():
            return "unknown"
        
        content = self.safe_read_file(str(gemfile_path))
        if content:
            # Busca 'ruby "3.1.2"'
            match = re.search(r"ruby\s+['\"]([\d.]+)['\"]", content)
            if match:
                return match.group(1)
        return "unknown"

    def extract_functions(self, file_content: str, file_path: str = "") -> List[FunctionModel]:
        # Utilizamos la regex del syntax_rules (el grupo 1 es el nombre del método)
        return self.apply_regex(
            pattern=r"^\s*def\s+([a-zA-Z0-9_!?]+)",
            content=file_content,
            name_group=1,
            default_return_type="dynamic"
        )
```

### Paso 3: Registrar el Paquete
Para que la auto-registración (`@register_parser`) tome efecto en la CLI, el archivo debe ser importado.
1. Crea/Edita `src/codeblueprint/legacy/languages/ruby/__init__.py`:
   ```python
   from codeblueprint.legacy.languages.ruby.vanilla_parser import RubyVanillaParser
   __all__ = ["RubyVanillaParser"]
   ```
2. Agrégalo al paquete general de lenguajes editando `src/codeblueprint/legacy/languages/__init__.py`:
   ```python
   # Agregar esto al final del archivo:
   import codeblueprint.legacy.languages.ruby  # noqa: F401
   ```

### ¡Es todo!
Al ejecutar `python -m codeblueprint.legacy.main --list-parsers`, `RubyVanillaParser` ya aparecerá en la lista y evaluará correctamente el código Ruby. Cero modificaciones al ciclo principal del Skeletonizer.
