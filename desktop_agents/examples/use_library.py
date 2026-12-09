"""Explicit live example: opens Calculator and sends screenshots to Gemini."""
from desktop_agents import DesktopAgent, HostedModel
from desktop_agents.windows import WindowsDesktop

if __name__ == "__main__":
    agent = DesktopAgent(HostedModel("gemini"), WindowsDesktop(), max_steps=8,
                         on_event=lambda e: print(f"{e['role']}: {e['message']}"))
    result = agent.run("Open Calculator and calculate 12 + 7.")
    print(result["status"], result["verdict"])
