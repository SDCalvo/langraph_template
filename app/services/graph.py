import os
from typing import List, Optional

from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.graph import MessagesState, StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

from app.tools.basic import get_time
from app.tools.webcam import take_picture



async def _call_model(state: MessagesState) -> dict:
    messages: List[BaseMessage] = state["messages"]
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    temperature = float(os.getenv("OPENAI_TEMPERATURE", "0.7"))

    llm = ChatOpenAI(model=model_name, temperature=temperature, streaming=True)
    llm_with_tools = llm.bind_tools(_TOOLS)
    ai_message: AIMessage = await llm_with_tools.ainvoke(messages)
    return {"messages": [ai_message]}


_TOOLS = [get_time, take_picture]
_tool_node = ToolNode(_TOOLS)


_builder = StateGraph(MessagesState)
_builder.add_node("agent", _call_model)
_builder.add_node("tools", _tool_node)

def _ingest_images(state: MessagesState) -> dict:
    # If the last assistant message included tool calls and ToolNode returned data URIs,
    # convert them into an image message part so the model can "see" the picture next turn.
    # ToolNode will append ToolMessage(s) with the string output; we wrap as an image_url part.
    new_messages: list[BaseMessage] = []
    for m in state["messages"]:
        if isinstance(m, ToolMessage):
            # Only ingest images produced by our webcam tool
            tool_name = getattr(m, "name", None)
            if tool_name == "take_picture":
                data = (m.content or "").strip()
                if data.startswith("data:image/"):
                    new_messages.append(
                        HumanMessage(
                            content=[
                                {"type": "image_url", "image_url": {"url": data}}
                            ]
                        )
                    )
        else:
            # keep other messages unchanged
            pass
    return {"messages": new_messages} if new_messages else {}

_builder.add_node("ingest_images", _ingest_images)

# Start → agent; if the agent emits tool calls, go to tools; else END
_builder.add_edge(START, "agent")
_builder.add_conditional_edges("agent", tools_condition)
_builder.add_edge("tools", "ingest_images")
_builder.add_edge("ingest_images", "agent")


GRAPH = _builder.compile()


def _build_content_parts(
    prompt: Optional[str],
    image_url: Optional[str],
    image_b64: Optional[str],
    image_mime_type: str,
) -> List[dict]:
    parts: List[dict] = []
    if prompt:
        parts.append({"type": "text", "text": prompt})
    if image_url:
        parts.append({"type": "image_url", "image_url": {"url": image_url}})
    if image_b64:
        parts.append({
            "type": "image_url",
            "image_url": {"url": f"data:{image_mime_type};base64,{image_b64}"},
        })
    if not parts:
        parts = [{"type": "text", "text": ""}]
    return parts


def generate_via_graph(
    prompt: Optional[str] = None,
    image_url: Optional[str] = None,
    image_b64: Optional[str] = None,
    image_mime_type: str = "image/jpeg",
) -> str:
    content_parts = _build_content_parts(prompt, image_url, image_b64, image_mime_type)
    state = GRAPH.invoke({"messages": [HumanMessage(content=content_parts)]})
    messages: List[BaseMessage] = state["messages"]
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            return msg.content or ""
    return ""


async def generate_via_graph_async(
    prompt: Optional[str] = None,
    image_url: Optional[str] = None,
    image_b64: Optional[str] = None,
    image_mime_type: str = "image/jpeg",
) -> str:
    content_parts = _build_content_parts(prompt, image_url, image_b64, image_mime_type)
    state = await GRAPH.ainvoke({"messages": [HumanMessage(content=content_parts)]})
    messages: List[BaseMessage] = state["messages"]
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            return msg.content or ""
    return ""


async def stream_via_graph_messages(
    prompt: Optional[str] = None,
    image_url: Optional[str] = None,
    image_b64: Optional[str] = None,
    image_mime_type: str = "image/jpeg",
):
    """Yield text token chunks from the graph using stream_mode="messages"."""
    content_parts = _build_content_parts(prompt, image_url, image_b64, image_mime_type)
    async for chunk, meta in GRAPH.astream(
        {"messages": [HumanMessage(content=content_parts)]},
        stream_mode=["messages"],
    ):
        text = getattr(chunk, "content", None)
        if text:
            yield text


