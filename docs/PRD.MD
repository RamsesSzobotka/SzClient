# PRD — SzClient

**Versión:** 0.1 — Documento inicial  
**Estado:** Propuesta inicial  
**Tipo de proyecto:** Desarrollo de software

---

# 1. Descripción general

## 1.1. Propósito

Desarrollar una plataforma que facilite la creación, configuración y utilización de agentes de inteligencia artificial mediante una interfaz conversacional. La plataforma permitirá trabajar con diferentes modelos de lenguaje, tanto locales como disponibles en la nube, y coordinar agentes especializados para realizar tareas de programación, análisis e investigación.

El sistema buscará simplificar el uso de agentes de IA, permitiendo que los usuarios creen asistentes especializados mediante instrucciones en lenguaje natural, sin necesidad de desarrollar cada agente desde cero.

Además, incorporará un sistema de workspaces que permitirá asociar conversaciones y agentes a proyectos específicos, proporcionando acceso controlado a sus archivos y herramientas de desarrollo.

## 1.2. Tipo de usuario

La plataforma estará dirigida principalmente a:

- **Desarrolladores de software:** interesados en utilizar agentes para analizar, desarrollar y mantener proyectos.
- **Estudiantes:** que deseen utilizar inteligencia artificial como apoyo en actividades académicas, programación e investigación.
- **Usuarios interesados en IA:** que busquen crear y utilizar agentes especializados sin necesidad de desarrollar su propia infraestructura.

## 1.3. Problema que busca resolver

El uso de agentes de inteligencia artificial generalmente requiere configurar instrucciones, herramientas, modelos y entornos de ejecución. Además, muchas soluciones requieren conocimientos técnicos para crear agentes especializados y coordinar sus actividades.

La plataforma busca centralizar estas capacidades en una interfaz conversacional, donde el usuario pueda interactuar con modelos de IA, crear agentes, delegar tareas y trabajar con proyectos desde un mismo entorno.

---

# 2. Objetivos del sistema

## 2.1. Objetivo general

Desarrollar una plataforma conversacional que permita utilizar diferentes modelos de lenguaje, crear agentes especializados y coordinar sus actividades para realizar tareas generales y relacionadas con proyectos de software.

## 2.2. Objetivos específicos

- Integrar modelos de lenguaje locales y de proveedores externos.
- Permitir la creación y administración de agentes mediante lenguaje natural.
- Implementar un mecanismo de orquestación que permita delegar tareas a agentes especializados.
- Incorporar workspaces para organizar proyectos y proporcionar acceso controlado a sus archivos.
- Implementar herramientas para la lectura, creación y modificación de archivos.
- Incorporar ejecución de comandos con autorización humana.
- Mantener el historial de conversaciones y ejecuciones de los agentes.

---

# 3. Concepto y funcionamiento general

La plataforma tendrá como elemento principal una interfaz de chat desde la cual el usuario podrá interactuar con modelos de inteligencia artificial.

Se contemplan dos contextos de utilización:

## 3.1. Modo general (sin workspace)

Cuando el usuario no tenga un workspace seleccionado, podrá utilizar la plataforma como un asistente conversacional convencional.

En este contexto podrá:

- Conversar con modelos de lenguaje locales o en la nube.
- Crear agentes especializados mediante instrucciones en lenguaje natural.
- Consultar, modificar y eliminar agentes existentes.
- Delegar tareas a agentes especializados.
- Consultar resultados e historial de ejecuciones.
- Realizar consultas generales e investigación.

No se permitirá el acceso a archivos de proyectos ni la ejecución de comandos asociados a un workspace.

## 3.2. Modo workspace (con proyecto seleccionado)

Cuando el usuario seleccione un workspace, la conversación quedará asociada a un proyecto y se habilitarán herramientas para trabajar con sus archivos.

En este contexto podrá:

- Analizar la estructura del proyecto.
- Consultar y modificar archivos.
- Crear y eliminar archivos y directorios.
- Buscar información dentro del proyecto.
- Ejecutar comandos dentro del workspace, previa autorización del usuario.
- Delegar tareas a agentes especializados.
- Utilizar los agentes principales Plan y Build.

El workspace funcionará como un entorno de trabajo aislado, delimitando los archivos y recursos a los que pueden acceder las herramientas.

---

# 4. Sistema de agentes

