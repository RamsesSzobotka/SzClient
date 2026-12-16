# Providers — Sistema de proveedores de IA

## 1. Propósito

La carpeta `providers` contiene las implementaciones encargadas de establecer la comunicación con los diferentes proveedores de modelos de inteligencia artificial.

Su responsabilidad es abstraer las diferencias entre las APIs de los proveedores para que el resto de la aplicación pueda utilizar los modelos mediante una interfaz común.

La interfaz ejecutable está definida en `base.py`. Se implementan:

- **Locales:** modelos ejecutados mediante Ollama.
- **Cloud:** APIs compatibles con OpenAI para OpenCode Zen y NVIDIA.

El alta desde la aplicación solo acepta OpenCode Zen y NVIDIA. Sus endpoints se determinan en el
backend; las API keys se guardan cifradas.

## 2. Responsabilidades

Los Providers deben encargarse exclusivamente de:

- Establecer conexiones con las APIs de los proveedores.
- Enviar mensajes y recibir respuestas de los modelos.
- Gestionar el streaming de respuestas.
- Consultar los modelos disponibles cuando la API lo permita.
- Gestionar los parámetros de generación.
- Adaptar las respuestas de cada API a un formato común.
- Gestionar errores específicos de comunicación con los proveedores.
- Implementar las funcionalidades soportadas por cada proveedor, como tool calling.

Los Providers NO deben encargarse de:

- Gestionar sesiones o historiales de conversación.
- Guardar mensajes en SQLite.
- Gestionar proyectos.
- Implementar memoria de los agentes.
- Ejecutar procesos RAG.
- Decidir qué mensajes se incluyen en el contexto.
- Gestionar la lógica de los agentes.
- Implementar endpoints de FastAPI.
- Contener lógica propia de los Controllers o Services.

Estas responsabilidades corresponden a otras capas de la aplicación.

## 3. Estructura de archivos

```text
providers/
├── README.md
├── base.py
├── ollama_provider.py
├── openai_compatible.py
└── registry.py
```

### base.py

Define `ProviderModel`, `ProviderMessage`, `GenerationChunk` y `ModelProvider`. Los proveedores
implementan `list_models()`, `generate_stream()` y `embed()`. Los fragmentos de generación usan
`kind="token"` o `kind="thinking"` para que el consumidor los entregue por separado. Cuando el
proveedor devuelve contadores exactos, también emite `kind="usage"` con `prompt_tokens` y
`completion_tokens`; no se estiman tokens a partir del texto.

Cada implementación declara sus capacidades con `supports_num_ctx` y `supports_think` (ambas
`False` por defecto). El Chat Service solo envía `num_ctx` y `think` al proveedor que las admite, así
que los proveedores cloud nunca reciben esas opciones. Ollama activa ambas: traduce `num_ctx` a
`options.num_ctx` y `think` a su modo de razonamiento; si se omite, conserva el comportamiento
configurado por el modelo. Cuando el proveedor emite ambos canales, se normalizan
independientemente.

### ollama_provider.py

Implementa la comunicación con la API de Ollama.

Responsabilidades:

- Consultar los modelos instalados localmente.
- Obtener información de los modelos.
- Enviar mensajes a Ollama.
- Gestionar respuestas normales y streaming.
- Adaptar las respuestas al formato común.
- Gestionar errores de conexión con el servidor local.

La conexión predeterminada será:

`http://localhost:11434`

### openai_compatible.py

Implementa la comunicación con APIs compatibles con el formato de OpenAI.

Se utilizará inicialmente para OpenCode Zen.

También deberá permitir incorporar otros proveedores que utilicen una API compatible, configurando sus respectivas credenciales y direcciones base.

Responsabilidades:

- Establecer conexiones mediante API Key.
- Enviar solicitudes de generación.
- Gestionar respuestas normales y streaming.
- Consultar modelos disponibles cuando el proveedor lo permita.
- Adaptar las respuestas al formato común.
- Gestionar errores HTTP, autenticación y límites de solicitudes.

La URL base y la API key de cada proveedor cloud se guardan en la tabla `providers`. La API key se
cifra con Fernet usando `PROVIDER_ENCRYPTION_KEY` de `backend/.env`; el valor descifrado solo vive
en memoria durante la llamada al proveedor.

Para OpenCode Zen, el registro usa `provider_type="opencode_zen"` y
`base_url="https://opencode.ai/zen/v1"`. No se guarda una API key cloud en `.env`.
Para NVIDIA, se usa `provider_type="nvidia"` y
`base_url="https://integrate.api.nvidia.com/v1"`.

No se deben asumir las mismas capacidades para todos los proveedores compatibles. Cada uno puede tener diferencias en tool calling, streaming y otros parámetros.

### registry.py

Contiene el registro y mecanismo de resolución de proveedores.

Su responsabilidad es identificar qué implementación debe utilizarse según el proveedor asociado al modelo seleccionado.

