"""Question counts and the workspace's descriptive Bloom blueprint check."""
from collections import Counter

from analysis.question_labels import BLOOM, COMPETENCY, REVIEW
from utils.translations import translate

BLOOM_TITLE = "Questions by Bloom level"
COMPETENCY_TITLE = "Questions by assessment objective"
BLOOM_TARGET = (.05, .15, .30, .30, .15, .05)
WARNING = ("The Bloom counts differ from the bell-shaped target for this check. "
           "Aim for more Apply and Analyze questions and fewer at either end when that fits your exam blueprint.")
SMALL = "At least six questions with a Bloom label are needed to compare the shape."


def question_mix(groups):
    rows = [row for _, group in groups for row in group]

    def counts(field, levels):
        observed = Counter(row[field] for row in rows)
        bins = [(translate(level), observed[translate(level)]) for level in levels]
        pending = observed[translate(REVIEW)]
        if pending:
            bins.append((translate(REVIEW), pending))
        return bins

    bloom = counts("bloom", BLOOM)
    competency = [(label.partition(" · ")[0], count) for label, count in counts("competency", COMPETENCY)]
    classified = [n for _, n in bloom[:len(BLOOM)]]
    total = sum(classified)
    if total < 6:
        note = SMALL
    else:
        # Total variation is the share of questions that would need reallocation.
        distance = sum(abs(n / total - target) for n, target in zip(classified, BLOOM_TARGET)) / 2
        note = WARNING if distance > .20 + 1e-10 else ""
    return [(BLOOM_TITLE, bloom), (COMPETENCY_TITLE, competency)], note
