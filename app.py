import json
import time
from typing import Any, Dict, List

import gradio as gr

from sql_agent_core import SQLAgent, TraceEvent


def _format_tool_call(ev: TraceEvent) -> str:
    name = ev.data.get("name")
    args = ev.data.get("arguments")
    return f"Calling tool `{name}` with args:\n{json.dumps(args, indent=2)}"


def _format_sql(ev: TraceEvent) -> str:
    return f"Executing SQL:\n{ev.data.get('query')}"


def _format_tool_result(ev: TraceEvent) -> str:
    name = ev.data.get("name")
    result = ev.data.get("result")
    # Keep results readable in the trace panel
    if isinstance(result, list) and len(result) > 20:
        preview = result[:20]
        return f"Result from `{name}` (showing 20/{len(result)}):\n{json.dumps(preview, indent=2)}\n..."
    return f"Result from `{name}`:\n{json.dumps(result, indent=2) if not isinstance(result, str) else result}"


def chat_submit(
    user_message: str,
    chat_history: List[Dict[str, str]],
    trace_lines: List[str],
    session_input_list: List[Dict[str, Any]],
):
    """
    Gradio streaming handler.
    - chat_history: list of (user, assistant) tuples
    - trace_lines: list of markdown-ish strings for the trace panel
    - session_input_list: the running Responses API `input` list, persisted across turns
    """
    if user_message is None or not user_message.strip():
        yield chat_history, trace_lines, session_input_list
        return

    agent = SQLAgent(model="gpt-5")

    # Gradio 6 Chatbot expects a list of message dicts: {"role": "...", "content": "..."}
    chat_history = chat_history + [
        {"role": "user", "content": user_message},
        {"role": "assistant", "content": ""},
    ]
    trace_lines = trace_lines + [f"### User\n{user_message}"]
    yield chat_history, trace_lines, session_input_list

    final_text = ""
    result = None
    gen = agent.run(user_question=user_message, prior_input=session_input_list)
    while True:
        try:
            ev = next(gen)
        except StopIteration as e:
            result = e.value
            break

        if ev.type == "model_request":
            trace_lines.append("### Model\nRequesting next step…")
        elif ev.type == "tool_call":
            trace_lines.append("### Tool call\n" + _format_tool_call(ev))
        elif ev.type == "sql":
            trace_lines.append("### SQL\n" + _format_sql(ev))
        elif ev.type == "tool_result":
            trace_lines.append("### Tool result\n" + _format_tool_result(ev))
        elif ev.type == "final":
            final_text = ev.data.get("text", "")

        # Update UI live
        if final_text:
            chat_history[-1]["content"] = final_text
        yield chat_history, trace_lines, session_input_list

        # Tiny delay so the trace feels “live” even on fast runs
        time.sleep(0.05)

    if isinstance(result, dict) and "input_list" in result:
        session_input_list = result["input_list"]

    yield chat_history, trace_lines, session_input_list


with gr.Blocks(
    title="SQL Agent (Chinook) — Tool Trace",
) as demo:
    gr.Markdown(
        """
        ## SQL Agent Chat (Chinook)
        Ask questions about the `Chinook.db` SQLite database. The right panel shows **live tool calls** and **executed SQL**.
        """
    )

    state_input_list = gr.State([])  # Responses API running input list (persists across turns)
    state_trace = gr.State([])       # Trace lines

    with gr.Row():
        with gr.Column(scale=3):
            chatbot = gr.Chatbot(
                label="Chat",
                height=560,
                buttons=["copy", "copy_all"],
                layout="bubble",
            )
            msg = gr.Textbox(
                label="Message",
                placeholder="e.g. Which genre has the longest average track length?",
            )
            with gr.Row():
                send = gr.Button("Send", variant="primary")
                clear = gr.Button("Clear")

        with gr.Column(scale=2):
            gr.Markdown("### Live tool trace")
            trace = gr.Markdown(value="", elem_id="trace_panel")

    def _trace_render(lines: List[str]) -> str:
        if not lines:
            return "Waiting…"
        return "\n\n---\n\n".join(lines)

    def _clear():
        return [], [], [], "Waiting…"

    def _submit_wrapper(user_message, chat_history, trace_lines, session_input_list):
        for ch, tl, il in chat_submit(user_message, chat_history, trace_lines, session_input_list):
            yield ch, tl, il, _trace_render(tl)

    send.click(
        _submit_wrapper,
        inputs=[msg, chatbot, state_trace, state_input_list],
        outputs=[chatbot, state_trace, state_input_list, trace],
    )
    msg.submit(
        _submit_wrapper,
        inputs=[msg, chatbot, state_trace, state_input_list],
        outputs=[chatbot, state_trace, state_input_list, trace],
    )
    clear.click(_clear, outputs=[chatbot, state_trace, state_input_list, trace])


if __name__ == "__main__":
    demo.launch(
        theme=gr.themes.Soft(),
        css="""
        .container { max-width: 1100px; margin: 0 auto; }
        #trace_panel { height: 560px; overflow: auto; }
        """,
    )