Ejemplo conceptual:

- `ollama` → OllamaProvider.
- `opencode_zen` → OpenAICompatibleProvider.
- `nvidia` → OpenAICompatibleProvider.

El Registry debe permitir registrar nuevos proveedores sin modificar la lógica principal del Chat Service.

También debe validar que el proveedor solicitado esté registrado y que el modelo corresponda al proveedor indicado.

Ollama local siempre está disponible y usa el id del registro compartido (`ollama` si no existe la
fila). Los proveedores cloud se cargan desde la tabla `providers` del usuario autenticado. Si un
proveedor habilitado tiene configuración incompleta o credenciales ilegibles, el registry lo omite,
lo registra en `skipped_providers` y el chat lo informa con el evento `aviso` sin cortar el stream.

## 4. Flujo de funcionamiento

La selección y comunicación con los modelos seguirá este flujo:

1. El usuario selecciona un modelo desde React.
2. React envía el identificador del modelo y los mensajes a FastAPI.
3. El Controller recibe la solicitud.
4. El Chat Service procesa la solicitud y recupera el contexto necesario.
5. El Chat Service solicita al Registry la implementación correspondiente.
6. El Registry identifica el proveedor y devuelve su instancia.
7. El Provider seleccionado realiza la comunicación con la API correspondiente.
8. La respuesta se normaliza y regresa al Chat Service.
9. El Chat Service procesa y persiste la respuesta cuando corresponda.
10. El Controller devuelve la respuesta al cliente.

Ejemplo de identificadores:

```text
ollama:qwen3:4b
ollama:llama3.2:3b
opencode:gpt-oss-120b
```

El prefijo identifica el proveedor y el resto identifica el modelo dentro de ese proveedor.

## 5. Formato común

Los Providers deben ofrecer una interfaz consistente.

Los Services no deben necesitar conocer los detalles internos de cada API.

Por ejemplo, independientemente del proveedor, el sistema debería poder solicitar una generación utilizando un formato común:

```python
response = await provider.generate(
    model=model_name,
    messages=messages,
    **generation_options
)
```

Las respuestas deberán normalizarse para que el Chat Service pueda procesarlas sin depender del proveedor utilizado.

Cuando una funcionalidad no esté soportada por un proveedor, debe informarse mediante capacidades declaradas o errores controlados, no mediante comportamientos inventados.

## 6. Configuración y seguridad

Las configuraciones de los proveedores deben mantenerse fuera de sus implementaciones. El registro
crea Ollama desde `OLLAMA_BASE_URL` y carga proveedores cloud habilitados del usuario autenticado.
`GET /models` devuelve identificadores cualificados por el ID del proveedor, incluye el nombre y
distingue `provider_type` como `local` o `cloud`; requiere sesión y no devuelve credenciales.

Ejemplos de configuración:

- Nombre del proveedor.
- Base URL.
- API Key.
- Estado de conexión.
- Modelos disponibles.

Las API Keys:

- Nunca deben enviarse al frontend.
- No deben almacenarse directamente en el código fuente.
- Deben recuperarse desde una configuración segura del backend.
- No deben aparecer en logs ni mensajes de error.

Ollama no necesita una API Key para su instalación local habitual.

Los errores HTTP incluyen el código de estado, nunca el cuerpo de respuesta del proveedor ni sus
encabezados de autenticación. Para HTTP 429 el mensaje indica que puede tratarse de un límite de
solicitudes, cuota o capacidad temporal; si el proveedor envía `Retry-After` numérico, también se
indica cuánto esperar.

## 7. Reglas de desarrollo

Los agentes que trabajen en esta carpeta deben respetar las siguientes reglas:

1. Mantener una separación clara entre comunicación externa y lógica de negocio.
2. No implementar consultas a SQLite o ChromaDB dentro de los Providers.
3. No importar Services, Controllers o Routes.
4. Mantener una interfaz común para todos los proveedores.
5. Evitar duplicar implementaciones cuando varios proveedores compartan el mismo protocolo.
6. No asumir que todos los modelos soportan las mismas funcionalidades.
7. Gestionar correctamente errores, desconexiones y respuestas incompletas.
8. Mantener la compatibilidad con los Services existentes.
9. No modificar otras capas de la aplicación sin que sea necesario.
10. Añadir pruebas para cada implementación y sus funcionalidades.

## 8. Objetivo de arquitectura

El objetivo es que la aplicación pueda utilizar distintos proveedores sin modificar el funcionamiento del Chat Service.

La selección del proveedor debe ser transparente para el resto del sistema.

Agregar un nuevo proveedor debería requerir únicamente:

- Implementar o reutilizar la interfaz correspondiente.
- Registrar el proveedor.
- Configurar su API y credenciales.
- Adaptar sus capacidades específicas.

La carpeta `providers` debe funcionar como una capa independiente de comunicación con modelos de IA.