# Arquitectura


## Patrones de Diseño Utilizados

1. **Strategy Pattern (`BaseParser`)**
2. **Factory / Registry Pattern (`@register_parser`)**
3. **Chain of Responsibility (`EnvironmentDetector`)**

---

## Módulos Principales y Flujo

El flujo de ejecución (`main.py`) sigue 5 pasos:

### 1. Carga de Reglas (`utils/regex_loader.py`)
Centralizamos todas las Expresiones Regulares en un archivo de texto plano `syntax_rules.txt`. Esto evita que las regex "ensucien" las clases de Python y permite ajustes rápidos sin recompilar o modificar la lógica.

### 2. Detección de Entorno (`core/detector.py`)
Utiliza la **Cadena de Responsabilidad**. Itera sobre todos los parsers registrados ordenados por `priority`. Al encontrar un indicador válido (ej. `nest-cli.json`), se detiene, asigna ese Parser y extrae la versión. 
*Nota: Los frameworks tienen prioridad alta (10-20), y los lenguajes vanilla tienen prioridad baja (1).*

### 3. Mapeo del Sistema de Archivos (`utils/file_system.py`)
Atraviesa los directorios recursivamente creando un diccionario anidado, ignorando automáticamente "agujeros negros" de archivos (`node_modules`, `__pycache__`, `.git`).

### 4. Extracción de Funciones (`core/base_parser.py` y Parsers Específicos)
Aplica el **Strategy Pattern**. El parser elegido ejecuta su método `extract_functions()` utilizando la regex cargada y el método heredado `apply_regex()`.

### 5. Ensamblaje (`core/models.py`)
Toda la información extraída es volcada a Modelos de Datos (`FileNode`, `FunctionModel`, `ProjectSkeleton`) que aseguran una salida estricta y se serializan a JSON puramente mediante `.to_dict()`.

---

## Extractos de Código Clave

### El Contrato Strategy: `BaseParser`
Todos los lenguajes implementan esta interfaz base:
```python
class BaseParser(ABC):
    language: str = "unknown"
    framework: str = "vanilla"
    priority: int = 0

    @abstractmethod
    def get_indicators(self) -> List[str]: ...

    @abstractmethod
    def get_file_extensions(self) -> List[str]: ...

    @abstractmethod
    def detect_version(self, project_path: str) -> str: ...

    @abstractmethod
    def extract_functions(self, file_content: str, file_path: str = "") -> List[FunctionModel]: ...
```

### El Orquestador: `EnvironmentDetector`
La magia de la evaluación por prioridad:
```python
class EnvironmentDetector:
    def detect(self, project_path: str):
        # self._parsers ya está ordenado de mayor a menor prioridad
        for parser in self._parsers:
            if parser.matches_project(project_path):
                version = parser.detect_version(project_path)
                env = DetectedEnvironment(parser.language, parser.framework, version)
                return env, parser
        return DetectedEnvironment(), None
```

### Auto-Registración Global (`core/registry.py`)
Eliminamos los gigantescos `if/else` usando decoradores:
```python
_registry: Dict[str, Type[BaseParser]] = {}

def register_parser(cls: Type[BaseParser]) -> Type[BaseParser]:
    key = f"{cls.language}:{cls.framework}".lower()
    _registry[key] = cls
    return cls
```
Simplemente importando la clase en el sistema, esta entra a la base de datos de lenguajes disponibles de forma autónoma.
