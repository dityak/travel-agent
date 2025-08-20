# import sys
# from agent import TravelAgent

# BANNER = """\
# Travel Agent (Single-Agent Demo)
# --------------------------------
# Commands:
#  - 'reset' to restart
#  - 'exit'  to quit
# """

# def main():
#     session_id = "demo-session"
#     agent = TravelAgent(session_id=session_id)

#     print(BANNER)
#     print(agent.next_prompt())

#     while True:
#         try:
#             user = input("> ").strip()
#         except (EOFError, KeyboardInterrupt):
#             print("\nGoodbye!")
#             break

#         reply = agent.handle(user)
#         print(reply)

#         if reply.lower().startswith("goodbye!"):
#             break

#         # In case the agent is waiting for next step, show the next prompt if needed
#         if reply.endswith("quit.") or "Type 'reset' to start over" in reply:
#             continue

#         # If the agent expects the next input but hasn't printed a prompt yet:
#         if "Where are you flying from and to" in reply:
#             continue
#         if "What are your start and end dates" in reply:
#             continue

#         # Surface a helper prompt if the agent is idle
#         nxt = agent.next_prompt()
#         if nxt and nxt not in reply:
#             print(nxt)

# if __name__ == "__main__":
#     sys.exit(main())
# app.py
import sys
from agent import TravelAgent

BANNER = """\
Travel Agent (LLM-Orchestrated Demo)
------------------------------------
Commands:
 - 'reset' to restart
 - 'exit'  to quit
"""

def main() -> int:
    # You can make this unique per run/user if you want
    session_id = "demo-session"

    agent = TravelAgent(session_id=session_id)

    print(BANNER)

    # Let the LLM produce the very first prompt
    first_prompt = agent.kickoff()
    print(first_prompt)

    while True:
        try:
            user = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            return 0

        reply = agent.handle(user)
        print(reply)

        # End the loop if the agent says goodbye
        if reply.strip().lower() == "goodbye!":
            return 0

    # Should never reach here
    return 0

if __name__ == "__main__":
    sys.exit(main())
