# core/loop.py

import asyncio
import json
import re
import traceback  # Add this import

from core.context import AgentContext
from core.session import MultiMCP
from core.strategy import decide_next_action
from modules.action import ToolCallResult, parse_function_call
from modules.memory import MemoryItem
from modules.perception import PerceptionResult, extract_perception


class AgentLoop:
    def __init__(self, user_input: str, dispatcher: MultiMCP):
        self.context = AgentContext(user_input)
        self.dispatcher = dispatcher
        self.tools = dispatcher.get_all_tools()

    def tool_expects_input(self, tool_name: str) -> bool:
        tool = next(
            (t for t in self.tools if getattr(t, "name", None) == tool_name), None
        )
        if not tool:
            return False
        parameters = getattr(tool, "parameters", {})
        return list(parameters.keys()) == ["input"]

    async def run(self) -> str:
        print(f"[agent] Starting session: {self.context.session_id}")

        try:
            max_steps = self.context.agent_profile.max_steps
            query = self.context.user_input

            for step in range(max_steps):
                self.context.step = step
                print(f"[loop] Step {step + 1} of {max_steps}")

                # 🧠 Perception
                perception_raw = await extract_perception(query)

                # ✅ Exit cleanly on FINAL_ANSWER
                # ✅ Handle string outputs safely before trying to parse
                if isinstance(perception_raw, str):
                    pr_str = perception_raw.strip()

                    # Clean exit if it's a FINAL_ANSWER
                    if pr_str.startswith("FINAL_ANSWER:"):
                        self.context.final_answer = pr_str
                        break

                    # Detect LLM echoing the prompt
                    if (
                        "Your last tool produced this result" in pr_str
                        or "Original user task:" in pr_str
                    ):
                        print(
                            "[perception] ⚠️ LLM likely echoed prompt. No actionable plan."
                        )
                        self.context.final_answer = "FINAL_ANSWER: [no result]"
                        break

                    # Try to decode stringified JSON if it looks valid
                    try:
                        perception_raw = json.loads(pr_str)
                    except json.JSONDecodeError:
                        print(
                            "[perception] ⚠️ LLM response was neither valid JSON nor actionable text."
                        )
                        self.context.final_answer = "FINAL_ANSWER: [no result]"
                        break

                # ✅ Try parsing PerceptionResult
                if isinstance(perception_raw, PerceptionResult):
                    perception = perception_raw
                else:
                    try:
                        # Attempt to parse stringified JSON if needed
                        if isinstance(perception_raw, str):
                            perception_raw = json.loads(perception_raw)
                        perception = PerceptionResult(**perception_raw)
                    except Exception as e:
                        print(f"[perception] ⚠️ LLM perception failed: {e}")
                        print(f"[perception] Raw output: {perception_raw}")
                        break

                print(
                    f"[perception] Intent: {perception.intent}, Hint: {perception.tool_hint}"
                )

                # 💾 Memory Retrieval
                retrieved = self.context.memory.retrieve(
                    query=query,
                    top_k=self.context.agent_profile.memory_config["top_k"],
                    type_filter=self.context.agent_profile.memory_config.get(
                        "type_filter", None
                    ),
                    session_filter=self.context.session_id,
                )
                print(f"[memory] Retrieved {len(retrieved)} memories")

                # 📊 Planning (via strategy)
                plan = await decide_next_action(
                    context=self.context,
                    perception=perception,
                    memory_items=retrieved,
                    all_tools=self.tools,
                )
                print(f"[plan] {plan}")

                if "FINAL_ANSWER:" in plan:
                    # Optionally extract the final answer portion
                    final_lines = [
                        line
                        for line in plan.splitlines()
                        if line.strip().startswith("FINAL_ANSWER:")
                    ]
                    if final_lines:
                        self.context.final_answer = final_lines[-1].strip()
                    else:
                        self.context.final_answer = (
                            "FINAL_ANSWER: [result found, but could not extract]"
                        )
                    break

                # ⚙️ Tool Execution
                try:
                    tool_name, arguments = parse_function_call(plan)
                    print(f"[debug] Calling tool: {tool_name} with args: {arguments}")

                    if self.tool_expects_input(tool_name):
                        tool_input = (
                            {"input": arguments}
                            if not (
                                isinstance(arguments, dict) and "input" in arguments
                            )
                            else arguments
                        )
                    else:
                        tool_input = arguments

                    print(f"[debug] Tool input prepared: {tool_input}")

                    response = await self.dispatcher.call_tool(tool_name, tool_input)
                    print(f"[debug] Tool response received, type: {type(response)}")

                    # ✅ Safe TextContent parsing
                    raw = ""
                    if hasattr(response, "content") and response.content:
                        print(
                            f"[debug] Response content type: {type(response.content)}"
                        )
                        if (
                            isinstance(response.content, list)
                            and len(response.content) > 0
                        ):
                            content_block = response.content[0]
                            print(f"[debug] Content block type: {type(content_block)}")
                            if hasattr(content_block, "text"):
                                raw = content_block.text
                                print(f"[debug] Extracted text length: {len(raw)}")
                        else:
                            print(f"[debug] Content is not a list or is empty")

                    try:
                        result_obj = (
                            json.loads(raw)
                            if raw.strip().startswith(("[", "{"))
                            else raw
                        )
                    except json.JSONDecodeError:
                        result_obj = raw

                    result_str = (
                        json.dumps(result_obj)
                        if isinstance(result_obj, (dict, list))
                        else str(result_obj)
                    )

                    # Truncate for display
                    display_str = (
                        result_str[:500] + "..."
                        if len(result_str) > 500
                        else result_str
                    )
                    print(f"[action] {tool_name} → {display_str}")

                    # 🧠 Add memory
                    try:
                        memory_item = MemoryItem(
                            text=f"{tool_name}({arguments}) → {result_str[:1000]}",
                            type="tool_output",
                            tool_name=tool_name,
                            user_query=query,
                            tags=[tool_name],
                            session_id=self.context.session_id,
                        )
                        self.context.add_memory(memory_item)
                        print(f"[memory] Added memory for {tool_name}")
                    except Exception as mem_error:
                        print(f"[memory] Warning: Failed to add memory: {mem_error}")
                        # Continue execution without memory

                    # 🔁 Next query
                    query = f"""Original user task: {self.context.user_input}

Your last tool produced this result:

{result_str}

If this fully answers the task, return:
FINAL_ANSWER: your answer

Otherwise, return the next FUNCTION_CALL."""

                except Exception as e:
                    print(f"[error] Tool execution failed: {e}")
                    print(f"[error] Full traceback:")
                    traceback.print_exc()
                    break

        except Exception as e:
            print(f"[agent] Session failed: {e}")
            traceback.print_exc()

        return self.context.final_answer or "FINAL_ANSWER: [no result]"
