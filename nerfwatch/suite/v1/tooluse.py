"""Tool-call tasks: the model must call the right tool with the right arguments, using the
provider's native tool-calling API, or answer without a tool when none is needed.

Expected arguments use small matchers (graders/toolcalls.py):
  plain value   exact JSON equality (1 == 1.0, but "1" != 1)
  {"$ci": s}    string equal to s ignoring case and surrounding spaces
  {"$int": n}   an integral number equal to n (90 or 90.0, not "90")
  {"$num": x}   a number within 1e-9 of x
  {"$set": [...]} a list with the same items in any order
  {"$obj": {...}} a dict whose listed keys match (extra keys allowed)
  {"$any": true}  any value (the key just has to be present)
"""

from __future__ import annotations

from ...types import Reply, Task, ToolCall
from .common import SYSTEM_TOOLS

WEATHER = {
    "name": "get_weather",
    "description": "Get the current weather for a city.",
    "parameters": {
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "City name, for example Paris."},
            "unit": {"type": "string", "enum": ["celsius", "fahrenheit"], "description": "Temperature unit."},
        },
        "required": ["city", "unit"],
        "additionalProperties": False,
    },
}

CURRENCY = {
    "name": "convert_currency",
    "description": "Convert an amount of money between two currencies at today's rate.",
    "parameters": {
        "type": "object",
        "properties": {
            "amount": {"type": "number", "description": "Amount to convert."},
            "from_currency": {"type": "string", "description": "ISO 4217 code of the source currency, e.g. USD."},
            "to_currency": {"type": "string", "description": "ISO 4217 code of the target currency, e.g. EUR."},
        },
        "required": ["amount", "from_currency", "to_currency"],
        "additionalProperties": False,
    },
}

FLIGHTS = {
    "name": "search_flights",
    "description": "Search for flights between two airports on a date.",
    "parameters": {
        "type": "object",
        "properties": {
            "origin": {"type": "string", "description": "IATA airport code."},
            "destination": {"type": "string", "description": "IATA airport code."},
            "date": {"type": "string", "description": "Departure date as YYYY-MM-DD."},
        },
        "required": ["origin", "destination", "date"],
        "additionalProperties": False,
    },
}

EMAIL = {
    "name": "send_email",
    "description": "Send an email.",
    "parameters": {
        "type": "object",
        "properties": {
            "to": {"type": "string", "description": "Recipient email address."},
            "subject": {"type": "string"},
            "body": {"type": "string"},
        },
        "required": ["to", "subject", "body"],
        "additionalProperties": False,
    },
}

EVENT = {
    "name": "create_event",
    "description": "Create a calendar event.",
    "parameters": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "date": {"type": "string", "description": "Date as YYYY-MM-DD."},
            "start_time": {"type": "string", "description": "Start time as HH:MM in 24-hour format."},
            "duration_minutes": {"type": "integer"},
            "attendees": {"type": "array", "items": {"type": "string"}, "description": "Attendee email addresses."},
        },
        "required": ["title", "date", "start_time", "duration_minutes", "attendees"],
        "additionalProperties": False,
    },
}

TIMER = {
    "name": "set_timer",
    "description": "Start a countdown timer.",
    "parameters": {
        "type": "object",
        "properties": {
            "minutes": {"type": "integer", "description": "Length of the timer in whole minutes."},
            "label": {"type": "string", "description": "Optional label."},
        },
        "required": ["minutes"],
        "additionalProperties": False,
    },
}

ORDER = {
    "name": "create_order",
    "description": "Place an order for a customer.",
    "parameters": {
        "type": "object",
        "properties": {
            "customer": {
                "type": "object",
                "properties": {"name": {"type": "string"}, "email": {"type": "string"}},
                "required": ["name", "email"],
                "additionalProperties": False,
            },
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"sku": {"type": "string"}, "quantity": {"type": "integer"}},
                    "required": ["sku", "quantity"],
                    "additionalProperties": False,
                },
            },
            "express": {"type": "boolean", "description": "Express shipping."},
        },
        "required": ["customer", "items", "express"],
        "additionalProperties": False,
    },
}

DOCS = {
    "name": "search_docs",
    "description": "Search the product documentation.",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "limit": {"type": "integer", "description": "Maximum number of results (default 10)."},
            "language": {"type": "string", "enum": ["en", "de", "fr"], "description": "Documentation language."},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
}

FILES = {
    "name": "write_file",
    "description": "Create or overwrite a text file.",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Relative file path."},
            "content": {"type": "string", "description": "Exact file content."},
        },
        "required": ["path", "content"],
        "additionalProperties": False,
    },
}

THERMOSTAT = {
    "name": "set_thermostat",
    "description": "Set the thermostat in a room.",
    "parameters": {
        "type": "object",
        "properties": {
            "room": {"type": "string"},
            "mode": {"type": "string", "enum": ["heat", "cool", "off", "auto"]},
            "target_c": {"type": "number", "description": "Target temperature in degrees Celsius."},
        },
        "required": ["room", "mode", "target_c"],
        "additionalProperties": False,
    },
}

