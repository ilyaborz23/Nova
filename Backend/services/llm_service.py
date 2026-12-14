import json
import time
import numpy as np
from google import genai
from google.genai import errors
from google.genai import types
from utils.app_config import AppConfig

# How many tool calls (save a lead, book) Gemini may make while answering one message
MAX_TOOL_ROUNDS = 4


class LLMService:
    """Calls Google Gemini. Runs only on the server."""

    def __init__(self):
        self.client = genai.Client(api_key=AppConfig.gemini_api_key)

    def get_reply(self, history, system_prompt, tools=None):
        """The assistant's answer to the conversation `history` ({role, content} list).

        `tools` maps a tool name to (declaration, handler). When Gemini decides to
        call a tool (for example to save a booking), the handler runs here and its
        result goes back to Gemini, which then writes the answer for the customer.
        """
        tools = tools or {}
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part(text=m["content"])],
            )
            for m in history
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=[types.Tool(function_declarations=[d for d, _ in tools.values()])] if tools else None,
            # We run the tools ourselves, so we control what they can touch
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        for _ in range(MAX_TOOL_ROUNDS + 1):
            response = self.client.models.generate_content(
                model=AppConfig.gemini_model, contents=contents, config=config
            )
            calls = response.function_calls or []
            if not calls:
                return response.text or ""

            contents.append(response.candidates[0].content)
            results = []
            for call in calls:
                if call.name not in tools:
                    result = {"ok": False, "error": f"Unknown tool {call.name}"}
                else:
                    _, handler = tools[call.name]
                    try:
                        result = handler(**(call.args or {}))
                    except (TypeError, AttributeError):  # unexpected or wrongly typed arguments
                        result = {"ok": False, "error": "Wrong arguments. Check the tool's parameters."}
                results.append(types.Part.from_function_response(name=call.name, response=result))
            contents.append(types.Content(role="user", parts=results))

        raise RuntimeError("The assistant called tools too many times")

    def extract_json(self, instructions, text):
        """Gemini reads `text` and answers only with a JSON object, as `instructions` describe."""
        response = self.client.models.generate_content(
            model=AppConfig.gemini_model,
            contents=text,
            config=types.GenerateContentConfig(
                system_instruction=instructions,
                response_mime_type="application/json",
                temperature=0.1,  # copy facts, don't be creative
            ),
        )
        result = json.loads(response.text or "{}")
        if not isinstance(result, dict):
            raise ValueError("The model did not answer with a JSON object")
        return result

    def embed(self, texts, task_type, batch=100, pause=0, retry_wait=1.5):
        """Embeddings of `texts` as a float32 matrix (one row per text, rows normalized).

        task_type: RETRIEVAL_DOCUMENT for knowledge base chunks, RETRIEVAL_QUERY for a question.
        Gemini's free tier counts every text against a per-minute limit: `batch` texts per call (100 at most)
        with `pause` seconds between calls; over the limit, a call is retried after `retry_wait`, 2x, 4x seconds.
        """
        rows = []
        for start in range(0, len(texts), batch):
            if start and pause:
                time.sleep(pause)
            for attempt in range(4):
                try:
                    response = self.client.models.embed_content(
                        model=AppConfig.embedding_model,
                        contents=texts[start:start + batch],
                        config=types.EmbedContentConfig(
                            task_type=task_type, output_dimensionality=AppConfig.embedding_size
                        ),
                    )
                    break
                except errors.APIError as err:
                    if err.code != 429 or attempt == 3:
                        raise
                    time.sleep(retry_wait * 2 ** attempt)
            rows.extend(e.values for e in response.embeddings)
        matrix = np.array(rows, dtype=np.float32)
        # Normalized vectors: cosine similarity is then just a dot product
        return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
