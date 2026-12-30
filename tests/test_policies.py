import pytest

from tour_aftersales_agent.policies import Policy, load_policies, parse_policies


def test_loads_every_policy():
    policies = load_policies()

    # Written out on purpose: renaming or removing an ID must be a visible change.
    assert set(policies) == {
        "OPERATOR-CANCELLATION",
        "LATE-REFUND",
        "NO-SHOW",
        "DATE-CHANGE",
        "REFUND-CAP",
        "DEADLINES",
        "ROUNDING",
    }


def test_parses_id_title_and_text():
    markdown = "# Intro\n\nIgnored.\n\n## NO-SHOW: Not there\n\nFirst.\n\nSecond.\n"

    assert parse_policies(markdown) == {
        "NO-SHOW": Policy(id="NO-SHOW", title="Not there", text="First.\n\nSecond.")
    }


def test_rejects_duplicate_ids():
    markdown = "## NO-SHOW: One\n\nText.\n\n## NO-SHOW: Two\n\nText.\n"

    with pytest.raises(ValueError, match="Duplicate policy ID: NO-SHOW"):
        parse_policies(markdown)


@pytest.mark.parametrize(
    "heading",
    ["## No ID here", "## no-show: Lowercase", "## NO-SHOW:", "## NO SHOW: Space"],
)
def test_rejects_malformed_headings(heading):
    with pytest.raises(ValueError, match="Malformed policy heading"):
        parse_policies(f"{heading}\n\nText.\n")


def test_rejects_policy_without_text():
    with pytest.raises(ValueError, match="Policy without text: NO-SHOW"):
        parse_policies("## NO-SHOW: Empty\n\n## ROUNDING: Next\n\nText.\n")


def test_rejects_document_without_policies():
    with pytest.raises(ValueError, match="No policies found"):
        parse_policies("# Only a title\n")
