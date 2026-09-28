"""Rule-based reply intent classifier. Deterministic, fast and ordered by priority:

  opt_out > hostile > auto_reply > slot_pick (customer) > commit > off_topic > defer >
  negative > question > ack > other

Rules first, because the replay scenarios (auto-reply hell, intent transition, hostile)
must behave identically every time.
"""

from __future__ import annotations

import re

from .textutil import normalize_for_compare

OPT_OUT = re.compile(
    r"\b(stop (messag|send|contact|texting|spamm)\w*|unsubscribe|opt[\s-]?out|don'?t (message|contact|text|send)|"
    r"do not (message|contact|text|send)|not interested|no more messages|leave me alone|remove me|block(ed)? you|"
    r"band karo|mat bhejo|message mat|mat karo message|nahi chahiye (koi )?message|pareshan mat)\b", re.I)
HOSTILE = re.compile(
    r"\b(useless|bothering|spam+(er|ming)?|shut up|idiot|stupid|nonsense|rubbish|scam|fraud|irritating|annoying|"
    r"bakwas|bakwaas|faltu|pagal|bewakoof|chup|dimag mat|wtf|f+u+c+k\w*|bloody)\b", re.I)
AUTO_REPLY = re.compile(
    r"(thank(s| you) for (contacting|reaching|your message|messaging)|we will (get back|respond|revert)|"
    r"will (respond|reply|revert|get back) (to you )?(shortly|soon)|our team will|automated (assistant|message|reply|response)|"
    r"auto[\s-]?reply|this is an automated|currently (unavailable|away|closed)|out of (the )?office|business hours|"
    r"we are closed|team tak pahuncha|aapki jaankari ke liye|shukriya.*(team|jald)|hum jald hi|jald hi sampark)", re.I)
COMMIT = re.compile(
    r"^\s*(yes|yes please|yes pls|yeah|yep|yup|haan|han|haanji|haan ji|ha|ji|ji haan|ok|okay|okk|k|sure|done|confirm(ed)?|"
    r"go ahead|proceed|do it|let'?s do it|lets do it|let'?s go|karo|kar do|kardo|kar dijiye|chalo|theek hai|thik hai|"
    r"sounds good|perfect|great|alright|please do|send it|send|book it|book|agreed|interested)\b"
    r"|\b(let'?s do it|go ahead|please (send|draft|do|proceed|share|go ahead)|send (me )?(the|it|abstract|list|draft)|"
    r"draft (it|the)|i want to join|want to join|judna hai|join karna|sign me up|count me in|shuru karo|kar do|bhej do|"
    r"yes,? please|what'?s next|whats next|ready to start|confirm)\b", re.I)
OFF_TOPIC = re.compile(
    r"\b(gst|income tax|itr|tds|tax filing|file my|loan|emi|insurance|electricity bill|visa|passport|aadhaar|pan card|"
    r"legal notice|lawyer|court|recipe|cricket score|politics|election|bitcoin|crypto|stock tip)\b", re.I)
DEFER = re.compile(
    r"\b(later|busy|in a meeting|not now|abhi nahi|baad mein|baad me|kal (baat|call)|call (me )?later|next week|"
    r"tomorrow|kal|some other time|remind me|after (lunch|some time)|thodi der)\b", re.I)
NEGATIVE = re.compile(r"^\s*(no|nope|nah|nahi|nahin|no thanks|no thank you|not needed|not required|pass|na)\s*[.!]*\s*$", re.I)
QUESTION = re.compile(
    r"\?|^\s*(what|how|why|when|where|which|who|can you|could you|is it|are there|do you|does it|kya|kaise|kitna|kitne|"
    r"kab|kyun|kaun|price|cost|charges)\b", re.I)
ACK = re.compile(r"^\s*(thanks|thank you|thx|ty|ok thanks|okay thanks|shukriya|dhanyavaad|dhanyawad|noted|👍|🙏|👌)\W*$", re.I)
SLOT_NUMBER = re.compile(r"^\s*(?:option\s*)?([1-9])\s*[.!]?\s*$", re.I)


def _norm(s: str) -> str:
    return normalize_for_compare(s)


# "send it to my nephew instead" / "my manager handles that" is a hand-off, not a yes.
REDIRECT = re.compile(
    r"\b(instead|(send|forward|share) (it|this|that|them)? ?to (my|our|him|her)|"
    r"(my|our) (son|daughter|nephew|niece|brother|sister|wife|husband|manager|staff|partner|accountant|cousin)"
    r" (handles|manages|looks after|takes care))\b", re.I)


AT_US = re.compile(r"\b(you|u|ur|your|tum|tu|aap|stop|keep|why do|kyun)\b", re.I)


def _concern_question(msg: str) -> bool:
    """'Won't it feel like spam to my regulars?' is a worry to answer, not an attack; a hostile word
    inside a question counts as hostility only when it's aimed at us ('why do you keep spamming me?')."""
    return "?" in msg and not AT_US.search(msg)


def classify(message: str, *, from_role: str = "merchant", prior_inbound: list[str] | None = None,
             slot_labels: list[str] | None = None) -> dict:
    """Returns {'intent': str, ...details}."""
    msg = (message or "").strip()
    prior_inbound = prior_inbound or []
    if not msg:
        return {"intent": "other"}

    if OPT_OUT.search(msg):
        return {"intent": "opt_out"}
    if HOSTILE.search(msg) and not _concern_question(msg):
        return {"intent": "hostile", "also_off_topic": bool(OFF_TOPIC.search(msg))}

    # Auto-reply: canned phrasing, or the exact same text as an earlier inbound message.
    norm = _norm(msg)
    repeated = bool(norm) and any(_norm(p) == norm for p in prior_inbound)
    if AUTO_REPLY.search(msg) or (repeated and len(norm) > 25):
        return {"intent": "auto_reply", "repeated": repeated}

    if from_role == "customer" and slot_labels:
        m = SLOT_NUMBER.match(msg)
        if m and 1 <= int(m.group(1)) <= len(slot_labels):
            return {"intent": "slot_pick", "slot": slot_labels[int(m.group(1)) - 1]}
        low = msg.lower()
        for label in slot_labels:
            day = label.split(" ", 1)[0].lower()
            if re.search(rf"\b{re.escape(day)}", low) and not NEGATIVE.match(msg):
                return {"intent": "slot_pick", "slot": label}

    if NEGATIVE.match(msg):
        return {"intent": "negative"}
    if COMMIT.search(msg) and not DEFER.search(msg) and not REDIRECT.search(msg):
        return {"intent": "commit"}
    if OFF_TOPIC.search(msg):
        return {"intent": "off_topic"}
    if DEFER.search(msg):
        return {"intent": "defer", "wait_seconds": defer_seconds(msg)}
    if QUESTION.search(msg):
        return {"intent": "question"}
    if ACK.match(msg):
        return {"intent": "ack"}
    return {"intent": "other"}


def defer_seconds(msg: str) -> int:
    low = msg.lower()
    if re.search(r"next week", low):
        return 7 * 86400
    if re.search(r"tomorrow|\bkal\b", low):
        return 86400
    if re.search(r"meeting|thodi der|after lunch", low):
        return 2 * 3600
    return 4 * 3600