La plataforma utilizará un modelo de orquestación centralizado. Un agente principal recibirá las solicitudes, podrá delegar tareas a agentes especializados y será responsable de interpretar los resultados para decidir cómo continuar.

Los agentes especializados no se comunicarán directamente entre sí. Cada uno recibirá una tarea, realizará su ejecución y devolverá el resultado al agente principal que realizó la delegación.

## 4.1. Agentes principales

Al seleccionar un workspace estarán disponibles dos agentes principales: Plan y Build.

### Plan Agent

Agente especializado en análisis, diagnóstico y planificación.

Sus responsabilidades serán:

- Analizar la estructura del proyecto.
- Leer y comprender archivos.
- Identificar errores y oportunidades de mejora.
- Investigar posibles soluciones.
- Dividir solicitudes complejas en tareas más pequeñas.
- Elaborar planes de implementación.
- Delegar análisis a agentes especializados.

**Restricciones:** no podrá crear, modificar ni eliminar archivos, ni ejecutar comandos.

### Build Agent

Agente especializado en implementación y modificación de proyectos.

Sus responsabilidades serán:

- Analizar archivos y estructura del proyecto.
- Implementar funcionalidades.
- Crear y modificar archivos.
- Eliminar archivos y directorios.
- Ejecutar comandos autorizados.
- Aplicar planes de implementación.
- Revisar los cambios realizados y corregir errores.

**Restricciones:** las operaciones de ejecución de comandos requerirán autorización humana. Todas las operaciones deberán permanecer dentro de los límites del workspace.

## 4.2. Agentes especializados

El usuario podrá crear agentes especializados mediante instrucciones en lenguaje natural.

Por ejemplo:

> Crea un agente especializado en analizar código Python que identifique errores, problemas de rendimiento y vulnerabilidades, sin modificar archivos.

El sistema utilizará esta solicitud para generar una configuración que incluya:

- Identificador único.
- Nombre.
- Descripción.
- Especialidad.
- Instrucciones o System Prompt.
- Herramientas permitidas.
- Fecha de creación.
- Estado del agente.

Los agentes especializados podrán ser utilizados por los agentes principales para realizar tareas específicas.

## 4.3. Ciclo de ejecución de agentes

El funcionamiento de una delegación seguirá el siguiente proceso:

1. El agente principal identifica una tarea que puede delegarse.
2. Selecciona un agente especializado.
3. Envía la descripción de la tarea y el contexto necesario.
4. El agente especializado ejecuta la tarea.
5. El resultado se devuelve al agente principal.
6. El agente principal evalúa el resultado y decide cómo continuar.

Cada ejecución deberá identificarse individualmente y mantener su propio estado y resultado.

**Importante:** en la primera versión no existirá comunicación directa entre agentes especializados ni delegación recursiva. La coordinación será responsabilidad exclusiva del agente principal.

---

# 5. Sistema de herramientas (Tools)

Las herramientas permitirán que los modelos interactúen con las funcionalidades de la plataforma y con los recursos de los workspaces.

La disponibilidad de herramientas dependerá del contexto de conversación y del perfil de permisos del agente.

## 5.1. Herramientas generales

Disponibles tanto con workspace como sin workspace.

| Herramienta | Descripción |
|---|---|
| create_agent | Crear un agente especializado. |
| list_agents | Consultar los agentes registrados. |
| get_agent | Consultar la configuración de un agente. |
| update_agent | Modificar la configuración de un agente. |
| delete_agent | Eliminar un agente. |
| delegate_task | Delegar una tarea a un agente especializado. |
| get_execution_result | Consultar el resultado de una ejecución. |
| list_executions | Consultar el historial de ejecuciones. |

## 5.2. Herramientas de workspace

Disponibles únicamente cuando existe un workspace seleccionado.

| Herramienta | Descripción |
|---|---|
| get_workspace_info | Consultar información del workspace actual. |
| list_files | Listar archivos y directorios. |
| read_file | Leer el contenido de un archivo. |
| write_file | Crear o sobrescribir archivos. |
| edit_file | Modificar contenido existente. |
| delete_file | Eliminar archivos. |
| create_directory | Crear directorios. |
| delete_directory | Eliminar directorios. |
| search_files | Buscar archivos por nombre o patrón. |
| search_in_files | Buscar contenido dentro de los archivos. |
| execute_command | Ejecutar comandos dentro del workspace, previa autorización. |

