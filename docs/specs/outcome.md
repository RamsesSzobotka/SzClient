# Spec: Outcome

## Problema

Usar agentes de IA exige configurar por separado prompts, herramientas, modelos y entornos de
ejecución. Crear un agente especializado requiere conocimientos técnicos, y coordinar varios agentes
o darles acceso controlado a un proyecto real no está al alcance de un usuario común.

## Outcome

El usuario consigue, en una sola interfaz conversacional y sin escribir código:

- Conversar con modelos locales (Ollama) o en la nube eligiendo el modelo en la misma pantalla.
- Crear y editar agentes especializados con instrucciones en lenguaje natural.
- Delegar una tarea a un agente principal (Plan o Build) y que este coordine subagentes.
- Trabajar sobre un workspace leyendo y modificando archivos, con ejecución de comandos solo tras
  aprobación explícita.
- Usar herramientas externas de servidores MCP.
- Retomar el trabajo: conversaciones, agentes y ejecuciones persisten.

## Criterios de éxito medibles (MVP)

1. Iniciar una conversación con un modelo local en menos de un minuto.
2. Crear un agente especializado sin tocar archivos de configuración.
3. Delegar una tarea a un agente y ver el resultado.
4. Ejecutar un comando solo aprobándolo; si se deniega, no se ejecuta.
5. Retomar conversaciones y ejecuciones guardadas tras reiniciar la aplicación.

Nada fuera del workspace es accesible. Conversaciones, agentes y ejecuciones persisten en SQLite.

## Fuera de alcance

Comunicación directa entre subagentes, delegación recursiva, ejecución paralela de agentes, memoria
de largo plazo, colaboración multiusuario y control de versiones integrado.

## Referencias

- Requisitos completos: [PRD](../PRD.MD) (RF-01..RF-16, secciones 11 a 14).
- Solución técnica: [architecture.md](../architecture.md).
- Criterios verificados: [acceptance-criteria.md](acceptance-criteria.md).
