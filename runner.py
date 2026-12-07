"""Resumable think -> act -> observe loop for the web app.

Same logic as agent.py, but instead of blocking on input() it PAUSES when a risky
tool needs approval, so the Streamlit UI can show Approve / Deny buttons.
"""
import json
import time

import agent

class AgentRun:
    def __init__(self, client, task, model, max_steps=12, tool_functions=None, system_prompt=None):
        self.client, self.model, self.max_steps = client, model, max_steps
        self.tool_functions = tool_functions or agent.TOOL_FUNCTIONS
        self.rate_retries = 0
        self.messages = [{"role": "system", "content": system_prompt or agent.SYSTEM_PROMPT},
                        {"role": "user", "content": task}]
        self.step = 0
        self.seen = set()
        self.queue = []        
        self.pending = None    
        self.done = False
        self.final = None

    def advance(self, decision=None):
        """Generator of log events. Returns when finished or when approval is needed.
        decision: None, True (approve) or False (deny), for the pending call."""
        if self.pending is not None:
            if decision is None:
                return
            tc, name, args = self.pending
            self.pending = None
            if decision:
                result = self._run(name, args)
            else:
                result = "DENIED by the human. Do not retry. briefly say what was not saved and stop."
            yield from self._observe(tc, result)

        while not self.done:
            if self.queue:
                tc = self.queue.pop(0)
                name = tc["function"]["name"]
                try:
                    args = json.loads(tc["function"]["arguments"] or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments must be a JSON object")
                except Exception as e:
                    yield {"type": "act", "text": f"{name} (bad arguments)"}
                    yield from self._observe(tc, f"ERROR: could not parse arguments ({e}).")
                    continue
                yield {"type": "act", "text": f"{name}({_short(args)})"}
                if name in agent.RISKY:
                    self.pending = (tc, name, args)
                    yield {"type": "approval", "name": name, "args": args}
                    return 
                key = (name, json.dumps(args, sort_keys=True))
                if key in self.seen:
                    result = "You already made this exact call. Use the earlier result and move on."
                else:
                    result = self._run(name, args)
                self.seen.add(key)
                yield from self._observe(tc, result)
                continue

            if self.step >= self.max_steps:
                self.done = True
                yield {"type": "stop", "text": f"Step limit ({self.max_steps}) reached. Agent halted."}
                return
            self.step += 1
            yield {"type": "step", "text": f"Step {self.step}/{self.max_steps}"}
            try:
                resp = self.client.chat.completions.create(
                    model=self.model, messages=self.messages, tools=agent.TOOL_SCHEMAS,
                    tool_choice="auto", temperature=0)
            except Exception as e:
                yield {"type": "think", "text": f"API/tool-call error: {e}"}
                if "tool_use_failed" not in str(e):
                    self.done = True
                    yield {"type": "stop", "text": "Non-recoverable API error, halting."}
                    return
                self.messages.append({"role": "user", "content":
                                      "Your last tool call was malformed. Retry with valid JSON arguments."})
                continue
            msg = resp.choices[0].message
            yield {"type": "think", "text": (msg.content or "").strip() or "(going straight to a tool)"}
            if not msg.tool_calls:
                self.done, self.final = True, msg.content
                yield {"type": "final", "text": msg.content}
                return
            calls = [{"id": t.id, "type": "function",
                      "function": {"name": t.function.name, "arguments": t.function.arguments or "{}"}}
                     for t in msg.tool_calls]
            # assistant message must be appended BEFORE the tool results
            self.messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": calls})
            self.queue = list(calls)

    def _run(self, name, args):
        if name not in agent.TOOL_FUNCTIONS:
            return f"ERROR: unknown tool '{name}'. Valid tools: {', '.join(agent.TOOL_FUNCTIONS)}."
        try:
            return agent.TOOL_FUNCTIONS[name](**args)
        except TypeError as e:
            return f"ERROR: wrong arguments for {name}: {e}"
        except Exception as e:
            return f"ERROR: {e}"

    def _observe(self, tc, result):
        preview = result if len(result) < 400 else result[:400] + f"... [{len(result)} chars total]"
        yield {"type": "observe", "text": preview}
        self.messages.append({"role": "tool", "tool_call_id": tc["id"], "content": result})


def _short(args):
    return {k: (v if len(str(v)) < 80 else str(v)[:77] + "...") for k, v in args.items()}