## 5.3. Perfiles de herramientas

La disponibilidad de herramientas se controlará mediante perfiles asociados a cada agente.

| Herramienta | Plan | Build |
|---|:---:|:---:|
| Consultar workspace | Sí | Sí |
| Listar archivos | Sí | Sí |
| Leer archivos | Sí | Sí |
| Buscar archivos | Sí | Sí |
| Buscar contenido | Sí | Sí |
| Crear archivos | No | Sí |
| Modificar archivos | No | Sí |
| Eliminar archivos | No | Sí |
| Crear directorios | No | Sí |
| Eliminar directorios | No | Sí |
| Ejecutar comandos | No | Con autorización |

La asignación de herramientas se realizará desde el backend. Las restricciones no dependerán únicamente de las instrucciones del modelo o de la interfaz, sino que deberán validarse al momento de ejecutar cada herramienta.

---

# 6. Autorización y control de operaciones

Las operaciones que puedan producir modificaciones importantes en el entorno de trabajo deberán contar con mecanismos de control.

## 6.1. Ejecución de comandos

Cuando Build solicite ejecutar un comando, el sistema deberá:

1. Recibir el comando solicitado.
2. Validar que corresponde al workspace activo.
3. Registrar una solicitud de autorización.
4. Mostrar al usuario el comando y el directorio donde se ejecutará.
5. Esperar la decisión del usuario.
6. Ejecutar el comando únicamente si fue aprobado.
7. Devolver el resultado al agente.

El usuario podrá aprobar o denegar la operación.

Si la operación es denegada, no se ejecutará y el agente recibirá la notificación correspondiente.

La autorización deberá estar asociada al comando exacto y a la ejecución que la solicitó. Si el comando cambia, será necesaria una nueva aprobación.

## 6.2. Seguridad de los workspaces

El sistema deberá garantizar que las herramientas de archivos y ejecución de comandos no puedan acceder a recursos externos al workspace autorizado.

Se deberán considerar:

- Validación de rutas.
- Prevención de acceso mediante rutas relativas que salgan del workspace.
- Restricción del directorio de trabajo de los comandos.
- Validación de permisos en el backend.
- Control de las operaciones destructivas.

---

# 7. Gestión de modelos de lenguaje

La plataforma permitirá utilizar modelos locales y modelos disponibles mediante proveedores externos.

## 7.1. Modelos locales

La integración inicial se realizará mediante Ollama.

El sistema deberá permitir:

- Detectar los modelos disponibles localmente.
- Consultar los modelos instalados.
- Seleccionar un modelo para una conversación.
- Enviar solicitudes de generación.
- Recibir respuestas mediante streaming cuando esté disponible.

## 7.2. Modelos en la nube

Se permitirá la integración con proveedores externos que ofrezcan APIs compatibles.

La primera integración prevista será OpenCode Zen, manteniendo una arquitectura que permita incorporar otros proveedores posteriormente.

## 7.3. Selección de modelos

La interfaz mostrará los modelos organizados en dos categorías:

- Modelos locales.
- Modelos cloud.

Cada modelo tendrá un identificador que permita al backend reconocer el proveedor y seleccionar automáticamente el mecanismo de comunicación correspondiente.

Las credenciales de los proveedores externos deberán permanecer en el backend.

---

# 8. Workspaces y proyectos

Un workspace representará el entorno de trabajo asociado a un proyecto.

Cada workspace deberá contener:

- Identificador único.
- Nombre.
- Descripción opcional.
- Ruta de la carpeta del proyecto.
- Fecha de creación.
- Fecha de última modificación.

Al crear un workspace, el usuario podrá seleccionar una carpeta existente o definir una nueva ubicación, según las capacidades implementadas.

Cada conversación asociada a un workspace deberá conservar su relación con el proyecto.

El sistema deberá permitir crear, consultar, seleccionar y eliminar workspaces, teniendo en cuenta que eliminar un registro de workspace no debe implicar eliminar automáticamente los archivos físicos del proyecto.

---

# 9. Persistencia de información

La plataforma utilizará diferentes mecanismos de almacenamiento según el tipo de información.

## 9.1. Base de datos relacional

Se utilizará SQLite como base de datos principal para almacenar:

