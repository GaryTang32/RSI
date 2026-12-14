"""A harder ticket-routing task for comparing prompt/skill optimizers (SkillOpt vs GEPA).

13 ticket types, 6 of them routed by house rules that contradict the obvious label, and a grader whose feedback only
names the expected label ("expected 'account', got 'billing'"), so an optimizer has to infer the rules from examples
instead of copying them from the feedback. Tickets are generated deterministically from templates.
"""

from __future__ import annotations

import itertools
import random
import re

from rsi.core import Execution, FunctionDomain, Task, TaskSuite

LABELS = ("billing", "technical", "account", "shipping")
SEED_PROMPT = "Classify the customer support ticket. Reply with one word: billing, technical, account or shipping.\n"

# type -> (label, is a house rule that contradicts the obvious label, templates)
TYPES: dict[str, tuple[str, bool, list[str]]] = {
    "invoice": (
        "billing",
        False,
        [
            "Can you send me the invoice for order {o}?",
            "I need a VAT receipt for my last purchase",
            "Why is there a {fee} fee on my statement?",
            "The invoice total for {o} does not match the order",
            "Please email me a copy of my receipt for {o}",
            "What is the {fee} fee I was charged?",
        ],
    ),
    "card_declined": (
        "billing",
        False,
        [
            "My card was declined when renewing",
            "Payment failed but my bank says the card is fine",
            "The site keeps rejecting my {card} card",
            "I can't update my payment card, it says declined",
            "Why was my {card} card declined for order {o}?",
            "My payment for {o} did not go through",
        ],
    ),
    "unrecognized_charge": (
        "account",
        True,
        [  # house rule: suspicious charges go to the account security desk
            "There is a charge from you I don't recognise",
            "I was charged twice for order {o}",
            "Someone made a purchase on my account that wasn't me",
            "My statement shows a {amount} charge I never made",
            "I see two identical charges of {amount} today",
            "Unknown payment of {amount} from your company on my card",
        ],
    ),
    "checkout_crash": (
        "billing",
        True,
        [  # house rule: errors while paying go to the payments team
            "The app crashes when I tap Pay",
            "Checkout freezes at the payment step",
            "I get error {code} when I press Place order",
            "The payment page goes blank after I enter my card",
            "Apple Pay spins forever and then the app closes",
            "Error {code} appears on the checkout screen every time",
        ],
    ),
    "app_bug": (
        "technical",
        False,
        [
            "The app crashes when I open the {page} page",
            "I get error {code} on the {page} screen",
            "Images don't load on {browser}",
            "Search returns a server error",
            "The {page} page is blank after the update",
            "Notifications stopped working after the update",
        ],
    ),
    "slow": (
        "technical",
        False,
        [
            "The website is extremely slow on {browser}",
            "Pages take a minute to load today",
            "The app is laggy when scrolling the {page} list",
            "Everything times out on {browser}",
            "Loading the {page} page takes forever",
            "The app freezes for seconds when I switch tabs",
        ],
    ),
    "login_error": (
        "account",
        True,
        [  # house rule: login errors go to account even when they look technical
            "Login keeps failing with error {code}",
            "My two-factor code is rejected every time",
            "I get error {code} when I try to sign in",
            "The password reset link says the token is invalid",
            "The app logs me out with an authentication error",
            "Sign-in page throws an error on {browser}",
        ],
    ),
    "cancel": (
        "account",
        True,
        [  # house rule: cancellations go to the retention team in account
            "Please cancel my subscription",
            "Stop the auto-renewal of my plan",
            "I want to pause my membership for {n} months",
            "How do I cancel premium before the next payment?",
            "End my subscription today, I no longer need it",
            "Downgrade me and cancel the premium plan",
        ],
    ),
    "profile": (
        "account",
        False,
        [
            "Change my display name to {name}",
            "How do I update the email on my profile?",
            "Please change my username to {name}",
            "I want to change the phone number on my account",
            "Remove my old email address from my profile",
            "How do I edit my profile picture?",
        ],
    ),
    "damaged_refund": (
        "shipping",
        True,
        [  # house rule: refunds for damaged or lost items go to logistics claims
            "The {item} arrived broken, I want my money back",
            "My parcel never came, please refund me",
            "Half the {item}s were missing from the box, refund please",
            "Received a damaged {item}, please return my money",
            "The courier lost my package, I need a refund",
            "Box was empty when it arrived, refund me",
        ],
    ),
    "tracking": (
        "shipping",
        False,
        [
            "Where is my order {o}? It is {n} days late",
            "The tracking number for {o} doesn't work",
            "When will order {o} be delivered?",
            "Courier says delivered but I have nothing",
            "Has order {o} been dispatched yet?",
            "Order {o} shows no movement for {n} days",
        ],
    ),
    "redirect_shipped": (
        "shipping",
        False,
        [
            "Order {o} has shipped, please redirect it to my office",
            "My parcel is on its way, can it go to a pickup point instead?",
            "Order {o} is in transit, I need it delivered to my new address",
            "The courier has my package, please change where it is delivered",
            "{o} was dispatched yesterday, please reroute it to my parents' house",
            "My shipped order {o} needs to go to a different address",
        ],
    ),
    "address_before_ship": (
        "account",
        True,
        [  # house rule: address changes before dispatch are profile edits
            "I just ordered {o}, please change the delivery address before it ships",
            "Order {o} hasn't shipped yet, update my address please",
            "Before you send {o}, my address has changed",
            "Please update the address on my account so {o} goes to the right place",
            "I typed the wrong postcode on {o}, it hasn't been sent yet",
            "Change the shipping address on my unsent order {o}",
        ],
    ),
}
FILL = {
    "o": ["#4471", "#9032", "#1187", "#5520"],
    "fee": ["service", "handling", "processing"],
    "card": ["Visa", "Mastercard"],
    "amount": ["$49.99", "$12.00", "$230"],
    "code": ["500", "E42", "403"],
    "page": ["settings", "orders", "cart"],
    "browser": ["Firefox", "Safari"],
    "n": ["two", "three"],
    "name": ["sam_k", "jlee"],
    "item": ["mug", "lamp", "glass"],
}
HOUSE_RULES = [t for t, (_, house, _) in TYPES.items() if house]


