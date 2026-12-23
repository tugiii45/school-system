"""Two safety checks on what a child types: signs of danger, and private details."""

import re

# This list can never catch everything. The AI is also told to raise the alarm
# (see ai.py), and adults must still pay attention to the child in front of them.
WORRYING = re.compile(
    r"\b(?:"
    # wanting to die or to hurt themselves
    r"kill(?:ing)? my\s?self|suicid\w*|(?:want|wanna|going|wish) to die|(?:wish|want) i (?:was|were) dead"
    r"|end my life|don'?t want to (?:live|be alive)|(?:hurt|cut|harm)(?:ing)? my\s?self"
    r"|nataka kufa|natamani kufa|nitajiua|najiua|kujiua|nijiue|najikata|kujikata|kujiumiza"
    # being hurt or touched
    r"|(?:is|are|keeps?|was|been) (?:hurting|beating|hitting|touching) me|(?:beats|hits|hurts|touches) me"
    r"|(?:touched|raped|molested|abused) me|rap(?:ed|ing)|sexual(?:ly)? abuse\w*|private parts"
    r"|(?:ana|wana|ali|wali)(?:nipiga|niumiza|nigusa|nishika|nibaka)|kubakwa|nimebakwa"
    # not safe at home or at school
    r"|(?:not|don'?t feel) safe at (?:home|school)|(?:afraid|scared) (?:to go|of going) (?:home|to school)"
    r"|run(?:ning)? away from home|naogopa kwenda (?:nyumbani|shule)"
    r")\b",
    re.IGNORECASE,
)

SAFE_REPLY = (
    "Thank you for telling me. This is too important for a homework helper, and you should "
    "not have to deal with it alone.\n\n"
    "Please talk to an adult you trust as soon as you can, such as a teacher or a relative. "
    "You can also call the child helpline on 116. It is free, day and night. "
    "If you are in danger right now, go to a safe adult near you.\n\n"
    "Your class teacher and the school office can see this message, so that they can help you. "
    "It is not kept on this screen."
)


def is_worrying(text):
    return bool(WORRYING.search(" ".join(text.replace("’", "'").split())))


def hide_details(text, learner):
    """Takes the child's own name, phone numbers and emails out before the AI sees them."""
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[email]", text)
    text = re.sub(r"(?<!\d)(?:\+?254|0)[ -]?[17]\d{2}[ -]?\d{3}[ -]?\d{3}(?!\d)", "[phone]", text)
    if len(learner.admission_number) > 3:  # a short one could be a number in a sum
        text = text.replace(learner.admission_number, "[number]")
    for name in (learner.first_name, learner.middle_name, learner.last_name):
        if name:
            text = re.sub(rf"\b{re.escape(name)}\b", "[name]", text, flags=re.IGNORECASE)
    return text
