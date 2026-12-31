"""Resume suggestions (F4) from one stored skill breakdown. Pure rules, no AI call, no profile edits.

- covered: the skill is listed in the profile. Shown as done, with the line it came from.
- partial: the profile describes the skill but does not list it. Suggest naming it, quoting the line.
- gaps: no evidence. Never an unconditional "add": the user must confirm it is true first.
"""

GAP_CONDITION = "Add this only if it is true for you; if it is, prepare a real example."


def _covered(item: dict) -> dict:
    return {"skill": item["skill"], "profile_evidence": item["profile_evidence"]}


def _partial(item: dict) -> dict:
    return {
        "skill": item["skill"],
        "profile_evidence": item["profile_evidence"],
        "suggestion": (
            f"Name {item['skill']} in your skills section and in the bullet for this entry. "
            "It is described in your profile but not listed."
        ),
    }


def _gap(item: dict) -> dict:
    return {
        "skill": item["skill"],
        "jd_evidence": item["jd_evidence"],
        "suggestion": f"The job asks for {item['skill']} (\"{item['jd_evidence']}\"). {GAP_CONDITION}",
    }


def suggestions_for(breakdown: dict) -> dict:
    return {
        "covered": [_covered(item) for item in breakdown.get("matched") or []],
        "partial": [_partial(item) for item in breakdown.get("partial") or []],
        "gaps": [_gap(item) for item in breakdown.get("missing") or []],
    }