def tickets(per_template: int = 4, seed: int = 7) -> list[Task]:
    """Deterministic tickets: each template filled ``per_template`` times, duplicates dropped."""
    rng, rows = random.Random(seed), []
    for typ, (label, _, temps) in TYPES.items():
        for t, _ in itertools.product(temps, range(per_template)):
            rows.append((typ, label, re.sub(r"\{(\w+)\}", lambda m: rng.choice(FILL[m.group(1)]), t)))
    rows = list(dict.fromkeys(rows))
    return [Task(f"{typ}-{i:03d}", text, label, family=typ) for i, (typ, label, text) in enumerate(rows)]


def execute(artifact, task, seed, llm):
    r = llm.complete(f"{artifact['prompt.md'].strip()}\n\nTicket: {task.input}", seed=seed, role="task")
    label = next((w for w in re.findall(r"[a-z]+", r.text.lower()) if w in LABELS), "?")
    return Execution(output=label, trace=r.text, tokens=r.usage.total_tokens, cost_usd=r.usage.cost_usd)


def grade(task, label):
    """Label-only feedback: names the expected label, never the rule."""
    return (1.0, "correct") if label == task.target else (0.0, f"expected {task.target!r}, got {label!r}")


def make_domain(fractions: dict | None = None, seed: int = 0) -> FunctionDomain:
    suite = TaskSuite.from_tasks(
        tickets(), fractions=fractions or {"evolve": 0.25, "val": 0.25, "holdout": 0.5}, seed=seed
    )
    return FunctionDomain(suite, execute, grade, name="ticket-routing-hard", description="Route support tickets.")


def offline_classifier(prompt: str, system, seed, i) -> str:
    """Offline stand-in: keyword routing from rules written in the prompt as 'X -> label' or 'X ... are label'."""
    ticket = prompt.rsplit("Ticket:", 1)[-1].lower()
    for words, label in re.findall(
        r"(?:about )?([a-z ,/'-]{3,80}?)\s*(?:->|are|go to|is)\s*(billing|technical|account|shipping)",
        prompt.rsplit("Ticket:", 1)[0].lower(),
    ):
        stems = [w[:5] for w in re.findall(r"[a-z]+", words) if len(w) > 3]
        if stems and any(s in ticket for s in stems):
            return label
    return "technical"
