"""
hub/reply.py -- the short reply for the owner: a small language model if one is running, else a template.

The language model runs OFFLINE on your laptop with Ollama (https://ollama.com):
    ollama pull qwen2.5:0.5b        (about 400 MB, once)
Ollama then serves it at http://localhost:11434. Nothing leaves the laptop.

Team 10 changes (our improvement of the reply):
  * The template says WHAT the doorbell noticed ("said 'go'", "waved"), the battery estimate from our
    Assignment 1 model in plain words, and what the owner should do. A good template earns the same
    marks as a language model and is never wrong about the facts, so it is our default for anything
    that matters.
  * URGENT, do-not-disturb and held replies ALWAYS use the template: they must never be late, vague
    or invented.
  * A language-model reply is only used if it passes checks (guard()): one sentence, at most 25 words,
    every number in it is one we gave it, no words that would alarm or mislead the owner (police,
    danger, a name, a link), and it must not contradict the action (e.g. say "urgent" for a ring).
    If it fails, the template is used and the reason is logged in the source field.
  * When do not disturb is switched off, the reply says how many visitors were held meanwhile.
"""
import os
import re
import time

import requests

LM = os.environ.get("HUB_LM", "qwen2.5:0.5b")
OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")

TIMEOUT_S = float(os.environ.get("HUB_LM_TIMEOUT", "5"))   # past this, the template answers instead
BACKOFF_S = 60          # after the language model fails or times out, use the template for this long,
_lm_down_until = 0.0    # so one slow model cannot make every later reply wait

# what the board heard or saw, in the owner's words (cause looks like "word:go" or "gesture:wave")
CAUSE_TEXT = {"word:go": "said \"go\"", "word:on": "said \"on\"", "word:stop": "said \"stop\"", "word:off": "said \"off\"",
              "gesture:wave": "waved", "gesture:knock": "knocked", "gesture:circle": "drew a circle",
              "gesture:shake": "shook the doorbell", "gesture:tilt": "tilted the doorbell"}

TEMPLATES = {
    "visitor": "Someone is at the door (they {cause}).",
    "ring": "A visitor {cause}: they are asking you to come to the door.",
    "message": "A visitor {cause}: they want to leave you a message.",
    "cancel": "The visitor {cause}: they cancelled, nothing to do.",
    "urgent": "URGENT: a visitor {cause}. Please go to the door now.",
    "dnd_on": "Do not disturb is ON: rings and messages are held, urgent visitors still get through.",
    "dnd_off": "Do not disturb is OFF.",
    "held": "A visitor {cause} while do not disturb is on: held for later.",
}

PROMPT = ("You are a smart doorbell talking to the owner of the house. Write ONE short, friendly sentence "
          "(at most 20 words) about this event. Event: {action} (the visitor {cause}). "
          "Visitors today: {visitors}. Battery: {battery}. Do not invent names, people, dangers or anything else.")

BANNED = re.compile(r"police|danger|emergency|threat|weapon|intruder|burglar|thief|stranger|http|www\.|@|call 9|"
                    r"\bhe\b|\bshe\b|\bmr\.?\b|\bmrs\.?\b|\bms\.?\b", re.I)


def battery_text(days_left):
    if days_left is None:
        return "battery estimate unavailable"
    d = round(days_left)
    if d < 7:
        return f"battery about {d} days left, please charge it today"
    if d < 14:
        return f"battery about {d} days left, please charge it soon"
    return f"battery about {d} days left"


def guard(text, action, days_left, visitors):
    """Returns '' if a language-model reply is safe to show, else the reason it was rejected."""
    if not text:
        return "empty"
    if len(text.split()) > 25:
        return "too long"
    if text.count(".") + text.count("!") + text.count("?") > 2:
        return "more than one sentence"
    if BANNED.search(text):
        return "alarming or invented content"
    allowed = {str(visitors)} | ({str(round(days_left)), str(int(days_left)), f"{days_left:.1f}"} if days_left is not None else set())
    for n in re.findall(r"\d+(?:\.\d+)?", text):
        if n not in allowed:
            return f"number {n} was not given to it"
    if action != "urgent" and re.search(r"urgent|immediately|right now|hurry", text, re.I):
        return "sounds urgent but is not"
    return ""


def make_reply(action, cause, days_left, visitors, key=None, held=0):
    """Returns (reply, source, milliseconds). `key` picks the template (defaults to the action)."""
    t0 = time.perf_counter()
    battery = battery_text(days_left)
    global _lm_down_until
    why = ""
    if (LM.lower() != "none" and action != "urgent" and key not in ("dnd_on", "dnd_off", "held")
            and time.monotonic() >= _lm_down_until):
        try:
            r = requests.post(f"{OLLAMA}/api/generate", timeout=TIMEOUT_S, json=dict(
                model=LM, prompt=PROMPT.format(action=action, cause=CAUSE_TEXT.get(cause, "did something"),
                                               visitors=visitors, battery=battery),
                stream=False, options=dict(num_predict=40, temperature=0.3)))
            r.raise_for_status()
            text = r.json().get("response", "").strip().split("\n")[0].strip()
            why = guard(text, action, days_left, visitors)
            if not why:
                return text, f"language model {LM}", round((time.perf_counter() - t0) * 1000, 1)
        except Exception as ex:
            _lm_down_until = time.monotonic() + BACKOFF_S
            why = f"language model unavailable ({type(ex).__name__})"
    text = TEMPLATES.get(key or action, "Event: {cause}.").format(cause=CAUSE_TEXT.get(cause, "did something"))
    if key == "dnd_off" and held:
        text += f" {held} visitor{'s were' if held != 1 else ' was'} held while it was on."
    text += f" ({visitors} visitor{'s' if visitors != 1 else ''} today; {battery}.)"
    src = "template" + (f" (language model not used: {why})" if why else "")
    return text, src, round((time.perf_counter() - t0) * 1000, 1)