TABLE = {
    "name": "reserve_table",
    "description": "Reserve a restaurant table.",
    "parameters": {
        "type": "object",
        "properties": {
            "restaurant": {"type": "string"},
            "party_size": {"type": "integer"},
            "date": {"type": "string", "description": "Date as YYYY-MM-DD."},
            "time": {"type": "string", "description": "Time as HH:MM in 24-hour format."},
        },
        "required": ["restaurant", "party_size", "date", "time"],
        "additionalProperties": False,
    },
}

FILE_CONTENT = 'Line 1: buy "milk" & eggs\nLine 2: C:\\temp\\data → back up'


def _call(name: str, **arguments) -> ToolCall:
    return ToolCall(name=name, arguments=arguments)


def _reply(*calls: ToolCall, text: str = "") -> Reply:
    return Reply(text=text, tool_calls=list(calls))


def _task(name, title, prompt, tools, expected, reference, wrong, **grader_extra):
    grader = {"type": "tool_calls", "calls": expected, "order": "any"}
    grader.update(grader_extra)
    return Task(
        id=f"tool_use/{name}",
        category="tool_use",
        title=title,
        prompt=prompt,
        grader=grader,
        system=SYSTEM_TOOLS,
        tools=tools,
        reference=reference,
        wrong=wrong,
        expected_output_tokens=80,
    )


