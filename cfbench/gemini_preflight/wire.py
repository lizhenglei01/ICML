"""Adapted from namkoong-lab/MBABench-2.0 d3fc95f, Apache-2.0.
Only in-memory wire conversion. Removed vendor fallbacks, logging and HTTP layer.
See LICENSE and README.md. Original source has no separate copyright header.
"""

import copy, json, re, time, threading

CHAT_MAX_TOKENS = 0
_turns = {}  # turn number -> the assistant message exactly as returned
_turn_lock = threading.Lock()
_turn_seq = [0]
_last_tools = [
    None
]  # the attempt's latest tool list, for requests that arrive without one
_OUR_ITEM = re.compile(r"^(?:rs|msg|fc)_tr(\d+)_\d+$")


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "\n\n".join(
        p.get("text", "")
        for p in content or []
        if isinstance(p, dict)
        and p.get("type") in ("input_text", "output_text", "text")
    )


def _user_content(content):
    """A string, or a list of chat parts when the message carries images."""
    if isinstance(content, str):
        return content
    parts = []
    for p in content or []:
        if not isinstance(p, dict):
            continue
        if p.get("type") in ("input_text", "output_text", "text"):
            parts.append({"type": "text", "text": p.get("text", "")})
        elif p.get("type") == "input_image" and p.get("image_url"):
            parts.append({"type": "image_url", "image_url": {"url": p["image_url"]}})
    if all(p["type"] == "text" for p in parts):
        return "\n\n".join(p["text"] for p in parts)
    return parts


