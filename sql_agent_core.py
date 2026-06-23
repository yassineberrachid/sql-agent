import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Generator, List, Optional

from dotenv import load_dotenv
from openai import OpenAI

from db_utils import execute_query, get_table_schema, list_tables


@dataclass
class TraceEvent:
    type: str
    data: Dict[str, Any]


class SQLAgent:
    """
    Minimal SQL agent runner using the OpenAI Responses API.
    Emits trace events so a UI can show tool calls + outputs "in real time".
    """

    def __init__(self, model: str = "gpt-5"):
        load_dotenv()
        self.client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        self.model = model

        # Tools in the Responses API format (as in the docs)
        self.tools = [
            {
                "type": "function",
                "name": "list_tables",
                "description": "List all table names in the SQLite database.",
                "parameters": {"type": "object", "properties": {}},
            },
            {
                "type": "function",
                "name": "get_table_schema",
                "description": "Return the CREATE TABLE statement (schema) for a table.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "table_name": {"type": "string", "description": "Table name"},
                    },
                    "required": ["table_name"],
                },
            },
            {
                "type": "function",
                "name": "execute_query",
                "description": "Execute a SQL SELECT query and return rows (or an error message).",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "SQL SELECT query"},
                    },
                    "required": ["query"],
                },
            },
        ]

        # Keep this intentionally short; the UI will show tool traces anyway.
        self.instructions = (
            "You are a SQL assistant for a SQLite database.\n"
            "Use tools to: list tables, inspect schema, run SELECT queries.\n"
            "Never use INSERT/UPDATE/DELETE/DROP.\n"
            "If a query errors, revise it and try again.\n"
            "When you respond, be concise. If helpful, add a short explanation based on tool results."
        )

    def _tool_execute(self, name: str, args: Dict[str, Any]) -> Any:
        if name == "list_tables":
            return list_tables()
        if name == "get_table_schema":
            return get_table_schema(args["table_name"])
        if name == "execute_query":
            return execute_query(args["query"])
        return {"error": f"Unknown tool: {name}"}

    def run(
        self,
        user_question: str,
        prior_input: Optional[List[Dict[str, Any]]] = None,
    ) -> Generator[TraceEvent, None, Dict[str, Any]]:
        """
        Runs the agent until it produces a final answer.
        Yields TraceEvent objects as it goes.
        Returns a dict with keys: { "final_text": str, "input_list": list }
        """
        input_list: List[Dict[str, Any]] = list(prior_input or [])
        input_list.append({"role": "user", "content": user_question})

        yield TraceEvent("user", {"text": user_question})

        while True:
            yield TraceEvent("model_request", {"model": self.model})

            response = self.client.responses.create(
                model=self.model,
                instructions=self.instructions,
                tools=self.tools,
                input=input_list,
            )

            # Append output to the running input list (docs pattern)
            input_list += response.output

            function_calls = [item for item in response.output if item.type == "function_call"]
            if not function_calls:
                final_text = response.output_text or ""
                yield TraceEvent("final", {"text": final_text})
                return {"final_text": final_text, "input_list": input_list}

            for call in function_calls:
                args = json.loads(call.arguments or "{}")
                yield TraceEvent(
                    "tool_call",
                    {"name": call.name, "arguments": args, "call_id": call.call_id},
                )

                result = self._tool_execute(call.name, args)

                # For UI friendliness: show query separately when present
                if call.name == "execute_query" and isinstance(args, dict) and "query" in args:
                    yield TraceEvent("sql", {"query": args["query"]})

                yield TraceEvent("tool_result", {"name": call.name, "result": result})

                # Docs pattern: output is a JSON string of an object
                input_list.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": json.dumps({"result": result}),
                    }
                )

