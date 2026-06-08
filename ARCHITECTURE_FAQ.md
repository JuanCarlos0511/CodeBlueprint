# Preguntas Frecuentes sobre la Arquitectura

**1. ¿Como identifica la herramienta el lenguaje y diferencia si es vanilla o utiliza un framework?**

La deteccion utiliza un patron secuencial combinado con indicadores de archivos. Cada parser tiene una prioridad asignada donde los frameworks tienen prioridad alta y los lenguajes vanilla tienen prioridad baja. El orquestador itera sobre los parsers registrados en orden de prioridad; si encuentra un archivo clave de un framework, asume ese entorno. Si ningun framework coincide, verifica los indicadores de los parsers vanilla.

**2. ¿Cuanto me ahorra de uso de tokens al entregar este contexto a un modelo LLM?**

El ahorro de tokens se situa entre un 85% y un 95% comparado con proveer el codigo fuente completo. En lugar de procesar implementaciones, importaciones y comentarios, el modelo recibe un mapa JSON estructurado que muestra el esqueleto del proyecto. Esto permite analizar repositorios que de otro modo excederian la ventana de contexto del modelo, y reduce el costo de la peticion.

**3. ¿Como maneja la herramienta las carpetas con dependencias o archivos compilados para no generar ruido en la salida?**

El sistema de lectura de archivos incluye una lista configurada con directorios que se omiten por defecto en el recorrido. Esta lista contiene carpetas de dependencias, entornos virtuales y directorios de compilacion. Al omitir estas carpetas, el resultado final contiene unicamente la estructura del codigo fuente del proyecto, evitando procesar archivos de terceros.

**4. ¿Que sucede si una funcion no tiene un tipo de retorno definido de forma explicita en el codigo?**

Cuando el lenguaje no obliga a declarar un tipo de retorno o el desarrollador omite escribirlo, el parser captura el nombre de la funcion y asigna un valor predeterminado como 'unknown' o 'void', segun el perfil del lenguaje. Esto asegura que la funcion se registre en el mapa de contexto aunque el tipado del codigo no sea estricto.

**5. ¿Como se asegura el orquestador de no mezclar parsers si un proyecto contiene varios lenguajes?**

La arquitectura ordena a los parsers por su especificidad. El orquestador ejecuta el analisis sobre la raiz del directorio y se detiene en el primer parser que valide el entorno. El diseno esta enfocado en extraer el dominio principal del proyecto; si existen sub-proyectos en otros lenguajes, la herramienta debe ser ejecutada apuntando a los subdirectorios correspondientes para obtener el contexto de cada uno.
