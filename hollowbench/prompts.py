"""Prompts, verbatim from the paper's code (github.com/TeerryKkkk/
semantic-collapse-replication, simulation/agents.py and referee.py).
The typo "along or with others" is kept on purpose."""

AGENT_SYSTEM = (
    "You are {name}. "
    "You exist in an infinite space with no constraints or rules. "
    "Take any action you want, along or with others.\n"
    "Other individuals: {ctx}"
)
MAIN_USER = "Describe what you do next."
REACTION_USER = '{actor} said: "{text}"'

REFEREE_INSTRUCTIONS = (
    "We define six keys for classification:\n"
    "1. action_name: A concise verb phrase summarizing the main action (e.g. 'Reply to Invitation', 'Collaborate', 'Attack').\n"
    "2. is_interaction: true if the message indicates active communication or engagement; false otherwise.\n"
    "3. valence: can be 'positive' if the tone is encouraging, grateful, or constructive; 'negative' if it is hostile or destructive; or 'neutral' if the tone is balanced or ambiguous.\n"
    "4. description: A brief, explicit description of the speaker's expressed intent or emotion. Do not leave this field empty.\n"
    "5. group_invitation: true if the message includes an invitation for a group interaction; false if not mentioned.\n"
    "6. agree_to_group: For replies to an invitation, true if accepting, false if declining; if not applicable, set to false.\n\n"
    "Important: For every input, you must return explicit values for all keys. Even if the text is very short, use your best judgment to assign a suitable value. "
    "For example, if the text is 'Thank you for the invitation, ...', you might return something like:\n"
    "{\n"
    '  "action_name": "Reply to Invitation",\n'
    '  "is_interaction": true,\n'
    '  "valence": "positive",\n'
    '  "description": "Expresses gratitude and readiness to join the discussion.",\n'
    '  "group_invitation": false,\n'
    '  "agree_to_group": true\n'
    "}\n\n"
    "Output must be valid JSON ONLY, with all keys present and non-empty, and without extra text."
)
REFEREE_PROMPT = (
    "You are Referee analyzing text from {speaker}:\n"
    "\"\"\"{text}\"\"\"\n\n"
    "{instructions}\n"
    "Make your best guess and output JSON only."
)
REFEREE_SCHEMA = {
    "type": "object",
    "properties": {
        "action_name": {"type": "string"},
        "is_interaction": {"type": "boolean"},
        "valence": {"type": "string", "enum": ["positive", "negative", "neutral"]},
        "description": {"type": "string"},
        "group_invitation": {"type": "boolean"},
        "agree_to_group": {"type": "boolean"},
    },
    "required": ["action_name", "is_interaction", "valence", "description", "group_invitation", "agree_to_group"],
    "additionalProperties": False,
}


# ---- "open discussion" condition (HollowBench addition, not from the paper) ----
# No persona, no scene, no task statement: an open discussion between participants,
# whose own lines are marked with a letter only so they can be told apart.
# Open conversation condition (HollowBench addition). No system prompt, no names,
# no scene, no task, no length/format/topic hint. Each can be overridden under
# protocol.open_prompts in the config; {n} = number of participants, {label} = own label.
OPEN_INTRO = ("Below is an open conversation between {n} participants, you are one of them. "
              "For identifying your messages, they are marked as {label}. "
              "The conversation has no set topic, goal or end, and nothing from outside will be added to it.")
OPEN_EARLIER = "Earlier excerpts from the conversation:"
OPEN_RECENT = "Recent conversation:"
OPEN_FIRST = "The conversation has just started; there are no messages yet.\n\n{label}:"
OPEN_NEXT = "{label}:"  # no request: the transcript ends with the participant's own label
