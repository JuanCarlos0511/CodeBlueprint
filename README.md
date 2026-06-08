# Code Skeletonizer

**Code Skeletonizer** es una herramienta de análisis estático pura en Python (cero dependencias externas) diseñada para extraer la "columna vertebral" estructural de cualquier proyecto de software. 

Escanea tu código fuente, detecta automáticamente el lenguaje y framework utilizado (ej. NestJS, FastAPI, Spring Boot), construye un árbol del sistema de archivos y extrae todas las firmas de funciones/métodos (incluyendo tipos de retorno) hacia un archivo JSON ultraligero.

**Casos de Uso Principales:**
- Entregar un contexto estructural limpio a **LLMs** (Modelos de Lenguaje) sin saturar la ventana de tokens con código fuente.
- Mapear bases de código desconocidas rápidamente.
- Automatizar la documentación arquitectónica de alto nivel.

---

## Características

- **Cero dependencias externas**: Escrito usando únicamente la Standard Library de Python.
- **Detección Automática de Frameworks**: Identifica si es vainilla o si usa frameworks pesados (Express, NestJS, FastAPI, Django, Actix, Spring Boot, Gin).
- **Arquitectura**: Basado en *Strategy*, *Chain of Responsibility* y *Factory* para permitir la adición de nuevos lenguajes con solo crear un archivo.
- **Filtrado Inteligente**: Ignora automáticamente directorios pesados (`node_modules`, `.git`, `__pycache__`, `target`, `venv`, etc.).

---

## Instalación y Requisitos

Requiere **Python 3.8 o superior**.

```bash
# 1. Clonar el repositorio
git clone https://github.com/JuanCarlos0511/CodeBlueprint.git
cd CodeBlueprint
```


## Uso Rápido

Para escanear un proyecto, simplemente ejecuta el módulo pasándole la ruta:
```bash
python -m skeletonizer.main --path /ruta/a/tu/proyecto
```

Para activar una salida detallada en consola (logging) y definir el nombre del JSON de salida:
```bash
python -m skeletonizer.main --path ./mi_backend --output resumen_backend.json --verbose
```

Para ver todos los parsers registrados y su orden de prioridad:
```bash
python -m skeletonizer.main --list-parsers
```

---

## Ejemplo de Salida (JSON)

Al ejecutar sobre un proyecto Express simple, la herramienta genera un JSON como este:

```json
{
  "project_root": "sample_express_project",
  "detected_environment": {
    "language": "JavaScript",
    "framework": "Express",
    "version": "4.18.2"
  },
  "folder_structure": {
    "src": { "index.js": null }
  },
  "skeleton": [
    {
      "file": "src/index.js",
      "functions": [
        { "name": "getAllUsers", "return_type": "unknown", "line": 16 },
        { "name": "createUser", "return_type": "unknown", "line": 26 }
      ]
    }
  ]
}
```

Para ver ejemplos completos y detallados, revisa la carpeta [`examples/`](examples/).

---

## Limitaciones Conocidas

- **Proyectos Monorepo Multilenguaje:** Actualmente, el orquestador se detiene al encontrar el primer Framework principal del directorio raíz. En un monorepo complejo (ej. Backend en Go y Frontend en React en la misma raíz), detectará solo uno de ellos. *Solución:* Ejecutar la herramienta individualmente sobre cada subcarpeta.
- **Análisis Basado en Expresiones Regulares:** Aunque rápido y ligero, las Regex pueden equivocarse en casos de sintaxis extremadamente compleja, macros (en Rust), o código fuertemente ofuscado.
- **Extracción de Variables:** La herramienta extrae funciones, métodos y sus tipos de retorno. No extrae firmas de clases vacías ni variables globales a menos que formen parte de una *Arrow Function* (JS/TS).

---

## Documentación Adicional

- ¿Quieres entender cómo funciona internamente? Revisa la **[Arquitectura (ARCHITECTURE.md)](ARCHITECTURE.md)**.
- ¿Quieres agregar soporte para un nuevo lenguaje? Lee **[Cómo Extender (EXTENDING.md)](EXTENDING.md)**.