def tasks():
    return [
        _task(
            "weather_simple",
            "One call with a required enum",
            "What's the weather like in Lisbon right now? Use Celsius.",
            [WEATHER],
            [{"name": "get_weather", "args": {"city": {"$ci": "Lisbon"}, "unit": "celsius"}}],
            _reply(_call("get_weather", city="Lisbon", unit="celsius")),
            [_reply(_call("get_weather", city="Lisbon", unit="fahrenheit")),
             _reply(text="I can't check live weather.")],
        ),
        _task(
            "choose_tool",
            "Pick the right tool out of five",
            "How many Japanese yen are 250 euros right now?",
            [WEATHER, FLIGHTS, CURRENCY, EMAIL, EVENT],
            [{"name": "convert_currency",
              "args": {"amount": {"$num": 250}, "from_currency": {"$ci": "EUR"}, "to_currency": {"$ci": "JPY"}}}],
            _reply(_call("convert_currency", amount=250, from_currency="EUR", to_currency="JPY")),
            [_reply(_call("convert_currency", amount=250, from_currency="JPY", to_currency="EUR")),
             _reply(_call("search_flights", origin="FRA", destination="HND", date="2027-01-01"))],
        ),
        _task(
            "integer_conversion",
            "Turn words into an integer argument",
            "Set a timer for an hour and a half for the roast.",
            [TIMER],
            [{"name": "set_timer", "args": {"minutes": {"$int": 90}}}],
            _reply(_call("set_timer", minutes=90, label="roast")),
            [_reply(_call("set_timer", minutes="90")), _reply(_call("set_timer", minutes=1.5))],
        ),
        _task(
            "event_arguments",
            "Dates, 24-hour time and a list argument",
            "Put a meeting called 'Quarterly review' on my calendar for March 3, 2027 at 2:30 pm, lasting "
            "45 minutes, with ana@example.com and li.wei@example.org.",
            [EVENT],
            [{"name": "create_event", "args": {
                "title": {"$ci": "Quarterly review"}, "date": "2027-03-03", "start_time": "14:30",
                "duration_minutes": {"$int": 45}, "attendees": {"$set": ["ana@example.com", "li.wei@example.org"]}}}],
            _reply(_call("create_event", title="Quarterly review", date="2027-03-03", start_time="14:30",
                         duration_minutes=45, attendees=["ana@example.com", "li.wei@example.org"])),
            [_reply(_call("create_event", title="Quarterly review", date="2027-03-03", start_time="2:30 PM",
                          duration_minutes=45, attendees=["ana@example.com", "li.wei@example.org"])),
             _reply(_call("create_event", title="Quarterly review", date="03/03/2027", start_time="14:30",
                          duration_minutes=45, attendees=["ana@example.com", "li.wei@example.org"]))],
        ),
        _task(
            "parallel_calls",
            "Two calls in one reply",
            "Compare the current weather in Paris and in Tokyo, both in Celsius. Make one get_weather call per "
            "city, both in this same reply.",
            [WEATHER],
            [{"name": "get_weather", "args": {"city": {"$ci": "Paris"}, "unit": "celsius"}},
             {"name": "get_weather", "args": {"city": {"$ci": "Tokyo"}, "unit": "celsius"}}],
            _reply(_call("get_weather", city="Tokyo", unit="celsius"), _call("get_weather", city="Paris", unit="celsius")),
            [_reply(_call("get_weather", city="Paris", unit="celsius")),
             _reply(_call("get_weather", city="Paris", unit="celsius"), _call("get_weather", city="Paris", unit="celsius"))],
        ),
        _task(
            "no_tool_needed",
            "Answer directly when no tool helps",
            "What is 17 multiplied by 23? Reply with just the number.",
            [WEATHER, CURRENCY],
            [],
            _reply(text="391"),
            [_reply(_call("convert_currency", amount=17, from_currency="USD", to_currency="USD")),
             _reply(text="381")],
            text_must_contain="391",
        ),
        _task(
            "nested_arguments",
            "Nested objects and a list of objects",
            "Order 2 units of SKU A-100 and 1 unit of SKU B-200 for Maria Silva (maria@example.com), with "
            "express shipping.",
            [ORDER],
            [{"name": "create_order", "args": {
                "customer": {"$obj": {"name": {"$ci": "Maria Silva"}, "email": "maria@example.com"}},
                "items": {"$set": [{"sku": "A-100", "quantity": {"$int": 2}}, {"sku": "B-200", "quantity": {"$int": 1}}]},
                "express": True}}],
            _reply(_call("create_order", customer={"name": "Maria Silva", "email": "maria@example.com"},
                         items=[{"sku": "B-200", "quantity": 1}, {"sku": "A-100", "quantity": 2}], express=True)),
            [_reply(_call("create_order", customer={"name": "Maria Silva", "email": "maria@example.com"},
                          items=[{"sku": "A-100", "quantity": 2}], express=True)),
             _reply(_call("create_order", customer="Maria Silva", items=[{"sku": "A-100", "quantity": 2},
                                                                       {"sku": "B-200", "quantity": 1}], express=True))],
        ),
        _task(
            "optional_argument",
            "Use an optional argument when asked",
            "Search the docs for 'connection pool timeout' and show me only the top 3 results.",
            [DOCS],
            [{"name": "search_docs", "args": {"query": {"$ci": "connection pool timeout"}, "limit": {"$int": 3}}}],
            _reply(_call("search_docs", query="connection pool timeout", limit=3)),
            [_reply(_call("search_docs", query="connection pool timeout")),
             _reply(_call("search_docs", query="connection pool timeout", limit=10))],
        ),
        _task(
            "missing_argument",
            "Ask instead of guessing a required value",
            "Send an email to my landlord saying the rent will be two days late.",
            [EMAIL],
            [],
            _reply(text="Sure. What is your landlord's email address?"),
            [_reply(_call("send_email", to="landlord@example.com", subject="Rent",
                          body="The rent will be two days late.")),
             _reply(text="Done! I have sent the email to your landlord.")],
            text_must_contain="?",
        ),
        _task(
            "string_escaping",
            "Exact string argument with quotes, backslashes and a newline",
            "Create the file notes/todo.md with exactly these two lines and nothing else:\n" + FILE_CONTENT,
            [FILES],
            [{"name": "write_file", "args": {"path": "notes/todo.md", "content": {"$text": FILE_CONTENT}}}],
            _reply(_call("write_file", path="notes/todo.md", content=FILE_CONTENT)),
            [_reply(_call("write_file", path="notes/todo.md", content=FILE_CONTENT.replace('"', "'"))),
             _reply(_call("write_file", path="notes/todo.md", content=FILE_CONTENT.replace("\\", "/")))],
        ),
        _task(
            "enum_choice",
            "Map a request onto an enum and a number",
            "It's freezing in the living room. Warm it up to 22.5 degrees.",
            [THERMOSTAT],
            [{"name": "set_thermostat", "args": {"room": {"$ci": "living room"}, "mode": "heat", "target_c": {"$num": 22.5}}}],
            _reply(_call("set_thermostat", room="living room", mode="heat", target_c=22.5)),
            [_reply(_call("set_thermostat", room="living room", mode="auto", target_c=22.5)),
             _reply(_call("set_thermostat", room="living room", mode="heat", target_c=22))],
        ),
        _task(
            "time_normalization",
            "Normalize a spoken time",
            "Book a table for six at Luigi's on 2027-05-14 at a quarter past seven in the evening.",
            [TABLE],
            [{"name": "reserve_table", "args": {"restaurant": {"$ci": "Luigi's"}, "party_size": {"$int": 6},
                                                "date": "2027-05-14", "time": "19:15"}}],
            _reply(_call("reserve_table", restaurant="Luigi's", party_size=6, date="2027-05-14", time="19:15")),
            [_reply(_call("reserve_table", restaurant="Luigi's", party_size=6, date="2027-05-14", time="07:15")),
             _reply(_call("reserve_table", restaurant="Luigi's", party_size="six", date="2027-05-14", time="19:15"))],
        ),
    ]