- Usuarios y preferencias de cliente por usuario.
- Sesiones de usuario revocables para login con cookie segura.
- Workspaces.
- Conversaciones.
- Mensajes, incluyendo el proveedor y el modelo usados en cada respuesta.
- Agentes.
- Configuraciones de agentes.
- Ejecuciones de agentes.
- Solicitudes de autorización.
- Proveedores y sus credenciales cifradas, asociadas a cada usuario; Ollama local es compartido.
- Metadatos relacionados con los proyectos.

Se utilizará SQLAlchemy como ORM para interactuar con la base de datos.

Cada chat pertenece a un usuario y puede asociarse a un workspace compartido. El modelo no se
asigna al chat: cada mensaje del asistente conserva el proveedor y el modelo utilizados, por lo que
se puede cambiar de modelo durante una conversación y mantener el historial como contexto. Las
llamadas y resultados de herramientas forman parte de los mensajes; las solicitudes de autorización
se almacenan ligadas al chat y a la llamada correspondiente, sin una tabla independiente de
ejecuciones.

Los workspaces y agentes son compartidos por el equipo y no pertenecen a un usuario. Las
configuraciones de cliente y los proveedores externos sí son por usuario. Las API keys se cifran en
el backend con una clave Fernet configurada fuera de la base de datos; Ollama local no requiere
credenciales y es el único proveedor compartido.

El inicio de sesión usa registro e email/contraseña, contraseñas con hash y una cookie `HttpOnly`,
`SameSite=Lax` y `Secure` en HTTPS. La sesión debe poder revocarse al cerrar sesión; solo se persiste
un hash del token de sesión. Las ejecuciones de agentes se registran separadamente de las llamadas
de herramientas: estas últimas pertenecen al historial del chat.

## 9.2. Sistema de archivos

Los archivos reales de los proyectos permanecerán en el sistema de archivos.

La base de datos almacenará sus rutas y metadatos, pero no se utilizará como almacenamiento principal del código de los proyectos.

Los prompts de los agentes podrán almacenarse en archivos Markdown, manteniendo sus metadatos y relaciones en SQLite.

## 9.3. Base de datos vectorial

Se contempla ChromaDB para almacenar embeddings y documentos utilizados en recuperación de información mediante RAG.

Esta funcionalidad podrá incorporarse progresivamente y no deberá convertirse en un requisito que impida completar el MVP.

---

# 10. Arquitectura tecnológica

La solución estará dividida en frontend y backend.

| Componente | Tecnología |
|---|---|
| Frontend | React |
| Lenguaje frontend | TypeScript |
| Estilos | Tailwind CSS |
| Backend | Python |
| Framework backend | FastAPI |
| ORM | SQLAlchemy |
| Base de datos principal | SQLite |
| Migraciones | Alembic |
| Modelos locales | Ollama |
| Modelos cloud | APIs externas compatibles |
| Base de datos vectorial | ChromaDB |
| Editor de código | Monaco Editor (previsto) |

## 10.1. Organización general del backend

La arquitectura deberá mantener separadas las responsabilidades:

- **Routes:** reciben solicitudes HTTP y devuelven respuestas.
- **Controllers:** coordinan las solicitudes y validaciones.
- **Services:** implementan la lógica de negocio y la orquestación.
- **Providers:** gestionan la comunicación con los proveedores de modelos.
- **Repositories:** gestionan el acceso y la persistencia de datos.
- **Tools:** exponen funcionalidades controladas que pueden utilizar los agentes.

Los proveedores de modelos no deberán encargarse de la lógica de negocio ni acceder directamente a las bases de datos.

---

# 11. Requisitos funcionales del MVP

| ID | Requisito | Prioridad |
|---|---|---|
| RF-01 | Permitir conversar con modelos locales mediante Ollama. | Alta |
| RF-02 | Permitir utilizar modelos cloud mediante un proveedor externo. | Alta |
| RF-03 | Permitir seleccionar el modelo de conversación. | Alta |
| RF-04 | Permitir crear agentes mediante lenguaje natural. | Alta |
| RF-05 | Permitir consultar, modificar y eliminar agentes. | Alta |
| RF-06 | Permitir delegar tareas a agentes especializados. | Alta |
| RF-07 | Permitir recibir y consultar resultados de ejecuciones. | Alta |
| RF-08 | Permitir crear y administrar workspaces. | Alta |
| RF-09 | Permitir asociar conversaciones a workspaces. | Alta |
| RF-10 | Implementar los agentes principales Plan y Build. | Alta |
| RF-11 | Controlar las herramientas disponibles según el agente. | Alta |
| RF-12 | Permitir consultar y buscar archivos del workspace. | Alta |
| RF-13 | Permitir crear, modificar y eliminar archivos. | Alta |
| RF-14 | Permitir ejecutar comandos con autorización humana. | Alta |
| RF-15 | Mantener el historial de conversaciones. | Alta |
| RF-16 | Registrar las ejecuciones de agentes especializados. | Alta |

