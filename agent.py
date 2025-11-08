# agent.py

import asyncio

import yaml

from core.loop import AgentLoop
from core.session import MultiMCP


def log(stage: str, msg: str):
    """Simple timestamped console logger."""
    import datetime

    now = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] [{stage}] {msg}")


async def run_agent_with_query(user_query: str) -> str:
    """
    Run the agent with a programmatic query (for Telegram bot, API, etc.)

    Args:
        user_query: The query/task to process

    Returns:
        str: The final response from the agent
    """
    try:
        log("agent", f"Processing query: {user_query}")

        # Load MCP server configs from profiles.yaml
        with open("config/profiles.yaml", "r") as f:
            profile = yaml.safe_load(f)
            mcp_servers = profile.get("mcp_servers", [])

        multi_mcp = MultiMCP(server_configs=mcp_servers)
        await multi_mcp.initialize()

        agent = AgentLoop(user_input=user_query, dispatcher=multi_mcp)

        final_response = await agent.run()
        result = final_response.replace("FINAL_ANSWER:", "").strip()

        log("agent", "Query processed successfully")
        return result

    except Exception as e:
        log("fatal", f"Agent failed: {e}")
        raise


async def main():
    """Interactive mode - original functionality"""
    print("🧠 Cortex-R Agent Ready")
    user_input = input("🧑 What do you want to solve today? → ")

    # Load MCP server configs from profiles.yaml
    with open("config/profiles.yaml", "r") as f:
        profile = yaml.safe_load(f)
        mcp_servers = profile.get("mcp_servers", [])

    multi_mcp = MultiMCP(server_configs=mcp_servers)
    print("Agent before initialize")
    await multi_mcp.initialize()

    agent = AgentLoop(
        user_input=user_input,
        dispatcher=multi_mcp,  # now uses dynamic MultiMCP
    )

    try:
        final_response = await agent.run()
        print(
            "\n💡 Final Answer:\n", final_response.replace("FINAL_ANSWER:", "").strip()
        )

    except Exception as e:
        log("fatal", f"Agent failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())


# Find the ASCII values of characters in INDIA and then return sum of exponentials of those values.
# How much Anmol singh paid for his DLF apartment via Capbridge?
# What do you know about Don Tapscott and Anthony Williams?
# What is the relationship between Gensol and Go-Auto?
# which course are we teaching on Canvas LMS?
# Summarize this page: https://theschoolof.ai/
# What is the log value of the amount that Anmol singh paid for his DLF apartment via Capbridge?
