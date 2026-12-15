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


def _safe_detail(detail: str | None, api_key: str) -> str | None:
    if detail and api_key:
        return detail.replace(api_key, "[oculta]")
    return detail


def _http_status_message(
    provider_name: str,
    status_code: int,
    operation: str,
    retry_after: str | None = None,
    detail: str | None = None,
) -> str:
    message = (
        f"El proveedor {provider_name} respondió con HTTP {status_code} "
        f"{operation}."
    )
    if status_code == 429:
        message += (
            " El servicio limitó las solicitudes o alcanzó su cuota/capacidad; "
            "inténtalo de nuevo más tarde y revisa la cuota si persiste."
        )
        if retry_after and retry_after.isdigit():
            message += f" Espera al menos {retry_after} segundos."
    if detail:
        message += f" Detalle: {detail}"
    return message


class OpenAICompatibleProvider(ModelProvider):
    provider_type = "cloud"

    def __init__(
        self,
        provider_id: str,
        base_url: str,
        api_key: str,
        timeout: float = 120,
        transport: httpx.AsyncBaseTransport | None = None,
        provider_name: str | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("La API key del proveedor no puede estar vacía.")
        self.provider_id = provider_id
        self.provider_name = provider_name or provider_id
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            transport=self.transport,
            headers={"Authorization": f"Bearer {self.api_key}"},
        )

    async def list_models(self) -> list[ProviderModel]:
        try:
            async with self._client() as client:
                response = await client.get("/models")
                response.raise_for_status()
                models = response.json()["data"]
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                _http_status_message(
                    self.provider_name,
                    error.response.status_code,
                    "al listar modelos",
                    error.response.headers.get("Retry-After"),
                    _safe_detail(response_error_detail(error.response), self.api_key),
                )
            ) from error
        except (httpx.RequestError, KeyError, TypeError, ValueError) as error:
            raise ProviderError(
                f"No se pudieron consultar los modelos de {self.provider_name}."
            ) from error

        if not isinstance(models, list):
            raise ProviderError(f"{self.provider_name} devolvió un catálogo inválido.")
        return [
            ProviderModel(
                id=f"{self.provider_id}:{model['id']}",
                provider_id=self.provider_id,
                provider_type=self.provider_type,
                model=model["id"],
                provider_name=self.provider_name,
                capabilities=frozenset({"chat", "embeddings"}),
            )
            for model in models
            if isinstance(model, dict) and isinstance(model.get("id"), str)
        ]

    async def generate_stream(
        self,
        model: str,
        messages: Sequence[ProviderMessage],
        *,
        num_ctx: int | None = None,
        think: bool | None = None,
        tools: Sequence[dict[str, object]] | None = None,
    ) -> AsyncIterator[GenerationChunk]:
        # num_ctx y think son opciones de Ollama; en la nube se ignoran en silencio.
        payload = {
            "model": model,
            "messages": [_serialize_message(message) for message in messages],
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            payload["tools"] = list(tools)
        produced = False
        try:
            async with self._client() as client:
                async with client.stream(
                    "POST", "/chat/completions", json=payload
                ) as response:
                    if response.status_code >= 400:
                        await response.aread()
                        raise ProviderError(
                            _http_status_message(
                                self.provider_name,
                                response.status_code,
                                "al generar texto",
                                response.headers.get("Retry-After"),
                                _safe_detail(
                                    response_error_detail(response), self.api_key
                                ),
                            )
                        )
                    async for line in response.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if not data or data == "[DONE]":
                            continue
                        try:
                            event = json.loads(data)
                        except json.JSONDecodeError as error:
                            raise ProviderError(
                                f"{self.provider_name} devolvió un evento de streaming inválido."
                            ) from error
                        if not isinstance(event, dict):
                            raise ProviderError(
                                f"{self.provider_name} devolvió un evento de streaming inválido."
                            )
                        # Varios proveedores mandan el error como evento SSE con HTTP 200.
                        if event.get("error") is not None:
                            detail = _safe_detail(
                                error_detail_from_payload(event), self.api_key
                            )
                            raise ProviderError(
                                f"{self.provider_name} rechazó la solicitud: {detail or 'error desconocido'}"
                            )
                        usage = event.get("usage")
                        if isinstance(usage, dict):
                            prompt_tokens = usage.get("prompt_tokens")
                            completion_tokens = usage.get("completion_tokens")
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
                        choices = event.get("choices", [])
                        if not choices:
                            continue
                        if not isinstance(choices[0], dict):
                            raise ProviderError(
                                f"{self.provider_name} devolvió un evento de streaming inválido."
                            )
                        delta = choices[0].get("delta", {})
                        if not isinstance(delta, dict):
                            raise ProviderError(
                                f"{self.provider_id} devolvió un evento de streaming inválido."
                            )
                        thinking = next(
                            (
                                delta[key]
                                for key in ("reasoning_content", "thinking", "reasoning")
                                if isinstance(delta.get(key), str) and delta[key]
                            ),
                            None,
                        )
                        content = delta.get("content")
                        if isinstance(thinking, str) and thinking:
                            yield GenerationChunk(kind="thinking", content=thinking)
                        if isinstance(content, str) and content:
                            produced = True
                            yield GenerationChunk(kind="token", content=content)
                        calls = delta.get("tool_calls", [])
                        if not isinstance(calls, list):
                            raise ProviderError(
                                f"{self.provider_name} devolvió llamadas de "
                                "herramientas inválidas."
                            )
                        for call in calls:
                            if not isinstance(call, dict):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            function = call.get("function", {})
                            if not isinstance(function, dict):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            index = call.get("index")
                            call_id = call.get("id")
                            name = function.get("name")
                            arguments = function.get("arguments")
                            if index is not None and (
                                not isinstance(index, int) or isinstance(index, bool)
                            ):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            if call_id is not None and not isinstance(call_id, str):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            if name is not None and not isinstance(name, str):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            if arguments is not None and not isinstance(arguments, str):
                                raise ProviderError(
                                    f"{self.provider_name} devolvió llamadas de "
                                    "herramientas inválidas."
                                )
                            produced = True
                            yield GenerationChunk(
                                kind="tool_call",
                                content=arguments or "",
                                tool_call_index=(
                                    index if isinstance(index, int) else None
                                ),
                                tool_call_id=call_id,
                                tool_name=name,
                            )
            if not produced:
                raise ProviderError(
                    f"{self.provider_name} no devolvió ninguna respuesta."
                )
        except httpx.TimeoutException as error:
            raise ProviderError(
                f"{self.provider_name} tardó más de {self.timeout:g} s en responder. "
                "Prueba de nuevo o elige otro modelo."
            ) from error
        except httpx.RequestError as error:
            raise ProviderError(
                f"No se pudo completar la generación en {self.provider_name}."
            ) from error

    async def embed(self, model: str, inputs: Sequence[str]) -> list[list[float]]:
        try:
            async with self._client() as client:
                response = await client.post(
                    "/embeddings",
                    json={"model": model, "input": list(inputs)},
                )
                response.raise_for_status()
                records: list[dict[str, Any]] = response.json()["data"]
        except httpx.HTTPStatusError as error:
            raise ProviderError(
                _http_status_message(
                    self.provider_name,
                    error.response.status_code,
                    "al generar embeddings",
                    error.response.headers.get("Retry-After"),
                    _safe_detail(response_error_detail(error.response), self.api_key),
                )
            ) from error
        except (httpx.RequestError, KeyError, TypeError, ValueError) as error:
            raise ProviderError(
                f"No se pudieron generar embeddings con {self.provider_name}."
            ) from error

        if not isinstance(records, list) or any(
            not isinstance(record, dict)
            or not isinstance(record.get("embedding"), list)
            for record in records
        ):
            raise ProviderError(f"{self.provider_name} devolvió embeddings inválidos.")
        records.sort(key=lambda record: record.get("index", 0))
        return [record["embedding"] for record in records]


def _serialize_message(message: ProviderMessage) -> dict[str, object]:
    serialized: dict[str, object] = {
        "role": message.role,
        "content": message.content or None,
    }
    if message.images:
        # Formato multimodal de la API compatible con OpenAI.
        serialized["content"] = [
            {"type": "text", "text": message.content or ""},
            *(
                {"type": "image_url", "image_url": {"url": image}}
                for image in message.images
            ),
        ]
    if message.name is not None:
        serialized["name"] = message.name
    if message.tool_call_id is not None:
        serialized["tool_call_id"] = message.tool_call_id
    if message.tool_calls:
        serialized["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in message.tool_calls
        ]
    return serialized