---

# 12. Requisitos no funcionales

- **Seguridad:** las herramientas deberán validar permisos y contexto antes de ejecutar operaciones.
- **Aislamiento:** los agentes no podrán acceder a archivos fuera del workspace autorizado.
- **Modularidad:** la arquitectura permitirá incorporar nuevos proveedores, agentes y herramientas.
- **Mantenibilidad:** el código deberá estar organizado por responsabilidades.
- **Persistencia:** las conversaciones, configuraciones y resultados deberán conservarse entre sesiones.
- **Usabilidad:** la interfaz deberá facilitar la selección de modelos, agentes y workspaces.
- **Trazabilidad:** las ejecuciones y solicitudes de autorización deberán poder identificarse y consultarse.

---

# 13. Alcance y limitaciones de la primera versión

Debido al tiempo disponible para el desarrollo del proyecto semestral, la primera versión estará enfocada en implementar el flujo principal de interacción, creación de agentes y orquestación básica.

## Incluido en el MVP

- Chat general con modelos locales y cloud.
- Creación y administración de agentes especializados.
- Delegación de tareas desde los agentes principales.
- Dos agentes principales por workspace: Plan y Build.
- Perfiles de herramientas diferenciados.
- Gestión básica de archivos del workspace.
- Ejecución de comandos con aprobación humana.
- Persistencia de conversaciones y ejecuciones.

## Fuera del alcance inicial

- Comunicación directa entre agentes especializados.
- Delegación recursiva o autónoma entre agentes.
- Ejecución paralela de múltiples agentes.
- Sistema avanzado de memoria a largo plazo.
- Integración completa con MCP.
- Control de versiones Git integrado.
- Ejecución de comandos sin autorización.
- Sistema avanzado de colaboración entre usuarios.
- RAG avanzado y gestión documental completa.

Estas funcionalidades podrán evaluarse para futuras versiones.

---

# 14. Criterios de aceptación del MVP

Se considerará que la primera versión cumple su propósito cuando sea posible:

1. Iniciar una conversación y seleccionar un modelo local o cloud.
2. Crear un agente especializado describiendo su función mediante lenguaje natural.
3. Consultar y administrar los agentes creados.
4. Delegar una tarea a un agente especializado y recibir su resultado.
5. Crear un workspace y asociarlo a una carpeta del sistema.
6. Seleccionar Plan y analizar los archivos del proyecto sin poder modificarlos.
7. Seleccionar Build y realizar operaciones de creación y modificación de archivos.
8. Intentar ejecutar un comando y recibir una solicitud de aprobación.
9. Aprobar o denegar el comando desde la interfaz.
10. Comprobar que las conversaciones y ejecuciones anteriores permanecen disponibles después de reiniciar la aplicación.

---

# 15. Consideraciones para futuras versiones

Una vez completado el MVP, se podrán evaluar las siguientes mejoras:

- Sistema de memoria contextual y persistente.
- Recuperación de información mediante RAG.
- Integración con servidores MCP.
- Más agentes principales y perfiles personalizados.
- Agentes especializados con herramientas configurables.
- Integración con Git para visualizar diferencias y restaurar cambios.
- Ejecución paralela de agentes.
- Sistema de permisos configurable por workspace.
- Compatibilidad con más proveedores de modelos.
- Seguimiento visual del proceso de orquestación y delegación.

---

# 16. Visión del producto

La plataforma busca convertirse en un entorno unificado para utilizar, crear y coordinar agentes de inteligencia artificial mediante una interfaz conversacional.

Su principal característica será permitir que los usuarios pasen de una conversación convencional a un entorno de trabajo donde los agentes puedan analizar proyectos, planificar tareas y realizar implementaciones controladas.

La separación entre los agentes Plan y Build, junto con la administración centralizada de herramientas y la autorización humana, permitirá mantener un equilibrio entre autonomía, control y seguridad.