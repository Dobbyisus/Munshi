"""What Prism decides: which item on screen is meant, and whether the task is really done."""

from munshi.sarvam import choose

SURE = 0.85  # below this we click nothing. In our tests, wrong picks scored up to 0.77
DONE = 0.7  # below this we don't call a task finished. In our tests, right results scored 0.79 or
# more and wrong ones 0.57 or less
NOTHING_LEFT = 0.87  # above this we stop at once. Below it, the step model looks as well. In our tests,
# finished tasks scored 0.89 or more, and one that wasn't finished scored 0.82
MOST = 250  # Prism takes at most 255 options


def find_item(wanted, items, goal):
    """Return (item, probability), or (None, probability) when Prism isn't sure.

    items are localdive's elements. An exact name needs no AI at all.
    """
    exact = [item for item in items if item.name.strip().lower() == wanted.strip().lower()]
    if exact:  # apps often list one item twice, such as a row and the button inside it
        return exact[0], 1.0
    options = items[:MOST]
    if not options:
        return None, 0.0
    options = [*options, None]  # so Prism can also say that nothing matches
    names = [f"{item.role}: {item.name}" if item else "none of these" for item in options]
    position, probability = choose(
        "Which item on the screen matches what we are looking for?",
        names,
        {"task": goal, "looking for": wanted},
    )
    sure = probability >= SURE
    return (options[position] if sure else None), probability


def nothing_left(goal, actions, screen):
    """Return Prism's probability that nothing is left to do. Asked after every step, because
    a bigger model can take many seconds to decide that it is finished. Prism needs about 0.1."""
    options = [
        "nothing is left: the screen now shows what the task asks for",
        "something is left to do",
    ]
    position, probability = choose(
        "Look at the task, the steps done and the screen now. Is anything left to do?",
        options,
        {"task": goal, "steps done": actions, "screen now": screen},
    )
    return probability if position == 0 else 1 - probability


def looks_done(goal, actions, screen, message, found=""):
    """Return Prism's probability that the task is finished and the message is true."""
    options = [
        "yes, the steps and the screen show it is done, and the message to the user is true",
        "no, something is missing, or the message says something the screen doesn't show",
    ]
    position, probability = choose(
        "Is the task finished? Judge only from what was done and what is on the screen.",
        options,
        {
            "task": goal,
            "what was done": actions,
            "screen now": screen,
            "message to the user": message,
            "what was looked up": found,
        },
    )
    return probability if position == 0 else 1 - probability
