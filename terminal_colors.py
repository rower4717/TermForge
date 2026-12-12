"""Fallback semantic colors for recognizable shell prompts; ANSI takes priority."""
import re
PROMPT=re.compile(r"^(?:\([^\n)]{1,80}\)\s+)?[\w.-]+@[\w.-]+:[^\r\n]*?[#$]\s*")
def roles(line):
    m=PROMPT.match(line)
    if m:
        return m.end(), "command"
    if line.startswith("> "):
        return 2,"command"
    return 0,"output"

def fallback(line,settings):
    end,role=roles(line)
    palette={"prompt":settings.get("prompt_color","#75d780"),
             "command":settings.get("command_color","#ffffff"),
             "output":settings.get("output_color",settings.get("foreground","#a9d2fa"))}
    return end,palette["prompt"],palette[role]
