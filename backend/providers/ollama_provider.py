import json
from collections.abc import AsyncIterator, Sequence
from typing import Any

import httpx

from providers.base import (
    GenerationChunk,
    ModelProvider,
    ProviderError,
    ProviderMessage,
    ProviderModel,
    error_detail_from_payload,
    response_error_detail,
)


class OllamaProvider(ModelProvider):
    provider_id = "ollama"
    provider_type = "local"
    supports_num_ctx = True
    supports_think = True

    def __init__(
        self,
        base_url: str,
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
        provider_id: str | None = None,
    ) -> None:
        if provider_id is not None:
            self.provider_id = provider_id
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self.transport,
        )

    async def list_models(self) -> list[ProviderModel]:
        try:
            async with self._client() as client:
                response = await client.get("/api/tags")
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                f"Ollama respondió con HTTP {error.response.status_code} al listar modelos."
            ) from error
        except (httpx.RequestError, ValueError) as error:
            raise ProviderError("No se pudieron consultar los modelos de Ollama.") from error

        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            raise ProviderError("Ollama devolvió un catálogo de modelos inválido.")
        return [
            ProviderModel(
                id=f"{self.provider_id}:{model['name']}",
                provider_id=self.provider_id,
                provider_type=self.provider_type,
                model=model["name"],
                provider_name="Ollama",
                capabilities=frozenset({"chat", "num_ctx", "embeddings"}),
            )
            for model in payload["models"]
            if isinstance(model, dict) and isinstance(model.get("name"), str)
        ]

    async def get_model_context(self, model: str) -> tuple[int | None, int | None]:
        try:
            async with self._client() as client:
                response = await client.post("/api/show", json={"model": model})
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                f"Ollama respondió con HTTP {error.response.status_code} al consultar el modelo."
            ) from error
        except (httpx.RequestError, ValueError) as error:
            raise ProviderError("No se pudo consultar la información del modelo de Ollama.") from error

        model_info: Any = payload.get("model_info") if isinstance(payload, dict) else None
        if not isinstance(model_info, dict):
            raise ProviderError("Ollama devolvió información de modelo inválida.")
        context_length = None
        for key, value in model_info.items():
            if key.endswith(".context_length") and isinstance(value, int):
                context_length = value
                break

        num_ctx = None
        parameters = payload.get("parameters")
        if isinstance(parameters, str):
            for line in parameters.splitlines():
                name, separator, value = line.strip().partition(" ")
                if name == "num_ctx" and separator:
                    try:
                        num_ctx = int(value.strip())
                    except ValueError as error:
                        raise ProviderError(
                            "Ollama devolvió un num_ctx inválido para el modelo."
                        ) from error
                    break
        return context_length, num_ctx

    async def generate_stream(
        self,
        model: str,
        messages: Sequence[ProviderMessage],
        *,
        num_ctx: int | None = None,
        think: bool | None = None,
        tools: Sequence[dict[str, object]] | None = None,
    ) -> AsyncIterator[GenerationChunk]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                _serialize_message(message)
                for message in messages
            ],
            "stream": True,
        }
        if tools:
            payload["tools"] = list(tools)
        if num_ctx is not None:
            payload["options"] = {"num_ctx": num_ctx}
        if think is not None:
            payload["think"] = think

        produced = False
        try:
            async with self._client() as client:
                async with client.stream("POST", "/api/chat", json=payload) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        detail = response_error_detail(response)
                        message = (
                            f"Ollama respondió con HTTP {response.status_code} "
                            "al generar texto."
                        )
                        raise ProviderError(
                            f"{message} Detalle: {detail}" if detail else message
                        )
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        try:
                            event = json.loads(line)
                        except json.JSONDecodeError as error:
                            raise ProviderError("Ollama devolvió un evento de streaming inválido.") from error
                        if not isinstance(event, dict):
                            raise ProviderError("Ollama devolvió un evento de streaming inválido.")
                        # Ollama puede mandar un error en el medio del stream con HTTP 200.
                        if event.get("error") is not None:
                            detail = (
                                error_detail_from_payload(event)
                                or "error desconocido"
                            )
                            raise ProviderError(
                                f"Ollama no pudo generar la respuesta: {detail}"
                            )
                        message = event.get("message", {})
                        if not isinstance(message, dict):
                            raise ProviderError("Ollama devolvió un evento de streaming inválido.")
                        thinking = message.get("thinking")
                        content = message.get("content")
                        if isinstance(thinking, str) and thinking:
                            yield GenerationChunk(kind="thinking", content=thinking)
                        if isinstance(content, str) and content:
                            produced = True
                            yield GenerationChunk(kind="token", content=content)
                        calls = message.get("tool_calls", [])
                        if not isinstance(calls, list):
                            raise ProviderError(
                                "Ollama devolvió llamadas de herramientas "
                                "inválidas."
                            )
                        for index, call in enumerate(calls):
                            if not isinstance(call, dict):
                                raise ProviderError(
                                    "Ollama devolvió llamadas de herramientas "
                                    "inválidas."
                                )
                            function = call.get("function", {})
                            if not isinstance(function, dict):
                                raise ProviderError(
                                    "Ollama devolvió llamadas de herramientas "
                                    "inválidas."
                                )
                            name = function.get("name")
                            arguments = function.get("arguments")
                            if not isinstance(name, str) or not name:
                                raise ProviderError(
                                    "Ollama devolvió llamadas de herramientas "
                                    "inválidas."
                                )
                            if not isinstance(arguments, (str, dict)):
                                raise ProviderError(
                                    "Ollama devolvió llamadas de herramientas "
                                    "inválidas."
                                )
                            produced = True
                            yield GenerationChunk(
                                kind="tool_call",
                                content=(
                                    arguments
                                    if isinstance(arguments, str)
                                    else json.dumps(
                                        arguments,
                                        ensure_ascii=False,
                                        separators=(",", ":"),
                                    )
                                ),
                                tool_call_index=index,
                                tool_call_id=call.get("id")
                                if isinstance(call.get("id"), str)
                                else None,
                                tool_name=name,
                            )
                        if event.get("done") is True:
                            prompt_tokens = event.get("prompt_eval_count")
                            completion_tokens = event.get("eval_count")
                            if (
                                isinstance(prompt_tokens, int)
                                and not isinstance(prompt_tokens, bool)
                                and prompt_tokens >= 0
                                and isinstance(completion_tokens, int)
                                and not isinstance(completion_tokens, bool)
                                and completion_tokens >= 0
                            ):
                                yield GenerationChunk(
                                    kind="usage",
                                    content="",
                                    prompt_tokens=prompt_tokens,
                                    completion_tokens=completion_tokens,
                                )
            if not produced:
                raise ProviderError("Ollama no devolvió ninguna respuesta.")
        except httpx.TimeoutException as error:
            raise ProviderError(
                f"Ollama tardó más de {self.timeout:g} s en responder. "
                "Prueba de nuevo o elige otro modelo."
            ) from error
        except httpx.RequestError as error:
            raise ProviderError("No se pudo completar la generación en Ollama.") from error

    async def embed(self, model: str, inputs: Sequence[str]) -> list[list[float]]:
        try:
            async with self._client() as client:
                response = await client.post(
                    "/api/embed",
                    json={"model": model, "input": list(inputs)},
                )
                response.raise_for_status()
                embeddings = response.json()["embeddings"]
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                f"Ollama respondió con HTTP {error.response.status_code} al generar embeddings."
            ) from error
        except (httpx.RequestError, KeyError, TypeError, ValueError) as error:
            raise ProviderError("No se pudieron generar embeddings con Ollama.") from error

        if not isinstance(embeddings, list) or any(
            not isinstance(vector, list) for vector in embeddings
        ):
            raise ProviderError("Ollama devolvió embeddings con un formato inválido.")
        return embeddings


def _serialize_message(message: ProviderMessage) -> dict[str, Any]:
    serialized: dict[str, Any] = {
        "role": message.role,
        "content": message.content,
    }
    if message.images:
        # Ollama espera el base64 sin el prefijo de la data URL.
        serialized["images"] = [
            image.partition(",")[2] for image in message.images
        ]
    if message.name is not None:
        serialized["name"] = message.name
    if message.tool_call_id is not None:
        serialized["tool_call_id"] = message.tool_call_id
    if message.tool_calls:
        tool_calls = []
        for call in message.tool_calls:
            try:
                arguments = json.loads(call.arguments)
            except json.JSONDecodeError as error:
                raise ProviderError(
                    "No se pudo serializar una llamada de herramienta para Ollama."
                ) from error
            tool_calls.append(
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.name,
                        "arguments": arguments,
                    },
                }
            )
        serialized["tool_calls"] = tool_calls
    return serialized
