"""Prompt text shared by the v1 tasks. Frozen with the suite."""

SYSTEM = (
    "You are a helpful assistant. Follow the user's instructions exactly, "
    "including any required output format."
)

SYSTEM_TOOLS = (
    SYSTEM
    + " You can call the provided tools. Call a tool only when it is needed to answer the request."
    " If a required argument is missing and cannot be inferred from the request,"
    " ask the user for it instead of calling the tool."
)

ANSWER_SUFFIX = (
    "\n\nYou may reason briefly first. Then give the final answer on the last line, "
    "in exactly this form:\nANSWER: <answer>"
)
