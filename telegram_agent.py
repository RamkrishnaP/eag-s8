# telegram_agent.py
# Telegram integration layer for the Cortex-R Agent system
import asyncio

from agent import run_agent_with_query


async def process_telegram_command(command_text: str, chat_id: str, telegram_app=None):
    """
    Process a Telegram command using the core Cortex-R Agent.
    Args:
        command_text: The command/query from Telegram user
        chat_id: Telegram chat ID to send response back to
        telegram_app: Telegram application instance for sending responses
    """
    try:
        print(f"\n🔄 Processing Telegram command from chat {chat_id}")
        print(f"📝 Query: {command_text}")

        # Create enhanced prompt with workflow instructions
        enhanced_query = f"""
Task: Process this Telegram query and complete the full workflow.

User Query: "{command_text}"

Required Workflow:
1. Use the 'search' tool to search the internet for information about: {command_text}

2. Parse the search results and organize all findings into a structured format suitable for a spreadsheet:
   - Format: List of lists with headers
   - Structure: [["Title", "URL", "Summary"], [result1_title, result1_url, result1_summary], ...]
   - The search results already contain all necessary information (title, link/URL, snippet/summary)
   - Extract and format these fields from the search response

3. Use the 'create_and_populate_sheet' tool to create a Google Sheet:
   - Sheet name: "Search Results: {command_text}"
   - Data: The structured results from step 2

4. Use the 'send_email' tool to send an email:
   - Recipient: myemail@gmail.com
   - Subject: "Search Results: {command_text}"
   - Body: Include a brief summary (2-3 sentences) and the Google Sheet link

Execute all steps in order and confirm completion.
"""

        # Use the core agent system to process the query
        print("🧠 Invoking Cortex-R Agent...")
        final_response = await run_agent_with_query(enhanced_query)
        print(f"✅ Agent completed processing")

        # Send result back to Telegram
        if telegram_app and chat_id:
            # Format response for Telegram
            response_text = f"✅ *Task Completed*\n\n{final_response}"

            # Telegram message limit is 4096 characters
            if len(response_text) > 4000:
                response_text = response_text[:4000] + "\n\n... [Response truncated]"

            try:
                await telegram_app.bot.send_message(
                    chat_id=int(chat_id), text=response_text, parse_mode="Markdown"
                )
                print(f"📱 Response sent to Telegram chat {chat_id}")
            except Exception as e:
                # Fallback without markdown if parsing fails
                await telegram_app.bot.send_message(
                    chat_id=int(chat_id), text=response_text.replace("*", "")
                )
                print(f"📱 Response sent to Telegram chat {chat_id} (plain text)")

        return final_response

    except Exception as e:
        error_msg = f"❌ Error processing command: {str(e)}"
        print(error_msg)

        if telegram_app and chat_id:
            try:
                await telegram_app.bot.send_message(
                    chat_id=int(chat_id), text=error_msg
                )
            except Exception as send_error:
                print(f"Failed to send error message to Telegram: {send_error}")
        raise


async def run_agent_once(command_text: str, chat_id: str, telegram_app=None):
    """
    Wrapper function for backward compatibility.
    Called by mcp_server_telegram.py
    """
    return await process_telegram_command(command_text, chat_id, telegram_app)
