"""Curated quantum-principle seeds for Mote's Story mode.

Each concept has a one-sentence real-physics grounding plus fictional
manifestations, objects, and stranger/character seeds. The Story Director uses
these to keep the strange events anchored in actual quantum ideas.
"""

from __future__ import annotations

STORY_CONCEPTS = [
    {
        "id": "superposition",
        "name": "Superposition",
        "principle": (
            "A quantum system can remain in a combination of possible states "
            "until a measurement selects one."
        ),
        "manifestations": [
            "a corridor that is simultaneously flooded and dry until someone steps into it",
            "a patch of grass that flickers between two places at once",
            "a doorway that is both open and sealed until knocked on",
        ],
        "objects": [
            "a half-decided coin that lands on its edge",
            "a glass jar holding weather that has not happened yet",
            "a map showing two versions of the same street",
        ],
        "characters": [
            {
                "name": "The Two-Room Caretaker",
                "kind": "caretaker",
                "note": "answers from whichever room you did not enter",
                "status": "exists in two places until addressed",
            },
            {
                "name": "The Unmeasured Twin",
                "kind": "twin",
                "note": "finishes Mote's sentences one second before he says them",
                "status": "watching from one possible side",
            },
        ],
    },
    {
        "id": "entanglement",
        "name": "Entanglement",
        "principle": (
            "Separated quantum particles can share correlated states, so "
            "measuring one instantly tells you something about the other."
        ),
        "manifestations": [
            "a telegraph that ticks in answer to a machine in an abandoned timeline",
            "twin doors that open together on opposite sides of the world",
            "two puddles that ripple in perfect unison though no stone touched either",
        ],
        "objects": [
            "a paired key that hums when its twin turns somewhere else",
            "two bells that ring at the same instant",
            "a photograph of a stranger who has Mote's shadow",
        ],
        "characters": [
            {
                "name": "The Correlated Cartographer",
                "kind": "cartographer",
                "note": "maps a city he has never visited by watching his twin's hands",
                "status": "linked across two rooms",
            },
            {
                "name": "The Other Mote",
                "kind": "alternate",
                "note": "a mirrored version who remembers a different door",
                "status": "entangled with Mote's choices",
            },
        ],
    },
    {
        "id": "tunneling",
        "name": "Quantum Tunneling",
        "principle": (
            "A quantum particle can pass through a barrier that classical "
            "physics says it cannot cross."
        ),
        "manifestations": [
            "a wall Mote can walk through, leaving a faint probability shadow behind",
            "a locked vault with a cold draft moving through solid steel",
            "a staircase that continues through what looks like a stone ceiling",
        ],
        "objects": [
            "a brass latch with no keyhole",
            "a stone that passes through glass when nobody counts",
            "a door frame with nothing on the other side until you step through",
        ],
        "characters": [
            {
                "name": "The Wall-Walker",
                "kind": "wanderer",
                "note": "only ever seen halfway through a barrier",
                "status": "partially arrived",
            },
            {
                "name": "The Barrier Keeper",
                "kind": "keeper",
                "note": "counts every crossing and is always off by one",
                "status": "suspicious of Mote",
            },
        ],
    },
    {
        "id": "observation",
        "name": "Observation & Measurement",
        "principle": (
            "Measuring a quantum system changes it; observation is part of the "
            "outcome, not a passive peek."
        ),
        "manifestations": [
            "creatures in the grass that freeze into stones when looked at directly",
            "a door that decides where it leads only after someone knocks",
            "a room that rearranges itself whenever the light changes",
        ],
        "objects": [
            "a mirror that shows the room one second after you look away",
            "a compass that points at whoever is watching it",
            "a notebook that writes only the things nobody has read yet",
        ],
        "characters": [
            {
                "name": "The Watcher Who Isn't There",
                "kind": "watcher",
                "note": "exists only in the corner of Mote's eye",
                "status": "unobserved, for now",
            },
            {
                "name": "The Blinking Archivist",
                "kind": "archivist",
                "note": "records only events nobody witnessed",
                "status": "waiting for Mote to blink",
            },
        ],
    },
    {
        "id": "probability",
        "name": "Probability & Interference",
        "principle": (
            "Quantum outcomes are probabilistic until realized, and possible "
            "paths can interfere with one another."
        ),
        "manifestations": [
            "a storm raining objects that were unlikely to exist",
            "a street where every doorway is partly open until tested",
            "a market where prices change when you decide to buy",
        ],
        "objects": [
            "a die with too many faces",
            "a bottle of rain that falls upward when shaken",
            "a receipt listing purchases Mote has not made yet",
        ],
        "characters": [
            {
                "name": "The Probability Farmer",
                "kind": "farmer",
                "note": "plants seeds that sprout only on a lucky glance",
                "status": "counting outcomes",
            },
            {
                "name": "The Oddsmaker",
                "kind": "gambler",
                "note": "bets on which version of the hallway will arrive",
                "status": "amused by Mote",
            },
        ],
    },
    {
        "id": "decoherence",
        "name": "Decoherence",
        "principle": (
            "When quantum possibilities leak into their surroundings, they "
            "settle into ordinary-looking outcomes."
        ),
        "manifestations": [
            "abandoned timelines hardening into chalky fossils underfoot",
            "a room where impossible furniture slowly becomes ordinary as dust gathers",
            "a street where yesterday's possibilities are swept up like leaves",
        ],
        "objects": [
            "a fossilized echo of a door",
            "a shard of yesterday's probability",
            "a broom that sweeps up unfinished versions of a room",
        ],
        "characters": [
            {
                "name": "The Dust Collector",
                "kind": "collector",
                "note": "catalogs worlds as they stop being possible",
                "status": "patient",
            },
            {
                "name": "The Faded Courier",
                "kind": "courier",
                "note": "delivers messages that are already memories",
                "status": "running late",
            },
        ],
    },
    {
        "id": "uncertainty",
        "name": "Uncertainty Principle",
        "principle": (
            "Certain pairs of properties, such as position and momentum, cannot "
            "both be known with perfect precision at once."
        ),
        "manifestations": [
            "a staircase whose height becomes uncertain when Mote tries to measure it",
            "a compass whose direction blurs into speed",
            "a clock that runs faster whenever Mote looks at its hands",
        ],
        "objects": [
            "a ruler with no tick marks that still measures regret",
            "a map that becomes more accurate the less Mote looks at it",
            "a ticket with an exact destination and no departure time",
        ],
        "characters": [
            {
                "name": "The Unknowing Guide",
                "kind": "guide",
                "note": "knows every path but not where any of them go",
                "status": "confused but confident",
            },
            {
                "name": "The Precision Thief",
                "kind": "thief",
                "note": "steals exact numbers and leaves vague approximations",
                "status": "proud of a recent haul",
            },
        ],
    },
    {
        "id": "no_cloning",
        "name": "No-Cloning Theorem",
        "principle": (
            "An unknown quantum state cannot be copied perfectly; making a copy "
            "disturbs or destroys the original."
        ),
        "manifestations": [
            "a copy shop where every duplicate is missing one detail and the original loses another",
            "a hall of portraits that improve as the subject fades",
            "a street of identical houses where one house is always different",
        ],
        "objects": [
            "a blank book that copies every page it touches, badly",
            "a twin photograph with one person missing in each",
            "a stamp that makes perfect copies except for one tiny lie",
        ],
        "characters": [
            {
                "name": "The Imperfect Scribe",
                "kind": "scribe",
                "note": "copies Mote's map and accidentally invents a country",
                "status": "apologetic",
            },
            {
                "name": "The Original Thief",
                "kind": "thief",
                "note": "collects originals by making copies of them",
                "status": "busy",
            },
        ],
    },
    {
        "id": "zeno",
        "name": "Quantum Zeno Effect",
        "principle": (
            "Repeatedly measuring a quantum system can slow or prevent it from "
            "changing."
        ),
        "manifestations": [
            "a village frozen mid-festival because everyone keeps watching it",
            "a candle that never burns down while someone stares",
            "a train that never leaves the station because the clock is checked too often",
        ],
        "objects": [
            "a frozen hourglass that resumes when ignored",
            "a photograph that prevents the room in it from decaying",
            "a clock that stops whenever a crowd gathers",
        ],
        "characters": [
            {
                "name": "The Eternal Mayor",
                "kind": "official",
                "note": "has been giving the same welcome speech for centuries because visitors keep arriving",
                "status": "frozen mid-gesture",
            },
            {
                "name": "The Lighthouse Watcher",
                "kind": "watcher",
                "note": "keeps time still by never blinking",
                "status": "tired",
            },
        ],
    },
    {
        "id": "time_dilation",
        "name": "Time Dilation",
        "principle": (
            "Time passes at different rates for observers in different frames "
            "or gravitational fields."
        ),
        "manifestations": [
            "a staircase where one step costs a year",
            "a village at the bottom of a gravity well where afternoons last decades",
            "a market where Mote's bread is warm when he buys it and dust by the time he turns around",
        ],
        "objects": [
            "a pocket watch that gains a minute every time Mote climbs",
            "a calendar with too many tomorrows",
            "a letter postmarked from a year that has not happened yet",
        ],
        "characters": [
            {
                "name": "The Patient Child",
                "kind": "child",
                "note": "has waited a hundred years for a game that started yesterday",
                "status": "hopeful",
            },
            {
                "name": "The Late Astronomer",
                "kind": "astronomer",
                "note": "sees stars that have not happened yet",
                "status": "unbothered",
            },
        ],
    },
    {
        "id": "interference",
        "name": "Wave Interference",
        "principle": (
            "Quantum paths behave like waves that can reinforce or cancel each "
            "other, changing where something is likely to appear."
        ),
        "manifestations": [
            "two bridges that cancel out when Mote tries to take both",
            "a hallway where footsteps echo before they are made",
            "a courtyard where every sound arrives twice, one version happier than the other",
        ],
        "objects": [
            "a tuning fork that creates doors when struck",
            "a shadow that splits into stripes",
            "a harp string that hums in a room nobody can find",
        ],
        "characters": [
            {
                "name": "The Echo Weaver",
                "kind": "weaver",
                "note": "speaks in overlapping voices, one sentence ahead and one behind",
                "status": "overlapping",
            },
            {
                "name": "The Quiet Twin",
                "kind": "twin",
                "note": "cancels one sound from every conversation",
                "status": "calm",
            },
        ],
    },
    {
        "id": "vacuum",
        "name": "Quantum Vacuum Fluctuations",
        "principle": (
            "Empty space is not truly empty; quantum fields fluctuate even in "
            "vacuum, borrowing energy in fleeting pairs."
        ),
        "manifestations": [
            "bubbles of borrowed energy popping out of nothing and paying themselves back",
            "a garden growing from seeds that were never planted",
            "a street where small objects briefly exist before deciding whether to stay",
        ],
        "objects": [
            "a sealed jar with a tiny storm of nothing inside",
            "a spoonful of borrowed vacuum",
            "a coinshaped absence that weighs less than nothing",
        ],
        "characters": [
            {
                "name": "The Borrower",
                "kind": "debtor",
                "note": "takes small things from nowhere and promises to return them later",
                "status": "indebted",
            },
            {
                "name": "The Pop-Up Oracle",
                "kind": "oracle",
                "note": "appears for a fraction of a second with one word of advice",
                "status": "brief",
            },
        ],
    },
]

CONCEPT_BY_ID = {item["id"]: item for item in STORY_CONCEPTS}


def get_concept(concept_id: str) -> dict:
    return CONCEPT_BY_ID.get(str(concept_id or ""), STORY_CONCEPTS[0])