def responses_to_chat(req: dict):
    """(chat request body, notes on anything that could not be carried over)."""
    notes = []
    items = req.get("input") or []
    if isinstance(items, str):
        items = [{"type": "message", "role": "user", "content": items}]
    system = [req["instructions"]] if req.get("instructions") else []
    k = 0
    while (
        k < len(items)
        and items[k].get("type", "message") == "message"
        and items[k].get("role") in ("system", "developer")
    ):
        system.append(_text(items[k].get("content")))
        k += 1
    msgs = (
        [{"role": "system", "content": "\n\n".join(s for s in system if s)}]
        if system
        else []
    )
    call_ids = {it.get("call_id") for it in items if it.get("type") == "function_call"}
    replayed, loose = set(), None

    def flush():
        nonlocal loose
        if loose is not None:
            if not loose["tool_calls"]:
                del loose["tool_calls"]
            msgs.append(loose)
            loose = None

    for it in items[k:]:
        kind, role = it.get("type", "message"), it.get("role")
        if kind in ("reasoning", "function_call") or (
            kind == "message" and role == "assistant"
        ):
            ours = _OUR_ITEM.match(str(it.get("id") or ""))
            turn = int(ours.group(1)) if ours else None
            with _turn_lock:
                orig = copy.deepcopy(_turns.get(turn)) if turn is not None else None
            if orig is not None:
                if turn not in replayed:
                    flush()
                    replayed.add(turn)
                    if orig.get("tool_calls"):  # only calls still in Codex's history
                        orig["tool_calls"] = [
                            c for c in orig["tool_calls"] if c.get("id") in call_ids
                        ]
                        if not orig["tool_calls"]:
                            del orig["tool_calls"]
                    if orig.get("content") or orig.get("tool_calls"):
                        msgs.append(orig)
                continue
            if kind == "reasoning":
                notes.append("reasoning item from another source dropped")
                continue
            if loose is None:
                loose = {"role": "assistant", "content": None, "tool_calls": []}
            if kind == "message":
                loose["content"] = (loose["content"] or "") + _text(it.get("content"))
            else:
                loose["tool_calls"].append(
                    {
                        "id": it.get("call_id"),
                        "type": "function",
                        "function": {
                            "name": it.get("name"),
                            "arguments": it.get("arguments") or "{}",
                        },
                    }
                )
            continue
        flush()
        if kind == "function_call_output":
            out = it.get("output")
            images = []
            if isinstance(out, list):
                parts = _user_content(out)
                if not isinstance(parts, str):
                    images = [p for p in parts if p["type"] == "image_url"]
                out = _text(out)
            msgs.append(
                {
                    "role": "tool",
                    "tool_call_id": it.get("call_id"),
                    "content": out or "",
                }
            )
            if images:
                msgs.append({"role": "user", "content": images})
        elif kind == "message":
            msgs.append(
                {
                    "role": "user" if role in ("system", "developer", None) else role,
                    "content": _user_content(it.get("content")),
                }
            )
        else:
            notes.append(f"input item of type {kind} dropped")
    flush()

    body = {
        "model": req.get("model"),
        "messages": msgs,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    tools = []
    for tool in req.get("tools") or []:
        if tool.get("type") != "function":
            notes.append(f"tool of type {tool.get('type')} dropped")
            continue
        fn = {
            "name": tool.get("name"),
            "parameters": tool.get("parameters")
            or {"type": "object", "properties": {}},
        }
        if tool.get("description"):
            fn["description"] = tool["description"]
        tools.append({"type": "function", "function": fn})
    if tools:
        body["tools"] = tools
        choice = req.get("tool_choice")
        if isinstance(choice, str):
            body["tool_choice"] = choice
        elif isinstance(choice, dict) and choice.get("name"):
            body["tool_choice"] = {
                "type": "function",
                "function": {"name": choice["name"]},
            }
        if "parallel_tool_calls" in req:
            body["parallel_tool_calls"] = req["parallel_tool_calls"]
        with _turn_lock:
            _last_tools[0] = copy.deepcopy(tools)
    elif any(m.get("tool_calls") or m.get("role") == "tool" for m in msgs):
        # 2026-09-24: Codex's context compaction ("CONTEXT CHECKPOINT COMPACTION", at
        # ~245k tokens) sends the whole history, tool calls and results included, with
        # no tools. Bedrock refuses a history that uses tools without a tool list
        # (Forge: 400 "The configured provider rejected the request"); Codex retried 15
        # times and the attempt would have failed (Opus 5 task 13). One relay serves one
        # attempt, so its own last tool list goes back, with no tool_choice: Bedrock
        # has no "none" (400), and "auto" is the default.
        with _turn_lock:
            last = copy.deepcopy(_last_tools[0])
        if last:
            body["tools"] = last
            notes.append(
                "tools re-attached: history has tool calls, request had no tools"
            )
    effort = (req.get("reasoning") or {}).get("effort")
    if effort:
        body["reasoning_effort"] = effort
    return body, notes


class ChatStream:
    """Turns one streamed chat completion into the Responses events Codex
    reads (the same event shapes Forge's own /v1/responses sends)."""

    def __init__(self, emit, model, turn):
        self.emit, self.model, self.turn = emit, model, turn
        self.rid, self.created, self.seq = f"resp_tr{turn}", int(time.time()), 0
        self.items = []  # output items in order of first appearance
        self.reasoning = self.message = None
        self.calls = {}  # chat tool-call index -> accumulated call
        self.extra = {}  # other assistant-message fields the provider sent
        self.usage = self.finish_reason = self.error = None

    def _ev(self, kind, **fields):
        self.seq += 1
        self.emit(kind, {"type": kind, **fields, "sequence_number": self.seq})

    def _response(self, status, **fields):
        return {
            "id": self.rid,
            "object": "response",
            "created_at": self.created,
            "status": status,
            "model": self.model,
            "output": [],
            **fields,
        }

    def start(self):
        self._ev("response.created", response=self._response("in_progress"))

    def _open(self, kind):
        entry = {
            "kind": kind,
            "index": len(self.items),
            "text": "",
            "id": f"{'rs' if kind == 'reasoning' else 'msg'}_tr{self.turn}_{len(self.items)}",
        }
        self.items.append(entry)
        if kind == "reasoning":
            self._ev(
                "response.output_item.added",
                output_index=entry["index"],
                item={
                    "id": entry["id"],
                    "type": "reasoning",
                    "summary": [],
                    "content": [],
                },
            )
            self._ev(
                "response.reasoning_summary_part.added",
                item_id=entry["id"],
                output_index=entry["index"],
                summary_index=0,
                part={"type": "summary_text", "text": ""},
            )
        else:
            self._ev(
                "response.output_item.added",
                output_index=entry["index"],
                item={
                    "id": entry["id"],
                    "type": "message",
                    "role": "assistant",
                    "status": "in_progress",
                    "content": [],
                },
            )
            self._ev(
                "response.content_part.added",
                item_id=entry["id"],
                output_index=entry["index"],
                content_index=0,
                part={
                    "type": "output_text",
                    "annotations": [],
                    "logprobs": [],
                    "text": "",
                },
            )
        return entry

    def feed(self, chunk: dict):
        if chunk.get("error"):
            self.error = chunk["error"]
            return
        if chunk.get("usage"):
            self.usage = chunk["usage"]
        for choice in chunk.get("choices") or []:
            self.finish_reason = choice.get("finish_reason") or self.finish_reason
            delta = choice.get("delta") or {}
            thought = delta.get("reasoning_content") or delta.get("reasoning")
            if isinstance(thought, str) and thought:
                if self.reasoning is None:
                    self.reasoning = self._open("reasoning")
                self.reasoning["text"] += thought
                self._ev(
                    "response.reasoning_summary_text.delta",
                    item_id=self.reasoning["id"],
                    output_index=self.reasoning["index"],
                    summary_index=0,
                    delta=thought,
                )
            text = delta.get("content")
            if isinstance(text, str) and text:
                if self.message is None:
                    self.message = self._open("message")
                self.message["text"] += text
                self._ev(
                    "response.output_text.delta",
                    item_id=self.message["id"],
                    output_index=self.message["index"],
                    content_index=0,
                    delta=text,
                    logprobs=[],
                )
            for call in delta.get("tool_calls") or []:
                acc = self.calls.setdefault(
                    call.get("index", len(self.calls)),
                    {"id": None, "name": "", "arguments": "", "extra": {}},
                )
                acc["id"] = call.get("id") or acc["id"]
                fn = call.get("function") or {}
                if fn.get("name") and not acc["name"]:
                    acc["name"] = fn["name"]
                acc["arguments"] += fn.get("arguments") or ""
                acc["extra"].update(
                    {
                        k: v
                        for k, v in call.items()
                        if k not in ("index", "id", "type", "function")
                        and v is not None
                    }
                )
            self.extra.update(
                {
                    k: v
                    for k, v in delta.items()
                    if k
                    not in (
                        "role",
                        "content",
                        "reasoning_content",
                        "reasoning",
                        "tool_calls",
                    )
                    and v is not None
                }
            )

    def _usage(self):
        u = self.usage or {}
        prompt, completion = (
            u.get("prompt_tokens") or 0,
            u.get("completion_tokens") or 0,
        )
        # Thinking a provider bills but leaves out of completion_tokens (Gemini).
        hidden = max(0, (u.get("total_tokens") or 0) - prompt - completion)
        reasoning = (
            (u.get("completion_tokens_details") or {}).get("reasoning_tokens")
            or (u.get("output_tokens_details") or {}).get("reasoning_tokens")
            or 0
        )
        return {
            "input_tokens": prompt,
            "input_tokens_details": {
                "cached_tokens": (u.get("prompt_tokens_details") or {}).get(
                    "cached_tokens"
                )
                or 0
            },
            "output_tokens": completion + hidden,
            "output_tokens_details": {"reasoning_tokens": reasoning + hidden},
            "total_tokens": prompt + completion + hidden,
        }

    def _outcome(self):
        """("completed" | "incomplete" | "failed", detail) for the whole reply."""
        if self.error is not None:
            err = (
                self.error
                if isinstance(self.error, dict)
                else {"message": str(self.error)}
            )
            return "failed", {
                "code": str(err.get("code") or "server_error"),
                "message": str(err.get("message") or err)[:2000],
            }
        if self.finish_reason == "length":
            return "incomplete", {"reason": "max_output_tokens"}
        if self.finish_reason == "content_filter":
            return "incomplete", {"reason": "content_filter"}
        if self.finish_reason is None:
            # The provider closed the stream before its finish_reason chunk: a
            # dropped call, whatever had already arrived. Passed on as
            # "completed", a reply of reasoning alone made Codex end the task
            # (2026-09-23, Kimi task 43: 471 s of thinking, stream cut, no
            # answer, no tool call, exit 0, no workbook). Failed → Codex retries.
            partial = bool(self.reasoning or self.message or self.calls)
            return "failed", {
                "code": "server_error",
                "message": "upstream stream ended without a finish_reason"
                + (" (partial reply discarded)" if partial else " (no reply)"),
            }
        if self.finish_reason not in (None, "stop", "tool_calls", "function_call"):
            # The provider stopped the reply for its own reason, e.g. Gemini's
            # "function_call_filter: MALFORMED_FUNCTION_CALL" (a tool call it
            # could not parse, sent back as plain text): passed on as a
            # finished answer, Codex would end the task there (2026-09-21,
            # Gemini light test).
            return "failed", {
                "code": "server_error",
                "message": f"provider stopped the reply: {self.finish_reason}",
            }
        return "completed", None

    def finish(self):
        status, detail = self._outcome()
        if status != "completed":
            # No item of a reply that did not finish is completed: Codex adds
            # completed items to its history, and the retry it makes must not
            # carry a cut-off or garbled turn.
            if status == "failed":
                self._ev(
                    "response.failed", response=self._response("failed", error=detail)
                )
            else:
                self._ev(
                    "response.incomplete",
                    response=self._response(
                        "incomplete", incomplete_details=detail, usage=self._usage()
                    ),
                )
            return
        output = []
        if self.reasoning:
            r = self.reasoning
            part = {"type": "summary_text", "text": r["text"]}
            self._ev(
                "response.reasoning_summary_text.done",
                item_id=r["id"],
                output_index=r["index"],
                summary_index=0,
                text=r["text"],
            )
            self._ev(
                "response.reasoning_summary_part.done",
                item_id=r["id"],
                output_index=r["index"],
                summary_index=0,
                part=part,
            )
            item = {
                "id": r["id"],
                "type": "reasoning",
                "summary": [part],
                "content": [],
            }
            self._ev("response.output_item.done", output_index=r["index"], item=item)
            output.append(item)
        if self.message:
            m = self.message
            part = {
                "type": "output_text",
                "annotations": [],
                "logprobs": [],
                "text": m["text"],
            }
            self._ev(
                "response.output_text.done",
                item_id=m["id"],
                output_index=m["index"],
                content_index=0,
                text=m["text"],
                logprobs=[],
            )
            self._ev(
                "response.content_part.done",
                item_id=m["id"],
                output_index=m["index"],
                content_index=0,
                part=part,
            )
            item = {
                "id": m["id"],
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [
                    {"type": "output_text", "text": m["text"], "annotations": []}
                ],
            }
            self._ev("response.output_item.done", output_index=m["index"], item=item)
            output.append(item)
        tool_calls = []
        for n in sorted(self.calls):
            acc = self.calls[n]
            call_id = acc["id"] or f"call_tr{self.turn}_{n}"
            index = len(self.items) + len(tool_calls)
            item = {
                "id": f"fc_tr{self.turn}_{index}",
                "type": "function_call",
                "status": "completed",
                "call_id": call_id,
                "name": acc["name"],
                "arguments": acc["arguments"] or "{}",
            }
            self._ev("response.output_item.done", output_index=index, item=item)
            output.append(item)
            tool_calls.append(
                {
                    "id": call_id,
                    "type": "function",
                    "function": {
                        "name": acc["name"],
                        "arguments": acc["arguments"] or "{}",
                    },
                    **acc["extra"],
                }
            )
        message = {
            "role": "assistant",
            "content": (self.message or {}).get("text") or None,
            **self.extra,
        }
        if tool_calls:
            message["tool_calls"] = tool_calls
        if self.reasoning:
            message["reasoning_content"] = self.reasoning["text"]
        with _turn_lock:
            _turns[self.turn] = message
        self._ev(
            "response.completed",
            response=self._response("completed", output=output, usage=self._usage()),
        )
