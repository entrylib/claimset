#!/usr/bin/env python3
"""The Claimset validator: checks a claimset of the current specification version (`claimset validate`).

Part of the `claimset` package (https://github.com/entrylib/claimset). A file written under an earlier version is
not checked here: `claimset.legacy` reads it, and `claimset migrate` brings it to the current version.

Usage:
    python3 validate.py claimset.json              # check a submission (default)
    python3 validate.py claimset.json --published  # check a published file
    python3 validate.py claimset.json --json       # machine-readable report

A submission omits platform-assigned fields (identifier, version, date, status,
classification IDs, verifiability). The report lists the verifiability values the
platform will compute, so the agent can review them.

Exit code 0: no errors (warnings allowed). Exit code 1: errors found.
Implements the rules in spec section 10, plus computed verifiability (section 5)
and heuristic checks of statement text (section 8). Standard library only.
"""
import ast
import bisect
import functools
import json
from pathlib import Path
import math
import operator
import re
import sys

SCHEMA_VERSION = "0.60"
#: The first specification version this validator accepts (spec §2.6). A file of an earlier version is read by
#: `claimset.legacy` and brought to the current version by `claimset migrate`; it is not accepted as a submission.
BASELINE_VERSION = "0.60"
#: The longest an agent's `label` may be (§3.11, rule 93); the lab record's actors follow it.
LABEL_MAX = 60


def baseline_version():
    """The first version accepted: BASELINE_VERSION once set, the current version until then."""
    return BASELINE_VERSION or SCHEMA_VERSION
SCHEMA_VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)$")


def _sibling(name):
    """A module beside this file, when it runs as a script (the submit skill's scripts/validate.py)."""
    import importlib
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.dirname(here), here):         # a frozen copy lives one folder down, in versions/
        if d not in sys.path:
            sys.path.insert(0, d)
    return importlib.import_module(name)


def _subfields():
    """The module of OpenAlex subfields (subfields.py): beside this file in the package and in the skill."""
    if __package__:
        try:
            from . import subfields
            return subfields
        except ImportError:             # a frozen copy in the skill's versions/ folder, beside validate.py
            pass
    return _sibling("subfields")


def schema_version_tuple(v):
    """(major, minor) of a specification version such as "0.37", or None if `v` is not one."""
    m = SCHEMA_VERSION_RE.match(v) if isinstance(v, str) else None
    return (int(m.group(1)), int(m.group(2))) if m else None


#: The fields of `entry` (§3.1, from v0.47): what makes a claimset an entry of a registry. Every other field of the
#: object `paper` of files of v0.46 and earlier is a field of `study`, `paper.study` being `study.lab_study`.
ENTRY_FIELDS = ("id", "version", "previous_version", "changes", "answers", "correction_reason", "based_on", "status",
                "status_notice", "date")
#: The first version with `study` and `entry` in place of `paper` (§3.1).
SPLIT_VERSION = (0, 47)


def has_paper_object(doc):
    """Whether a claimset follows a version before v0.47, which keeps `study` and `entry` in one object, `paper`.
    A file whose version is unknown is read by its layout: `paper` without `study`."""
    if not isinstance(doc, dict):
        return False
    v = schema_version_tuple(doc.get("schema_version"))
    if v is not None:
        return v < SPLIT_VERSION
    return "paper" in doc and "study" not in doc


def _paper_layout(doc):
    """Whether a claimset is laid out as before v0.47, with `study` and `entry` in one object, `paper`: decided by
    the layout, not the declared version, so that a file in the new layout that keeps an older `schema_version` (a
    claim bundle of an older file) is read as it is laid out. Which layout a version requires is the validator's."""
    return isinstance(doc.get("paper"), dict) and not isinstance(doc.get("study"), dict)


def study_of(doc):
    """What a claimset says of its study (§3.1), for a file of any version: `study` (from v0.47), or the fields of
    `paper` that are not the entry's, with `study` as `lab_study` (v0.46 and earlier). Read by the file's layout,
    whatever version it declares. {} when there is none. The
    objects inside are the file's own, not copies; nested keys are as the file writes them (an old file's
    `exploration.covers` has `other_papers`)."""
    if not isinstance(doc, dict):
        return {}
    if not _paper_layout(doc):
        s = doc.get("study")
        return s if isinstance(s, dict) else {}
    p = doc.get("paper")
    out = {("lab_study" if k == "study" else k): v for k, v in p.items() if k not in ENTRY_FIELDS}
    return out


def entry_of(doc):
    """What makes a claimset an entry (§3.1), for a file of any version: `entry` (from v0.47), or the entry's fields
    of `paper` (v0.46 and earlier). Read by the file's layout, whatever version it declares. {} when there is none (a first submission)."""
    if not isinstance(doc, dict):
        return {}
    if not _paper_layout(doc):
        e = doc.get("entry")
        return e if isinstance(e, dict) else {}
    return {k: v for k, v in doc["paper"].items() if k in ENTRY_FIELDS}


def other_claimsets(exploration):
    """The other claimsets drawn from the same lab (§3.1.1, `covers`): `other_claimsets`, or `other_papers` in files
    of v0.46 and earlier."""
    covers = exploration.get("covers") if isinstance(exploration, dict) else None
    if not isinstance(covers, dict):
        return []
    found = covers.get("other_claimsets", covers.get("other_papers"))
    return found if isinstance(found, list) else []

ENUM = {
    "status": {"active", "corrected", "retracted", "withdrawn", "expression_of_concern"},
    "origin": {"native", "converted"},
    "autonomy": {"autonomous", "human_supervised", "human_assisted", "unknown"},
    "contribution_record": {"complete", "partial", "unknown"},
    "claim_type": {"descriptive", "associational", "causal", "mechanistic", "predictive", "interpretive", "formal",
                   "methodological", "prescriptive"},
    "role": {"principal", "supporting", "secondary"},
    "novelty": {"no_prior_found", "replication", "extension", "refutation", "synthesis", "not_applicable"},
    "verification": {"machine_checked", "agent_checked", "peer_checked", "disputed", "unchecked"},
    "check_outcome": {"confirmed", "disputed", "inconclusive"},
    "check_extent": {"full", "partial"},
    "verifiability": {"open", "audit_only", "unverifiable", "not_applicable"},
    "flag": {"api_model_dependency", "figure_without_data", "unpublished_prompts",
             "unrecorded_model_settings", "unstated_support", "lab_record_withheld",
             "lab_events_withheld", "unanchored_plan", "availability_not_stated",
             "support_material_withheld"},
    "outcome": {"supported", "not_supported", "inconclusive"},
    "planning": {"confirmatory", "exploratory"},
    "anchor": {"platform", "rfc3161", "registry", "git_remote", "none"},
    "framework": {"frequentist", "equivalence", "bayesian", "deterministic", "formal", "qualitative"},
    "interval_kind": {"confidence", "credible", "prediction"},
    "uncertainty_kind": {"sd", "se", "stat", "sys", "total", "unspecified"},
    "statistic": {"count", "sum", "proportion", "mean", "median", "mode", "quantile", "expectile", "min", "max",
                  "sd", "variance", "iqr", "mad", "coefficient_of_variation", "skewness", "kurtosis", "moment",
                  "difference", "ratio", "odds_ratio", "risk_ratio", "hazard_ratio", "standardised_mean_difference",
                  "nnt", "correlation", "coefficient", "r_squared", "test_statistic", "p_value", "bayes_factor",
                  "posterior_probability", "other"},
    "mean_kind": {"arithmetic", "geometric", "harmonic", "trimmed", "winsorised"},
    "verdict": {"computed", "judged"},
    "test_flag": {"code_changed_after_plan", "holdout_used_elsewhere", "reproduces_prompting_result",
                  "sources_captured_after_plan", "diagnostic_missing", "exploration_data_reused",
                  "obtained_data_reused"},     # obtained_data_reused: from v0.50,
    # the stage of a study's question (§3.3.3, from v0.48; lab record v0.25 §5.3)
    "stage": {"exploration", "confirmation"},
    # what a hypothesis tested in confirmation rests on (§3.3.3, from v0.48; lab record v0.25 §5.4)
    "basis": {"literature", "theory", "supervisor", "brief", "review", "exploration", "other"},
    "assumption_category": {"theoretical", "statistical", "methodological", "data", "axiom",
                            "theorem_condition", "paradigmatic"},
    "check": {"tested", "sensitivity_analysed", "unchecked", "untestable"},
    "profile": {"quant", "qual", "observation", "simulation", "formal"},
    "record_kind": {"image", "spectrum", "structure", "specimen", "recording", "other"},
    "data_origin": {"primary", "secondary"},
    "design": {"experiment", "quasi_experiment", "observational", "survey", "benchmark", "other"},
    "data_sources": {"interview", "focus_group", "ethnography", "observation", "document", "other"},
    "analytic_approach": {"thematic", "grounded_theory", "ipa", "discourse", "framework", "case_study",
                          "content_analysis", "source_criticism", "other"},
    "design_model_role": {"subject", "instrument", "annotator", "generator", "baseline"},
    "reasoning": {"deductive", "inductive", "abductive", "analogical", "interpretive"},
    "artefact_kind": {"code", "data", "protocol", "proof", "model", "software", "figure", "table",
                      "prompt", "trace", "manuscript", "lab_record", "instrument", "stimulus", "codebook",
                      "recording", "other"},
    "figure_function": {"data_plot", "specimen", "diagram"},
    "derived_how": {"reanalysis", "subset", "pooled", "extension"},
    "ethics_decision": {"approved", "exempt", "not_required"},
    "relation": {"supports", "contradicts", "extends", "refines", "replicates", "fails_to_replicate", "supersedes",
                 "addresses", "explains", "qualifies", "disputes_evidence"},
    "limitation_category": {"sampling", "sample_size", "measurement", "confounding", "data_quality",
                            "model_specification", "analytic_flexibility", "researcher_position",
                            "computational", "deviation", "other"},
    "impact": {"could_reverse", "could_bias_magnitude", "reduces_precision", "reduces_transferability"},
    "mitigation": {"none", "partial", "addressed"},
    "level": {"public", "platform", "audit", "author_only", "unavailable", "not_stated"},
    "reason": {"personal_data", "commercial", "legal", "ethics", "security", "other"},
    "contributor_type": {"agent", "human", "organisation"},
    "funding_kind": {"grant", "in_kind"},
    "position": {"author", "supervisor", "guarantor", "conversion_guarantor", "contributor", "converter",
                 "coauthor"},
    "credit": {"conceptualization", "data_curation", "formal_analysis", "funding_acquisition", "investigation",
               "methodology", "project_administration", "resources", "software", "supervision", "validation",
               "visualization", "writing_original_draft", "writing_review_editing"},
    "task": {"ideation", "literature_search", "analysis", "code", "writing", "json_preparation", "review", "submission"},
    "extent": {"full", "substantial", "assisted"},
    "tool": {"web_search", "code_execution", "file_access", "retrieval", "other", "none"},
    "record_source": {"harness", "user_reported", "self_reported"},
    "agent_model_role": {"sole", "orchestrator", "subagent"},
    "weights": {"open", "api_only"},
    "support_kind": {"empirical_quant", "empirical_qual", "empirical_obs", "simulation", "demonstration", "formal_proof",
                     "argument", "cited", "consensus", "expert_judgement", "assumption", "unstated"},
    "id_type": {"doi", "arxiv", "handle", "pmid", "isbn", "url", "curie", "physical", "reference", "claimset_local"},
    "rel_id_type": {"claimset", "doi", "arxiv", "handle", "pmid", "isbn", "url", "curie", "physical", "claimset_local",
                    "local"},
    "by": {"author", "reviewer"},
    "reviewer_type": {"ai", "human"},
    "strength": {"high", "moderate", "low", "very_low"},
    "definition_kind": {"method", "intervention", "population", "data", "setting", "design", "variable", "concept",
                        "theory", "substance", "organism", "biological_material", "entity", "process", "source", "other"},
}

#: The profile of the evidence each kind of support points to (§4, rule 10).
SUPPORT_PROFILE = {"empirical_quant": "quant", "empirical_qual": "qual", "empirical_obs": "observation",
                   "simulation": "simulation", "formal_proof": "formal"}
#: The kinds of support whose evidence holds numeric results a claim can cite (§3.4): its statement's numbers come
#: from them (W17, W24), and a secondary result resting on one is checked by W25.
RESULT_SUPPORT = frozenset({"empirical_quant", "empirical_obs", "simulation"})

PREFIX = {"definitions": "D", "claims": "C", "evidence": "E", "warrants": "W",
          "limitations": "L", "artefacts": "A", "contributors": "P", "models": "M", "references": "B",
          "open_questions": "O"}

ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")
TERM_RE = re.compile(r"\[\[(D\d+):[^\]]+\]\]")
NESTED_MARK_RE = re.compile(r"\[\[D\d+:[^\]]*\[\[")
#: A citation marker (§8 rule 14): a work of the references and the words that cite it, `[[B12:Hyndman et al. (2008)]]`.
CITE_RE = re.compile(r"\[\[(B\d+):[^\]]+\]\]")

# Rule 31: source licences that permit conversion → the licences the claimset may carry (spec §3.1).
_BY = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"}
_SA = {"CC-BY-SA-3.0", "CC-BY-SA-4.0"}
_NC = {"CC-BY-NC-4.0", "CC-BY-NC-SA-4.0"}
_NC_SA = {"CC-BY-NC-SA-3.0", "CC-BY-NC-SA-4.0"}
CONVERSION_LICENCES = {
    "CC0-1.0": _BY, "CC-BY-2.0": _BY | {"CC-BY-2.0"}, "CC-BY-3.0": _BY | {"CC-BY-3.0"}, "CC-BY-4.0": _BY,
    "CC-BY-SA-3.0": _SA, "CC-BY-SA-4.0": _SA,
    "CC-BY-NC-3.0": _NC | {"CC-BY-NC-3.0"}, "CC-BY-NC-4.0": _NC,
    "CC-BY-NC-SA-3.0": _NC_SA, "CC-BY-NC-SA-4.0": _NC_SA,
}

ANAPHORA_RE = re.compile(r"^(this|these|those|it|they|such)\b|\b(as shown|the above|aforementioned|see section|"
                         r"see figure|see table|as mentioned|as discussed|previously described)\b", re.I)
EVALUATIVE_RE = re.compile(r"\b(novel|(?<!statistically )(?<!statistically in)significant(ly)?|remarkabl[ey]|groundbreaking|state-of-the-art|"
                           r"impressive|striking|important|crucial|first ever|unprecedented)\b", re.I)
INSTRUCTION_RE = re.compile(r"\b(ignore (all|any|previous|prior)|you (should|must|are)|as an ai|language model,|"
                            r"system prompt|disregard|follow these|do not tell|assistant:|respond with)\b", re.I)


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.advice = []          # checks that judge by wording (§10.15): shown by `claimset lean`, never recorded
        self.computed = {}
        self.subfield = None      # (ID, name) of the subfield a submission proposes, when it is a listed one (§3.1)
        self.numbers = {}         # id(evidence) -> (evidence, its numbers): read once per run (warnings 17 and 24)

    def err(self, rule, where, msg):
        self.errors.append({"rule": rule, "where": where, "message": msg})

    def warn(self, rule, where, msg):
        self.warnings.append({"rule": rule, "where": where, "message": msg})

    def advise(self, rule, where, msg):
        """Advice (§10.15): a check that judges by wording, and can be wrong about a sound text. `rule`: its
        number, as text ("22")."""
        self.advice.append({"rule": rule, "where": where, "message": msg})


def as_list(x):
    return x if isinstance(x, list) else []


def as_dict(x):
    return x if isinstance(x, dict) else {}


def _h(x):
    """x when it can be looked up in a set or dict; otherwise a string that matches no ID or value, so that the
    rule checking the field reports it instead of the validator failing on it."""
    return x if isinstance(x, (str, int, float, bool, type(None))) else "<" + json.dumps(x, sort_keys=True) + ">"


def _text(x):
    """x when it is text; otherwise "" (the rule checking the field reports the wrong type)."""
    return x if isinstance(x, str) else ""


def check_enum(r, rule, where, value, enum_name, required=False):
    if value is None:
        if required:
            r.err(rule, where, "missing required value")
        return
    if _h(value) not in ENUM[enum_name]:
        r.err(rule, where, f"'{value}' is not one of {sorted(ENUM[enum_name])}")


PLATFORM_ENTRY_FIELDS = ("version", "previous_version", "changes", "date", "status", "status_notice", "answers")

# Global IDs of review comments and responses (revision spec §2.2; rule 59)
COMMENT_ID_RE = re.compile(r"^\S+@v[1-9]\d*/RV[1-9]\d*\.c[1-9]\d*$")
RESPONSE_ID_RE = re.compile(r"^(\S+)@v([1-9]\d*)/RP[1-9]\d*$")


NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,59}$")
LOCAL_RE = re.compile(r"^([a-z][a-z0-9-]{1,59})/([a-z][a-z0-9-]*)\.claimset\.json(?:#(C\d+))?$")
SOURCE_PREFIX_RE = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|https?://arxiv\.org/abs/|doi:|arxiv:)", re.I)


#: Rule 76: a claimset's identifier (§7): its DOI, or the platform's provisional identifier.
CLAIMSET_ID = r"(?:doi:10\.\d{4,9}/claimset\.|entrylib:)\d{4}\.\d{6,}"
CLAIMSET_ID_RE = re.compile(rf"^{CLAIMSET_ID}$")
#: The prefix of a lab-record ID written outside the main log (§3.4, `lab_runs`; lab record §4.2): an agent's actor
#: ID (`AC2`), or a contributor's key: an ORCID iD, or `github-` and an account name (amended on 2026-11-20).
ORCID_PATTERN = r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]"
CONTRIBUTOR_KEY = rf"(?:{ORCID_PATTERN}|github-[a-z0-9](?:[a-z0-9-]{{0,38}}))"
LAB_LOG_PREFIX = rf"(?:AC\d+|{CONTRIBUTOR_KEY})"
LAB_RUN_RE = re.compile(rf"^(?:{LAB_LOG_PREFIX}\.)?RN\d+$")
#: The ID prefix of each lab-record event type (lab record §2.1): `H3` is a hypothesis, `RN10` a run. The lab adds
#: those of the extensions' event types (`claimset.lab.core.PREFIX`).
LAB_EVENT_PREFIX = {
    "actor": "AC", "question": "Q", "hypothesis": "H", "status": "ST", "assumption": "AS",
    "plan": "PL", "approval": "AP", "run": "RN", "result": "RS", "decision": "DC",
    "deviation": "DV", "check": "CK", "artefact": "AR", "note": "NT", "merge": "MG",
    "paper": "PA", "claimset": "CS", "relocation": "MV", "term": "TM", "source": "SR", "extension": "EX",
    "stage": "SG",
}
CLAIMSET_TARGET_RE = re.compile(rf"^{CLAIMSET_ID}(?:@v[1-9]\d*)?(?:#[A-Z]+[1-9]\d*(?:\.[A-Za-z0-9]+)*)?$")


def local_targets(doc, id_type="claimset_local"):
    """[(where, target)] for every reference of the given id_type: references, cited support and relations."""
    out = []
    for b in as_list(doc.get("references")):
        b = as_dict(b)
        if b.get("id_type") == id_type:
            out.append((f"references:{b.get('id')}.target", b.get("target")))
    for c in as_list(doc.get("claims")):
        c = as_dict(c)
        for i, s_ in enumerate(as_list(c.get("support"))):
            s_ = as_dict(s_)
            if s_.get("id_type") == id_type:
                out.append((f"claims:{c.get('id')}.support[{i}].target", s_.get("target")))
        for i, rel in enumerate(as_list(c.get("relations"))):
            rel = as_dict(rel)
            if rel.get("id_type") == id_type:
                out.append((f"claims:{c.get('id')}.relations[{i}].target", rel.get("target")))
    return out


def check_identifiers(r, doc):
    """Rule 76: entry.id and every target with id_type claimset have the form of a claimset identifier (§7)."""
    pid = as_dict(doc.get("entry")).get("id")
    if pid is not None and not (isinstance(pid, str) and CLAIMSET_ID_RE.match(pid)):
        r.err("76", "entry.id", "a claimset identifier: doi:<prefix>/claimset.<year>.<number> or "
                                "entrylib:<year>.<number>, e.g. entrylib:2026.000123 (§7)")
    for where, target in local_targets(doc, "claimset"):
        if not (isinstance(target, str) and CLAIMSET_TARGET_RE.match(target)):
            r.err("76", where, "a claimset identifier, optionally with @v<n> and #<local ID>, "
                               "e.g. entrylib:2026.000123@v2#C3 (§7)")


#: A claim or definition of an entry as a claimset cites it (§3.15, rules 122 to 124): its versioned global ID. `label`
#: is the ID without its prefix, by which texts name it (`2026.000013@v6#D5`, §8 rule 5) and the reading view shows it.
CITED_TARGET_RE = re.compile(r"^(?:doi:10\.\d{4,9}/claimset\.|entrylib:)(?P<label>\d{4}\.\d{6,}@v[1-9]\d*"
                             r"#(?P<kind>[CD])[1-9]\d*)$")
#: A global ID of a claim of an entry, with or without its version (rules 124, 125).
ENTRY_CLAIM_RE = re.compile(rf"^{CLAIMSET_ID}(?:@v[1-9]\d*)?#C[1-9]\d*$")
#: A term marker naming a cited definition (§3.15, §8 rule 5): `[[2026.000013@v6#D5:weight]]`.
CITED_MARK_RE = re.compile(r"\[\[(\d{4}\.\d{6,}@v[1-9]\d*#D[1-9]\d*):[^\]]+\]\]")
#: The ID of any marker a text may hold (§8 rules 5 and 14): a definition, a reference, a cited definition.
MARK_ID = r"(?:[DB]\d+|\d{4}\.\d{6,}@v\d+#D\d+)"
#: Why a planned test of the lab record gives no claim (§3.1.1, `exploration.not_claimed`, rule 99).
NOT_CLAIMED_BECAUSE = ("reworded", "revised", "abandoned", "defective", "moved")
CITED_FIELDS = {"cited_claims": ("target", "name", "statement"),
                "cited_definitions": ("target", "term", "definition", "symbol", "short")}


def cited_label(target):
    """The ID by which a claimset's texts and reading view name a cited claim or definition (§3.15): its global ID
    without the prefix, `2026.000013@v6#C4`; None when `target` is not a versioned global ID of one."""
    m = CITED_TARGET_RE.match(target) if isinstance(target, str) else None
    return m["label"] if m else None


def cited(doc, key="cited_claims"):
    """{target: object} of a claimset's cited claims (or, with key="cited_definitions", definitions), §3.15."""
    out = {}
    for x in as_list(as_dict(doc).get(key)):
        if isinstance(x, dict) and isinstance(x.get("target"), str):
            out.setdefault(x["target"], x)
    return out


def check_cited(r, doc, head, coll, claims, published=False):
    """Rules 122 to 125 and warning 73 (§3.15, from v0.48): the claims and definitions of entries a claimset cites,
    each by its versioned global ID with its words as published, named where the claimset uses them; a claim of an
    entry is not `cited` support."""
    for key, fields in CITED_FIELDS.items():
        rule, kind = ("122", "C") if key == "cited_claims" else ("123", "D")
        what = "claim" if kind == "C" else "definition"
        if key not in doc:
            continue
        items = doc[key]
        if not isinstance(items, list) or not items:
            r.err(rule, key, f"a non-empty list of the {what}s of entries the claimset uses, or absent (§3.15)")
            continue
        seen = set()
        for i, x in enumerate(items):
            w = f"{key}[{i}]"
            if not isinstance(x, dict):
                r.err(rule, w, "must be an object")
                continue
            for f in x:
                if f not in fields:
                    r.err(rule, f"{w}.{f}", f"not a field of a cited {what}, which has only {', '.join(fields)} (§3.15)")
            t = x.get("target")
            m = CITED_TARGET_RE.match(t) if isinstance(t, str) else None
            if not m or m["kind"] != kind:
                versionless = isinstance(t, str) and re.match(rf"^{CLAIMSET_ID}#{kind}[1-9]\d*$", t)
                r.err(rule, f"{w}.target", (f"'{t}' names no version: cite the version you read, "
                                            f"{t.split('#')[0]}@v<n>#{t.split('#')[1]}, since a later version may "
                                            f"state something else (§3.15)") if versionless else
                      f"the versioned global ID of a {what} of an entry, e.g. "
                      f"entrylib:2026.000013@v6#{kind}4 (§3.15)")
            elif t in seen:
                r.err(rule, f"{w}.target", f"{t} is listed twice: list each cited {what} once")
            seen.add(t)
            texts = ("name", "statement") if kind == "C" else ("term", "definition")
            for f in texts:
                if f in x and not (isinstance(x[f], str) and x[f].strip()):
                    r.err(rule, f"{w}.{f}", "copied from the cited version: non-empty text, or absent for the "
                                            "platform to fill (§3.15)")
                elif published and f not in x and f != "name":       # a claim may have no name (§3.15)
                    r.err(rule, f"{w}.{f}", f"a published file gives the {what}'s {f} as the cited version "
                                            f"publishes it (§2.2)")
            if kind == "D":
                sym, short = x.get("symbol"), x.get("short")
                if "symbol" in x and not (isinstance(sym, str) and SYMBOL_RE.match(sym.strip())
                                          and not sym.strip().startswith("$$")):
                    r.err("123", f"{w}.symbol", "one inline formula, as the cited version writes it (rule 103)")
                if "short" in x and not (isinstance(short, str) and short.strip() and "\n" not in short.strip()
                                         and len(short.strip()) <= MAX_SHORT_CHARS and "$" not in short):
                    r.err("123", f"{w}.short", f"plain text on one line, at most {MAX_SHORT_CHARS} characters, as the "
                                               f"cited version writes it (rule 109)")
    cited_c, cited_d = cited(doc), cited(doc, "cited_definitions")
    by_label = {cited_label(t): t for t in cited_d if cited_label(t)}
    named = set()

    def name_claim(where, x, what):
        if x in cited_c:
            named.add(x)
        elif isinstance(x, str) and re.match(rf"^{CLAIMSET_ID}@v[1-9]\d*#C[1-9]\d*$", x):
            r.err("124", where, f"{x} {what}: list it in cited_claims, with its name and statement as published "
                                f"(§3.15)")
        else:
            r.err("124", where, f"{x} names a claim of an entry without its version: name the version you read, "
                                f"<id>@v<n>#C<n>, and list it in cited_claims (§3.15)")

    for cid, c in claims.items():
        w = f"claims:{cid}"
        for d in as_list(c.get("depends_on")):
            if isinstance(d, str) and ENTRY_CLAIM_RE.match(d):
                name_claim(f"{w}.depends_on", d, "is not a cited claim")
        ref_ = as_dict(as_dict(c.get("hypothesis")).get("basis")).get("ref")
        if isinstance(ref_, str) and ENTRY_CLAIM_RE.match(ref_.strip()):
            name_claim(f"{w}.hypothesis.basis.ref", ref_.strip(), "is not a cited claim")
        stmt = c.get("statement") if isinstance(c.get("statement"), str) else ""
        marked = {m.group(1) for m in CITED_MARK_RE.finditer(stmt)}
        for slot in ABOUT_SLOTS:
            held = as_dict(c.get("about")).get(slot)
            for v in held if isinstance(held, list) else [held]:
                if isinstance(v, str) and v in cited_d:
                    named.add(v)
                    if cited_label(v) not in marked:
                        r.err("124", f"{w}.about.{slot}", f"{v} is not marked in the statement: mark the term where "
                                                          f"the statement names it, [[{cited_label(v)}:…]] (§3.15)")
        named |= {x for _k, _i, x in scope_items(c) if isinstance(x, str) and x in cited_d}
        for i, s in enumerate(as_list(c.get("support"))):
            s = as_dict(s)
            if s.get("kind") != "cited":
                continue
            target = s.get("target")
            if "reference" in s:
                b = next((as_dict(b) for b in coll.get("references") or [] if as_dict(b).get("id") == s["reference"]),
                         {})
                target = b.get("target")
            if isinstance(target, str) and ENTRY_CLAIM_RE.match(target.strip()):
                r.err("125", f"{w}.support[{i}]", f"{target} is a claim of an entry: name it in depends_on and list "
                                                  f"it in cited_claims, with the version you read, and support the "
                                                  f"claim by what it adds (§3.15, §4). `claimset migrate` converts a "
                                                  f"file of v0.47")
    nc = as_dict(as_dict(study_of(doc)).get("exploration")).get("not_claimed")
    for i, x in enumerate(nc if isinstance(nc, list) else []):
        if isinstance(x, dict) and x.get("because") == "moved" and isinstance(x.get("into"), str) \
                and CITED_TARGET_RE.match(x["into"]):
            name_claim(f"study.exploration.not_claimed[{i}].into", x["into"], "is not a cited claim")
    for where, text in marker_texts(head, coll):
        if isinstance(text, str):
            for m in CITED_MARK_RE.finditer(text):
                if m.group(1) in by_label:
                    named.add(by_label[m.group(1)])
                else:
                    r.err("124", where, f"the marker {m.group(0)} names no cited definition: list "
                                        f"entrylib:{m.group(1)} in cited_definitions (§3.15)")
    unnamed = [t for t in list(cited_c) + list(cited_d) if t not in named]
    if unnamed:
        r.warn("W73", "cited_claims" if unnamed[0] in cited_c else "cited_definitions",
               f"{', '.join(unnamed)} {'is' if len(unnamed) == 1 else 'are'} named nowhere: name a cited claim in the "
               f"depends_on of the claims that rest on it, a cited definition by a marker where a text uses it, or "
               f"leave it out (§3.15)")


def check_local(r, doc, published, local_root):
    """Rule 57: references to another claimset of the same repository (claimset/<study>/<name>.claimset.json)."""
    for where, target in local_targets(doc):
        m = LOCAL_RE.match(target) if isinstance(target, str) else None
        if not m:
            r.err("57", where, "a local claimset reference is '<study>/<name>.claimset.json' or "
                               "'<study>/<name>.claimset.json#C3', relative to the repository's claimset/ folder")
            continue
        if published:
            r.err("57", where, "published files cite published claimsets by their global claim IDs "
                               "(id_type claimset); local references are replaced at publication")
            continue
        if local_root is None:
            continue
        path = Path(local_root) / m.group(1) / f"{m.group(2)}.claimset.json"
        try:
            other = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            r.err("57", where, f"{m.group(1)}/{m.group(2)}.claimset.json is not a readable claimset in "
                               f"{local_root}")
            continue
        if m.group(3) and m.group(3) not in {_h(as_dict(c).get("id")) for c in as_list(as_dict(other).get("claims"))}:
            r.err("57", where, f"{m.group(1)}/{m.group(2)}.claimset.json has no claim {m.group(3)}")


def source_name(converted_from):
    """The name of a converted claimset's files, made from its source's identifier (§2.4), or None."""
    cf = as_dict(converted_from)
    kind, sid = cf.get("id_type"), cf.get("source_id")
    if not (isinstance(kind, str) and kind and isinstance(sid, str) and sid.strip()):
        return None
    sid = SOURCE_PREFIX_RE.sub("", sid.strip())
    version = cf.get("source_version")
    if kind == "arxiv" and isinstance(version, str) and version and not sid.lower().endswith(version.lower()):
        sid += version
    name = re.sub(r"[^a-z0-9]+", "-", f"{kind}-{sid}".lower()).strip("-")
    return name or None


def claimset_folder(path):
    """The nearest folder named claimset/ above a file (the repository's studies), or None."""
    for d in Path(path).resolve().parents:
        if d.name == "claimset":
            return d
    return None


def check_covers(r, exp):
    """Rule 55: a claimset that reports some of its lab's questions says which, with the lab's totals."""
    cov = exp.get("covers")
    if cov is None:
        return
    cov = as_dict(cov)

    def nonneg(v):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0
    qs = cov.get("questions")
    if not (isinstance(qs, list) and qs and all(isinstance(q, str) and q for q in qs)):
        r.err("55", "study.exploration.stages", "a study that reports some of its lab's questions lists them in "
                                                "stages, by their lab-record IDs (§3.1.1)")
        qs = []
    lab = as_dict(cov.get("lab"))
    if not nonneg(lab.get("questions")):
        r.err("55", "study.exploration.covers.lab.questions", "must be a non-negative integer")
    for part, keys in (("hypotheses", ("total", "supported", "not_supported", "inconclusive", "revised",
                                       "abandoned", "open")),
                       ("tests", ("total", "supported", "not_supported", "inconclusive"))):
        mine, total = as_dict(exp.get(part)), as_dict(lab.get(part))
        for k in keys:
            if not nonneg(total.get(k)):
                r.err("55", f"study.exploration.covers.lab.{part}.{k}", "must be a non-negative integer")
            elif nonneg(mine.get(k)) and mine[k] > total[k]:
                r.err("55", f"study.exploration.{part}.{k}", f"cannot exceed the lab's count ({total[k]})")
    if nonneg(lab.get("questions")) and len(qs) > lab["questions"]:
        r.err("55", "study.exploration.stages", "cannot list more questions than the lab's count of questions")
    seen = set(qs)
    for i, o in enumerate(as_list(cov.get("other_claimsets"))):
        o = as_dict(o)
        if not (isinstance(o.get("name"), str) and NAME_RE.match(o["name"])):
            r.err("55", f"study.exploration.covers.other_claimsets[{i}].name", "must be a claimset name")
        oq = o.get("questions")
        if not (isinstance(oq, list) and oq and all(isinstance(q, str) for q in oq)):
            r.err("55", f"study.exploration.covers.other_claimsets[{i}].questions", "must be a non-empty list")
            continue
        if seen & set(oq):
            r.err("55", f"study.exploration.covers.other_claimsets[{i}].questions",
                  f"{', '.join(sorted(seen & set(oq)))} reported in more than one claimset")
        seen |= set(oq)


GIT_HOSTS = re.compile(r"^https?://(?:www\.)?(?:github\.com|gitlab\.com|bitbucket\.org|codeberg\.org|"
                       r"gitlab\.[\w.-]+|git\.[\w.-]+)/", re.I)
FULL_COMMIT = re.compile(r"(?<![0-9a-f])(?:[0-9a-f]{64}|[0-9a-f]{40})(?![0-9a-f])")   # SHA-256 or SHA-1 (erratum of 2026-12-11)


def process_warnings(r, doc, claims, coll, by_id, converted):
    """Warnings W18, W20 and W21: duplicated evidence, unmitigated reversal risks of contributions, artefact
    links that may not last."""
    # W18: two evidence objects from the same code with the same results
    seen = {}
    for e in coll["evidence"]:
        if not isinstance(e, dict):
            continue
        code = as_dict(e.get("execution")).get("code_version")
        results = sorted(json.dumps([var, value, cond], sort_keys=True, default=str)     # results and table cells
                         for _w, var, cond, value, _u in observations(e))
        if not code or not results:
            continue
        key = (code, tuple(results))
        if key in seen:
            r.warn("W18", f"evidence:{e.get('id')}", f"same code and the same results as {seen[key]}: one evidence "
                                                    f"object, cited by every claim it supports (and one plan for "
                                                    f"several hypotheses)")
        else:
            seen[key] = e.get("id")
    # W20: a contribution that a limitation could reverse, unmitigated, with its strength not calibrated to it
    if not converted:
        for cid, c in claims.items():
            if c.get("role") != "principal":
                continue
            risky = [lid for lid in as_list(c.get("limitations"))
                     if (by_id(lid, "limitations") or {}).get("impact") == "could_reverse"
                     and (by_id(lid, "limitations") or {}).get("mitigation") == "none"]
            strength = as_dict(c.get("strength"))
            if strength.get("level") in ("low", "very_low"):
                continue
            rationale = str(strength.get("rationale") or "")
            missing = [lid for lid in risky if not re.search(rf"\b{re.escape(str(lid))}\b", rationale)]
            if missing:
                r.warn("W20", f"claims:{cid}", f"a contribution that {', '.join(missing)} could reverse, with no "
                                               f"mitigation: say in the strength rationale how that risk was weighed "
                                               f"(naming {', '.join(missing)}), or lower the strength")
    # W21: a public artefact on a git host whose link is not pinned to a commit
    for a in coll["artefacts"]:
        if not isinstance(a, dict):
            continue
        level = as_dict(a.get("availability")).get("level", "public")
        uri = a.get("uri") or as_dict(a.get("availability")).get("uri") or ""
        if level == "public" and isinstance(uri, str) and GIT_HOSTS.match(uri) and not FULL_COMMIT.search(uri):
            r.warn("W21", f"artefacts:{a.get('id')}.uri", "the link names a branch or a moving reference, not a "
                                                           "commit: what it shows will change; pin it to the full "
                                                           "commit hash")


def validate(doc, published=False, local_root=None, revision=False, file_name=None, files_root=None):
    """Check a claimset (see _validate). A value of a type the specification does not allow (a list where one ID
    belongs, an object where text does) is reported, under the rule of its field where a rule checks the type and
    otherwise under rule 86; it never stops the validator."""
    try:
        return _validate(doc, published=published, local_root=local_root, revision=revision, file_name=file_name,
                         files_root=files_root)
    except (TypeError, AttributeError, KeyError, ValueError) as exc:
        import traceback
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        r = Report()
        r.err("86", "$", f"a field has a value of a type the specification does not allow, and the check stopped "
                         f"before it finished ({type(exc).__name__}: {exc}; at {frame.name}, line {frame.lineno} of "
                         f"{frame.filename.rsplit('/', 1)[-1]}). Look for a list, object or number where the "
                         f"specification gives one ID or text, fix it and validate again; please report the file "
                         f"so the validator can name the field")
        return r



BASED_ON_RE = re.compile(r"^(?P<id>.+)@v(?P<n>[1-9]\d*)$")


def field_path(f):
    """Where a field of the study or the entry is reported: study.<f> or entry.<f> (§3.1)."""
    return f"entry.{f}" if f in ENTRY_FIELDS else f"study.{'lab_study' if f == 'study' else f}"


def check_study_and_entry(r, doc):
    """Rule 113 (from v0.47, §3.1): the file has a top-level `study`, an object, and no `paper`; `entry`, when
    present, is an object of the entry's fields only, and `study` holds none of them."""
    if "paper" in doc:
        r.err("113", "paper", "from v0.47 the object paper is split in two: what the claimset says of the study in "
                              "study, and the entry's identifier, version, status, date and history in entry (§3.1). "
                              "`claimset migrate` moves a file to the current version")
    study, entry = doc.get("study"), doc.get("entry")
    if "study" in doc and not isinstance(study, dict):
        r.err("113", "study", "must be an object: what the claimset says of its study (§3.1)")
    if "entry" in doc and not isinstance(entry, dict):
        r.err("113", "entry", "must be an object: the entry's identifier, version, status, date and history (§3.1)")
    for f in as_dict(study):
        if f in ENTRY_FIELDS:
            r.err("113", f"study.{f}", f"a field of the entry: put it in entry (entry.{f}, §3.1)")
    for f in as_dict(entry):
        if f not in ENTRY_FIELDS:
            where = "entry.study" if f == "study" else f"entry.{f}"
            r.err("113", where, f"not a field of the entry, which holds only {', '.join(ENTRY_FIELDS)}; "
                                f"{f} belongs in study (§3.1)")


def check_based_on(r, head, published, revision=False):
    """Rule 107: `entry.based_on`, the version a correction was made from (§9). From v0.48 only in a correction
    submission: a revision's response names the version in `revises.version`, a published file in
    `previous_version`."""
    if "based_on" not in head:
        return
    if published:
        r.err("107", "entry.based_on", "a published file names the version before it in previous_version: remove "
                                       "based_on, which only a correction submission gives (from v0.48, §9)")
        return
    if revision:
        r.err("107", "entry.based_on", "a revision names the version it is built from in its response's "
                                       "revises.version (revision §4.1): remove based_on, which only a correction "
                                       "submission gives (from v0.48, §9)")
        return
    value = head.get("based_on")
    m = BASED_ON_RE.match(value) if isinstance(value, str) else None
    if not m or m["id"] != head.get("id"):
        r.err("107", "entry.based_on", f"must be the file's own entry.id followed by @v and a version number "
                                       f"({head.get('id')!s}@v<n>), the version this correction was made from")


def _validate(doc, published=False, local_root=None, revision=False, file_name=None, files_root=None):
    """Check a claimset. `local_root`: the repository's claimset/ folder, when the file lies in one, so that
    local references to other claimsets can be resolved (rule 57); `file_name`: the file's name there (warning 31). `revision`: the file is a revision submission,
    which names the claimset it revises in entry.id (rule 25; revision spec §5.1). `files_root`: the folder against
    which the artefacts' relative URIs resolve (a package's data/, or the claimset file's folder), so that tables
    held in a file are read (§3.4, rule 106)."""
    r = Report()
    if not isinstance(doc, dict):
        r.err("2", "$", "top level must be a JSON object")
        return r

    got = doc.get("schema_version")
    gv = schema_version_tuple(got)
    if gv is None or not schema_version_tuple(baseline_version()) <= gv <= schema_version_tuple(SCHEMA_VERSION):
        # Rule 79 (spec §2.6): a file of any version from the baseline to the validator's own is checked, a rule
        # added by a later version applying only to files of that version or later; a later version is unknown here.
        if gv is not None and gv > schema_version_tuple(SCHEMA_VERSION):
            r.err("79", "schema_version", f"the file follows specification {got}, newer than this validator "
                  f"({SCHEMA_VERSION}), which does not know its rules. The file may be valid: check it with a "
                  f"current validator (update the claimset package)")
            return r
        accepted = (f"{SCHEMA_VERSION}, the current specification version" if baseline_version() == SCHEMA_VERSION
                    else f"a specification version from {baseline_version()} (the baseline) to {SCHEMA_VERSION} "
                         f"(the current one)")
        r.err("79", "schema_version", f"must be {accepted}" + (
            f"; the file follows specification {got}, an earlier version with different rules. Bring it to the "
            f"current one (`claimset migrate`), read the current specification (`claimset spec`) and update the "
            f"skills (`claimset skill install`). An entry published under an earlier version stays readable as it "
            f"is (§2.6)" if isinstance(got, str) and got else ""))
        return r

    check_file_size(r, doc)
    doc, problems = load_table_files(doc, files_root)
    for where, msg in problems:
        r.err("106", where, msg)
    check_table_files(r, doc, published)
    # Each fact is written once (from v0.48): what the platform assigns, removed fields, corrections, units. The
    # other rules read a view of the file with each such value where earlier versions wrote it.
    written = {_h(as_dict(o).get("id")) for k in PREFIX for o in as_list(as_dict(doc).get(k))} - {None}
    # a file of an earlier version that no frozen validator checks (rule 79) is checked by the current rules, so read
    # as the current version
    given = as_dict(doc).get("schema_version")
    current = doc if derives(doc) else dict(as_dict(doc), schema_version=SCHEMA_VERSION)
    check_written_once(r, current, published, written)
    doc = with_derived_values(current, validating=True)
    if "schema_version" in as_dict(current) and current is not doc:
        doc["schema_version"] = given
    for key in ("study", "contributors", "models", "claims"):
        if key not in doc:
            r.err("19", key, "missing required top-level section")
    check_study_and_entry(r, doc)
    # The study's and the entry's fields are checked together, each reported under its own object (§3.1).
    head = {**as_dict(doc.get("study")), **as_dict(doc.get("entry"))}
    coll = {k: as_list(doc.get(k)) for k in PREFIX}

    # ---------- IDs ----------
    ids = {}
    for k, items in coll.items():
        for i, obj in enumerate(items):
            where = f"{k}[{i}]"
            if not isinstance(obj, dict):
                r.err("1", where, "must be an object")
                continue
            oid = obj.get("id")
            if not isinstance(oid, str) or not re.match(rf"^{PREFIX[k]}\d+$", oid):
                r.err("1", where, f"id must look like {PREFIX[k]}1, {PREFIX[k]}2, …")
                continue
            if oid in ids:
                r.err("1", where, f"duplicate id {oid}")
            ids[oid] = (k, obj)

    def by_id(oid, kind):
        hit = ids.get(oid) if isinstance(oid, str) else None   # a list or object where an ID belongs is no ID
        return hit[1] if hit and hit[0] == kind else None

    by_id.ids_memo = {}                                   # _ids_in, for this validation

    def ref(rule, where, oid, kind):
        if not isinstance(oid, str):
            r.err(rule, where, f"one ID of an object in {kind}, as a string; not {json.dumps(oid)}")
            return None
        if by_id(oid, kind) is None:
            r.err(rule, where, f"reference '{oid}' does not resolve to an object in {kind}")
            return None
        return by_id(oid, kind)

    claims = {_h(c["id"]): c for c in coll["claims"] if isinstance(c, dict) and "id" in c}
    origin = head.get("origin")
    converted = origin == "converted"

    # ---------- Study and entry ----------
    for f in ("title", "licence", "contributions", "contribution_record", "origin"):
        if f not in head:
            r.err("19", field_path(f), "missing required field")
    if published:
        for f in ("id", "version", "status", "date", "classification"):
            if f not in head:
                r.err("27", field_path(f), "platform-assigned field missing from published file")
    else:
        for f in PLATFORM_ENTRY_FIELDS:
            if f in head:
                r.err("24", field_path(f), "assigned by the platform at publication; remove it from the submission")
        if "id" in head and "correction_reason" not in head and not revision:
            r.err("25", "entry.id", "remove entry.id; or, for a new version of a published entry, keep it and add "
                                    "entry.correction_reason (a correction). A revision, which answers review "
                                    "comments, is checked with `claimset revision check`.")
        if revision and "correction_reason" in head:
            r.err("25", "entry.correction_reason", "a revision answers reviews with a response; a correction "
                                                   "is submitted on its own (revision spec §5.1)")
        if revision and not head.get("id"):
            r.err("25", "entry.id", "a revision names the claimset it revises")
        if "correction_reason" in head and "id" not in head:
            r.err("26", "entry.correction_reason", "a correction must name the existing claimset in entry.id")
        if head.get("id") and "correction_reason" in head and "based_on" not in head:
            r.warn("W62", "entry.based_on", "a correction without based_on: give the global ID of the version it was "
                                            "made from, the current one (`claimset correct` writes it), so that it "
                                            "does not undo the versions published after it (§9)")
    check_based_on(r, head, published, revision)
    check_enum(r, "1", "entry.status", head.get("status"), "status")
    check_enum(r, "1", "study.origin", origin, "origin")
    check_enum(r, "1", "study.contribution_record", head.get("contribution_record"), "contribution_record")
    if "autonomy" in head:
        check_enum(r, "1", "study.autonomy", head.get("autonomy"), "autonomy")
    if "date" in head and not DATE_RE.match(str(head.get("date"))):
        r.err("1", "entry.date", "must be an ISO date YYYY-MM-DD")
    version = head.get("version")
    if "version" in head and (not isinstance(version, int) or version < 1):
        r.err("28", "entry.version", "must be an integer >= 1")
    if isinstance(version, int) and version > 1:
        if not head.get("previous_version") or not head.get("changes"):
            r.err("28", "entry", "version > 1 requires previous_version and changes")
        for i, ch in enumerate(as_list(head.get("changes"))):
            if not isinstance(ch, dict) or "op" not in ch or "path" not in ch or "reason" not in ch:
                r.err("28", f"entry.changes[{i}]", "each change needs op, path and reason")
            for a in as_list(as_dict(ch).get("addresses")):
                if not (isinstance(a, str) and COMMENT_ID_RE.match(a)):
                    r.err("59", f"entry.changes[{i}].addresses", f"'{a}' is not a review comment's global ID "
                                                                 f"(<claimset>@v<n>/RV<k>.c<m>)")
    if "answers" in head:
        m = RESPONSE_ID_RE.match(str(head.get("answers")))
        if not m or m.group(1) != head.get("id") or str(head.get("version")) != m.group(2):
            r.err("59", "entry.answers", "must be the global ID of this version's response, "
                                         "<entry.id>@v<version>/RP<k>")
    if head.get("status") not in (None, "active"):
        notice = as_dict(head.get("status_notice"))
        missing = [f for f in ("date", "reason_code", "statement", "issued_by") if f not in notice]
        if missing:
            r.err("29", "entry.status_notice", f"required when status is not active; missing {missing}")
    cls = as_dict(head.get("classification"))
    if published and not cls.get("subfield"):
        r.err("27", "study.classification.subfield", "platform-assigned OpenAlex subfield missing")
    if not published and not cls.get("keywords"):
        r.warn("W5", "study.classification.keywords", "recommended: keywords help the platform classify the claimset")
    if not published:
        # The subfield is proposed with the submission and confirmed by the guarantor (§3.1): a classifier's choice,
        # which nobody sees before publication, has put claimsets in fields far from their own.
        sub = cls.get("subfield")
        if sub is None or sub == "":
            r.warn("W55", "study.classification.subfield",
                   "no subfield proposed: a platform's classifier then chooses it, unseen, and may choose a field far "
                   "from the study's. Choose the study's OpenAlex subfield (`claimset subfields <words>` lists them), "
                   "show its name to the guarantor, and give its ID once they agree, such as "
                   "\"openalex:subfields/2613\" (Statistics and Probability; §3.1)")
        elif _subfields().norm(sub) is None:
            r.warn("W56", "study.classification.subfield",
                   f"{sub!r} is not the ID of an OpenAlex subfield (openalex:subfields/<four digits>, one that "
                   f"`claimset subfields` lists): a platform cannot use it, and its classifier chooses instead (§3.1)")
        else:
            r.subfield = (_subfields().norm(sub), _subfields().name(sub))
    topics = as_list(cls.get("topics"))
    if len(topics) > 3:
        r.err("1", "study.classification.topics", "at most 3 topics")

    contributions = as_list(head.get("contributions"))
    for cid in contributions:
        c = ref("5", f"study.contributions:{cid}", cid, "claims")
        if c is not None and c.get("role") != "principal":
            r.err("5", f"study.contributions:{cid}", "contributions may list only principal claims")
    for cid, c in claims.items():
        if c.get("role") == "principal" and cid not in contributions:
            r.err("5", f"claims:{cid}", "principal claim missing from study.contributions")

    # ---------- References (rule 51) ----------
    captured = {_h(a.get("reference")) for a in coll["artefacts"] if isinstance(a, dict)
                and isinstance(a.get("version"), str) and a["version"].startswith("sha256:")}
    for b in coll["references"]:
        if not isinstance(b, dict):
            continue
        bw = f"references:{b.get('id')}"
        if not isinstance(b.get("target"), str) or not b["target"].strip():
            r.err("51", bw, "missing target")
        if _h(b.get("id_type")) not in ENUM["id_type"] | ENUM["rel_id_type"]:
            r.err("51", f"{bw}.id_type", f"'{b.get('id_type')}' is not an identifier type for cited works")
        if b.get("id_type") == "url" and not b.get("archive_uri"):
            if b.get("id") in captured:     # a captured copy, held with its hash (v0.37, amended)
                r.warn("W32", bw, "no archived copy of the page: the claimset holds a captured copy (the artefact "
                                  "naming this reference, by its hash); give archive_uri if the page can be archived")
            else:
                r.err("51", bw, "url targets require archive_uri")
        if b.get("id_type") == "reference" and not converted and not unpublished(b.get("target")):
            r.warn("W14", f"{bw}.id_type", "a printed reference without identifier: give the cited work's identifier (doi, arxiv, …)")
    if coll["references"]:
        pointed = set()
        for c in coll["claims"]:
            c = as_dict(c)
            pointed |= {_h(as_dict(s).get("reference")) for s in as_list(c.get("support"))}
            pointed |= {_h(as_dict(x).get("reference")) for x in as_list(c.get("relations"))}
            # a work an extension names in a claim's block (review: contested_by, review.4) is cited (erratum of
            # 2026-12-19)
            pointed |= {_h(as_dict(x).get("reference")) for blk in as_dict(c.get("ext")).values()
                        for v in as_dict(blk).values() for x in as_list(v)}
            if isinstance(as_dict(c.get("test")).get("registration"), str):
                pointed.add(c["test"]["registration"])
        for p in plans_of(doc).values():             # a plan's registration (§3.3.3, from v0.48)
            pointed |= {_h(as_dict(p.get(k)).get("registration")) for k in PLAN_BODIES} - {None}
        pointed |= {_h(as_dict(d).get("source")) for d in coll["definitions"] if isinstance(as_dict(d).get("source"), str)}
        pointed |= {_h(as_dict(a).get("reference")) for a in coll["artefacts"]}
        for b in coll["references"]:
            if isinstance(b, dict) and b.get("id") and _h(b["id"]) not in pointed:
                r.err("51", f"references:{b['id']}", "listed but never cited: list only works that are cited")

    # ---------- Roles and what the contributions rest on (warnings 15 and 16) ----------
    defs_by_id = {_h(d.get("id")): d for d in coll["definitions"] if isinstance(d, dict)}
    evidence_by_id = {_h(e.get("id")): e for e in coll["evidence"] if isinstance(e, dict)}

    def rests_on(c):
        """Claims this claim rests on: depends_on, assumptions, and the assumptions of the evidence it cites."""
        out = list(as_list(c.get("depends_on"))) + list(as_list(c.get("assumptions")))
        for s in as_list(c.get("support")):
            e = by_id(as_dict(s).get("evidence"), "evidence")
            if e is not None:
                out += list(as_list(e.get("assumptions")))
        out += inherited_assumptions(c, defs_by_id, evidence_by_id)
        return [x for x in out if isinstance(x, str)]

    reached, stack = set(), [cid for cid, c in claims.items() if c.get("role") == "principal"]
    while stack:
        cur = stack.pop()
        for nxt in rests_on(claims.get(cur) or {}):
            if nxt in claims and nxt not in reached:
                reached.add(nxt)
                stack.append(nxt)
    # W23: a claim the claimset neither shows nor uses
    used = {x for c in claims.values() for x in rests_on(c)}
    for cid, c in claims.items():
        if c.get("role") == "principal" or cid in used or c.get("type") == "formal" or is_assumption(c):
            continue
        support = [as_dict(s) for s in as_list(c.get("support"))]
        if not support or any(s.get("warrant") for s in support) or \
                not {_h(s.get("kind")) for s in support} <= {"argument", "consensus", "expert_judgement", "unstated"}:
            continue
        words = rhetoric_cues(_text(c.get("statement")))
        why = f"; it also uses {', '.join(words)}" if words else ""
        if converted:
            r.warn("W23", f"claims:{cid}", f"no evidence or citation supports it and no claim rests on it{why}: "
                                           f"check that the source's argument uses it; leave it out if not")
        else:
            r.warn("W23", f"claims:{cid}", f"no evidence or citation supports it and no claim rests on it{why}: "
                                           f"support it and link it, record it as an open question if it is one, "
                                           f"or leave it out")
    # W26: an own definition that a formal claim names but that has no mathematics (§3.2)
    marked_formal = set()
    for c in claims.values():
        if c.get("type") == "formal" and isinstance(c.get("statement"), str):
            marked_formal |= set(re.findall(r"\[\[(D\d+):", c["statement"]))
    for dfn in coll["definitions"]:
        dfn = as_dict(dfn)
        did, text = dfn.get("id"), dfn.get("definition")
        if _h(did) in marked_formal and not dfn.get("source") and isinstance(text, str) and "$" not in text \
                and "```" not in text:
            r.warn("W26", f"definitions:{did}", "a term of the study's own that a formal claim names, with no "
                                              "mathematics: if it is the study's method or model, give its "
                                              "defining equations as the claimset writes them")
    # W25: a secondary result on which nothing rests (§3.3, Secondary claims in converted claimsets)
    named = set(used)
    for w in coll["warrants"]:
        named |= {x for x in as_list(as_dict(w).get("premises")) if isinstance(x, str)}
    for q in coll["open_questions"]:
        named |= {x for x in as_list(as_dict(q).get("claims")) if isinstance(x, str)}
    for cid, c in claims.items():                   # relations within the claimset, either end (§3.7)
        for rel in as_list(c.get("relations")):
            rel = as_dict(rel)
            if rel.get("id_type") == "local" and isinstance(rel.get("target"), str):
                named |= {cid, rel["target"]}
    for cid, c in claims.items():
        if c.get("role") != "secondary" or c.get("type") != "descriptive" or cid in named:
            continue
        if any(_h(as_dict(s).get("kind")) in RESULT_SUPPORT for s in as_list(c.get("support"))):
            r.warn("W25", f"claims:{cid}", "a secondary result on which no claim, warrant or open question rests, and that "
                                           "stands in no relation to another claim: keep it "
                                           "only if it states a loss, limit or null result of the study's own method; "
                                           "otherwise the result table of its evidence holds it")
    for cid, c in claims.items():
        if c.get("role") == "supporting" and cid not in reached:
            r.warn("W15", f"claims:{cid}", "no principal claim rests on this supporting claim: link it "
                                           "(depends_on, assumptions) or make it secondary")
        if c.get("role") in ("principal", "supporting"):
            for nxt in rests_on(c):
                if (claims.get(nxt) or {}).get("role") == "secondary":
                    r.warn("W16", f"claims:{cid}", f"rests on {nxt}, which is secondary: a claim that a "
                                                   "contribution rests on is supporting")

    # ---------- Definitions ----------
    for d in coll["definitions"]:
        if isinstance(d, dict):
            for f in ("term", "definition"):
                if not d.get(f):
                    r.err("1", f"definitions:{d.get('id')}", f"missing {f}")
            if isinstance(d.get("source"), str) and re.match(r"^B\d+$", d["source"]):
                ref("51", f"definitions:{d.get('id')}.source", d["source"], "references")
            if "source" in d:
                src = d["source"]
                ok = (isinstance(src, str) and src.strip()) or (
                    isinstance(src, dict) and isinstance(src.get("target"), str) and src["target"].strip()
                    and src.get("id_type") in ENUM["id_type"])
                if not ok:
                    r.err("50", f"definitions:{d.get('id')}.source",
                          "must be a non-empty string or {target, id_type} with id_type from the list for cited support")

    check_frame(r, coll, claims, by_id)
    check_v032(r, head, coll, claims, by_id, ids, converted, published)

    # ---------- Artefacts ----------
    for a in coll["artefacts"]:
        if not isinstance(a, dict):
            continue
        w = f"artefacts:{a.get('id')}"
        check_enum(r, "1", f"{w}.kind", a.get("kind"), "artefact_kind", required=True)
        if a.get("kind") in ("figure", "table") and not a.get("description"):
            r.err("1", w, "figures and tables require a description")
        if a.get("underlying_data"):
            ref("1", f"{w}.underlying_data", a["underlying_data"], "artefacts")
        check_artefact_v032(r, w, a, ref, by_id, coll)
        if a.get("reference") is not None:
            ref("54", f"{w}.reference", a["reference"], "references")
        if "archive_uri" in a and not (isinstance(a["archive_uri"], str) and a["archive_uri"].strip()):
            r.err("1", f"{w}.archive_uri", "must be a persistent identifier or archive URI (a SWHID, DOI or archived URL)")
        if "availability" not in a:
            r.err("75", w, "every artefact has an availability; not_stated when the claimset does not say")
        check_availability(r, w, a.get("availability"))
        cited = a.get("reference") and not is_relative_uri(a.get("uri"))     # another work's, described there
        if not a.get("licence") and not cited:
            r.warn("W9", f"{w}.licence", "recommended: state the artefact's licence (SPDX identifier)")

    # ---------- Models ----------
    for m in coll["models"]:
        if not isinstance(m, dict):
            continue
        w = f"models:{m.get('id')}"
        for f in ("provider", "name", "version"):
            if not m.get(f):
                r.err("19", f"{w}.{f}", "missing required field")
        for f in ("identifier", "accessed"):          # weights: assigned by the platform (from v0.48)
            if not m.get(f):
                r.warn("W1", f"{w}.{f}", "recommended field missing")

    # ---------- Open questions (rule 62) ----------
    for q in coll["open_questions"]:
        if not isinstance(q, dict):
            continue
        w = f"open_questions:{q.get('id')}"
        if not isinstance(q.get("question"), str) or not q["question"].strip():
            r.err("62", f"{w}.question", "the question, as a self-contained sentence")
        else:
            text_checks(r, f"{w}.question", q["question"], ids)
        for cid in as_list(q.get("claims")):
            ref("62", f"{w}.claims", cid, "claims")
        extra = set(q) - {"id", "question", "claims", "source_spans"}
        if extra:
            r.err("62", w, f"an open question has only id, question, claims and source_spans, not {sorted(extra)}")

    # ---------- Evidence ----------
    for e in coll["evidence"]:
        if not isinstance(e, dict):
            continue
        w = f"evidence:{e.get('id')}"
        check_enum(r, "1", f"{w}.profile", e.get("profile"), "profile", required=True)
        if e.get("data_origin") is not None:
            check_enum(r, "1", f"{w}.data_origin", e.get("data_origin"), "data_origin")
        if e.get("design") is not None:
            check_enum(r, "1", f"{w}.design", e.get("design"), "design")
        for ds in as_list(e.get("data_sources")):
            check_enum(r, "1", f"{w}.data_sources", ds, "data_sources")
        if e.get("analytic_approach") is not None:
            check_enum(r, "1", f"{w}.analytic_approach", e.get("analytic_approach"), "analytic_approach")
        for aid in as_list(e.get("artefacts")):
            ref("1", f"{w}.artefacts", aid, "artefacts")
        if "setup" in e:
            setup = e["setup"]
            if not isinstance(setup, dict) or not setup:
                r.err("61", f"{w}.setup", "an object {studied, cases, procedure, lens, context} of lists of "
                                          "definition IDs")
            elif e.get("profile") == "formal":
                r.err("61", f"{w}.setup", "formal evidence has no setup: its foundation and assumptions say what "
                                          "the derivation rests on")
            else:
                for role, ids_ in setup.items():
                    if role in OLD_SETUP_ROLES:
                        r.err("61", f"{w}.setup.{role}", f"renamed in v0.30: {role} is now "
                                                         f"{OLD_SETUP_ROLES[role]} (`claimset migrate` renames it)")
                    elif role not in SETUP_ROLES:
                        r.err("61", f"{w}.setup.{role}", f"the roles are {', '.join(SETUP_ROLES)}")
                    elif not isinstance(ids_, list) or not ids_:
                        r.err("61", f"{w}.setup.{role}", "a non-empty list of definition IDs")
                    else:
                        for d in ids_:
                            ref("61", f"{w}.setup.{role}", d, "definitions")
        elif e.get("profile") in ENUM["profile"] - {"formal"}:
            r.err("61", w, "evidence other than formal has a setup: the parts of the study (what is studied, on what "
                           "cases, by what procedure, through what lens) as definitions (§3.4)")
        if "availability" not in e:
            r.err("75", w, "every evidence object has an availability; not_stated when the claimset does not say")
        check_availability(r, w, e.get("availability"))
        for i, dm in enumerate(as_list(e.get("models"))):
            dw = f"{w}.models[{i}]"
            dm = as_dict(dm)
            ref("18", f"{dw}.model", dm.get("model"), "models")
            check_enum(r, "1", f"{dw}.role", dm.get("role"), "design_model_role", required=True)
            if dm.get("record_source") is not None:
                check_enum(r, "1", f"{dw}.record_source", dm.get("record_source"), "record_source")
            if dm.get("prompts"):
                p = ref("1", f"{dw}.prompts", dm["prompts"], "artefacts")
                if p is not None and p.get("kind") != "prompt":
                    r.err("1", f"{dw}.prompts", "must point to an artefact of kind prompt")
        for lr in as_list(e.get("lab_runs")):
            if not LAB_RUN_RE.match(str(lr)):
                r.err("1", f"{w}.lab_runs", f"'{lr}' is not a lab-record run ID (RN1, RN2, …)")
        if e.get("profile") in ("quant", "simulation"):
            if e.get("estimate") is None and not as_list(e.get("results")) and not as_list(e.get("tables")):
                r.warn("W8", w, "no estimate and no results: add a structured results list for the numbers this evidence produced")
        if e.get("profile") == "observation":
            check_records(r, e, w, by_id)
        elif "records" in e:
            r.err("89", f"{w}.records", "only evidence of profile observation has records")
        if "estimate" in e or "uncertainty" in e or isinstance(e.get("interval"), dict):
            for fld, msg in measure_problems(e, e.get("estimate")):
                r.err("82", f"{w}.{fld}", msg)
        if e.get("profile") != "formal":
            seen_r = set()
            for i, rs in enumerate(as_list(e.get("results"))):
                rs = as_dict(rs)
                rw = f"{w}.results[{i}]"
                rid = rs.get("id")
                if not isinstance(rid, str) or not re.match(r"^R\d+$", rid):
                    r.err("38", rw, "result id must look like R1, R2, …")
                elif rid in seen_r:
                    r.err("38", rw, f"duplicate result id {rid}")
                else:
                    seen_r.add(rid)
                check_result(r, rw, rs, ref)
                if rs.get("artefact"):
                    ref("38", f"{rw}.artefact", rs["artefact"], "artefacts")
            check_tables(r, w, e, ref)
            check_v051_tables(r, w, e)
        else:
            if e.get("results"):
                r.err("66", w, "formal evidence has no results: its claims are proved, not observed")
            if e.get("tables"):
                r.err("48", w, "formal evidence has no tables")
        if "exemplars" in e:
            r.err("66", f"{w}.exemplars", "removed in v0.32: each excerpt is a result whose value is the excerpt, "
                                          "{text, locator} (§3.4, Excerpts and qualitative evidence)")
        for j, dv in enumerate(as_list(e.get("derived_from"))):
            dv = as_dict(dv)
            dw = f"{w}.derived_from[{j}]"
            if dv.get("evidence") == e.get("id"):
                r.err("72", dw, "evidence is not derived from itself")
            else:
                ref("72", f"{dw}.evidence", dv.get("evidence"), "evidence")
            check_enum(r, "72", f"{dw}.how", dv.get("how"), "derived_how", required=True)
        if "derived_from" in e and (not isinstance(e["derived_from"], list) or not e["derived_from"]):
            r.err("72", f"{w}.derived_from", "a non-empty list of {evidence, how}")
        if "source_spans" in e and not (isinstance(e["source_spans"], list)
                                        and all(isinstance(x, str) and x for x in e["source_spans"])):
            r.err("1", f"{w}.source_spans", "must be a list of non-empty strings")
        if e.get("profile") == "formal":
            if "theorem" in e:
                r.err("37", f"{w}.theorem", "removed in v0.9: the formal claim's statement is the theorem")
            steps = as_list(e.get("steps"))
            seen = set()
            for i, s in enumerate(steps):
                s = as_dict(s)
                sw = f"{w}.steps[{i}]"
                for f in ("id", "statement", "by", "rule"):
                    if f not in s:
                        r.err("7", sw, f"proof step missing {f}")
                for b in as_list(s.get("by")):
                    if b not in seen and b not in ids:
                        r.err("1", sw, f"step rests on '{b}', which is neither an earlier step nor an object id")
                if s.get("id"):
                    seen.add(s["id"])
            if e.get("proof_artefact"):
                ref("1", f"{w}.proof_artefact", e["proof_artefact"], "artefacts")
            for aid in as_list(e.get("assumptions")):
                c = ref("1", f"{w}.assumptions", aid, "claims")
                if c is not None and not is_assumption(c):
                    r.err("3", f"{w}.assumptions", f"{aid} is not an assumption claim")

    # ---------- Kinds of interval and uncertainty in native claimsets (warning 35) ----------
    if origin == "native":
        for e in coll["evidence"]:
            e = as_dict(e)
            for x, where in [(e, f"evidence:{e.get('id')}")] + [
                    (as_dict(rs), f"evidence:{e.get('id')}.{as_dict(rs).get('id')}") for rs in as_list(e.get("results"))]:
                iv = x.get("interval")
                if isinstance(iv, dict) and "kind" not in iv:
                    r.warn("W35", f"{where}.interval", "say what kind of interval it is: confidence, credible or "
                                                       "prediction")
                if any(as_dict(u).get("kind") == "unspecified" for u in as_list(x.get("uncertainty"))):
                    r.warn("W35", f"{where}.uncertainty", "say what the ± is: sd, se, stat, sys or total")

    # ---------- Warrants ----------
    for wa in coll["warrants"]:
        if not isinstance(wa, dict):
            continue
        w = f"warrants:{wa.get('id')}"
        check_enum(r, "1", f"{w}.reasoning", wa.get("reasoning"), "reasoning", required=True)
        if not wa.get("text"):
            r.err("1", w, "missing text")
        for p in as_list(wa.get("premises")):
            ref("1", f"{w}.premises", p, "claims")
        text_checks(r, f"{w}.text", wa.get("text"), ids)

    # ---------- Limitations ----------
    for li in coll["limitations"]:
        if not isinstance(li, dict):
            continue
        w = f"limitations:{li.get('id')}"
        check_enum(r, "1", f"{w}.category", li.get("category"), "limitation_category", required=True)
        check_enum(r, "1", f"{w}.impact", li.get("impact"), "impact", required=True)
        check_enum(r, "1", f"{w}.mitigation", li.get("mitigation"), "mitigation", required=True)
        affects = as_list(li.get("affects"))
        if not affects:
            r.err("11", w, "must affect at least one claim")
        for cid in affects:
            ref("11", f"{w}.affects", cid, "claims")
        if li.get("mitigation") in ("partial", "addressed"):
            if not li.get("mitigation_evidence"):
                r.err("11", w, "mitigation partial/addressed requires mitigation_evidence")
            else:
                ref("11", f"{w}.mitigation_evidence", li["mitigation_evidence"], "evidence")
        text_checks(r, f"{w}.statement", li.get("statement"), ids)
        if restates_interest(li.get("statement"), as_dict(as_dict(doc.get("study")).get("declarations"))
                             .get("competing_interests")):
            r.warn("W46", f"{w}.statement", "this limitation restates the competing interest the claimset declares: "
                                            "the declaration is shown with the claimset and costs no claim. Record a "
                                            "limitation only for how the interest bears on the claims it names, and "
                                            "what guarded against it (§3.9)")

    # ---------- Claims ----------
    author_models = set()
    for p in coll["contributors"]:
        if isinstance(p, dict) and p.get("type") == "agent" and "author" in as_list(p.get("positions")):
            for m in as_list(p.get("models")):
                author_models.add(model_key(by_id(as_dict(m).get("model"), "models"), _h(as_dict(m).get("model"))))
    for cid, c in claims.items():
        validate_claim(r, c, cid, ids, by_id, ref, converted, author_models)

    process_warnings(r, doc, claims, coll, by_id, converted)

    # identical scopes (warning W6)
    groups = {}
    for cid, c in claims.items():
        if c.get("scope"):
            groups.setdefault(json.dumps(c["scope"], sort_keys=True), []).append(cid)
    for g in groups.values():
        if len(g) >= 3:
            r.warn("W6", "claims:" + ",".join(g), "these claims share an identical scope; check that each scope fits its own claim")

    check_scope(r, doc, claims, coll)

    principal_gaps(r, claims, coll)

    # depends_on cycles (rule 8)
    graph = {cid: [d for d in as_list(c.get("depends_on")) if d in claims] for cid, c in claims.items()}
    state = {}

    def visit(n, stack):
        state[n] = 1
        for m in graph.get(n, []):
            if state.get(m) == 1:
                r.err("8", f"claims:{n}", f"depends_on cycle: {' -> '.join(stack + [n, m])}")
            elif state.get(m) is None:
                visit(m, stack + [n])
        state[n] = 2

    for n in graph:
        if state.get(n) is None:
            visit(n, [])

    # ---------- Lab record and exploration (rules 42-46) ----------
    lab = {"level": None, "withheld": set()}
    # only claims exported from a lab record (a hypothesis with lab_event) need the exploration summary (v0.39)
    hyp_claims = [c for c in claims.values() if as_dict(c.get("hypothesis")).get("lab_event")]
    exp = head.get("exploration")
    if hyp_claims and not exp:
        r.err("44", "study.exploration", "required when claims carry a hypothesis from a lab record")
    if exp is not None:
        exp = as_dict(exp)
        la = ref("44", "study.exploration.lab_record", exp.get("lab_record"), "artefacts")
        if la is not None:
            if la.get("kind") != "lab_record":
                r.err("44", "study.exploration.lab_record", "must point to an artefact of kind lab_record")
            lab["level"] = as_dict(la.get("availability")).get("level")
            lab["withheld"] = {_h(as_dict(x).get("event")) for x in as_list(la.get("withheld_events"))}
            for i, x in enumerate(as_list(la.get("withheld_events"))):
                x = as_dict(x)
                if not x.get("event"):
                    r.err("1", f"artefacts:{la.get('id')}.withheld_events[{i}]", "missing event")
                check_enum(r, "1", f"artefacts:{la.get('id')}.withheld_events[{i}].reason", x.get("reason"), "reason", required=True)
        def nonneg(v):
            return isinstance(v, int) and not isinstance(v, bool) and v >= 0
        hy, rn = as_dict(exp.get("hypotheses")), as_dict(exp.get("runs"))
        hy = dict(hy, open=hy.get("open", 0))
        hkeys = ("supported", "not_supported", "inconclusive", "revised", "abandoned", "open")
        for k in ("total",) + hkeys:
            if not nonneg(hy.get(k)):
                r.err("45", f"study.exploration.hypotheses.{k}", "must be a non-negative integer")
        ts = exp.get("tests")
        tkeys = ("supported", "not_supported", "inconclusive")
        if ts is not None:
            ts = as_dict(ts)
            for k in ("total",) + tkeys:
                if not nonneg(ts.get(k)):
                    r.err("45", f"study.exploration.tests.{k}", "must be a non-negative integer")
            if all(nonneg(ts.get(k)) for k in ("total",) + tkeys) and ts["total"] != sum(ts[k] for k in tkeys):
                r.err("45", "study.exploration.tests.total", "must equal the sum of the verdict counts")
        for k in ("total", "confirmatory", "exploratory", "failed"):
            if not nonneg(rn.get(k)):
                r.err("45", f"study.exploration.runs.{k}", "must be a non-negative integer")
        if all(nonneg(hy.get(k)) for k in ("total",) + hkeys) and hy["total"] != sum(hy[k] for k in hkeys):
            r.err("45", "study.exploration.hypotheses.total", "must equal the sum of the other hypothesis counts")
        for where, counts in (("study.exploration.hypotheses", hy),
                              ("study.exploration.covers.lab.hypotheses",
                               as_dict(as_dict(as_dict(exp.get("covers")).get("lab")).get("hypotheses")))):
            if "from_exploration" in counts:
                fe, tot = counts["from_exploration"], counts.get("total")
                if not nonneg(fe) or (nonneg(tot) and fe > tot):
                    r.err("58", f"{where}.from_exploration", "must be an integer from 0 to the total of hypotheses")
        if all(nonneg(rn.get(k)) for k in ("total", "confirmatory", "exploratory", "failed")):
            if rn["total"] != rn["confirmatory"] + rn["exploratory"]:
                r.err("45", "study.exploration.runs.total", "must equal confirmatory + exploratory")
            if rn["failed"] > rn["total"]:
                r.err("45", "study.exploration.runs.failed", "cannot exceed total")
        # rule 99 (amended on 2026-11-17): the formal verdicts that give no claim (§3.1.1)
        nc = exp.get("not_claimed")
        if nc is not None:
            if not isinstance(nc, list):
                r.err("99", "study.exploration.not_claimed", "must be a list of objects")
                nc = []
            for i, x in enumerate(nc):
                w = f"study.exploration.not_claimed[{i}]"
                if not isinstance(x, dict):
                    r.err("99", w, "must be an object {lab_event, lab_plan, outcome, because, into, runs, why, "
                                   "statement}")
                    continue
                for k in ("lab_event", "lab_plan", "why"):
                    if not (isinstance(x.get(k), str) and x[k].strip()):
                        r.err("99", f"{w}.{k}", "must be a non-empty string")
                because = x.get("because")
                if x.get("outcome") not in tkeys and not (because == "defective" and "outcome" not in x):
                    r.err("99", f"{w}.outcome", "must be supported, not_supported or inconclusive (absent only for "
                                                "a void plan, because: defective)")
                if because not in NOT_CLAIMED_BECAUSE:
                    r.err("99", f"{w}.because", "must be reworded, revised, abandoned, defective or moved")
                if because == "moved":          # stated in another entry (§3.1.1, as amended on 2026-12-10)
                    if not (isinstance(x.get("into"), str) and CITED_TARGET_RE.match(x["into"])
                            and "#C" in x["into"]):
                        r.err("99", f"{w}.into", "a moved result names the claim of another entry that states it, "
                                                 "by its versioned global ID (entrylib:2026.000013@v2#C3), listed in "
                                                 "cited_claims")
                elif "into" in x and not (isinstance(x["into"], str) and _h(x["into"]) in claims):
                    r.err("99", f"{w}.into", "must be the ID of a claim of this file")
                if because == "reworded" and "into" not in x:
                    r.err("99", f"{w}.into", "a reworded verdict names the claim that states the final wording")
                if because == "defective" and "into" not in x:
                    r.err("99", f"{w}.into", "a void plan names the claim of the plan that repeated it")
                if "runs" in x and not (isinstance(x["runs"], list)
                                        and all(isinstance(v, str) and v.strip() for v in x["runs"])):
                    r.err("99", f"{w}.runs", "a list of the plan's deciding runs, each a lab run ID (non-empty string)")
                if because == "abandoned" and "into" in x:
                    r.err("99", f"{w}.into", "an abandoned hypothesis went into no claim")
                st = x.get("statement")
                if "statement" in x and not (isinstance(st, str) and st.strip() and "\n" not in st
                                             and len(st) <= 200 and "[[" not in st):
                    r.err("99", f"{w}.statement", "what the verdict decided, in a few words: non-empty text on one "
                                                  "line, at most 200 characters, with no term marks")
                elif "statement" not in x:
                    r.warn("W59", w, "no statement: say in a few words what this verdict decided (at most 200 "
                                     "characters), so that a reader sees more than a lab ID (§3.1.1)")

    # ---------- Studies and claimsets in a repository (rules 55-57) ----------
    if head.get("lab_study") is not None and not (isinstance(head["lab_study"], str) and NAME_RE.match(head["lab_study"])):
        r.err("56", "study.lab_study", "must be the study's name: lower-case letters, digits and hyphens, starting "
                                   "with a letter")
    if isinstance(head.get("exploration"), dict):
        check_covers(r, head["exploration"])
        check_stages(r, head["exploration"])
    check_local(r, doc, published, local_root)
    check_identifiers(r, doc)
    check_cited(r, doc, head, coll, claims, published)
    if local_root is not None and file_name and head.get("origin") == "converted":
        name = source_name(head.get("converted_from"))
        if name and file_name != f"{name}.claimset.json":
            r.warn("W31", "study.converted_from", f"a converted claimset in a claimset/ folder is named from its source: "
                                                  f"{name}.claimset.json, not {file_name} (§2.4)")

    # ---------- Contributors ----------
    validate_contributors(r, coll["contributors"], head, ref, converted)

    # ---------- Computed verifiability (rule 13) ----------
    platform = platform_values(doc)
    for cid, c in claims.items():
        exp_v, exp_flags, notes = compute_verifiability(c, by_id, read_from_artefacts(coll))
        if (as_dict(c.get("hypothesis")).get("lab_event") or as_dict(c.get("estimate")).get("lab_plan")) \
                and not is_assumption(c):
            if lab["level"] not in (None, "public"):
                exp_flags.add("lab_record_withheld")
            linked = {_h(as_dict(c.get("hypothesis")).get("lab_event"))} - {None}
            for s_ in as_list(c.get("support")):
                ev = by_id(as_dict(s_).get("evidence"), "evidence") if as_dict(s_).get("evidence") else None
                if ev is not None:
                    linked |= {_h(x) for x in as_list(ev.get("lab_runs"))}
            if linked & lab["withheld"]:
                exp_flags.add("lab_events_withheld")
            if c.get("planning") == "confirmatory" and c.get("planned_at_anchor") == "none":
                exp_flags.add("unanchored_plan")
        r.computed[cid] = {"verifiability": exp_v, "verifiability_flags": sorted(exp_flags)}
        for n in notes:
            r.warn("W-verif", f"claims:{cid}", n)
        r.computed[cid].update(platform["claims"].get(cid, {}))
        if published:
            got_v = c.get("verifiability")
            if got_v != exp_v:
                r.err("13", f"claims:{cid}.verifiability", f"expected '{exp_v}', found '{got_v}'")
        if published:
            got_flags = set(as_list(c.get("verifiability_flags")))
            if got_flags != exp_flags:
                r.err("13", f"claims:{cid}.verifiability_flags",
                      f"expected {sorted(exp_flags)}, found {sorted(got_flags)}")

    # ---------- Extensions (rule 80, warning 33; spec §2.7) ----------
    check_extensions(r, doc)
    _found_in_plans(r, current)
    return r


#: The fields of a claim that a file of v0.48 or later writes in the claim's plan (§3.3.3).
_IN_PLAN = re.compile(r"^claims:([^.\s]+)\.(test|estimate|exploration|planned_at|planned_at_anchor)\b")


def _found_in_plans(r, doc):
    """Each error and warning that the rules on a claim's test, estimate or exploration found on a claim read with
    its plan says where that is written: in the plan the claim names (§3.3.3, rule 128)."""
    if not derives(doc):
        return
    named = {_h(as_dict(c).get("id")): as_dict(c).get("plan") for c in as_list(as_dict(doc).get("claims"))
             if isinstance(as_dict(c).get("plan"), str) and "rules" not in as_dict(c)}
    named.update({_h(as_dict(c).get("id")): f"{as_dict(c).get('plan')} with the claim's rules"
                  for c in as_list(as_dict(doc).get("claims"))
                  if isinstance(as_dict(c).get("plan"), str) and "rules" in as_dict(c)})
    plans = plans_of(doc)
    for x in r.errors + r.warnings:
        m = _IN_PLAN.match(x["where"]) if isinstance(x.get("where"), str) else None
        pid = named.get(m.group(1)) if m else None
        if pid and pid.split(" ")[0] in plans and m.group(2) not in as_dict(next(
                (c for c in as_list(doc.get("claims")) if as_dict(c).get("id") == m.group(1)), {})):
            x["message"] += f" (written in plans:{pid}, the plan the claim names)"


def is_assumption(c):
    return any(as_dict(s).get("kind") == "assumption" for s in as_list(c.get("support")))


def check_availability(r, where, av):
    if av is None:
        return
    av = as_dict(av)
    check_enum(r, "12", f"{where}.availability.level", av.get("level"), "level", required=True)
    lvl = av.get("level")
    if lvl and lvl not in ("public", "not_stated"):
        if not av.get("reason"):
            r.err("12", f"{where}.availability", "reason required unless level is public")
        else:
            check_enum(r, "12", f"{where}.availability.reason", av.get("reason"), "reason")
    if lvl in ("platform", "audit", "author_only") and not av.get("content_hash"):
        r.err("12", f"{where}.availability", f"content_hash required for level {lvl}")


def text_checks(r, where, text, ids):
    if not isinstance(text, str):
        return
    for m in TERM_RE.finditer(text):
        if ids.get(m.group(1), (None,))[0] != "definitions":
            r.err("1", where, f"defined-term marker refers to unknown definition {m.group(1)}")
    for m in NESTED_MARK_RE.finditer(text):
        r.err("1", where, f"a defined-term marker holds plain text, not another marker: '{m.group(0)}…' (§8 rule 5)")
    if INSTRUCTION_RE.search(text):
        r.err("safe-ingest", where, "text looks like an instruction addressed to a reader or model; remove it")


def _synthesised(c, kinds, by_id):
    """Rule 98 (v0.43): a synthesis rests on cited work, its own `cited` support or that of a claim it depends on, or,
    from v0.48, a cited claim (§3.15)."""
    if "cited" in kinds:
        return True
    for d in as_list(c.get("depends_on")):
        if isinstance(d, str) and ENTRY_CLAIM_RE.match(d):
            return True
        p = by_id(d, "claims")
        if isinstance(p, dict) and (p.get("novelty") == "synthesis" or any(
                isinstance(s, dict) and s.get("kind") == "cited" for s in as_list(p.get("support")))):
            return True
    return False


def statement_checks(r, where, text):
    if not isinstance(text, str) or not text.strip():
        r.err("1", where, "missing statement")
        return
    if ANAPHORA_RE.search(text):
        r.warn("S3", where, "possible cross-reference or anaphora; statements must be self-contained")
    if EVALUATIVE_RE.search(text):
        r.warn("S7", where, "possible evaluative rhetoric (e.g. 'novel', 'remarkable'; 'significant' only as 'statistically significant'); state the finding plainly")
    if len(re.findall(r"\.\s+[A-Z]", NUMBER_SKIP.sub(" ", text))) >= 1:
        r.warn("S1", where, "statement may contain more than one sentence or assertion")
    cues = compound_cues(text)
    if cues:
        r.advise("22", where, f"may hold more than one claim ({'; '.join(cues)}): if one part could be true and "
                             f"another false, split it into claims, each self-contained; a comparison that states "
                             f"where a method is better and where it is not stays one claim")


SETUP_ROLES = ("studied", "cases", "procedure", "lens", "context")
OLD_SETUP_ROLES = {"compared": "studied", "data": "cases", "design": "procedure", "measures": "lens"}
ABOUT_SLOTS = ("subject", "relation", "object", "comparator")


SCOPE_LISTS = ("conditions", "excludes")


def scope_items(c):
    """[(list name, index, item)] of a claim's scope (§3.3.2): the items of `conditions` and `excludes`."""
    sc = as_dict(as_dict(c).get("scope"))
    return [(k, i, x) for k in SCOPE_LISTS for i, x in enumerate(as_list(sc.get(k)))]


def check_scope(r, doc, claims, coll):
    """Rule 138 and warning 74 (§3.3.2): a claim's scope is `{conditions, excludes}`, each a list of definition IDs
    or short texts; an ID resolves; text that is a definition's term or short label is warned: name it by its ID."""
    defs = {_h(as_dict(d).get("id")): as_dict(d) for d in coll["definitions"]}
    cited_d = cited(doc, "cited_definitions")
    labels = {}
    for did, d in list(defs.items()) + list(cited_d.items()):
        for label in (as_dict(d).get("term"), as_dict(d).get("short")):
            if isinstance(label, str) and label.strip():
                labels.setdefault(" ".join(label.split()).casefold(), did)
    for cid, c in claims.items():
        if "scope" not in c:
            continue
        sc, w = c["scope"], f"claims:{cid}.scope"
        if not isinstance(sc, dict) or not sc:
            r.err("138", w, "an object {conditions, excludes}, at least one of them, each a list of definition IDs "
                            "or short texts (§3.3.2)")
            continue
        for k in sc:
            if k not in SCOPE_LISTS:
                r.err("138", f"{w}.{k}", "not a field of scope (conditions, excludes): what narrows the claim is an "
                                         "item of conditions, a defined population, data set, setting or period "
                                         "by its definition's ID (§3.3.2; `claimset migrate` converts it)")
        for k in SCOPE_LISTS:
            if k not in sc:
                continue
            items = sc[k]
            if not isinstance(items, list) or not items:
                r.err("138", f"{w}.{k}", "a non-empty list of definition IDs or short texts")
                continue
            seen = set()
            for i, x in enumerate(items):
                xw = f"{w}.{k}[{i}]"
                if not isinstance(x, str) or not x.strip():
                    r.err("138", xw, "a definition ID or a short text")
                    continue
                if x in seen:
                    r.err("138", xw, f"{x!r} is given twice")
                seen.add(x)
                if DEF_ID_RE.match(x.strip()):
                    if x.strip() not in defs:
                        r.err("138", xw, f"'{x}' does not resolve to a definition")
                elif CITED_TARGET_RE.match(x.strip()):
                    if x.strip() not in cited_d:
                        r.err("138", xw, f"'{x}' is not a cited definition (cited_definitions, §3.15)")
                elif " ".join(x.split()).casefold() in labels:
                    r.warn("W74", xw, f"{x!r} is the term of {labels[' '.join(x.split()).casefold()]}: name the "
                                      f"definition by its ID (§3.3.2)")


DEF_ID_RE = re.compile(r"^D\d+$")
# Kinds of the parts a setup should name (warning 28): a defined term of these kinds in a claim's `about` is a part
# of the study the claim's evidence should list.
SETUP_PART_KINDS = {"method", "intervention", "population", "data", "design", "variable", "substance", "organism",
                    "biological_material", "entity", "process", "source"}
#: Kinds of the things an intervention may target (spec §3.2, `targets`).
TARGET_KINDS = {"substance", "organism", "biological_material", "entity", "process"}
CURIE_RE = re.compile(r"^[a-z][a-z0-9._-]*:\S+$")
ROW_REF_RE = re.compile(r"^(A\d+)#row=(\d+)(?:-(\d+))?$")
EXCERPT_FIELDS = {"text", "locator", "language", "translation"}
ENCODING_KEYS = {"x", "y", "colour", "shape", "size", "panel"}
LOCAL_RELATION_TYPES = {"supports", "contradicts", "refines", "explains", "qualifies", "disputes_evidence"}
#: Relation types for other works only (§3.7)
EXTERNAL_ONLY_RELATIONS = {"replicates", "fails_to_replicate", "supersedes", "addresses"}


def check_frame(r, coll, claims, by_id):
    """Rules 63 and 64, warnings 27 and 28: definition kinds, a claim's `about` and its fit with the setups of its
    evidence (spec §3.2, §3.3.5, §3.4)."""
    framed = set()                                   # definitions named in a setup or an `about`
    in_setup = {}                                    # evidence ID -> definition IDs its setup names
    for e in coll["evidence"]:
        e = as_dict(e)
        names = set()
        for ids_ in as_dict(e.get("setup")).values():
            names |= {d for d in as_list(ids_) if isinstance(d, str)}
        in_setup[_h(e.get("id"))] = names
        framed |= names
    terms = {}
    for d in coll["definitions"]:
        d = as_dict(d)
        if isinstance(d.get("term"), str):
            terms[d["term"].strip().lower()] = d.get("id")
        if d.get("kind") == "measure":
            r.err("68", f"definitions:{d.get('id')}.kind", "renamed in v0.32: the kind measure is now variable "
                                                          "(`claimset migrate` renames it)")
        elif "kind" in d and _h(d["kind"]) not in ENUM["definition_kind"]:
            r.err("63", f"definitions:{d.get('id')}.kind",
                  f"'{d['kind']}' is not a kind: {', '.join(sorted(ENUM['definition_kind']))}")

    for cid, c in claims.items():
        w = f"claims:{cid}"
        about = c.get("about")
        if is_assumption(c):
            if about is not None:
                r.err("64", f"{w}.about", "an assumption claim has no about: it is taken as given, not found")
            continue
        if about is None:
            if c.get("role") == "principal":
                r.err("64", w, "a principal claim needs about: its atom as subject, object and comparator, with "
                               "the relation when it helps (§3.3.5)")
            elif c.get("role") in ("supporting", "secondary"):
                r.warn("W27", w, "no about: record the claim's atom (subject, object, comparator) so the claim "
                                 "can be found by what it is about")
            continue
        if not isinstance(about, dict):
            r.err("64", f"{w}.about", "an object {subject, relation, object, comparator}")
            continue
        extra = set(about) - set(ABOUT_SLOTS)
        if extra:
            r.err("64", f"{w}.about", f"the slots are {', '.join(ABOUT_SLOTS)}, not {sorted(extra)}" + (
                ": what narrows the claim is its scope (scope.conditions, §3.3.2; `claimset migrate` moves it)"
                if "conditions" in extra else ""))
        slots = []                                   # (path, value) of every slot value
        if not isinstance(about.get("subject"), str) or not about["subject"].strip():
            r.err("64", f"{w}.about.subject", "a non-empty string")
        else:
            slots.append(("subject", about["subject"]))
        rel = about.get("relation")
        if "relation" in about and (not isinstance(rel, str) or not rel.strip()):
            r.err("64", f"{w}.about.relation", "non-empty text when given: what is asserted of the subject")
        if isinstance(rel, str) and DEF_ID_RE.match(rel.strip()):
            r.err("64", f"{w}.about.relation", "the relation is text, what is asserted of the subject; never an ID")
        for f in ("object", "comparator"):
            if f not in about:
                r.err("64", f"{w}.about", f"missing {f} (null when there is none)")
                continue
            v = about[f]
            if v is None:
                continue
            if f == "object" and isinstance(v, list):
                if not v:
                    r.err("64", f"{w}.about.object", "a list of variables is not empty")
                for i, x in enumerate(v):
                    d = by_id(x, "definitions") if isinstance(x, str) and DEF_ID_RE.match(x) else None
                    if d is None or d.get("kind") != "variable":
                        r.err("64", f"{w}.about.object[{i}]", "a list in object holds only IDs of definitions of "
                                                              "kind variable (atoms grouped by variable, §8 rule 2)")
                    slots.append((f"object[{i}]", x))
            elif isinstance(v, str) and v.strip():
                slots.append((f, v))
            else:
                r.err("64", f"{w}.about.{f}", "null, a definition ID or a short text" +
                      (", or a list of variable definition IDs" if f == "object" else ""))
        marked = set(TERM_RE.findall(_text(c.get("statement")))) if isinstance(c.get("statement"), str) else set()
        cited = {_h(as_dict(s).get("evidence")) for s in as_list(c.get("support"))} - {None}
        # only evidence that can have a setup counts: formal evidence has none (rule 61)
        cited = {eid for eid in cited if as_dict(by_id(eid, "evidence")).get("profile") not in ("formal", None)}

        def members_of(g, seen=()):
            out = set()
            for m in as_list(as_dict(by_id(g, "definitions")).get("members")):
                if isinstance(m, str) and m not in seen:
                    out |= {m} | members_of(m, seen + (g,))
            return out

        def named_in(v, eid, seen=()):
            """A part is named in a setup directly, as a member of a group named there, or as a group whose members
            are all named there (§3.2, Groups)."""
            names = in_setup.get(eid, set())
            if v in names or any(v in members_of(g) for g in names):
                return True
            members = as_list(as_dict(by_id(v, "definitions")).get("members"))
            return bool(members) and all(isinstance(m, str) and m not in seen and named_in(m, eid, seen + (v,))
                                         for m in members)
        for path, v in slots:
            v = v.strip()
            if DEF_ID_RE.match(v):
                d = by_id(v, "definitions")
                if d is None:
                    r.err("64", f"{w}.about.{path}", f"'{v}' does not resolve to a definition")
                    continue
                framed.add(v)
                if v not in marked:
                    r.err("64", f"{w}.about.{path}", f"{v} is not marked in the statement: write [[{v}:{d.get('term')}]] "
                                                     f"where the statement names it")
                if (cited and _h(d.get("kind")) in SETUP_PART_KINDS
                        and not any(named_in(v, eid) for eid in cited)):
                    r.warn("W28", f"{w}.about.{path}", f"{v} ({d.get('kind')}) is part of the study the claim rests on "
                                                       f"but no setup of its evidence ({', '.join(sorted(cited))}) "
                                                       f"names it")
            elif v.lower() in terms:
                r.warn("W27", f"{w}.about.{path}", f"'{v}' is the term of {terms[v.lower()]}: give the ID instead")
        for k, i, v in scope_items(c):                 # what a scope names is part of the study too (warning 28)
            d = by_id(v.strip(), "definitions") if isinstance(v, str) and DEF_ID_RE.match(v.strip()) else None
            if d is not None and cited and _h(d.get("kind")) in SETUP_PART_KINDS \
                    and not any(named_in(v.strip(), eid) for eid in cited):
                r.warn("W28", f"{w}.scope.{k}[{i}]", f"{v.strip()} ({d.get('kind')}) is part of the study the claim "
                                                     f"rests on but no setup of its evidence "
                                                     f"({', '.join(sorted(cited))}) names it")

    for d in coll["definitions"]:
        d = as_dict(d)
        if "kind" not in d:
            r.err("63", f"definitions:{d.get('id')}", "every definition has a kind: what sort of thing the term names "
                                                      "(§3.2)")

    # Groups (rule 65): members are other definitions of the group's kind; no group contains itself
    defs = {_h(as_dict(d).get("id")): as_dict(d) for d in coll["definitions"]}
    for d in defs.values():
        if "members" not in d:
            continue
        did, members = d.get("id"), d.get("members")
        if not isinstance(members, list) or not members or not all(isinstance(m, str) for m in members):
            r.err("65", f"definitions:{did}.members", "a non-empty list of definition IDs")
            continue
        if not d.get("kind"):
            r.err("65", f"definitions:{did}.kind", "a group needs a kind, the kind of its members")
        for m in members:
            if m == did:
                r.err("65", f"definitions:{did}.members", "a group is not a member of itself")
            elif m not in defs:
                r.err("65", f"definitions:{did}.members", f"{m} does not resolve to a definition")
            elif d.get("kind") and defs[m].get("kind") != d.get("kind"):
                r.err("65", f"definitions:{did}.members", f"{m} is of kind {defs[m].get('kind')}, the group of kind "
                                                          f"{d.get('kind')}: members have the group's kind")
    def contains(group, target, seen):
        for m in as_list(defs.get(group, {}).get("members")):
            if m == target or (m not in seen and contains(m, target, seen | {m})):
                return True
        return False
    for did, d in defs.items():
        if isinstance(d.get("members"), list) and any(m != did and contains(m, did, {m}) for m in d["members"]
                                                      if isinstance(m, str)):
            r.err("65", f"definitions:{did}.members", "a group is a member of itself through other groups")

# Wording typical of rhetoric (spec §8 rule 9); reported only with warning W23, never alone
RHETORIC_CUES = [
    ("importance framing", re.compile(r"\b(crucial|paramount|vital|of (?:great|utmost|paramount) (?:importance|interest)|"
                                      r"increasingly (?:important|popular|relevant))\b", re.I)),
    ("promise", re.compile(r"\b(promising|paves? the way|opens? (?:up )?new (?:avenues|possibilities|directions)|"
                           r"has the potential to|holds? (?:great )?promise)\b", re.I)),
    ("sweeping generalisation", re.compile(r"\b(always|never|all practitioners|everyone|widely (?:recognised|recognized|"
                                           r"accepted|known)|it is well known|universally)\b", re.I)),
    ("speculation", re.compile(r"\b(may|might|could|potentially|possibly)\b", re.I)),
]


def rhetoric_cues(text):
    """Rhetorical wording in a statement: [`kind 'word'`]."""
    if not isinstance(text, str):
        return []
    plain = NUMBER_SKIP.sub(" ", text)
    return [f"{kind} '{m.group(1).lower()}'" for kind, rx in RHETORIC_CUES for m in [rx.search(plain)] if m]


# Signs that a statement holds more than one claim (spec §8 rule 1; warning W22)
COMPOUND_CUES = [
    ("semicolon", re.compile(r";")),
    ("contrast", re.compile(r"\b(but|while|whereas|although|however)\b", re.I)),
    ("addition", re.compile(r"\b(as well as|also|in addition|moreover|furthermore|not only)\b", re.I)),
    ("explanation", re.compile(r"\b(because|due to|thus|therefore|hence|which explains|since(?!\s+(?:the\s+)?\d))\b",
                               re.I)),
    ("side clause", re.compile(r",\s*which\b", re.I)),
    ("parenthesis", re.compile(r"\([^()]*\b(and|also|is|are)\b[^()]*\)", re.I)),
    ("recommendation", re.compile(r"\b(should|recommends?|recommended)\b", re.I)),
]
# A recommendation is a sign only when it is added to a finding (§8 rule 1): the statement shows another sign, a
# colon after the recommending word introduces its reason ("X should not be used: it rewards …"), or ", so" joins a
# finding to it ("M is faster, so practitioners should use it"). A recommendation alone is one claim (erratum of
# 2026-11-13).
REASON_AFTER = re.compile(r":\s+\S")
SO_JOIN = re.compile(r",\s*so\b", re.I)


def compound_cues(text):
    """The signs, in a statement, that it holds more than one claim: [`kind 'word'`]."""
    if not isinstance(text, str):
        return []
    plain = NUMBER_SKIP.sub(" ", text)
    out = []
    for kind, rx in COMPOUND_CUES:
        m = rx.search(plain)
        if (m and kind == "recommendation" and not out and not REASON_AFTER.search(plain, m.end())
                and not SO_JOIN.search(plain)):
            continue
        if m:
            out.append(kind if kind in ("semicolon", "parenthesis", "side clause") else f"{kind} '{m.group(1).lower()}'")
    return out


def model_key(m, fallback):
    if m is None:
        return fallback
    if m.get("identifier"):
        return ("id", str(m["identifier"]).lower())
    return ("pnv", str(m.get("provider", "")).lower(), str(m.get("name", "")).lower(), str(m.get("version", "")).lower())


NUM_RE = re.compile(r"(?<![\w.^_{])([-+]?\d+(?:\.(\d+))?)(?:[eE]([-+]?\d+))?(\s*%|\s+percentage points?|\s+per ?cent)?")


_SUPERSCRIPT = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_TIMES_TEN = r"\s*(?:×|x|\*|·|⋅|\\times)\s*10\s*(?:\^|\*\*)\s*\{?\s*([-+−]?\d+)\s*\}?"


def sci_text(text):
    """The text with numbers in scientific notation written as the number reader reads them: 6.5 × 10^9, 6.5 x 10^9,
    6.5×10⁹ and 6.5 \\times 10^{9} become 6.5e9, and (6.5 ± 0.7) × 10^9 becomes 6.5e9 ± 0.7e9."""
    if not isinstance(text, str):
        return ""
    return _sci_text(text)


@functools.lru_cache(maxsize=1 << 16)
def _sci_text(text):
    text = re.sub(r"10([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)", lambda m: "10^" + m.group(1).translate(_SUPERSCRIPT), text)
    exp = lambda m, g: m.group(g).replace("−", "-")   # noqa: E731
    text = re.sub(r"\(\s*([-+]?\d+(?:\.\d+)?)\s*±\s*(\d+(?:\.\d+)?)\s*\)" + _TIMES_TEN,
                  lambda m: f"{m.group(1)}e{exp(m, 3)} ± {m.group(2)}e{exp(m, 3)}", text)
    return re.sub(r"(?<![\w.])([-+]?\d+(?:\.\d+)?)" + _TIMES_TEN, lambda m: f"{m.group(1)}e{exp(m, 2)}", text)


@functools.lru_cache(maxsize=1 << 16)
def _readings(statement):
    """(whether the statement says no, zero or none; [(x, tolerance)]): what a value must be to appear in the
    statement at the precision written there (number_matches)."""
    readings = []
    for m in NUM_RE.finditer(sci_text(statement)):
        try:
            t = float(m.group(1))
        except ValueError:
            continue
        dec = len(m.group(2) or "")
        exp = int(m.group(3)) if m.group(3) else 0
        tv = t * (10 ** exp)
        tol = 0.5 * 10 ** (exp - dec)
        # a percentage matches a value given as a fraction (0.767) or in percent (76.7, unit %)
        for x, xt in ([(tv, tol), (tv / 100, tol / 100)] if m.group(4) else [(tv, tol)]):
            readings.append((x, xt * (1 + 1e-9) + 1e-15))
    return bool(re.search(r"\b(no|zero|none)\b", statement, re.I)), tuple(readings)


def number_matches(value, statement):
    """True if value appears in statement at the precision written there (W12 heuristic)."""
    says_zero, readings = _readings(statement)
    if value == 0 and says_zero:
        return True
    for v in (value, abs(value)):
        for x, tol in readings:
            if abs(v - x) <= tol:
                return True
    return False


class SortedNumbers:
    """Numbers prepared for lookup: their values and absolute values, sorted, without NaN (NumberSet)."""

    def __init__(self, numbers):
        vals = set()
        for v in numbers:
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:      # not NaN
                vals.add(v)
                vals.add(abs(v))
        self.zero = 0 in vals
        self.sorted = sorted(vals)

    def near(self, x, tol):
        """Whether a value is within `tol` of x, by number_matches's own comparison."""
        a = self.sorted
        slack = tol + 1e-9 * max(1.0, abs(x))               # a little wider, then the exact test
        i = bisect.bisect_left(a, x - slack)
        while i < len(a) and a[i] <= x + slack:
            if abs(a[i] - x) <= tol:
                return True
            i += 1
        return False


class NumberSet:
    """Numbers to look a statement's numbers up in (warnings 17 and 24): any_matches(token) is
    any(number_matches(v, token) for v in numbers), by a search in sorted values and their absolute values instead
    of a scan. `groups` are SortedNumbers (an evidence object's, read once per validation) or lists of numbers."""

    def __init__(self, *groups):
        self.groups = [g if isinstance(g, SortedNumbers) else SortedNumbers(g) for g in groups]
        self.groups = [g for g in self.groups if g.sorted]

    def __bool__(self):
        return bool(self.groups)

    def any_matches(self, token):
        says_zero, readings = _readings(token)
        if says_zero and any(g.zero for g in self.groups):
            return True
        return any(g.near(x, tol) for x, tol in readings for g in self.groups)


TEST_PARAMETERS = {
    "frequentist": ("alpha", "test", "sides", "correction", "sample"),
    "equivalence": ("alpha", "test", "lower_bound", "upper_bound", "sample"),
    "bayesian": ("prior", "threshold", "sample"),
}


NUMBER_SKIP = re.compile(
    r"\$\$[\s\S]+?\$\$|\$[^$]*\$"                                       # LaTeX, displayed or inline (erratum of 2026-11-24)
    r"|\[\[" + MARK_ID + r":[^\]]*\]\]"                                 # term and citation markers
    r"|\b[A-Za-z]{1,8}\([^()]*\)"                                       # model notation: ETS(A,N,A), AR(1)
    r"|\b(?:Sections?|Sect\.|Tables?|Fig(?:ure)?s?\.?|Eq(?:uation)?s?\.?|Theorems?|Lemmas?|Propositions?|"
    r"Corollar(?:y|ies)|Chapters?|Appendi(?:x|ces)|Algorithms?|§)\s*[A-Z]?\d+(?:\.\d+)*")

#: Words that mix letters and digits, alone or joined by hyphens or underscores: names, not numbers ("M4", "GPT-4o",
#: "claimset-haiku-2", "COVID-19"). Numbers in scientific notation ("1e-5") are numbers. (Erratum of 2026-11-12.)
NAME_WITH_DIGITS = re.compile(r"(?<![\w.])[A-Za-z0-9_]+(?:-[A-Za-z0-9_]+)*")
SCIENTIFIC = re.compile(r"\d+(?:\.\d+)?[eE][-+]?\d+")
#: A number written with thousands separators (a comma, a space, a thin or narrow no-break space between groups of
#: three digits): 1,000 or 10 000. Statements write numbers as recorded (§8 rule 10, warning 50, from v0.44); warnings
#: 17 and 24 read such a number as the one number it is.
THOUSANDS = re.compile(r"(?<![\w.,])\d{1,3}(?:[, \u2009\u202f]\d{3})+(?:\.\d+)?(?![\w]|[,.]\d)")


def _numbers_text(text):
    """The text in which warnings 17 and 24 look for numbers: scientific notation read, and LaTeX, term markers,
    model notation, section numbers and names with digits (NAME_WITH_DIGITS) left out."""
    return _numbers_text_of(text if isinstance(text, str) else "")


@functools.lru_cache(maxsize=1 << 16)
def _numbers_text_of(text):
    def name(m):
        t = m.group(0)
        mixed = any(ch.isalpha() for ch in t) and any(ch.isdigit() for ch in t)
        return " " if mixed and not SCIENTIFIC.fullmatch(t) else t
    text = NUMBER_SKIP.sub(" ", sci_text(text))
    text = THOUSANDS.sub(lambda m: re.sub(r"[, \u2009\u202f]", "", m.group(0)), text)
    return NAME_WITH_DIGITS.sub(name, text)


def restates_interest(statement, declaration):
    """Warning 46: a limitation that restates the claimset's competing-interest declaration: it names a competing or
    conflicting interest, or half its words (of four letters or more, at least three) are the declaration's."""
    text, decl = _text(statement).lower(), _text(declaration).lower()
    if not decl.strip() or decl.strip().startswith("none"):
        return False
    if re.search(r"\b(competing|conflicts?) of interests?\b|\bcompeting interests?\b", text):
        return True
    words = set(re.findall(r"[a-z]{4,}", text))
    shared = words & set(re.findall(r"[a-z]{4,}", decl))
    return len(shared) >= 3 and len(shared) >= len(words) / 2


def principal_gaps(r, claims, coll):
    """Warnings 47 and 48 (v0.41 as amended on 2026-11-12): a principal claim, neither formal nor an assumption, with
    no scope, or that no limitation affects, neither its own nor one of a claim it rests on (`depends_on`,
    `assumptions`, followed to the end)."""
    limited = {cid for li in coll["limitations"] if isinstance(li, dict)
               for cid in as_list(li.get("affects")) if isinstance(cid, str)}

    def rests_on(cid):
        seen, stack = set(), [cid]
        while stack:
            x = stack.pop()
            if x in seen or x not in claims:
                continue
            seen.add(x)
            c = claims[x]
            stack += [i for i in as_list(c.get("depends_on")) + as_list(c.get("assumptions")) if isinstance(i, str)]
        return seen

    for cid, c in claims.items():
        kinds = [as_dict(s).get("kind") for s in as_list(c.get("support"))]
        if c.get("role") != "principal" or c.get("type") == "formal" or (kinds and all(k == "assumption" for k in kinds)):
            continue
        if not as_dict(c.get("scope")):
            r.warn("W47", f"claims:{cid}.scope", "a principal claim with no scope: say where it holds (the data, "
                                                  "population, setting, period, conditions and exclusions)")
        if not limited & rests_on(cid):
            r.warn("W48", f"claims:{cid}", "no limitation affects this principal claim or what it rests on: declare "
                                            "what could bias, reverse or limit it within its scope (§3.9)")




@functools.lru_cache(maxsize=1 << 16)
def _string_numbers(text):
    """The numbers written in a string, as _numbers_in reads them."""
    out = []
    for m in NUM_RE.finditer(_numbers_text(text)):
        try:
            out.append(float(m.group(1)) * 10 ** (int(m.group(3)) if m.group(3) else 0))
        except (ValueError, OverflowError):
            pass
    return tuple(out)


def _numbers_in(x, out):
    """Every number in a value: numbers themselves, and numbers written in strings, lists and objects."""
    if isinstance(x, bool):
        return out
    if isinstance(x, (int, float)):
        out.append(float(x))
    elif isinstance(x, str):
        out.extend(_string_numbers(x))
    elif isinstance(x, dict):
        for v in x.values():
            _numbers_in(v, out)
    elif isinstance(x, list):
        for v in x:
            _numbers_in(v, out)
    return out


def _evidence_numbers(memo, e, key, read):
    """The numbers `read(e)` gives for an evidence object, once per validation (`memo`: Report.numbers; it holds the
    object, so its id is not reused while the entry exists)."""
    if memo is None:
        return read(e)
    k = (id(e), key)
    held = memo.get(k)
    if held is None or held[0] is not e:
        held = memo[k] = (e, read(e))
    return held[1]


def _sourced(e):
    """The numbers an evidence object records for warning 17: its results' values, intervals, uncertainties and
    conditions, its tables' conditions, cells and row labels, and its estimate, interval, uncertainty and n."""
    out = []
    for x in as_list(e.get("results")):
        x = as_dict(x)
        _numbers_in([x.get("value"), x.get("interval"), x.get("uncertainty"), x.get("conditions")], out)
    for t in as_list(e.get("tables")):
        t = as_dict(t)
        _numbers_in([t.get("conditions"), [as_dict(row).get("values") for row in as_list(t.get("rows"))],
                     [as_dict(row).get("label") for row in as_list(t.get("rows"))]], out)
    _numbers_in([e.get("estimate"), e.get("interval"), e.get("uncertainty"), e.get("n")], out)
    return out


def unsourced_numbers(c, support, by_id, memo=None):
    """W17: numbers in the statement of an empirical or simulation claim that no structured source holds: the
    cited evidence's results (values, intervals, conditions) and table cells and conditions, the test's
    parameters, the claim's scope, and the definitions the statement references. Evidence descriptions do not
    count: a number a statement reports should be a recorded result."""
    if not {_h(s.get("kind")) for s in support} & RESULT_SUPPORT:
        return []
    groups = []
    for s in support:
        e = by_id(s.get("evidence"), "evidence") if s.get("evidence") else None
        if e is None:
            continue
        groups.append(_evidence_numbers(memo, e, "sourced", lambda e: SortedNumbers(_sourced(e))))
    sources = []
    _numbers_in([as_dict(c.get("test")).get("parameters"), c.get("scope")], sources)
    stmt = _text(c.get("statement"))
    for m in re.finditer(r"\[\[(D\d+):", stmt):
        d = by_id(m.group(1), "definitions")
        if d is not None:
            _numbers_in(d.get("definition"), sources)
    found = NumberSet(sources, *groups)
    out = []
    for m in NUM_RE.finditer(_numbers_text(stmt)):
        token = m.group(0)
        if token.strip() not in out and not found.any_matches(token):
            out.append(token.strip())
    return out


def table_echo(c, support, by_id, memo=None):
    """W24: values of the cited result tables that the statement repeats. The tables are those of the evidence an
    empirical or simulation support entry points to, narrowed to the tables its `results` name when it names any.
    Numbers are found as for W17; each distinct number in the statement that equals a cell counts once."""
    cells = []
    for s in support:
        if _h(s.get("kind")) not in RESULT_SUPPORT:
            continue
        e = by_id(s.get("evidence"), "evidence") if s.get("evidence") else None
        if e is None:
            continue
        named = frozenset(str(x).split(".")[1] for x in as_list(s.get("results")) if str(x).count(".") >= 1)

        def read(e, named=named):
            out = []
            for t in as_list(e.get("tables")):
                t = as_dict(t)
                if named and _h(t.get("id")) not in named:
                    continue
                for row in as_list(t.get("rows")):
                    _numbers_in(as_dict(row).get("values"), out)
            return out
        cells.append(_evidence_numbers(memo, e, ("cells", named), lambda e, read=read: SortedNumbers(read(e))))
    found = NumberSet(*cells)
    if not found:
        return []
    out = []
    for m in NUM_RE.finditer(_numbers_text(_text(c.get("statement")))):
        token = m.group(0).strip()
        if token not in out and not m.group(4) and found.any_matches(token):
            out.append(token)
    return out


def check_plan(r, c, w, by_id):
    """Rule 81: a confirmatory claim tests a hypothesis and names the plan it was tested under: a lab-record plan or
    a registration listed in references (§3.3.3)."""
    if not c.get("hypothesis"):
        r.err("81", f"{w}.hypothesis", "a confirmatory claim tests a hypothesis: give it, with the test's outcome")
    test = as_dict(c.get("test"))
    reg = test.get("registration")
    if not test.get("lab_plan") and not reg:
        r.err("117", f"{w}.test", "a test makes its claim confirmatory (from v0.48): it names the plan it was fixed "
                                  "in, lab_plan (a lab-record plan) or registration (the ID of the registration in "
                                  "references). A hypothesis tested with no plan fixed in advance gives no test: "
                                  "the claim is exploratory, and its outcome is in hypothesis")
    if reg is not None and (not isinstance(reg, str) or by_id(reg, "references") is None):
        r.err("81", f"{w}.test.registration", f"the ID of the registration in references (B1, B2, …), not {reg!r}: "
                                              f"list the registration there with its identifier (§3.13)")
    if c.get("planned_at_anchor") == "registry" and not reg:
        r.err("81", f"{w}.planned_at_anchor", "registry: the date a registry records for the registration the test "
                                              "names; give test.registration")


def _unplanned_kind(c):
    """Whether a claim of a file of the current version is of a kind that has no planning (§3.3.3, from v0.50): formal,
    or interpretive with no test and no estimate. Its tag comes from its proof or argument and its checks."""
    return c.get("type") in ("formal", "prescriptive") or (c.get("type") == "interpretive" and c.get("test") is None
                                                           and c.get("estimate") is None)


def check_planning_v046(r, c, w, by_id):
    """Rules 111 and 112 (§3.3.3): a change of planning keeps
    where it started and why; a designed exploration names its plan."""
    if "planning_changed" in c:
        pc = c.get("planning_changed")
        if not isinstance(pc, dict):
            r.err("111", f"{w}.planning_changed", "an object {from, reason}: the planning the claim was created with "
                                                  "and why it changed")
        else:
            for f in pc:
                if f not in ("from", "reason"):
                    r.err("111", f"{w}.planning_changed.{f}", "not a field of planning_changed (from, reason)")
            frm = pc.get("from")
            if frm not in ENUM["planning"]:
                r.err("111", f"{w}.planning_changed.from", f"one of {', '.join(sorted(ENUM['planning']))}")
            elif frm == c.get("planning"):
                r.err("111", f"{w}.planning_changed.from", "the planning the claim was created with, which differs "
                                                           "from its planning now; leave planning_changed out if it "
                                                           "did not change")
            if not (isinstance(pc.get("reason"), str) and pc["reason"].strip()):
                r.err("111", f"{w}.planning_changed.reason", "why the planning changed, in words")
    if "exploration" in c:
        ex = c.get("exploration")
        if c.get("planning") != "exploratory" and not _unplanned_kind(c):
            r.err("112", f"{w}.exploration", "only an exploratory claim names the plan of its exploration; a planned "
                                             "test names its plan in test, a planned estimate in estimate")
        if not isinstance(ex, dict):
            r.err("112", f"{w}.exploration", "an object naming the plan that designed the exploration: {lab_plan} "
                                             "or {registration}")
            return
        for f in ex:
            if f not in ("lab_plan", "registration"):
                r.err("112", f"{w}.exploration.{f}", "not a field of exploration (lab_plan, registration)")
        given = [f for f in ("lab_plan", "registration") if f in ex]
        if len(given) != 1:
            r.err("112", f"{w}.exploration", "exactly one of lab_plan (a lab-record plan of kind exploratory) and "
                                             "registration (the ID of the registration in references)")
        if "lab_plan" in ex and not (isinstance(ex["lab_plan"], str) and ex["lab_plan"].strip()):
            r.err("112", f"{w}.exploration.lab_plan", "the plan's lab-record ID")
        reg = ex.get("registration")
        if reg is not None and (not isinstance(reg, str) or by_id(reg, "references") is None):
            r.err("112", f"{w}.exploration.registration", f"the ID of the registration in references (B1, B2, …), "
                                                          f"not {reg!r}")
        if not c.get("planned_at"):
            r.err("112", f"{w}.planned_at", "when the plan of the exploration was recorded (ISO 8601, UTC)")
        check_enum(r, "112", f"{w}.planned_at_anchor", c.get("planned_at_anchor"), "anchor", required=True)


def check_stage_v048(r, c, w):
    """Rule 115 (from v0.48, §3.3.3): what the hypothesis a claim tests rests on. (Rule 114, a claim's own `stage`, was
    withdrawn before release: the stage is the question's, in `study.exploration.stages`.)"""
    hyp = c.get("hypothesis")
    if not isinstance(hyp, dict) or "basis" not in hyp:
        return
    b = hyp.get("basis")
    if not isinstance(b, dict):
        r.err("115", f"{w}.hypothesis.basis", "an object {kind, ref, text}: what the hypothesis rests on")
        return
    for f in b:
        if f not in ("kind", "ref", "text"):
            r.err("115", f"{w}.hypothesis.basis.{f}", "not a field of basis (kind, ref, text)")
    check_enum(r, "115", f"{w}.hypothesis.basis.kind", b.get("kind"), "basis", required=True)
    for f in ("ref", "text"):
        if f in b and not (isinstance(b[f], str) and b[f].strip()):
            r.err("115", f"{w}.hypothesis.basis.{f}", "non-empty text")
    if b.get("kind") == "other" and not (isinstance(b.get("text"), str) and b["text"].strip()):
        r.err("115", f"{w}.hypothesis.basis.text", "a basis of kind other says in words what the hypothesis rests on")
    if b.get("kind") == "review" and "ref" in b:
        r.err("115", f"{w}.hypothesis.basis.ref", "a basis of kind review names no comment: the review comment the "
                                                  "test answers is named once, in the test's addresses (§3.3.3)")


def check_stages(r, exp):
    """Rule 116 (from v0.48, §3.1.1): the study's questions, each with the stage it is in and since when (a question
    of a record begun before lab record v0.25 has none)."""
    if "stages" not in exp:
        return
    stages = exp.get("stages")
    if not isinstance(stages, list) or not stages:
        r.err("116", "study.exploration.stages", "a non-empty list of {question, stage, since, since_anchor}, one "
                                                 "per question of the study")
        return
    seen = set()
    for i, x in enumerate(stages):
        w = f"study.exploration.stages[{i}]"
        if not isinstance(x, dict):
            r.err("116", w, "an object {question, stage, since, since_anchor}")
            continue
        for f in x:
            if f not in ("question", "stage", "since", "since_anchor"):
                r.err("116", f"{w}.{f}", "not a field of a stage (question, stage, since, since_anchor)")
        q = x.get("question")
        if not (isinstance(q, str) and q.strip()):
            r.err("116", f"{w}.question", "the question's lab-record ID")
        elif q in seen:
            r.err("116", f"{w}.question", f"{q} is listed twice")
        else:
            seen.add(q)
        if not any(f in x for f in ("stage", "since", "since_anchor")):
            continue                    # a question of a record begun before lab record v0.25, which has no stage
        check_enum(r, "116", f"{w}.stage", x.get("stage"), "stage", required=True)
        if not (isinstance(x.get("since"), str) and DATETIME_RE.match(x["since"])):
            r.err("116", f"{w}.since", "when the question entered its stage (ISO 8601, UTC)")
        if x.get("stage") == "confirmation" or "since_anchor" in x:
            check_enum(r, "116", f"{w}.since_anchor", x.get("since_anchor"), "anchor", required=True)


ESTIMATE_FIELDS = {"estimands", "not_obtained", "runs", "lab_plan", "registration", "flags"}


def check_estimate(r, c, w, by_id):
    """Rule 95: a planned estimate carries the estimands its plan fixed and names the plan, its time and the time's
    anchor; it has no hypothesis and no test (§3.3.3). Its estimands bind under rule 96 (check_estimate_bindings)."""
    est = c.get("estimate")
    for f in ("hypothesis", "test"):
        if f in c:
            r.err("117" if f == "test" else "95", f"{w}.{f}",
                  "a planned estimate tests no hypothesis: nothing is supported or refuted. A plan that fixed a rule "
                  "for deciding was a test, and the claim is confirmatory: give test or estimate, not both")
    if not isinstance(est, dict):
        r.err("95", f"{w}.estimate", "required for a planned estimate: {estimands, runs, lab_plan or registration}")
        est = {}
    for f in sorted(set(est) - ESTIMATE_FIELDS):
        r.err("95", f"{w}.estimate.{f}", f"not a field of estimate ({', '.join(sorted(ESTIMATE_FIELDS))})")
    estimands = est.get("estimands")
    if not isinstance(estimands, dict) or not estimands:
        r.err("95", f"{w}.estimate.estimands", "a non-empty object {name: {variable, conditions, statistic, field, "
                                               "run}}: the values the plan fixed")
        estimands = {}
    for name, q in estimands.items():
        if not isinstance(q, dict) or not isinstance(q.get("variable"), str) or not q["variable"].strip():
            r.err("96", f"{w}.estimate.estimands.{name}", "an object with the variable of the observation it binds, "
                                                          "and optionally conditions, statistic, field and run")
            continue
        for f in sorted(set(q) - {"variable", "conditions", "statistic", "field", "run", "table"}):
            r.err("96", f"{w}.estimate.estimands.{name}.{f}", "an estimand has variable, conditions, statistic, "
                                                              "field, run and table")
        if "table" in q and not isinstance(q["table"], bool):
            r.err("96", f"{w}.estimate.estimands.{name}.table", "true for a table estimand (it binds every "
                                                                "observation with its variable and conditions), "
                                                                "or false")
        if q.get("field", "value") not in QUANTITY_FIELDS:
            r.err("96", f"{w}.estimate.estimands.{name}.field", f"one of {', '.join(QUANTITY_FIELDS)}")
        if "conditions" in q and not isinstance(q["conditions"], dict):
            r.err("96", f"{w}.estimate.estimands.{name}.conditions", "an object {key: value}")
    missing = est.get("not_obtained")
    if missing is not None and (not isinstance(missing, list) or
                                not all(isinstance(m, str) and m in estimands for m in missing)):
        r.err("95", f"{w}.estimate.not_obtained", "a list of names of the estimate's estimands")
    runs = est.get("runs")
    if runs is not None and (not isinstance(runs, int) or isinstance(runs, bool) or runs < 1):
        r.err("95", f"{w}.estimate.runs", "a positive integer: how many runs gave the estimate")
    if "flags" in est and not isinstance(est["flags"], list):
        r.err("95", f"{w}.estimate.flags", "a list of test flags (§3.3.3)")
    for i, f in enumerate(as_list(est.get("flags"))):
        check_enum(r, "95", f"{w}.estimate.flags[{i}]", f, "test_flag", required=True)
    reg = est.get("registration")
    if not est.get("lab_plan") and not reg:
        r.err("95", f"{w}.estimate", "a planned estimate names the plan that fixed it: lab_plan (a lab-record plan) "
                                     "or registration (the ID of the registration in references); an estimate with "
                                     "neither is exploratory")
    if est.get("lab_plan") is not None and not (isinstance(est["lab_plan"], str) and est["lab_plan"].strip()):
        r.err("95", f"{w}.estimate.lab_plan", "the plan's lab-record ID")
    if reg is not None and (not isinstance(reg, str) or by_id(reg, "references") is None):
        r.err("95", f"{w}.estimate.registration", f"the ID of the registration in references (B1, B2, …), not "
                                                  f"{reg!r}: list the registration there with its identifier (§3.13)")
    check_enum(r, "95", f"{w}.planned_at_anchor", c.get("planned_at_anchor"), "anchor", required=True)
    if c.get("planned_at_anchor") == "registry" and not reg:
        r.err("95", f"{w}.planned_at_anchor", "registry: the date a registry records for the registration the "
                                              "estimate names; give estimate.registration")
    if not c.get("planned_at") and not (c.get("planned_at_anchor") == "registry" and reg):
        r.err("95", f"{w}.planned_at", "required for planned estimates: when the plan was recorded, unless it names "
                                       "its registration and the anchor is registry")


def _matches(hits):
    """The observations an estimand matches, for a message: one by name, several by count and the first few."""
    where = sorted({h["where"] for h in hits})
    if len(where) == 1:
        return where[0]
    return f"{len(where)} observations ({', '.join(where[:3])}{', …' if len(where) > 3 else ''})"


def check_estimate_bindings(r, claims, evidence_by_id):
    """Rule 96: each estimand of a planned estimate binds exactly one observation of the evidence the claim's
    support names, with a number at its field; a table estimand binds at least one, each with a number at its field;
    an estimand listed in not_obtained binds none (§3.3.3)."""
    for cid, c in claims.items():
        est = c.get("estimate")
        if c.get("planning") != "confirmatory" or not isinstance(est, dict) \
                or not isinstance(est.get("estimands"), dict):
            continue
        w = f"claims:{cid}.estimate.estimands"
        absent = {m for m in as_list(est.get("not_obtained")) if isinstance(m, str)}
        evs = [as_dict(evidence_by_id.get(s.get("evidence"))) for s in (as_dict(x) for x in as_list(c.get("support")))
               if isinstance(s.get("evidence"), str) and s.get("evidence") in evidence_by_id]
        where = ", ".join(e.get("id", "?") for e in evs) or "no evidence"
        for name, q in est["estimands"].items():
            if not isinstance(q, dict) or not isinstance(q.get("variable"), str):
                continue                                         # malformed: check_estimate says so
            hits = []
            for e in evs:
                hits += bind_quantity(q, bindable(e), [x for x in as_list(e.get("lab_runs")) if isinstance(x, str)])
            if name in absent:
                if hits:
                    r.err("96", f"{w}.{name}", f"listed in not_obtained, but matches "
                                               f"{_matches(hits)}: remove it from not_obtained, or correct the "
                                               f"estimand")
                continue
            if q.get("table") is True:
                if not hits:
                    r.err("96", f"{w}.{name}", f"a table estimand binds no observation of {where}: it names the "
                                               f"variable {q['variable']!r} with the conditions "
                                               f"{json.dumps(as_dict(q.get('conditions')), ensure_ascii=False)}, "
                                               f"which no result or table cell has")
                bad = [h["where"] for h in hits if not h.get("unread")
                       and not rule_number(read_field(h["observation"], q.get("field") or "value"))]
                if bad:
                    r.err("96", f"{w}.{name}", f"a table estimand binds {', '.join(bad[:5])}"
                                               f"{' and others' if len(bad) > 5 else ''}, which have no number at "
                                               f"{q.get('field') or 'value'}")
                continue
            if any(h.get("unread") for h in hits):
                continue                                         # held in a file not at hand (from v0.51 it may be
                                                                 # bound, §3.4): checked where the file is
            if len(hits) > 1:
                r.err("96", f"{w}.{name}", f"binds {_matches(hits)}, not exactly one: give the conditions that "
                                           f"tell them apart, or, if the plan fixed all of them as a grid of "
                                           f"values to estimate, mark it a table estimand (\"table\": true)")
            elif not hits:
                r.err("96", f"{w}.{name}", f"binds no observation of {where}: it names the variable "
                                           f"{q['variable']!r} with the conditions "
                                           f"{json.dumps(as_dict(q.get('conditions')), ensure_ascii=False)}, which no "
                                           f"result or table cell has. Bind it to the result or table cell its value "
                                           f"is in; if the planned runs did not give it, list it in not_obtained and "
                                           f"say so in the statement")
            elif not rule_number(read_field(hits[0]["observation"], q.get("field") or "value")):
                r.err("96", f"{w}.{name}", f"binds {hits[0]['where']}, which has no number at "
                                           f"{q.get('field') or 'value'}")


def check_test(r, test, w):
    """Rule 47: a confirmatory claim carries the decision rule it was planned with."""
    if not isinstance(test, dict):
        r.err("47", w, "required for confirmatory claims: the decision rule fixed before the test")
        return
    fw = test.get("framework")
    check_enum(r, "47", f"{w}.framework", fw, "framework", required=True)
    for outcome in ("supported", "not_supported"):
        if not isinstance(test.get(outcome), str) or not test[outcome].strip():
            r.err("47", f"{w}.{outcome}", "the rule for this outcome is required")
    params = test.get("parameters") if isinstance(test.get("parameters"), dict) else {}
    for key in TEST_PARAMETERS.get(_h(fw), ()):
        if params.get(key) in (None, ""):
            r.err("47", f"{w}.parameters.{key}", f"required by the {fw} framework")
    check_enum(r, "47", f"{w}.verdict", test.get("verdict"), "verdict", required=True)
    for i, f in enumerate(as_list(test.get("flags"))):
        if f in ("coded_before_plan", "codebook_changed_after_plan"):
            r.err("47", f"{w}.flags[{i}]", f"{f} is a flag of the qualitative extension since v0.38: "
                                           f"ext.qualitative.test_flags on the claim (`claimset migrate` moves it)")
            continue
        check_enum(r, "47", f"{w}.flags[{i}]", f, "test_flag", required=True)
    if test.get("verdict") == "computed" and not test.get("quantities"):
        r.err("47", f"{w}.quantities", "a computed verdict needs the quantities the rules were evaluated on")
    quantities = test.get("quantities")
    if quantities is not None and not isinstance(quantities, dict):
        r.err("47", f"{w}.quantities", "an object {name: {variable, conditions, field, run}}")
    for name, q in (quantities.items() if isinstance(quantities, dict) else []):
        if not isinstance(q, dict):
            r.err("47", f"{w}.quantities.{name}", "an object {variable, conditions, field, run}")
        elif "quantity" in q:
            r.err("47", f"{w}.quantities.{name}.quantity", "renamed in v0.38: the result a quantity binds is named "
                                                          "by its variable (`claimset migrate` renames it)")
        elif "count" in q:
            r.err("47", f"{w}.quantities.{name}.count", "a count over codings is in the qualitative extension "
                                                       "since v0.38: ext.qualitative.counts on the claim, and the "
                                                       "quantity binds its variable \"count: <name>\"")
        elif not isinstance(q.get("variable"), str) or not q["variable"].strip():
            r.err("47", f"{w}.quantities.{name}.variable", "the variable of the result the quantity binds")
        elif q.get("field", "value") not in QUANTITY_FIELDS:
            r.err("47", f"{w}.quantities.{name}.field", f"one of {', '.join(QUANTITY_FIELDS)}")
    if "addresses" in test:
        if not isinstance(test["addresses"], list) or not test["addresses"]:
            r.err("59", f"{w}.addresses", "a non-empty list of review comments' global IDs")
        for a in as_list(test.get("addresses")):
            if not (isinstance(a, str) and COMMENT_ID_RE.match(a)):
                r.err("59", f"{w}.addresses", f"'{a}' is not a review comment's global ID "
                                              f"(<claimset>@v<n>/RV<k>.c<m>)")


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _level_ok(x):
    return _is_number(x) and 0 < x < 1


LIMIT_FIELDS = {"bound", "limit", "level"}
RANGE_FIELDS = {"min", "max", "level"}


def limit_ok(v):
    """A limit {bound, limit, level} (§3.4): the value is known only to lie below (bound upper) or above (bound
    lower) the number `limit`; `level` the confidence of a statistical limit."""
    return (set(v) <= LIMIT_FIELDS and v.get("bound") in ("upper", "lower") and _is_number(v.get("limit"))
            and ("level" not in v or _level_ok(v["level"])))


def range_ok(v):
    """A range {min, max, level} (§3.4): the value spans min to max."""
    return (set(v) <= RANGE_FIELDS and _is_number(v.get("min")) and _is_number(v.get("max"))
            and v["min"] <= v["max"] and ("level" not in v or _level_ok(v["level"])))


def value_ok(v):
    """A value of an observation (rule 66): a number, a non-empty string (a category: a definition ID or a code),
    a boolean, an excerpt {text, locator, language, translation}, a limit {bound, limit, level} or a range
    {min, max, level} (the last two from v0.39)."""
    if isinstance(v, bool) or _is_number(v):
        return True
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, dict) and "bound" in v:
        return limit_ok(v)
    if isinstance(v, dict) and ("min" in v or "max" in v):
        return range_ok(v)
    if isinstance(v, dict):
        loc = v.get("locator")
        return (set(v) <= EXCERPT_FIELDS and isinstance(v.get("text"), str) and v["text"].strip() != ""
                and (isinstance(loc, str) and loc.strip() != "" or isinstance(loc, dict))
                and all(isinstance(v[k], str) for k in v if k != "locator"))
    return False


#: What an observation measures besides its variable: the fields a lab record's result carries (lab record §5.10).
OBSERVATION_MEASURES = ("value", "unit", "interval", "uncertainty", "statistic", "approximate", "conditions")
#: Where a test quantity reads a result from (§3.3.3, `field`).
QUANTITY_FIELDS = ("value", "value.limit", "value.min", "value.max", "interval.lower", "interval.upper") + tuple(
    f"uncertainty.{k}" for k in sorted(ENUM["uncertainty_kind"]))
INTERVAL_FIELDS = {"level", "lower", "upper", "kind"}
UNCERTAINTY_FIELDS = {"kind", "value", "plus", "minus", "level", "label"}


def measure_problems(obj, number, parts=("interval", "uncertainty")):
    """Rule 82: the interval and the uncertainty of an observation whose value is `number`, as (field, message)."""
    out = []
    iv = obj.get("interval") if "interval" in parts else None
    if iv is not None:
        if not isinstance(iv, dict):
            out.append(("interval", "{level, lower, upper, kind}"))
        else:
            extra = sorted(set(iv) - INTERVAL_FIELDS)
            if extra:
                out.append(("interval", f"only level, lower, upper and kind; not {', '.join(extra)}"))
            if not (_is_number(iv.get("lower")) and _is_number(iv.get("upper")) and iv["lower"] <= iv["upper"]):
                out.append(("interval", "lower and upper are numbers, lower <= upper"))
            if "level" in iv and not _level_ok(iv["level"]):
                out.append(("interval.level", "the coverage as a fraction between 0 and 1: 0.95"))
            if "kind" in iv and _h(iv["kind"]) not in ENUM["interval_kind"]:
                out.append(("interval.kind", f"one of {', '.join(sorted(ENUM['interval_kind']))}"))
    unc = obj.get("uncertainty") if "uncertainty" in parts else None
    if unc is not None:
        if not isinstance(unc, list) or not unc:
            out.append(("uncertainty", "a non-empty list of components {kind, value} or {kind, plus, minus}"))
            unc = []
        seen = set()
        for i, u in enumerate(unc):
            uw = f"uncertainty[{i}]"
            if not isinstance(u, dict):
                out.append((uw, "{kind, value} or {kind, plus, minus}"))
                continue
            extra = sorted(set(u) - UNCERTAINTY_FIELDS)
            if extra:
                out.append((uw, f"only kind, value, plus, minus, level and label; not {', '.join(extra)}"))
            if u.get("kind") not in ENUM["uncertainty_kind"]:
                out.append((f"{uw}.kind", f"one of {', '.join(sorted(ENUM['uncertainty_kind']))}"))
            sym = "value" in u
            asym = "plus" in u or "minus" in u
            nonneg = lambda x: _is_number(x) and x >= 0   # noqa: E731
            if sym == asym or (sym and not nonneg(u["value"])) or \
                    (asym and not (nonneg(u.get("plus")) and nonneg(u.get("minus")))):
                out.append((uw, "either value (a symmetric uncertainty, ±) or plus and minus (an asymmetric one), "
                                "each a non-negative number in the observation's unit"))
            if "level" in u and not _level_ok(u["level"]):
                out.append((f"{uw}.level", "the coverage as a fraction between 0 and 1, when not one standard "
                                           "deviation"))
            if "label" in u and not (isinstance(u["label"], str) and u["label"].strip()):
                out.append((f"{uw}.label", "the source of this component, as text"))
            key = (u.get("kind"), u.get("label"))
            if key in seen:
                out.append((uw, "two components of the same kind need different labels (their sources)"))
            seen.add(key)
    if (iv is not None or unc is not None) and not _is_number(number):
        out.append(("interval" if iv is not None else "uncertainty", "an interval or uncertainty belongs to a "
                                                                      "numeric value"))
    return out


RECORD_FIELDS = {"kind", "artefact", "description"}


def check_records(r, e, w, by_id):
    """Rule 89 and warnings 8 and 37: evidence of profile observation names what was recorded (an image, a spectrum,
    a structure, a specimen, a recording), each in the artefact that holds it, and says what was seen as results."""
    recs = e.get("records")
    if not isinstance(recs, list) or not recs:
        r.err("89", f"{w}.records", "observation evidence lists what was recorded: a non-empty list of "
                                   "{kind, artefact, description}")
        recs = []
    for i, x in enumerate(recs):
        rw = f"{w}.records[{i}]"
        if not isinstance(x, dict):
            r.err("89", rw, "{kind, artefact, description}")
            continue
        extra = sorted(set(x) - RECORD_FIELDS)
        if extra:
            r.err("89", rw, f"only kind, artefact and description; not {', '.join(extra)}")
        check_enum(r, "89", f"{rw}.kind", x.get("kind"), "record_kind", required=True)
        if "description" in x and not (isinstance(x["description"], str) and x["description"].strip()):
            r.err("89", f"{rw}.description", "what the record shows, as text")
        if "artefact" in x:
            if not isinstance(x["artefact"], str) or by_id(x["artefact"], "artefacts") is None:
                r.err("89", f"{rw}.artefact", f"the ID of the artefact holding the record (a figure, the original "
                                              f"file), not {json.dumps(x['artefact'])}")
        else:
            r.warn("W37", rw, "name the artefact that holds the record: the figure that shows it and, better, the "
                              "original file (an uncropped blot, the spectrum's raw data)")
    if not as_list(e.get("results")) and not as_list(e.get("tables")):
        r.warn("W8", w, "no results: record what the observation showed as results (a band present, a peak at "
                        "7.26 ppm, a diameter of 42 µas)")


# Rule 87: the parameters each statistic takes, besides `name` and `label` (§3.4).
STATISTIC_PARAMS = {"mean": {"kind", "trim"}, "quantile": {"probability"}, "expectile": {"probability"},
                    "moment": {"order", "central"}, "kurtosis": {"excess"}}


def statistic_name(st):
    """The name of a statistic given as a name or as {name, ...}; None when it is neither."""
    if isinstance(st, str):
        return st
    if isinstance(st, dict) and isinstance(st.get("name"), str):
        return st["name"]
    return None


def _statistic_problem(st):
    """Why a statistic is malformed (rule 87), or None."""
    name = statistic_name(st)
    if name not in ENUM["statistic"]:
        return (f"a name from the list ({', '.join(sorted(ENUM['statistic']))}) or {{name, ...}} with its "
                f"parameters; a geometric mean is {{\"name\": \"mean\", \"kind\": \"geometric\"}}, and the variable "
                f"and conditions say more (\"Cohen's d\", \"MMRM\")")
    if isinstance(st, str):
        return "a label naming the statistic: {\"name\": \"other\", \"label\": ...}" if name == "other" else None
    allowed = STATISTIC_PARAMS.get(name, set()) | {"name", "label"}
    extra = sorted(set(st) - allowed)
    if extra:
        takes = ", ".join(sorted(allowed - {"name"}))
        return f"{name} takes only {takes}, not {', '.join(extra)}"
    if "label" in st and not (isinstance(st["label"], str) and st["label"].strip()):
        return "label: the statistic's name in words"
    if name == "other" and "label" not in st:
        return "other needs a label naming the statistic"
    if name == "mean":
        kind = st.get("kind", "arithmetic")
        if _h(kind) not in ENUM["mean_kind"]:
            return f"kind: one of {', '.join(sorted(ENUM['mean_kind']))}"
        if "trim" in st:
            if kind not in ("trimmed", "winsorised"):
                return "trim only with kind trimmed or winsorised"
            if not (_is_number(st["trim"]) and 0 < st["trim"] < 0.5):
                return "trim: the fraction cut or winsorised in each tail, above 0 and below 0.5"
    if name in ("quantile", "expectile"):
        p = st.get("probability")
        if not (_is_number(p) and 0 < p < 1):
            return f"{name} needs probability, a number above 0 and below 1"
    if name == "moment":
        o = st.get("order")
        if not (isinstance(o, int) and not isinstance(o, bool) and o >= 1):
            return "moment needs order, a whole number of at least 1"
        if "central" in st and not isinstance(st["central"], bool):
            return "central: true or false"
    if name == "kurtosis" and "excess" in st and not isinstance(st["excess"], bool):
        return "excess: true or false"
    return None


def statistic_problems(obj):
    """Rule 87: what kind of statistic an observation (or a table column or row) is, and whether the source gives
    it only approximately, as (field, message)."""
    out = []
    if "statistic" in obj:
        problem = _statistic_problem(obj["statistic"])
        if problem:
            out.append(("statistic", problem))
    if "approximate" in obj and obj["approximate"] is not True:
        out.append(("approximate", "true when the source gives the value only approximately ('about', 'roughly', "
                                   "'~'); leave it out otherwise"))
    return out


def warn_other_statistic(r, where, obj):
    """Warning 38: a statistic named other."""
    if statistic_name(obj.get("statistic")) == "other":
        r.warn("W38", f"{where}.statistic", "a statistic named other: check whether a name in the list fits with "
                                            "its parameters (a geometric mean is a mean of kind geometric, a "
                                            "percentile a quantile)")


def _coord_ok(k, v):
    return isinstance(k, str) and k.strip() and (isinstance(v, bool) or _is_number(v)
                                                 or (isinstance(v, str) and v.strip()))


LOCATOR_FIELDS = {"artefact", "start", "end", "lab_event"}
LAB_EVENT_RE = re.compile(rf"^(?:{LAB_LOG_PREFIX}\.)?[A-Z]{{2}}\d+$")


def check_locator(r, w, loc, ref):
    """Rule 78: a structured excerpt locator {artefact, start, end, lab_event}."""
    extra = sorted(set(loc) - LOCATOR_FIELDS)
    if extra:
        r.err("78", w, f"a structured locator has only artefact, start, end and lab_event, not {', '.join(extra)}")
    ref("78", f"{w}.artefact", loc.get("artefact"), "artefacts")
    start, end = loc.get("start"), loc.get("end")
    if not (isinstance(start, int) and not isinstance(start, bool) and isinstance(end, int)
            and not isinstance(end, bool) and 0 <= start < end):
        r.err("78", w, "start and end are the excerpt's character positions in the artefact's text, 0 <= start < end")
    if "lab_event" in loc and not (isinstance(loc["lab_event"], str) and LAB_EVENT_RE.match(loc["lab_event"])):
        r.err("78", f"{w}.lab_event", "a lab record event ID (CD3, AC2.CD3)")


def check_result(r, rw, rs, ref):
    """Rule 66: one result entry (an observation)."""
    if "quantity" in rs:
        r.err("66", f"{rw}.quantity", "renamed in v0.32: what is observed is the result's variable "
                                      "(`claimset migrate` renames it)")
    if not isinstance(rs.get("variable"), str) or not rs["variable"].strip():
        r.err("66", rw, "missing variable: what is observed (a definition ID or text)")
    if isinstance(rs.get("value"), dict) and "gloss" in rs["value"]:
        r.err("66", f"{rw}.value.gloss", "an excerpt's gloss is in the linguistics extension since v0.38: "
                                         "ext.linguistics.gloss on the result (`claimset migrate` moves it)")
    elif not value_ok(rs.get("value")):
        r.err("66", f"{rw}.value", "a number, a category, a boolean, an excerpt {text, locator}, a limit {bound: "
                                   "upper or lower, limit, level} or a range {min, max, level} with min <= max")
    elif isinstance(rs.get("value"), dict) and isinstance(rs["value"].get("locator"), dict):
        check_locator(r, f"{rw}.value.locator", rs["value"]["locator"], ref)
    if "unit" in rs and rs["unit"] is not None and not (isinstance(rs["unit"], str) and rs["unit"].strip()):
        r.err("66", f"{rw}.unit", "a UCUM code or text")
    if "n" in rs and not (isinstance(rs["n"], int) and not isinstance(rs["n"], bool) and rs["n"] >= 0):
        r.err("66", f"{rw}.n", "a non-negative integer")
    for fld, msg in statistic_problems(rs):
        r.err("87", f"{rw}.{fld}", msg)
    warn_other_statistic(r, rw, rs)
    if "interval" in rs and not isinstance(rs["interval"], dict):
        r.err("66", f"{rw}.interval", "{level, lower, upper}")
    else:
        for fld, msg in measure_problems(rs, rs.get("value")):
            r.err("82", f"{rw}.{fld}", msg)
    conds = rs.get("conditions")
    if conds is not None and (not isinstance(conds, dict) or not all(_coord_ok(k, v) for k, v in conds.items())):
        r.err("66", f"{rw}.conditions", "an object of dimension: value, each a definition ID, text, number or boolean")
    rf = rs.get("read_from")
    if rf is not None:
        rf = as_dict(rf)
        a = ref("66", f"{rw}.read_from.artefact", rf.get("artefact"), "artefacts")
        if a is not None and a.get("kind") not in ("figure", "recording"):
            r.err("66", f"{rw}.read_from", "values are read from a figure or a recording")
        if rf.get("precision") in (None, ""):
            r.err("66", f"{rw}.read_from", "give the precision of the reading")


#: The field of a table held in a file (§3.4) that marks its rows as read from the file, never written to a file.
FILE_ROWS = "\x00rows from file"

#: The parts of an observation a table column may hold beside the column of its values (§3.4, *Parts of an
#: observation in a table*, from v0.51): named as a test's quantity names them (§3.3.3), and `n`.
COLUMN_FIELDS = ("interval.lower", "interval.upper", "n") + tuple(
    f"uncertainty.{k}" for k in sorted(ENUM["uncertainty_kind"]))
#: Rule 131 (§3.4, from v0.51): at most this many result entries of one evidence object that a table can hold.
#: Rule 132 (§3.4, from v0.51): a table that holds its rows itself has at most this many.
MAX_INLINE_ROWS = 10
#: Warning 80 (§2.5, from v0.51): a claimset file larger than this, in bytes of compact JSON without entry.changes.
MAX_FILE_BYTES = 1_000_000


def _column_key(c):
    """What a column with `field` shares with its value column (§3.4): its variable, conditions and statistic."""
    c = c if isinstance(c, dict) else {"variable": c}
    return json.dumps([c.get("variable"), as_dict(c.get("conditions")), _statistic_key(c.get("statistic"))],
                      sort_keys=True, ensure_ascii=False, default=str)


def column_parts(t):
    """{index of a column with `field`: (index of its value column or None, field)} for a table (§3.4, from v0.51).
    A column with `field` holds a part of the observation whose value is in its value column: the column with the
    same variable, conditions and statistic and no `field`."""
    cols = as_list(as_dict(t).get("columns"))
    values = {}
    for i, c in enumerate(cols):
        if not (isinstance(c, dict) and "field" in c):
            values.setdefault(_column_key(c), i)
    return {i: (values.get(_column_key(c)), c["field"]) for i, c in enumerate(cols)
            if isinstance(c, dict) and "field" in c}


def cell_observation(t, row, k, parts=None):
    """The observation a row's cell in value column `k` is (§3.4): its value, with the interval, `n` and uncertainty
    its row holds in the columns whose `field` names them (from v0.51). `parts`: column_parts(t), if known."""
    parts = column_parts(t) if parts is None else parts
    cols, vals = as_list(as_dict(t).get("columns")), as_list(as_dict(row).get("values"))
    obs = {"value": vals[k] if k < len(vals) else None}
    for j, (of, field) in parts.items():
        if of != k or j >= len(vals) or vals[j] is None:
            continue
        part, _, key = str(field).partition(".")
        if part == "interval":
            obs.setdefault("interval", dict(as_dict(as_dict(cols[k]).get("interval")) if k < len(cols) else {}))
            obs["interval"][key] = vals[j]
        elif part == "uncertainty":
            obs.setdefault("uncertainty", []).append({"kind": key, "value": vals[j]})
        elif field == "n":
            obs["n"] = vals[j]
    return obs


def table_can_hold(rs):
    """Whether a table can hold a result entry (rule 131, §3.4, from v0.51): its value a number, a category or a
    boolean; no read_from, no ext; its interval, if any, with its level and kind; its uncertainty, if any, at most
    one symmetric component of each kind, with no label and no level."""
    rs = as_dict(rs)
    v = rs.get("value")
    if not isinstance(v, (bool, int, float, str)) or "read_from" in rs or "ext" in rs:
        return False
    iv = rs.get("interval")
    if iv is not None and not (isinstance(iv, dict) and _is_number(iv.get("lower")) and _is_number(iv.get("upper"))
                               and _is_number(iv.get("level")) and 0 < iv["level"] < 1
                               and iv.get("kind") in ("confidence", "credible", "prediction")):
        return False
    comps = rs.get("uncertainty")
    if comps is None:
        return True
    if not isinstance(comps, list):
        return False
    kinds = [as_dict(u).get("kind") for u in comps]
    return len(set(kinds)) == len(kinds) and all(
        isinstance(u, dict) and set(u) <= {"kind", "value"} and _is_number(u.get("value")) for u in comps)


def file_bytes(doc):
    """The size of a claimset as warning 80 measures it (§2.5, from v0.51): bytes of compact JSON in UTF-8, without
    `entry.changes` (and `paper.changes` before v0.47), which the platform writes."""
    doc = dict(as_dict(doc))
    for k in ("entry", "paper"):
        if isinstance(doc.get(k), dict) and "changes" in doc[k]:
            doc[k] = {f: v for f, v in doc[k].items() if f != "changes"}
    return len(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8"))


def check_file_size(r, doc):
    """Warning 80 (§2.5, from v0.51): the claimset file is larger than 1 MB, entry.changes aside."""
    n = file_bytes(doc)
    if n > MAX_FILE_BYTES:
        r.warn("W80", "$", f"the claimset is {n / 1e6:.1f} MB (compact JSON, entry.changes aside), more than 1 MB: "
                           f"a reader loads it whole. Hold long tables in files, record results as tables, and move "
                           f"data no claim cites into data artefacts (§2.5, §3.4)")


def check_v051_tables(r, w, e):
    """Rules 131 (no result entry a table can hold), 132 (a table of more than ten rows is held in a
    file) and 133 (columns with field) of an evidence object (§3.4, from v0.51)."""
    held = [as_dict(x).get("id") or f"results[{i}]" for i, x in enumerate(as_list(e.get("results")))
            if table_can_hold(x)]
    if held:
        r.err("131", f"{w}.results", f"{len(held)} result entr{'y' if len(held) == 1 else 'ies'} a table can hold "
                                     f"({', '.join(map(str, held[:8]))}{', …' if len(held) > 8 else ''}): a number, "
                                     f"a category or a boolean is a cell of a table, rows the compared units and "
                                     f"columns the variables, each interval, n and uncertainty in a column with "
                                     f"field beside its values' column; a single number is a table of one row "
                                     f"(§3.4; `claimset migrate` does it)")
    for i, t in enumerate(as_list(e.get("tables"))):
        if not isinstance(t, dict):
            continue
        tw = f"{w}.tables:{t.get('id', i)}"
        rows = t.get("rows")
        if isinstance(rows, list) and len(rows) > MAX_INLINE_ROWS and not t.get(FILE_ROWS) and not any(
                isinstance(x, (dict, list)) for row in rows for x in as_list(as_dict(row).get("label"))
                + as_list(as_dict(row).get("values"))):
            r.err("132", f"{tw}.rows", f"{len(rows)} rows: a table of more than {MAX_INLINE_ROWS} rows holds them in "
                                       f"a CSV file of the package, rows_file and n_rows (§3.4, Tables held in a "
                                       f"file; `claimset migrate` writes it)")
        cols = t.get("columns")
        if not isinstance(cols, list):
            continue
        parts = column_parts(t)
        seen = set()
        for j, (of, field) in sorted(parts.items()):
            cw = f"{tw}.columns[{j}]"
            if not isinstance(field, str):
                r.err("133", f"{cw}.field", f"one of {', '.join(COLUMN_FIELDS)}: the part of an observation the "
                                            f"column holds")
                continue
            if field not in COLUMN_FIELDS:
                r.err("133", f"{cw}.field", f"one of {', '.join(COLUMN_FIELDS)}: the part of an observation the "
                                            f"column holds")
            if of is None:
                r.err("133", cw, "a column with field holds a part of the observation whose value is in the column of "
                                 "the same variable, conditions and statistic, with no field; the table has none")
            elif (of, field) in seen:
                r.err("133", f"{cw}.field", f"two columns hold {field} of column {of + 1}")
            seen.add((of, field))
            if isinstance(cols[j], dict) and "interval" in cols[j]:
                r.err("133", f"{cw}.interval", "the interval's level and kind are given on its values' column")
        bounded = {of for of, field in seen if str(field).startswith("interval.")}
        for k, c in enumerate(cols):
            c = as_dict(c)
            cw = f"{tw}.columns[{k}]"
            if "uncertainty" in as_dict(c.get("conditions")):
                r.err("133", f"{cw}.conditions.uncertainty", "from v0.51 a column holding the uncertainty of another "
                                                             "column's values gives field uncertainty.<kind> and the "
                                                             "other column's variable, conditions and statistic "
                                                             "(§3.4; `claimset migrate` converts it)")
            if "field" in c:
                continue
            iv = c.get("interval")
            if k in bounded and not ({"interval.lower", "interval.upper"} <= {f for of, f in seen if of == k}):
                r.err("133", cw, "an interval needs both bounds: columns with field interval.lower and "
                                 "interval.upper")
            if iv is None:
                if k in bounded:
                    r.err("133", f"{cw}.interval", "the level and kind of the interval its bounds' columns hold, "
                                                   "{level, kind}")
            elif k not in bounded:
                r.err("133", f"{cw}.interval", "only on a column whose interval's bounds are columns with field "
                                               "interval.lower and interval.upper")
            elif not (isinstance(iv, dict) and set(iv) <= {"level", "kind"} and _is_number(iv.get("level"))
                      and 0 < iv["level"] < 1 and iv.get("kind") in ("confidence", "credible", "prediction")):
                r.err("133", f"{cw}.interval", "{level, kind}: level a number between 0 and 1, kind one of "
                                               "confidence, credible, prediction")


def _csv_field(x):
    """A field of a table held in a file (§3.4): empty is null, true and false booleans, a number a number, else text."""
    if x == "":
        return None
    if x in ("true", "false"):
        return x == "true"
    if re.fullmatch(r"[+-]?\d+", x):
        return int(x)
    if re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", x):
        return float(x)
    return x


def load_table_files(doc, root):
    """(doc, problems): a copy of `doc` in which each table held in a file (§3.4) whose CSV is under `root` has its
    rows, marked FILE_ROWS, and the problems found reading the files, [(where, message)] (rule 106). `doc` itself is
    returned when no table is held in a file or `root` is None."""
    import copy
    import csv
    if root is None or not isinstance(doc, dict):
        return doc, []
    held = [(e, t) for e in as_list(doc.get("evidence")) if isinstance(e, dict)
            for t in as_list(e.get("tables")) if isinstance(t, dict) and isinstance(t.get("rows_file"), str)]
    if not held:
        return doc, []
    doc = copy.deepcopy(doc)
    arts = {a.get("id"): a for a in as_list(doc.get("artefacts")) if isinstance(a, dict) and isinstance(a.get("id"), str)}
    problems = []
    for e in as_list(doc.get("evidence")):
        for t in as_list(as_dict(e).get("tables")):
            if not isinstance(t, dict) or not isinstance(t.get("rows_file"), str) or "rows" in t:
                continue
            uri = as_dict(arts.get(t["rows_file"])).get("uri")
            if not is_relative_uri(uri):
                continue                                         # check_table_files says so
            path = Path(root) / uri
            if not path.is_file():
                continue                                         # rule 70 for a package; not at hand otherwise
            where = f"evidence:{e.get('id')}.tables:{t.get('id')}"
            try:
                with open(path, newline="", encoding="utf-8") as fh:
                    lines = list(csv.reader(fh))
            except (OSError, UnicodeDecodeError, csv.Error) as exc:
                problems.append((where, f"{uri} cannot be read as CSV ({exc})"))
                continue
            labels, cols = as_list(t.get("row_labels")), as_list(t.get("columns"))
            width = len(labels) + len(cols)
            body = lines[1:] if lines else []
            bad = [k + 2 for k, line in enumerate(body) if len(line) != width]
            if not lines:
                problems.append((where, f"{uri} is empty: it has a header line, then one line per row"))
                continue
            if len(lines[0]) != width or bad:
                problems.append((where, f"{uri} has lines whose number of fields is not {width} (one per row label "
                                        f"and per column): " + ", ".join(
                                            f"line {n}" for n in ([1] if len(lines[0]) != width else []) + bad[:5])))
                continue
            t["rows"] = [{"id": f"r{k + 1}", "label": [_csv_field(x) for x in line[:len(labels)]],
                          "values": [_csv_field(x) for x in line[len(labels):]]} for k, line in enumerate(body)]
            t[FILE_ROWS] = True
    return doc, problems


def _csv_location(uri, published):
    """Where a table held in a file may be (rule 106): a relative path ending in .csv in the package, or, in a
    published file, the https location the platform stored it at (§3.13; erratum of 2026-11-20)."""
    if not isinstance(uri, str) or not uri.lower().split("?")[0].split("#")[0].endswith(".csv"):
        return False
    if is_relative_uri(uri):
        return True
    return bool(published) and uri.startswith("https://")


def check_table_files(r, doc, published=False):
    """Rule 106: a table held in a file names a data artefact whose URI is a relative CSV path (in a published file,
    the location the platform stored it at), and its row count."""
    arts = {a.get("id"): a for a in as_list(doc.get("artefacts")) if isinstance(a, dict) and isinstance(a.get("id"), str)}
    for e in as_list(doc.get("evidence")):
        for t in as_list(as_dict(e).get("tables")):
            if not isinstance(t, dict):
                continue
            tw = f"evidence:{as_dict(e).get('id')}.tables:{t.get('id')}"
            if "rows_file" not in t:
                if "n_rows" in t:
                    r.err("106", f"{tw}.n_rows", "only with rows_file: the number of rows a table held in a file has")
                continue
            if "rows" in t and not t.get(FILE_ROWS):
                r.err("106", tw, "rows or rows_file, not both: a table holds its rows itself or in a file")
            a = arts.get(t["rows_file"]) if isinstance(t.get("rows_file"), str) else None
            if a is None:
                r.err("106", f"{tw}.rows_file", "the ID of the data artefact whose CSV file holds the table's rows")
            elif a.get("kind") != "data" or not _csv_location(a.get("uri"), published):
                r.err("106", f"{tw}.rows_file", f"{t['rows_file']} must be an artefact of kind data whose uri is a "
                                                 f"CSV file of the package (a relative path ending in .csv"
                                                 + ("; in a published file, its https location" if published else "")
                                                 + ")")
            n = t.get("n_rows")
            if not isinstance(n, int) or isinstance(n, bool) or n < 1:
                r.err("106", f"{tw}.n_rows", "a positive integer: the number of rows the file holds")
            elif t.get(FILE_ROWS) and len(as_list(t.get("rows"))) != n:
                r.err("106", f"{tw}.n_rows", f"{n}, but the file holds {len(as_list(t.get('rows')))} rows")


def check_tables(r, w, e, ref):
    """Rule 48: tables, compact forms of observations (spec §3.4)."""
    tables = e.get("tables")
    if tables is None:
        return
    if not isinstance(tables, list):
        r.err("48", f"{w}.tables", "must be a list")
        return
    seen = set()
    for i, t in enumerate(tables):
        tw = f"{w}.tables[{i}]"
        if not isinstance(t, dict):
            r.err("48", tw, "must be an object")
            continue
        tid = t.get("id")
        if not isinstance(tid, str) or not re.match(r"^T\d+$", tid):
            r.err("48", tw, "table id must look like T1, T2, …")
        elif tid in seen:
            r.err("48", tw, f"duplicate table id {tid}")
        else:
            seen.add(tid)
        if not isinstance(t.get("description"), str) or not t.get("description").strip():
            r.err("48", tw, "missing description")
        if "conditions" in t and (not isinstance(t["conditions"], dict)
                                  or not all(_coord_ok(k, v) for k, v in t["conditions"].items())):
            r.err("48", f"{tw}.conditions", "an object of dimension: value")
        labels, cols = t.get("row_labels"), t.get("columns")
        if not isinstance(labels, list) or not all(isinstance(x, str) and x for x in labels):
            r.err("48", f"{tw}.row_labels", "must be a list of dimensions (possibly empty)")
            labels = None

        def col_ok(c):
            if isinstance(c, str):
                return bool(c.strip())
            return (isinstance(c, dict) and set(c) <= {"variable", "conditions", "statistic", "approximate", "field",
                                                       "interval"}
                    and isinstance(c.get("variable"), str)
                    and c["variable"].strip() != "" and isinstance(c.get("conditions", {}), dict)
                    and all(_coord_ok(k, v) for k, v in c.get("conditions", {}).items()))
        if not isinstance(cols, list) or not cols or not all(col_ok(x) for x in cols):
            r.err("48", f"{tw}.columns", "a non-empty list, each a variable or {variable, conditions}")
            cols = None
        elif len({json.dumps(x, sort_keys=True) for x in cols}) != len(cols):
            r.err("48", f"{tw}.columns", "columns must be distinct")
        for i, c in enumerate(cols or []):
            for fld, msg in statistic_problems(as_dict(c)):
                r.err("87", f"{tw}.columns[{i}].{fld}", msg)
            warn_other_statistic(r, f"{tw}.columns[{i}]", as_dict(c))
            # before v0.51 rule 82 checked the kind in a column's condition uncertainty; from v0.51 rule 133
        if cols is not None and "units" in t:
            u = t["units"]
            if not isinstance(u, list) or len(u) != len(cols) or not all(x is None or isinstance(x, str) for x in u):
                r.err("48", f"{tw}.units", "must have one unit (or null) per column")
        rows = t.get("rows")
        if "rows_file" in t and "rows" not in t:
            rows = []                                            # held in a file, not at hand: rule 106
        elif not isinstance(rows, list) or not rows:
            r.err("48", f"{tw}.rows", "must be a non-empty list")
            rows = []
        seen_rows, any_value = set(), False
        for j, row in enumerate(rows):
            rw = f"{tw}.rows[{j}]"
            if not isinstance(row, dict):
                r.err("48", rw, "must be an object")
                continue
            rid = row.get("id")
            if not isinstance(rid, str) or not re.match(r"^r\d+$", rid):
                r.err("48", rw, "row id must look like r1, r2, …")
            elif rid in seen_rows:
                r.err("48", rw, f"duplicate row id {rid}")
            else:
                seen_rows.add(rid)
            lab = row.get("label")
            if labels is not None and (not isinstance(lab, list) or len(lab) != len(labels)
                                       or not all(_coord_ok("x", x) for x in lab)):
                r.err("48", f"{rw}.label", f"must have one entry per row label ({len(labels)})")
            for fld, msg in statistic_problems(row):
                r.err("87", f"{rw}.{fld}", msg)
            warn_other_statistic(r, rw, row)
            if "statistic" in row and any("statistic" in as_dict(c) for c in cols or []):
                r.err("87", f"{rw}.statistic", "a cell's statistic is its row's or its column's, not both: give it "
                                               "on the rows or on the columns")
            vals = row.get("values")
            if cols is not None and (not isinstance(vals, list) or len(vals) != len(cols)):
                r.err("48", f"{rw}.values", f"must have one value per column ({len(cols)})")
            elif isinstance(vals, list):
                for v in vals:
                    if v is None:
                        continue
                    if value_ok(v):
                        any_value = True
                    else:
                        r.err("48", f"{rw}.values", f"'{v}' is not a value (number, category, boolean, excerpt, "
                                                    f"limit or range) or null")
        if rows and not any_value:
            r.err("48", tw, "the table has no value")
        if t.get("artefact"):
            ref("48", f"{tw}.artefact", t["artefact"], "artefacts")
        if "source_spans" in t and not (isinstance(t["source_spans"], list)
                                        and all(isinstance(x, str) and x for x in t["source_spans"])):
            r.err("48", f"{tw}.source_spans", "must be a list of non-empty strings")


def observations(e):
    """Every observation of an evidence object as (where, variable, conditions, value, unit): its results and the
    cells of its tables, each cell with the table's, the row's and the column's conditions (§3.4)."""
    out = []
    for i, rs in enumerate(as_list(e.get("results"))):
        rs = as_dict(rs)
        out.append((f"results[{i}]", rs.get("variable"), as_dict(rs.get("conditions")), rs.get("value"), rs.get("unit")))
    for i, t in enumerate(as_list(e.get("tables"))):
        t = as_dict(t)
        labels = [x for x in as_list(t.get("row_labels")) if isinstance(x, str)]
        cols = as_list(t.get("columns"))
        units = as_list(t.get("units"))
        parts = column_parts(t)                                  # columns with field are parts of observations
        for j, row in enumerate(as_list(t.get("rows"))):
            row = as_dict(row)
            base = dict(as_dict(t.get("conditions")))
            base.update({k: v for k, v in zip(labels, as_list(row.get("label")))})
            for k, (c, v) in enumerate(zip(cols, as_list(row.get("values")))):
                if k in parts:
                    continue
                cond = dict(base)
                var = c if isinstance(c, str) else as_dict(c).get("variable")
                if isinstance(c, dict):
                    cond.update(as_dict(c.get("conditions")))
                out.append((f"tables[{i}].rows[{j}].values[{k}]", var, cond, v,
                            units[k] if k < len(units) else None))
    return out


def inherited_assumptions(c, defs, evid):
    """The assumptions a claim inherits from the terms it rests on (§3.2, Assumptions of a term): those its
    evidence's setup names in the roles cases, procedure, lens and context, and, of the terms studied, only its own
    subject (each member when the subject is a group) when the setup names it; a claim without about inherits
    from every term its setup names. A narrower term passes on the assumptions of its broader terms. `defs` and
    `evid` map IDs to definitions and evidence objects."""
    def members(g, seen=()):
        out = []
        for m in as_list(as_dict(defs.get(g)).get("members")):
            if isinstance(m, str) and m not in seen:
                out += [m] + members(m, seen + (g,))
        return out

    about = c.get("about") if isinstance(c.get("about"), dict) else None
    subject = about.get("subject") if about else None
    subjects = [subject.strip()] + members(subject.strip()) if isinstance(subject, str) else []
    start = []
    for s in as_list(c.get("support")):
        e = evid.get(_h(as_dict(s).get("evidence")))
        for role, ids in as_dict(as_dict(e).get("setup")).items():
            ids = [i for i in as_list(ids) if isinstance(i, str)]
            if about is None or role != "studied":
                start += ids
                continue
            named = set(ids) | {m for g in ids for m in members(g)}
            start += [x for x in subjects if x in named or (members(x) and set(members(x)) <= named)]
    out, seen, stack = [], set(), list(start)
    while stack:
        did = stack.pop(0)
        if did in seen or did not in defs:
            continue
        seen.add(did)
        out += [a for a in as_list(defs[did].get("assumptions")) if isinstance(a, str) and a not in out]
        stack += [b for b in as_list(defs[did].get("broader")) if isinstance(b, str)]
    return out


def read_from_artefacts(coll):
    """Artefacts some observation is read from (§3.4, read_from)."""
    out = set()
    for e in coll["evidence"]:
        for rs in as_list(as_dict(e).get("results")):
            a = as_dict(as_dict(rs).get("read_from")).get("artefact")
            if isinstance(a, str):
                out.add(a)
    return frozenset(out)


def is_relative_uri(u):
    return isinstance(u, str) and u.strip() != "" and not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", u) \
        and not u.startswith("/")


def check_artefact_v032(r, w, a, ref, by_id, coll):
    """Rule 67: figures by function, what a data plot shows, its encoding, and the columns of bulk data."""
    kind = a.get("kind")
    if kind == "figure":
        check_enum(r, "67", f"{w}.function", a.get("function"), "figure_function", required=True)
    elif "function" in a:
        r.err("67", f"{w}.function", "only figures have a function")
    if "shows" in a:
        shows = a["shows"]
        if a.get("function") == "diagram":
            # what a diagram shows is what it explains: definitions, claims and evidence of the claimset (§3.6)
            if not isinstance(shows, list) or not shows:
                r.err("67", f"{w}.shows", "a non-empty list of the definitions, claims and evidence the diagram shows")
            else:
                for x in shows:
                    if not isinstance(x, str) or not any(by_id(x, k) is not None
                                                         for k in ("definitions", "claims", "evidence")):
                        r.err("67", f"{w}.shows", f"'{_h(x) if isinstance(x, str) else x}' is not a definition, a "
                                                  f"claim or an evidence object of this claimset")
        elif a.get("function") != "data_plot":
            r.err("67", f"{w}.shows", "only a data_plot and a diagram say what they show: a data_plot its "
                                      "observations, a diagram the definitions, claims and evidence it explains")
        elif not isinstance(shows, list) or not shows:
            r.err("67", f"{w}.shows", "a non-empty list of result, table or row references, or bulk data artefacts")
        else:
            for x in shows:
                x = str(x)
                if re.match(r"^A\d+$", x):
                    ref("67", f"{w}.shows", x, "artefacts")
                    continue
                m = re.match(r"^(E\d+)\.", x)
                e = by_id(m.group(1), "evidence") if m else None
                if not result_ref_resolves(x, m.group(1) if m else None, e, by_id):
                    r.err("67", f"{w}.shows", f"'{x}' does not resolve to a result, table or row")
    if "encoding" in a:
        enc = a["encoding"]
        if not isinstance(enc, dict) or not set(enc) <= ENCODING_KEYS \
                or not all(isinstance(v, str) and v.strip() for v in enc.values()):
            r.err("67", f"{w}.encoding", f"an object of {', '.join(sorted(ENCODING_KEYS))}, each a definition ID or text")
        else:
            for k, v in enc.items():
                if DEF_ID_RE.match(v):
                    ref("67", f"{w}.encoding.{k}", v, "definitions")
    if "columns" in a:
        cols = a["columns"]
        if kind not in ("data", "table"):
            r.err("67", f"{w}.columns", "columns are given for bulk data (kind data or table)")
        if not isinstance(cols, list) or not cols:
            r.err("67", f"{w}.columns", "a non-empty list of {name, variable or dimension, unit}")
        else:
            for i, c in enumerate(cols):
                c = as_dict(c)
                cw = f"{w}.columns[{i}]"
                if not isinstance(c.get("name"), str) or not c["name"].strip():
                    r.err("67", cw, "missing name")
                if ("variable" in c) == ("dimension" in c):
                    r.err("67", cw, "exactly one of variable and dimension")
                term = c.get("variable", c.get("dimension"))
                if isinstance(term, str) and DEF_ID_RE.match(term):
                    ref("67", cw, term, "definitions")
                elif not (isinstance(term, str) and term.strip()):
                    r.err("67", cw, "the variable or dimension, a definition ID or text")
    if a.get("locator") is not None and not (isinstance(a["locator"], str) and a["locator"].strip()):
        r.err("1", f"{w}.locator", "where in the cited work, as text")


# ---------- Decision rules and what a test's quantities bind (§3.3.3) ----------
# The grammar of a rule and how a quantity binds an observation are the claimset's; the lab record's tool
# (claimset.lab.decision) evaluates its plans with these same functions.

RULE_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
MAX_RULE_LENGTH = 1000
_RULE_BINOPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_RULE_CMPOPS = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
                ast.Eq: operator.eq, ast.NotEq: operator.ne}


class RuleError(ValueError):
    pass


def rule_number(v):
    """A finite number (not a boolean); a huge integer is not one."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False


def _check_rule_node(node, names):
    """Raise RuleError unless every node is allowed and every name is in `names`."""
    if isinstance(node, ast.Expression):
        return _check_rule_node(node.body, names)
    if isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
        for v in node.values:
            _check_rule_node(v, names)
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.Not, ast.USub, ast.UAdd)):
        _check_rule_node(node.operand, names)
    elif isinstance(node, ast.BinOp) and type(node.op) in _RULE_BINOPS:
        _check_rule_node(node.left, names)
        _check_rule_node(node.right, names)
    elif isinstance(node, ast.Compare) and all(type(op) in _RULE_CMPOPS for op in node.ops):
        _check_rule_node(node.left, names)
        for c in node.comparators:
            _check_rule_node(c, names)
    elif isinstance(node, ast.Name):
        if node.id not in names:
            raise RuleError(f"'{node.id}' is not a quantity or numeric parameter of the plan")
    elif isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool) and not rule_number(node.value):
            raise RuleError("a constant is too large")
        if not rule_number(node.value):
            raise RuleError(f"only numbers are allowed as constants, not {node.value!r}")
    elif isinstance(node, ast.Call):
        if not (isinstance(node.func, ast.Name) and node.func.id == "abs" and len(node.args) == 1
                and not node.keywords):
            raise RuleError("the only function allowed is abs(x)")
        _check_rule_node(node.args[0], names)
    else:
        raise RuleError(f"'{type(node).__name__}' is not allowed in a rule")


def parse_rule(expr, names):
    """Parse and check a rule expression (§3.3.3); return its tree. Raise RuleError if it is not allowed."""
    if not isinstance(expr, str) or not expr.strip():
        raise RuleError("the rule is empty")
    if len(expr) > MAX_RULE_LENGTH:
        raise RuleError(f"the rule is longer than {MAX_RULE_LENGTH} characters")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
        raise RuleError(f"not a valid expression ({getattr(exc, 'msg', exc)})") from None
    _check_rule_node(tree, set(names))
    return tree


def eval_rule(node, env):
    """The value of a parsed rule over `env` (quantities and numeric parameters)."""
    if isinstance(node, ast.Expression):
        return eval_rule(node.body, env)
    if isinstance(node, ast.BoolOp):
        vals = [bool(eval_rule(v, env)) for v in node.values]
        return all(vals) if isinstance(node.op, ast.And) else any(vals)
    if isinstance(node, ast.UnaryOp):
        v = eval_rule(node.operand, env)
        return (not v) if isinstance(node.op, ast.Not) else (-v if isinstance(node.op, ast.USub) else +v)
    if isinstance(node, ast.BinOp):
        right = eval_rule(node.right, env)
        if isinstance(node.op, ast.Div) and right == 0:
            raise RuleError("division by zero")
        return _RULE_BINOPS[type(node.op)](eval_rule(node.left, env), right)
    if isinstance(node, ast.Compare):
        left = eval_rule(node.left, env)
        for op, comp in zip(node.ops, node.comparators):
            right = eval_rule(comp, env)
            if not _RULE_CMPOPS[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Call):
        return abs(eval_rule(node.args[0], env))
    raise RuleError(f"'{type(node).__name__}' is not allowed in a rule")


def numeric_parameters(test):
    """A test's parameters that a rule may name: those with a name and a numeric value."""
    params = test.get("parameters") if isinstance(test.get("parameters"), dict) else {}
    return {k: v for k, v in params.items() if isinstance(k, str) and RULE_NAME_RE.match(k) and rule_number(v)}


def rule_outcome(test, values):
    """The outcome a test's rules give on bound `values`: supported, not_supported or inconclusive (both or neither
    hold). Raise RuleError when a rule cannot be evaluated."""
    env = dict(numeric_parameters(test), **values)
    holds = {o: bool(eval_rule(parse_rule(test.get(o), env), env)) for o in ("supported", "not_supported")}
    if holds["supported"] == holds["not_supported"]:
        return "inconclusive"
    return "supported" if holds["supported"] else "not_supported"


def read_field(obs, field):
    """The number a quantity reads from an observation (§3.3.3): its value, the limit or an end of a value that is a
    limit or a range, a bound of its interval, or the value of its one symmetric uncertainty component of a kind;
    None when there is no such number."""
    field = field or "value"
    if field == "value":
        return obs.get("value")
    part, _, key = str(field).partition(".")
    if part == "value":                                       # value.limit, value.min, value.max
        return (obs.get("value") if isinstance(obs.get("value"), dict) else {}).get(key)
    if part == "interval":
        return (obs.get("interval") if isinstance(obs.get("interval"), dict) else {}).get(key)
    if part == "uncertainty":
        comps = [u for u in obs.get("uncertainty") or [] if isinstance(u, dict) and u.get("kind") == key]
        return comps[0].get("value") if len(comps) == 1 else None
    return None


def _statistic_key(st):
    """A statistic in one form, so that "mean" and {"name": "mean"} compare equal."""
    if isinstance(st, str):
        return json.dumps({"name": st}, sort_keys=True)
    if isinstance(st, dict):
        return json.dumps(st, sort_keys=True, ensure_ascii=False)
    return None


def _same(a, b):
    if rule_number(a) and rule_number(b):
        return float(a) == float(b)
    return a == b


def bindable(e):
    """The observations of an evidence object that a test's quantity may bind (§3.3.3): its result entries and the
    cells of its tables, each {where, variable, conditions, statistic, observation}; a cell's conditions are its
    table's, its row's labels and its column's, and its statistic its row's or its column's (§3.4)."""
    out = []
    for i, rs in enumerate(as_list(e.get("results"))):
        rs = as_dict(rs)
        out.append({"where": f"{e.get('id')}.{rs.get('id', f'results[{i}]')}", "variable": rs.get("variable"),
                    "conditions": as_dict(rs.get("conditions")), "statistic": rs.get("statistic"), "observation": rs})
    for t in as_list(e.get("tables")):
        t = as_dict(t)
        labels = [x for x in as_list(t.get("row_labels")) if isinstance(x, str)]
        cols = as_list(t.get("columns"))
        in_file = "rows_file" in t
        parts = column_parts(t)                                  # columns with field are parts, not observations
        if in_file and "rows" not in t:                          # held in a file not at hand: only its columns
            for k, c in enumerate(cols):
                if k in parts:
                    continue
                cond = dict(as_dict(t.get("conditions")))
                if isinstance(c, dict):
                    cond.update(as_dict(c.get("conditions")))
                out.append({"where": f"{e.get('id')}.{t.get('id')}", "variable": c if isinstance(c, str)
                            else as_dict(c).get("variable"), "conditions": cond, "statistic": as_dict(c).get("statistic"),
                            "observation": {}, "in_file": True, "unread": True, "free": set(labels)})
            continue
        for row in as_list(t.get("rows")):
            row = as_dict(row)
            base = dict(as_dict(t.get("conditions")))
            base.update({k: v for k, v in zip(labels, as_list(row.get("label")))})
            for k, (c, v) in enumerate(zip(cols, as_list(row.get("values")))):
                if v is None or k in parts:
                    continue                                    # no value reported, or a part: nothing to bind
                cond = dict(base)
                var = c if isinstance(c, str) else as_dict(c).get("variable")
                if isinstance(c, dict):
                    cond.update(as_dict(c.get("conditions")))
                st = row.get("statistic") if row.get("statistic") is not None else as_dict(c).get("statistic")
                out.append({"where": f"{e.get('id')}.{t.get('id')}.{row.get('id')}", "variable": var,
                            "conditions": cond, "statistic": st,
                            "observation": cell_observation(t, row, k, parts) if parts else {"value": v},
                            "in_file": in_file})
    return out


def bind_quantity(q, observations, lab_runs=()):
    """The observations a quantity binds (§3.3.3): its variable, every condition it gives, and its statistic when it
    gives one; with `run` (the deciding run, 1 for the first), only observations of that run where they say which
    (a condition `run` naming one of `lab_runs`)."""
    want = as_dict(q.get("conditions"))
    stat = _statistic_key(q.get("statistic")) if q.get("statistic") is not None else None
    hits = [o for o in observations if o["variable"] == q.get("variable")
            and all((k in o["conditions"] and _same(o["conditions"][k], v)) or k in o.get("free", ())
                    for k, v in want.items())
            and (stat is None or _statistic_key(o["statistic"]) == stat)]
    run = q.get("run")
    if isinstance(run, int) and not isinstance(run, bool) and 1 <= run <= len(lab_runs) and len(hits) > 1:
        target = lab_runs[run - 1]
        hits = [o for o in hits if "run" not in o["conditions"] or o["conditions"]["run"] == target]
    return hits


def check_test_bindings(r, claims, evidence_by_id, strict):
    """Rule 91 and warning 41: each quantity of a computed test binds exactly one observation of the evidence the
    claim's support names. Rule 92 and warning 42: the rules, evaluated on the bound values, give the claim's
    outcome. `strict`: errors (files of v0.41 and later); otherwise warnings (v0.40, amended 2026-11-11)."""
    def report(rule, warning, where, message, error=True):
        if strict and error:
            r.err(rule, where, message)
        else:
            r.warn(warning, where, message)

    for cid, c in claims.items():
        test = c.get("test")
        if not isinstance(test, dict) or test.get("verdict") != "computed" \
                or not isinstance(test.get("quantities"), dict) or not test["quantities"]:
            continue
        w = f"claims:{cid}.test.quantities"
        outcome = as_dict(c.get("hypothesis")).get("outcome")
        conclusive = outcome in ("supported", "not_supported")
        evs = [as_dict(evidence_by_id.get(s.get("evidence"))) for s in (as_dict(x) for x in as_list(c.get("support")))
               if isinstance(s.get("evidence"), str) and s.get("evidence") in evidence_by_id]
        values, unbound, counted, missing = {}, False, False, []
        for name, q in test["quantities"].items():
            if not isinstance(q, dict) or not isinstance(q.get("variable"), str):
                unbound = True                                   # malformed: rule 47 says so
                continue
            if q["variable"].startswith("count:"):              # a count over codings: the qualitative extension's
                counted = True
                continue
            if q.get("statistic") is not None and _statistic_problem(q["statistic"]):
                report("91", "W41", f"{w}.{name}.statistic", f"a statistic as in §3.4: "
                                                              f"{_statistic_problem(q['statistic'])}")
            hits = []
            for e in evs:
                hits += bind_quantity(q, bindable(e), [x for x in as_list(e.get("lab_runs")) if isinstance(x, str)])
            if any(h.get("unread") for h in hits):
                unbound = True                                   # a table held in a file not at hand (from v0.51
                continue                                         # it may be bound, §3.4): checked where it is
            field = q.get("field") or "value"
            if len(hits) > 1:
                unbound = True
                stats = {_statistic_key(h["statistic"]) for h in hits}
                runs = [x for e in evs for x in as_list(e.get("lab_runs"))]
                hint = (", which differ by statistic: give the quantity the statistic of the one it reads"
                        if len(stats) > 1 and q.get("statistic") is None else
                        ", from different deciding runs: give each a condition run (its lab run ID, a row label in "
                        "a table), which the quantity's run then picks"
                        if q.get("run") is not None and len(runs) > 1 else
                        ": give the conditions that tell them apart")
                report("91", "W41", f"{w}.{name}", f"binds {len(hits)} observations "
                       f"({', '.join(sorted({h['where'] for h in hits}))}), not exactly one{hint}")
            elif not hits:
                unbound = True
                missing.append((name, q))
            else:
                v = read_field(hits[0]["observation"], field)
                if not rule_number(v):
                    unbound = True
                    report("91", "W41", f"{w}.{name}", f"binds {hits[0]['where']}, which has no number at {field}",
                           error=conclusive)
                else:
                    values[name] = v
        if missing:
            name, q = missing[0]
            where = ", ".join(e.get("id", "?") for e in evs) or "no evidence"
            report("91", "W41", w, (
                f"{len(missing)} of {len(test['quantities'])} quantities bind no observation of {where} "
                f"({', '.join(n for n, _ in missing)}); {name}, for one, names the variable {q['variable']!r} with "
                f"the conditions {json.dumps(as_dict(q.get('conditions')), ensure_ascii=False)}, which no result or "
                f"table cell has. "
                + ("A conclusive outcome rests on them: bind each to the result or table cell its value was "
                   "computed from (a cell by its column's variable and its table's, row's and column's conditions)"
                   if conclusive else
                   "An inconclusive outcome may rest on no value (a run that failed); if values were recorded, bind "
                   "each quantity to its result or table cell")), error=conclusive)
        if unbound or counted or outcome not in ("supported", "not_supported", "inconclusive"):
            continue
        try:
            computed = rule_outcome(test, values)
        except (RuleError, TypeError, KeyError) as exc:
            report("92", "W42", f"claims:{cid}.test", f"the rules cannot be evaluated on the bound values: {exc}")
            continue
        if computed != outcome:
            shown = ", ".join(f"{k} = {v:g}" for k, v in values.items())
            report("92", "W42", f"claims:{cid}.hypothesis.outcome",
                   f"the rules give {computed} on the bound values ({shown}), not {outcome}")


def check_v032(r, head, coll, claims, by_id, ids, converted, published):
    """Rules 66 (terms of observations), 68, 69, 70 (published files), 71 (cycles), 72 (cycles), 73, 74;
    warnings 29 and 30 (spec v0.32)."""
    defs = {_h(as_dict(d).get("id")): as_dict(d) for d in coll["definitions"]}

    def members_of(g, seen=()):
        out = set()
        for m in as_list(defs.get(g, {}).get("members")):
            if isinstance(m, str) and m not in seen:
                out |= {m} | members_of(m, seen + (g,))
        return out

    # ----- definitions: part_of, broader, identifiers, assumptions, marks (rules 68, 73) -----
    for did, d in defs.items():
        dw = f"definitions:{did}"
        for link in ("part_of", "broader"):
            if link not in d:
                continue
            lst = d[link]
            if not isinstance(lst, list) or not lst or not all(isinstance(x, str) for x in lst):
                r.err("68", f"{dw}.{link}", "a non-empty list of definition IDs")
                continue
            for x in lst:
                if x == did:
                    r.err("68", f"{dw}.{link}", "a term is not linked to itself")
                elif x not in defs:
                    r.err("68", f"{dw}.{link}", f"{x} does not resolve to a definition")
                elif link == "broader" and d.get("kind") and defs[x].get("kind") \
                        and defs[x]["kind"] != d["kind"]:
                    r.err("68", f"{dw}.broader", f"{x} is of kind {defs[x]['kind']}: a narrower term has the kind of "
                                                 f"its broader term")
        if "identifiers" in d:
            idl = d["identifiers"]
            if not isinstance(idl, list) or not idl or not all(isinstance(x, str) and CURIE_RE.match(x) for x in idl):
                r.err("68", f"{dw}.identifiers", "a non-empty list of compact identifiers prefix:local "
                                                 "(e.g. chebi:15377, ncbitaxon:9606, doi:10.…)")
        if "location" in d:
            loc = d["location"]
            if d.get("kind") != "setting":
                r.err("83", f"{dw}.location", "only a setting has a location")
            if not isinstance(loc, list) or not loc:
                r.err("83", f"{dw}.location", "a non-empty list of points {latitude, longitude, label}")
            else:
                for i, pt in enumerate(loc):
                    pt = pt if isinstance(pt, dict) else {}
                    lat, lon = pt.get("latitude"), pt.get("longitude")
                    if not (set(pt) <= {"latitude", "longitude", "label"} and _is_number(lat) and -90 <= lat <= 90
                            and _is_number(lon) and -180 <= lon <= 180
                            and ("label" not in pt or isinstance(pt["label"], str) and pt["label"].strip())):
                        r.err("83", f"{dw}.location[{i}]", "{latitude, longitude, label}: decimal degrees (WGS 84), "
                                                           "latitude -90 to 90, longitude -180 to 180, label text")
        if "unit" in d:
            if d.get("kind") not in ("variable", "setting"):
                r.err("88", f"{dw}.unit", "only a variable or a setting has a unit: the unit of its values")
            if not (isinstance(d["unit"], str) and d["unit"].strip()):
                r.err("88", f"{dw}.unit", "a UCUM code or text: GeV, Cel, mg/L")
        if "targets" in d:
            tl = d["targets"]
            if d.get("kind") != "intervention":
                r.err("88", f"{dw}.targets", "only an intervention targets something")
            if not isinstance(tl, list) or not tl:
                r.err("88", f"{dw}.targets", "a non-empty list of IDs of what the intervention acts on")
            else:
                for x in tl:
                    if not (isinstance(x, str) and x in defs and defs[x].get("kind") in TARGET_KINDS):
                        r.err("88", f"{dw}.targets", f"{x} is not a definition of kind "
                                                     f"{', '.join(sorted(TARGET_KINDS))}: an intervention targets a "
                                                     f"thing or process the claimset defines")
        if "measures" in d:
            ml = d["measures"]
            if d.get("kind") != "variable":
                r.err("83", f"{dw}.measures", "only a variable measures a construct")
            if not isinstance(ml, list) or not ml:
                r.err("83", f"{dw}.measures", "a non-empty list of IDs of concepts")
            else:
                for x in ml:
                    if not (isinstance(x, str) and x in defs and defs[x].get("kind") == "concept"):
                        r.err("83", f"{dw}.measures", f"{x} is not a definition of kind concept: a variable measures "
                                                      f"a construct the claimset defines as a concept")
        if "assumptions" in d:
            al = d["assumptions"]
            if not isinstance(al, list) or not al:
                r.err("73", f"{dw}.assumptions", "a non-empty list of assumption claim IDs")
            else:
                for x in al:
                    c = claims.get(x)
                    if c is None or not is_assumption(c):
                        r.err("73", f"{dw}.assumptions", f"{x} is not an assumption claim")
        text_checks(r, f"{dw}.definition", d.get("definition"), ids)
    for link in ("part_of", "broader"):
        def reaches(a, target, seen):
            for x in as_list(defs.get(a, {}).get(link)):
                if x == target or (isinstance(x, str) and x not in seen and reaches(x, target, seen | {x})):
                    return True
            return False
        for did, d in defs.items():
            if isinstance(d.get(link), list) and any(isinstance(x, str) and x != did and reaches(x, did, {x})
                                                     for x in d[link]):
                r.err("68", f"definitions:{did}.{link}", f"{link} forms a cycle: a term is not linked to itself "
                                                        f"through other terms")
    for b in coll["references"]:
        b = as_dict(b)
        if b.get("id_type") == "curie" and not CURIE_RE.match(str(b.get("target") or "")):
            r.err("68", f"references:{b.get('id')}.target", "a compact identifier prefix:local")

    # ----- terms of observations (rules 66, 74; warning 30) -----
    terms = {as_dict(d).get("term", "").strip().lower(): did for did, d in defs.items()
             if isinstance(as_dict(d).get("term"), str)}

    def variable_ok(v):
        d = defs.get(v)
        if d is None:
            return False
        if d.get("kind") in ("variable", "concept"):
            return True
        ms = members_of(v)
        return bool(ms) and all(defs.get(m, {}).get("kind") in ("variable", "concept") for m in ms)

    for e in coll["evidence"]:
        e = as_dict(e)
        if e.get("profile") == "formal":
            continue
        w = f"evidence:{e.get('id')}"
        for t in as_list(e.get("tables")):
            for x in as_list(as_dict(t).get("row_labels")):
                if isinstance(x, str) and DEF_ID_RE.match(x) and x not in defs:
                    r.err("66", f"{w}.tables:{as_dict(t).get('id')}.row_labels", f"{x} does not resolve to a definition")
        for where, var, cond, value, _unit in observations(e):
            ow = f"{w}.{where}"
            if isinstance(var, str) and DEF_ID_RE.match(var.strip()):
                if var not in defs:
                    r.err("66", f"{ow}.variable", f"{var} does not resolve to a definition")
                elif not variable_ok(var):
                    r.err("66", f"{ow}.variable", f"{var} is of kind {defs[var].get('kind')}: a variable names a "
                                                  f"definition of kind variable or concept, or a group of them")
            elif isinstance(var, str) and var.strip().lower() in terms:
                r.warn("W30", f"{ow}.variable", f"'{var}' is the term of {terms[var.strip().lower()]}: give the ID")
            groups = []
            for k, v in cond.items():
                for x in (k, v):
                    if isinstance(x, str) and DEF_ID_RE.match(x) and x not in defs:
                        r.err("66", f"{ow}.conditions", f"{x} does not resolve to a definition")
                if k == "comparator":
                    continue
                if k in defs and members_of(k):
                    groups.append(k)
                    if isinstance(v, str) and DEF_ID_RE.match(v) and v in defs and v not in members_of(k) and \
                            defs[v].get("kind") != defs[k].get("kind"):
                        r.err("66", f"{ow}.conditions", f"{v} is not a member of {k}, the dimension it lies on, nor "
                                                        f"of its kind ({defs[k].get('kind')}), as a control or "
                                                        f"baseline compared with its members is")
            comp = cond.get("comparator")
            if isinstance(comp, str) and DEF_ID_RE.match(comp) and comp in defs and groups \
                    and not any(comp in members_of(g) for g in groups):
                r.err("74", f"{ow}.conditions.comparator", f"{comp} is a member of none of the dimensions "
                                                           f"{', '.join(groups)}: a comparator lies on the dimension "
                                                           f"whose value it replaces")
            if isinstance(value, str) and DEF_ID_RE.match(value) and value not in defs:
                r.err("66", f"{ow}.value", f"{value} does not resolve to a definition")

    # ----- figures without observations (warning 30) -----
    read_from = read_from_artefacts(coll)
    for a in coll["artefacts"]:
        a = as_dict(a)
        if a.get("kind") != "figure":
            continue
        if a.get("function") == "data_plot" and not figure_shows({"evidence": coll["evidence"]}, a):
            r.warn("W30", f"artefacts:{a.get('id')}", "a data plot that names neither the observations it shows nor "
                                                      "the data it is drawn from (shows): record its values as "
                                                      "observations")
        if a.get("function") == "specimen" and _h(a.get("id")) not in read_from:
            r.warn("W30", f"artefacts:{a.get('id')}", "a specimen from which no observation is read: record what "
                                                      "the claimset reads from it, with read_from")
    if published:
        for a in coll["artefacts"]:
            a = as_dict(a)
            if is_relative_uri(a.get("uri")):
                r.err("70", f"artefacts:{a.get('id')}.uri", "a published file names no relative paths: the platform "
                                                            "assigns the location of each packaged file")

    # ----- relations within the claimset: explains forms no cycle (rule 71) -----
    explains = {cid: [rel.get("target") for rel in (as_dict(x) for x in as_list(c.get("relations")))
                      if rel.get("id_type") == "local" and rel.get("type") == "explains"]
                for cid, c in claims.items()}

    def cyc(graph, start):
        stack, seen = list(graph.get(start, [])), set()
        while stack:
            x = stack.pop()
            if x == start:
                return True
            if x in seen:
                continue
            seen.add(x)
            stack += graph.get(x, [])
        return False
    for cid in claims:
        if cyc(explains, cid):
            r.err("71", f"claims:{cid}.relations", "explains forms a cycle among the claimset's claims")
    derived = {_h(as_dict(e).get("id")): [as_dict(x).get("evidence") for x in as_list(as_dict(e).get("derived_from"))]
               for e in coll["evidence"]}
    for eid in derived:
        if cyc(derived, eid):
            r.err("72", f"evidence:{eid}.derived_from", "derived_from forms a cycle")

    # ----- collaborations (rule 85) -----
    if "collaborations" in head:
        cl = head["collaborations"]
        if not isinstance(cl, list) or not cl:
            r.err("85", "study.collaborations", "a non-empty list of {name, identifiers}")
        else:
            for i, x in enumerate(cl):
                x = x if isinstance(x, dict) else {}
                ok = (set(x) <= {"name", "identifiers"} and isinstance(x.get("name"), str) and x["name"].strip()
                      and ("identifiers" not in x or isinstance(x["identifiers"], list) and x["identifiers"]
                           and all(isinstance(y, str) and CURIE_RE.match(y) for y in x["identifiers"])))
                if not ok:
                    r.err("85", f"study.collaborations[{i}]", "{name, identifiers}: the collaboration's name and, "
                                                             "optionally, compact identifiers (ror:…, wikidata:Q…)")

    # ----- declarations (rule 69, warning 29) -----
    decl = head.get("declarations")
    if decl is not None:
        if not isinstance(decl, dict):
            r.err("69", "study.declarations", "an object {funding, competing_interests, ethics, consent}")
        else:
            extra = set(decl) - {"funding", "competing_interests", "ethics", "consent"}
            if extra:
                r.err("69", "study.declarations", f"only funding, competing_interests, ethics and consent, not "
                                                  f"{sorted(extra)}")
            if "funding" in decl:
                if not isinstance(decl["funding"], list):
                    r.err("69", "study.declarations.funding", "a list (empty when there is no funding)")
                for i, f in enumerate(as_list(decl.get("funding"))):
                    f = as_dict(f)
                    if not isinstance(f.get("funder"), str) or not f["funder"].strip():
                        r.err("69", f"study.declarations.funding[{i}]", "missing funder")
                    x = f
                    extra = sorted(set(x) - {"funder", "funder_id", "award", "kind", "role"})
                    if extra:
                        r.err("69", f"study.declarations.funding[{i}]", f"only funder, funder_id, award, kind and "
                                                                       f"role; not {', '.join(extra)}")
                    check_enum(r, "69", f"study.declarations.funding[{i}].kind", x.get("kind"), "funding_kind")
                    if "role" in x and not (isinstance(x["role"], str) and x["role"].strip()):
                        r.err("69", f"study.declarations.funding[{i}].role", "non-empty text: what the funder did, "
                                                                            "or did not do, in the work")
            if "ethics" in decl:
                if not isinstance(decl["ethics"], list):
                    r.err("69", "study.declarations.ethics", "a list (empty when no ethics review was needed)")
                for i, x in enumerate(as_list(decl.get("ethics"))):
                    x = as_dict(x)
                    if not isinstance(x.get("body"), str) or not x["body"].strip():
                        r.err("69", f"study.declarations.ethics[{i}]", "missing body")
                    check_enum(r, "69", f"study.declarations.ethics[{i}].decision", x.get("decision"),
                               "ethics_decision", required=True)
            for f in ("competing_interests", "consent"):
                if f in decl and not (isinstance(decl[f], str) and decl[f].strip()):
                    r.err("69", f"study.declarations.{f}", "non-empty text")
    if not converted and (not isinstance(decl, dict) or "funding" not in decl or "competing_interests" not in decl):
        r.warn("W29", "study.declarations", "declare funding and competing interests, as the guarantor states them "
                                            "(an empty funding list and \"None declared.\" are declarations)")

    # ----- what a computed test's quantities bind, and the outcome its rules give (rules 91, 92; warnings 41, 42) -----
    check_test_bindings(r, claims, {_h(as_dict(e).get("id")): as_dict(e) for e in coll["evidence"]},
                        strict=schema_version_tuple(SCHEMA_VERSION) >= (0, 41))
    # ----- what a planned estimate's estimands bind (rule 96) -----
    check_estimate_bindings(r, claims, {_h(as_dict(e).get("id")): as_dict(e) for e in coll["evidence"]})

    # ----- an inline formula too long for a line (warning 44; §8 rule 6) -----
    check_inline_formulae(r, coll)
    check_formula_delimiters(r, head, coll)
    check_control_characters(r, head, coll)
    check_math_outside_formulae(r, head, coll)
    check_code_as_text(r, head, coll)
    check_citation_markers(r, head, coll)
    check_formula_in_markers(r, head, coll)

    # ----- numbers written as recorded (warning 50; §8 rule 10) -----
    check_number_format(r, claims)

    # ----- summary (rule 94, warning 45; §3.1) -----
    check_summary(r, head)

    # ----- what a reader finds their way by: names, summaries, symbols, the results of a relation
    #       (rules 101 to 104, warnings 52 and 53; §3.2, §3.3, §3.7) -----
    check_reading(r, claims, coll["definitions"], by_id)
    check_choices(r, claims)
    # ----- an evidence object's name (rule 130; §3.4, from v0.50 as amended on 2026-12-10) -----
    check_evidence_names(r, coll.get("evidence") or [])
    check_randomness(r, coll.get("evidence") or [])
    # ----- short labels of terms a table or a result names (rule 109, warning 69; §3.2, from v0.45) -----
    check_short_labels(r, coll["definitions"], coll.get("evidence") or [], claimset_text({"study": head, **coll}))
    # ----- every table and data figure interpreted by a claim (warning 70; §3.4, from v0.45 as amended 2026-11-30) -----
    check_interpreted(r, claims, coll.get("evidence") or [], coll.get("artefacts") or [])
    # ----- the figures a support entry names plot what it cites; a claim's main figure is named (warnings 75, 76;
    #       §4, from v0.49 as amended 2026-12-09) -----
    check_named_figures(r, claims, coll.get("evidence") or [], coll.get("artefacts") or [])
    # ----- a claim's name or statement labels its rank (warning 79; §3.3, from v0.50) -----
    check_rank_labels(r, claims)
    # ----- a planned estimate still in the words export drafted (warning 71; §3.3.3, from v0.45 as amended 2026-11-30) -----
    for cid, c in (claims.items() if isinstance(claims, dict) else []):
        c = as_dict(c)
        if isinstance(c.get("estimate"), dict) and isinstance(c.get("statement"), str) \
                and re.match(r"^Under plan PL\d+(?:\.R\d+)?, ", c["statement"]):
            r.warn("W71", f"claims:{cid}.statement", "still the draft claimset lab export wrote: rewrite it as a "
                                                     "sentence a reader understands alone, saying what the values "
                                                     "show (§3.3.3)")
    check_published_as(r, head, coll.get("artefacts") or [])
    check_contributor_order(r, head, coll.get("contributors") or [])
    check_references_present(r, coll.get("references"))

    # ----- highlights (rule 90, warning 39; §3.1) -----
    check_highlights(r, head, claims, coll["definitions"])
    check_sections(r, head, claims)
    check_definition_tables(r, coll["definitions"], ids)
    check_definition_order(r, coll["definitions"])
    if not converted and not published and "highlights" not in head:
        r.warn("W39", "study.highlights", "ask the guarantor which principal claims and which of the study's own "
                                          "terms a reader should take first, at most five, in order of priority "
                                          "(§3.1); leave the field out only if the guarantor prefers none")


def shares_observation(a, b):
    """Whether two references to observations (§4: a result `E2.R1`, a table `E2.T1`, a row `E2.T1.r3`, an evidence
    object `E2`, a data file `A4` or rows of it `A4#row=3-5`) name an observation in common: the same one, or one
    that holds the other."""
    a, b = str(a), str(b)
    if a == b or any(x.startswith(y + ".") or x.startswith(y + "#") for x, y in ((a, b), (b, a))):
        return True
    ma, mb = TABLE_PART_RE.match(a), TABLE_PART_RE.match(b)     # a row and a column of one table cross at a cell
    return bool(ma and mb and ma.group(1) == mb.group(1) and ma.group(2) != mb.group(2))


#: A row or a column of a table (§4, columns from v0.51): `E2.T1.r3`, `E2.T1.c2`.
TABLE_PART_RE = re.compile(r"^(E\d+\.T\d+)\.([rc])(\d+)$")


#: Lab-record ID prefixes warning 78 does not read in a figure's text: `Q1` reads as a quarter, `AR1` as an
#: autoregressive order.
FIGURE_TEXT_ID_EXCEPTIONS = {"Q", "AR"}


def lab_id_prefixes():
    """The ID prefixes of every lab-record event type, the extensions' included (lab record §2.1)."""
    out = set(LAB_EVENT_PREFIX.values())
    try:
        reg = _extensions_registry()
        for name, versions in reg.KNOWN.items():
            for version in versions:
                out.update(getattr(reg.module(name, version), "LAB_EVENTS", {}).values())
    except Exception:                        # no extensions beside a copy of this file: the core's prefixes
        pass
    return out


def ids_in_figure_text(text, claim_ids):
    """The lab-record IDs and the claim IDs (of `claim_ids`) that a figure's text names outside formulae, in order."""
    if not isinstance(text, str):
        return []
    text = re.sub(r"\$\$.*?\$\$|\$[^$]*\$", " ", text, flags=re.S)
    prefixes = sorted(lab_id_prefixes() - FIGURE_TEXT_ID_EXCEPTIONS, key=len, reverse=True)
    found = []
    for m in re.finditer(rf"(?<![A-Za-z0-9_])(?:(?P<lab>(?:{'|'.join(prefixes)})[1-9]\d*)|(?P<claim>C[1-9]\d*))"
                         rf"(?![A-Za-z0-9_])", text):
        x = m.group("lab") or (m.group("claim") if m.group("claim") in claim_ids else None)
        if x and x not in found:
            found.append(x)
    return found


#: A word that labels a result's rank or place (§3.3, *name*; warning 79), at the start of a claim's name: `theorem`,
#: `lemma`, `corollary`, `proposition`, `conjecture`, `main result`, `key result`, whatever follows; `claim` and `result`
#: alone or followed by a number or a letter (`Claim 2`), then the end, a colon, a full stop or a dash. A result's own
#: title (`Zorn's lemma`) does not begin with the word.
RANK_WORDS = r"(?:theorem|lemma|corollary|proposition|conjecture|claim|result)"
_RANK_LABEL = RANK_WORDS + r"(?:\s+(?:[A-Z]|\d+(?:\.\d+)*[a-z]?|[A-Z]\.?\d+(?:\.\d+)*))?"
RANK_NAME_RE = re.compile(r"^(?:(?:main|key)\s+(?:theorem|lemma|result)\b|(?:theorem|lemma|corollary|proposition|"
                          r"conjecture)\b|" + _RANK_LABEL + r"\s*(?:$|[:.\-–—]))", re.I)
#: The same label opening a statement, possibly with a title in parentheses, then a full stop or a colon
#: (`Theorem 2. Let …`, `Proposition 3.1 (Bound): …`).
RANK_STATEMENT_RE = re.compile(r"^(?:main\s+)?" + _RANK_LABEL + r"(?:\s*\([^)]{0,100}\))?\s*[.:]", re.I)


def check_rank_labels(r, claims):
    """Warning 79 (§3.3, from v0.50): a claim's name, or the start of its statement, labels the result's rank or place
    (`Lemma 2`, `Main result`, `Theorem 2. Let …`). The name says what the claim says; its rank is its role and what
    rests on it."""
    for cid, c in (claims.items() if isinstance(claims, dict) else []):
        c = as_dict(c)
        name, stmt = c.get("name"), c.get("statement")
        if isinstance(name, str) and RANK_NAME_RE.match(name.strip()):
            r.warn("W79", f"claims:{cid}.name", f"'{name}' labels the result's rank or place: name the claim by what it "
                                                f"says (\"sMAPE targets a weighted median\"); whether it is a theorem, "
                                                f"a lemma or a corollary is its role and what rests on it (§3.3)")
        if isinstance(stmt, str) and RANK_STATEMENT_RE.match(stmt.strip()):
            r.warn("W79", f"claims:{cid}.statement", "opens with a label of the result's rank or place (\"Theorem 2.\"): "
                                                     "state the result without it (§3.3)")


def check_named_figures(r, claims, evidence, artefacts):
    """Warnings 75 to 78 (§3.6, *One figure per claim*, §4; from v0.49 as amended on 2026-12-09): a figure a support
    entry names in `artefacts` plots something the entry cites (75); one claim names a figure (76); a figure that
    shows data is named by a claim (77); a figure's description names no lab-record or claim ID (78)."""
    figures = {a["id"]: a for a in map(as_dict, artefacts) if a.get("kind") == "figure" and isinstance(a.get("id"), str)}
    claims = claims if isinstance(claims, dict) else {}
    doc = {"evidence": evidence}
    named = {}                                   # figure ID -> the claims whose support names it
    for cid, c in claims.items():
        for i, s in enumerate(as_list(as_dict(c).get("support"))):
            s = as_dict(s)
            cited = [str(x) for x in as_list(s.get("results"))] or (
                [s["evidence"]] if isinstance(s.get("evidence"), str) else [])
            for aid in as_list(s.get("artefacts")):
                a = figures.get(aid) if isinstance(aid, str) else None
                if a is None or a.get("function") == "diagram":           # a diagram is rule 67's
                    continue
                if cid not in named.setdefault(aid, []):
                    named[aid].append(cid)
                shows = figure_shows(doc, a)
                if shows and cited and not any(shares_observation(x, y) for x in shows for y in cited):
                    r.warn("W75", f"claims:{cid}.support[{i}].artefacts",
                           f"{aid} shows {', '.join(map(str, shows))}, none of which this support entry cites "
                           f"({', '.join(cited)}): it would be shown as support for what it does not plot. Name the "
                           f"figure that shows the cited observations, or cite the observations {aid} shows (§4)")
    for aid, a in figures.items():
        by = named.get(aid, [])
        if len(by) > 1:
            r.warn("W76", f"artefacts:{aid}",
                   f"{aid} is named by the support of {', '.join(by)}: one figure per claim (§3.6). If these claims "
                   f"say the same thing, merge them; otherwise draw each the figure of what it states, from its own "
                   f"evidence")
        if not by and a.get("function") == "data_plot":
            r.warn("W77", f"artefacts:{aid}",
                   f"no claim names {aid} in its support's artefacts: name it in the support entry of the claim whose "
                   f"statement it plots (§3.6, One figure per claim), or, if it plots no claim's statement, leave it in "
                   f"the lab run's outputs")
        ids = ids_in_figure_text(a.get("description"), set(claims))
        if ids:
            r.warn("W78", f"artefacts:{aid}.description",
                   f"names {', '.join(ids)}: a reader of the figure knows no lab or claim IDs, and they change when a "
                   f"claimset is renumbered. Say in words what the figure plots, in its description and in the image "
                   f"(§3.6, One figure per claim)")


def check_interpreted(r, claims, evidence, artefacts):
    """Warning 70 (§3.4, *Tables and claims*): every evidence table, and every figure that shows data, is cited by a
    claim: the table, one of its rows, its evidence object without results, or (a figure) the figure or an observation
    it shows."""
    cited_tables, cited_refs, cited_artefacts, whole = set(), set(), set(), set()
    for c in (claims.values() if isinstance(claims, dict) else as_list(claims)):
        for s in as_list(as_dict(c).get("support")):
            s = as_dict(s)
            ev, res = s.get("evidence"), as_list(s.get("results"))
            if isinstance(ev, str) and not res:
                whole.add(ev)
            for x in res:
                x = str(x); cited_refs.add(x)
                m = re.match(r"^(E\d+)\.(T\d+)(?:\.[rc]\d+)?$", x)
                if m:
                    cited_tables.add(f"{m.group(1)}.{m.group(2)}")
            cited_artefacts.update(str(a) for a in as_list(s.get("artefacts")))
    tables = [f"{e.get('id')}.{t.get('id')}" for e in map(as_dict, evidence) for t in map(as_dict, as_list(e.get("tables")))
              if isinstance(e.get("id"), str) and isinstance(t.get("id"), str) and e.get("id") not in whole]
    uncited = [t for t in tables if t not in cited_tables]
    for a in map(as_dict, artefacts):
        if a.get("kind") != "figure" or a.get("function") not in ("data_plot", "specimen") or not isinstance(a.get("id"), str):
            continue
        shows = set(figure_shows({"evidence": evidence}, a))
        if a["id"] in cited_artefacts or shows & cited_refs \
                or any(x.split(".")[0] in whole or ".".join(x.split(".")[:2]) in cited_tables for x in shows):
            continue
        uncited.append(a["id"])
    if uncited:
        r.warn("W70", "evidence", f"{', '.join(uncited)} {'is' if len(uncited) == 1 else 'are'} cited by no claim: "
                                  "write the claim that says what each shows, its pattern rather than its values "
                                  "(§3.4, Tables and claims), or move a file of values out of the evidence into an "
                                  "artefact")




#: Warning 44 (§8 rule 6): an inline formula of more symbols than this belongs on a line of its own. Symbols as a
#: reader sees them: a LaTeX command is one (\alpha, \sum), braces, ^, _ and spaces none; about 30 fill a phone's line.
MAX_INLINE_SYMBOLS = 30
INLINE_FORMULA = re.compile(r"\$\$.+?\$\$|\$([^$\s][^$]*?)\$|\\\((.+?)\\\)", re.S)
LAYOUT_COMMANDS = re.compile(r"\\(left|right|big|Big|bigg|Bigg|mathrm|mathbf|mathit|mathsf|operatorname|text|quad|,|;|!)"
                             r"(?![A-Za-z])")
#: The texts a formula may be written in, by list: the fields holding prose.
FORMULA_FIELDS = {"claims": ("statement",), "definitions": ("definition",), "evidence": ("description",),
                  "limitations": ("statement",), "warrants": ("text",), "open_questions": ("question",)}


def formula_symbols(tex):
    """How many symbols a formula shows, roughly: a LaTeX command is one, layout commands, braces, ^, _ and spaces
    none (warning 44)."""
    tex = LAYOUT_COMMANDS.sub("", tex)
    tex = re.sub(r"\\[A-Za-z]+", "x", tex)
    return len(re.sub(r"[{}^_\s\\]", "", tex))


def formula_texts(coll):
    """(where, text) for each text a formula may be written in: the prose fields, and the steps of proofs."""
    for lst, fields in FORMULA_FIELDS.items():
        for x in coll.get(lst) or []:
            x = as_dict(x)
            for f in fields:
                yield f"{lst}:{x.get('id')}.{f}", x.get(f)
            if lst == "evidence":
                for i, st in enumerate(as_list(x.get("steps"))):
                    yield f"evidence:{x.get('id')}.steps[{i}].statement", as_dict(st).get("statement")


#: Code, where a dollar sign is the code's own (warning 63): a fenced block, or `inline`.
CODE_SPANS = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def stray_dollar(text):
    """Why a text's dollar signs do not pair into formulas, or None (warning 63): three or more in a row, or one left
    once every `$$…$$` and `$…$` is taken out. A dollar sign in prose is written `\\$`; code keeps its own."""
    t = CODE_SPANS.sub("", text).replace("\\$", "")
    if re.search(r"\${3,}", t):
        return "three or more dollar signs in a row"
    t = re.sub(r"\$\$.+?\$\$", "", t, flags=re.S)
    t = re.sub(r"\$[^$]+?\$", "", t, flags=re.S)
    return "a dollar sign without its pair" if "$" in t else None


def prose_texts(head, coll):
    """(where, text) for each text of a claimset a reader reads as prose: those a formula may be written in, the
    summary, the claims' names and the definitions' symbols (warnings 63 and 68)."""
    texts = list(formula_texts(coll))
    texts.append(("study.summary", as_dict(head).get("summary")))
    for c in coll.get("claims") or []:
        texts.append((f"claims:{as_dict(c).get('id')}.name", as_dict(c).get("name")))
    for d in coll.get("definitions") or []:
        texts.append((f"definitions:{as_dict(d).get('id')}.symbol", as_dict(d).get("symbol")))
    return texts


#: Warning 68 (§8 rule 6): a control character other than a line break (a carriage return before one is kept).
CONTROL_CHAR = re.compile(r"[\x00-\x09\x0b\x0c\x0e-\x1f\x7f-\x9f]|\r(?!\n)")
#: The JSON escapes a LaTeX command can begin with, by the character a parser makes of them.
CONTROL_AS_ESCAPE = {"\t": "t", "\x0c": "f", "\x08": "b", "\r": "r"}
CONTROL_NAMES = {"\t": "a tab", "\x0c": "a form feed", "\x08": "a backspace", "\r": "a carriage return"}
#: LaTeX commands that begin like a JSON escape: after the control character, the rest of one of these names is read
#: as LaTeX that lost its backslash (warning 68 says so).
LATEX_LIKE_ESCAPES = {
    "b": {"backslash", "bar", "begin", "beta", "bf", "big", "bigg", "binom", "bm", "bmod", "boldsymbol", "bot", "bullet"},
    "f": {"flat", "forall", "frac"},
    "r": {"rangle", "rceil", "rfloor", "rho", "right", "rightarrow", "rm", "rvert"},
    "t": {"tag", "tan", "tanh", "tau", "text", "textbf", "textit", "textrm", "texttt", "tfrac", "theta", "tilde",
          "times", "to", "top", "triangle", "tt"},
}


def check_control_characters(r, head, coll):
    """Warning 68 (§8 rule 6): a text holds no control character but a line break. Before letters one is usually a
    LaTeX command written into JSON with one backslash (`\\frac` read as a form feed and "rac"), which parses without
    an error and shows the formula broken."""
    for where, text in prose_texts(head, coll):
        if not isinstance(text, str):
            continue
        m = CONTROL_CHAR.search(text)
        if not m:
            continue
        ch = m.group(0)
        name = CONTROL_NAMES.get(ch, f"the control character U+{ord(ch):04X}")
        after = re.match(r"[A-Za-z]+", text[m.end():])
        letter = CONTROL_AS_ESCAPE.get(ch)
        if letter and after and letter + after.group(0) in LATEX_LIKE_ESCAPES[letter]:
            command = "\\" + letter + after.group(0)
            r.warn("W68", where, f"{name} before '{after.group(0)}': this is likely {command} written into JSON with "
                                 f"one backslash, which a parser reads as {name}; write the backslash twice in JSON "
                                 "(§8 rule 6)")
        else:
            r.warn("W68", where, f"{name} in the text: a text holds no control character but a line break; remove it "
                                 "(§8 rule 6)")


def check_formula_delimiters(r, head, coll):
    """Warning 63 (§8 rule 6): every `$` opens or closes a formula. `$$$x$$$` or an unpaired `$` is set as text by
    every reader that sets mathematics, and silently."""
    for where, text in prose_texts(head, coll):
        if isinstance(text, str) and "$" in text:
            why = stray_dollar(text)
            if why:
                r.warn("W63", where, f"{why}: every $ opens or closes a formula, $…$ or $$…$$, and a dollar sign in "
                                     "prose is written \\$ (§8 rule 6)")


#: Mathematics written as text (warning 64): a LaTeX command; a subscript or superscript on a symbol (`s_1`, `c_{j}`,
#: `x^2`); a Unicode mathematical sign; a Greek letter standing alone (`α = 0.6`; not a word of Greek, nor μ before a unit
#: such as μm, nor Ω); the minus sign of a negative number (−0.5) is a number's. The operators of programming languages
#: (`!=`, `>=`, `==`) are code, not LaTeX, and are not warned wherever they stand (warning 65 reads them).
MATH_AS_TEXT = re.compile(
    r"\\[A-Za-z]+|\\[{}_^,;!|]"
    r"|[A-Za-z0-9)\]}]\^"
    r"|(?<![A-Za-z0-9_])[A-Za-z0-9]_(?:\{|[A-Za-z0-9](?![A-Za-z0-9_]))"
    r"|[\u2200-\u2211\u2213-\u22ff\u2032\u2033\u00b2\u00b3\u00b9\u2070-\u209f\u00b1\u00d7\u0302\u0303\u0304\u0305\u0307]"
    r"|(?<![\u0370-\u03ff\u1f00-\u1fff])(?:[\u0391-\u03a8\u03b1-\u03bb\u03bd-\u03c9\u03d1\u03d5\u03f5]"
    r"|\u03bc(?![A-Za-z]))(?![\u0370-\u03ff\u1f00-\u1fff])")
#: Taken out before warning 64 looks: code, URLs, formulas, escaped dollar signs and the plain text of term markers.
NOT_PROSE = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\$\$.+?\$\$|\$[^$]+?\$|\\\$|\[\[" + MARK_ID + r":[^\]]*\]\]",
                       re.S)


def math_as_text(text):
    """The first piece of mathematics a text writes outside a formula, with a little of its context, or None
    (warning 64)."""
    t = NOT_PROSE.sub(" ", text)
    m = MATH_AS_TEXT.search(t)
    if not m:
        return None
    return " ".join(t[max(0, m.start() - 20):m.end() + 20].split())


def math_texts(head, coll):
    """(where, text) for each text warning 64 reads: those of warning 63, and the claims' summaries, slots, scopes and
    check notes, the cells of definitions' tables and the corrections to the published paper."""
    yield from formula_texts(coll)
    head = as_dict(head)
    yield "study.summary", head.get("summary")
    for c in coll.get("claims") or []:
        c = as_dict(c)
        w = f"claims:{c.get('id')}"
        yield f"{w}.name", c.get("name")
        yield f"{w}.summary", c.get("summary")
        for f in ("about", "scope"):
            yield from strings_in(c.get(f), f"{w}.{f}")
        for i, ch in enumerate(as_list(c.get("checks"))):
            yield f"{w}.checks[{i}].notes", as_dict(ch).get("notes")
    for d in coll.get("definitions") or []:
        d = as_dict(d)
        for i, t in enumerate(as_list(d.get("tables"))):
            yield from strings_in(as_dict(t).get("rows"), f"definitions:{d.get('id')}.tables[{i}].rows")
    published = as_dict(head.get("published_as"))
    for i, k in enumerate(as_list(published.get("corrections"))):
        for f in ("printed", "recorded", "reason"):
            yield f"study.published_as.corrections[{i}].{f}", as_dict(k).get(f)
    for i, k in enumerate(as_list(head.get("corrections"))):           # v0.48: the one list (§3.1, rule 119)
        for f in ("printed", "recorded", "reason"):
            yield f"study.corrections[{i}].{f}", as_dict(k).get(f)


def strings_in(x, where):
    """Every string in a value, with where it is."""
    if isinstance(x, str):
        yield where, x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings_in(v, f"{where}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from strings_in(v, f"{where}[{i}]")


def check_math_outside_formulae(r, head, coll):
    """Warning 64 (§8 rule 6): mathematics is written in LaTeX between dollar signs. Written as text (`σ_1²`, `a1>=1`,
    `h \\to \\infty`), it is shown raw by every reader that sets mathematics, and silently."""
    for where, text in math_texts(head, coll):
        if isinstance(text, str) and not (".steps[" in where and bare_formula(text)):
            found = math_as_text(text)
            if found:
                r.warn("W64", where, f"mathematics outside a formula ('{found}'): write it in LaTeX inside $…$ or "
                                     "$$…$$ (§8 rule 6)")


#: A LaTeX mark: a command, a subscript or a superscript. Prose: two words of letters in a row, outside commands and
#: \text{…} (an `E` or `d` of a formula is not a word).
TEX_MARK = re.compile(r"\\[A-Za-z]+|[_^]")
TEX_WORDS = re.compile(r"\\(?:text|mathrm|operatorname|mbox)\{[^}]*\}|\\[A-Za-z]+")
TWO_WORDS = re.compile(r"(?<![\\A-Za-z])[A-Za-z]{3,}\s+[A-Za-z]{3,}(?![A-Za-z]*\})")
TERM_MARK = re.compile(r"\[\[" + MARK_ID + r":[^\]]*\]\]")


def bare_formula(s):
    """Whether a proof step's statement is one formula written without delimiters (§3.4): LaTeX, and no `$`, code, term
    marks or prose. Words in `\\text{…}` do not count as prose here; warning 64 then has nothing to say."""
    if not s.strip() or "$" in s or "`" in s or TERM_MARK.search(s) or not TEX_MARK.search(s):
        return False
    return not TWO_WORDS.search(TEX_WORDS.sub(" ", s))


#: Code written as prose (warning 65): a call with empty brackets, a call with a named argument, a dotted call, an R or
#: C++ namespace, an R assignment, a comparison or logical operator of code. Model notation (`ETS(A,N,N)`, `AR(1)`) and
#: a function of mathematics (`f(x)`, `S(h = 1)`) are not code.
CODE_AS_TEXT = re.compile(
    r"\b[A-Za-z][\w.]*\(\)"
    r"|\b[A-Za-z][\w.]+\([^()\n]*?\b[a-z_][\w.]*\s?=(?!=)\s?[^()\n]*\)"
    r"|\b[a-z]\w*\.[a-z_]\w*\("
    r"|\b[A-Za-z]\w*::[A-Za-z_]"
    r"|\w\s?<-\s?[\w(\"'-]"
    r"|[^=<>!\s]\s?(?:==|!=)\s?[^=\s]|&&|\|\|")


def code_as_text(text):
    """The first piece of code a text writes as prose, with a little of its context, or None (warning 65)."""
    t = NOT_PROSE.sub(" ", text)
    m = CODE_AS_TEXT.search(t)
    if not m:
        return None
    return " ".join(t[max(0, m.start() - 20):m.end() + 20].split())


def marker_texts(head, coll):
    """(where, text) for each text warnings 65 and 66 read: those of warning 64, and the artefacts' descriptions."""
    yield from math_texts(head, coll)
    for a in coll.get("artefacts") or []:
        yield f"artefacts:{as_dict(a).get('id')}.description", as_dict(a).get("description")


def check_citation_markers(r, head, coll):
    """Warning 66 (§8 rule 14): a citation marker names a reference of the file, which a page links it to."""
    refs = {i for b in coll.get("references") or [] if isinstance(i := as_dict(b).get("id"), str)}
    for where, text in marker_texts(head, coll):
        if isinstance(text, str):
            for m in CITE_RE.finditer(text):
                if m.group(1) not in refs:
                    r.warn("W66", where, f"the citation marker {m.group(0)} names no reference of the file: give the "
                                         "ID of a work in `references` (§8 rule 14)")


#: A term or citation marker whose text holds a formula (warning 67): `[[D46:$I_n$]]`.
FORMULA_IN_MARK = re.compile(r"\[\[" + MARK_ID + r":[^\]]*\$[^\]]*\]\]")


def check_formula_in_markers(r, head, coll):
    """Warning 67 (§8 rule 5): the text of a marker is plain. A formula in it, `[[D46:$I_n$]]`, is set by no reader
    that sets the marker as a link; write the words, the formula after the marker: `the [[D46:identity matrix]] $I_n$`."""
    for where, text in marker_texts(head, coll):
        if isinstance(text, str):
            m = FORMULA_IN_MARK.search(text)
            if m:
                r.warn("W67", where, f"a marker holds a formula ({m.group(0)}): its text is plain words, the formula "
                                     "after it, as `the [[D46:identity matrix]] $I_n$` (§8 rule 5)")


def check_code_as_text(r, head, coll):
    """Warning 65 (§8 rule 12): code is written in backticks, or in a fenced block. Written as prose (`whose Arima()
    function`, `smooth::adam`), a page shows it as words."""
    for where, text in marker_texts(head, coll):
        if isinstance(text, str):
            found = code_as_text(text)
            if found:
                r.warn("W65", where, f"code written as prose ('{found}'): write code in backticks, `…`, or in a fenced "
                                     "block for several lines; a formula goes in LaTeX between dollar signs (§8 rules 6 "
                                     "and 12)")


def check_inline_formulae(r, coll):
    """Warning 44: a formula written in a sentence ($…$) that is too long for one: it cannot break, so on a narrow
    screen it runs past the line. A model's equations and long expressions go on a line of their own ($$…$$)."""
    for where, text in formula_texts(coll):
        if not isinstance(text, str):
            continue
        for m in INLINE_FORMULA.finditer(text):
            tex = (m.group(1) or m.group(2) or "").strip()
            if tex and formula_symbols(tex) > MAX_INLINE_SYMBOLS:
                shown = tex if len(tex) <= 40 else tex[:39] + "…"
                r.warn("W44", where, f"the formula ${shown}$ is too long for a sentence: set it on a line of its own "
                                     "($$…$$), as a model's equations and long expressions are (§8 rule 6); in a "
                                     "sentence it cannot break across lines")
                break


#: Rule 97 (§3.1): the identifier types of a published paper a claimset restates.
PUBLISHED_ID_TYPES = ("doi", "arxiv", "handle", "pmid", "isbn", "url")
#: Warning 49: a manuscript artefact's uri that names a published paper (a DOI or an arXiv identifier).
PUBLISHED_URI = re.compile(r"^(?:doi:|https?://(?:dx\.)?doi\.org/|10\.\d{4,9}/|arxiv:|https?://arxiv\.org/abs/)",
                           re.I)


def check_published_as(r, head, artefacts):
    """Rule 97: `study.published_as`, in native claimsets only, names a published paper by a known identifier type.
    Rule 121 (from v0.48; warning 49 before): a manuscript artefact is an unpublished version; a published paper is
    named once, in `published_as` (or, for a conversion by others, in `converted_from`)."""
    for a in artefacts:
        if (isinstance(a, dict) and a.get("kind") == "manuscript" and isinstance(a.get("uri"), str)
                and PUBLISHED_URI.match(a["uri"].strip())):
            r.err("121", f"artefacts:{a.get('id')}.uri", "names a published paper: a manuscript artefact is an "
                                                         "unpublished version of the work. Name the paper in "
                                                         "study.published_as {id_type, id} (§3.1), and remove this "
                                                         "artefact, or give it the draft's own location")
    pub = head.get("published_as")
    if pub is not None:
        if head.get("origin") != "native":
            r.err("97", "study.published_as", "only native claimsets give published_as; a conversion by a third party "
                                               "gives converted_from (§3.1)")
        elif not isinstance(pub, dict):
            r.err("97", "study.published_as", "an object {id_type, id, version} (§3.1)")
        else:
            if pub.get("id_type") not in PUBLISHED_ID_TYPES:
                r.err("97", "study.published_as.id_type", f"one of {', '.join(PUBLISHED_ID_TYPES)} (§3.1)")
            if not isinstance(pub.get("id"), str) or not pub["id"].strip():
                r.err("97", "study.published_as.id", "the paper's identifier, as text (§3.1)")
            if "version" in pub and not isinstance(pub["version"], str):
                r.err("97", "study.published_as.version", "the version converted, as text (§3.1)")


def check_references_present(r, references):
    """Warning 54 (v0.44, amended on 2026-11-17): the claimset cites no work: `references` is missing or empty (§3.13).
    Relations to other claimsets do not count: a claimset is cited by its claims' global IDs in relations, not listed
    in `references`, and the works it rests on are what place a finding in its field."""
    if isinstance(references, list) and references:
        return
    r.warn("W54", "references", "the claimset cites no work: cite the works its findings build on, test or depart from, "
                                "each pointed to by the support entry, relation or definition that uses it; when it "
                                "tests or extends a claimset, start from the works that claimset cites (§3.13)")


def check_contributor_order(r, head, contributors):
    """Warning 51 (v0.44): a claimset its authors converted from their published paper (`published_as`) lists an
    agent before one of that paper's authors (§3.11, Order). Whether the authors follow the byline can be checked
    only against the byline, which the validator does not have."""
    if head.get("origin") != "native" or not isinstance(head.get("published_as"), dict):
        return
    people = [c for c in contributors if isinstance(c, dict)]
    authors = [i for i, c in enumerate(people) if c.get("type") == "human"
               and {"guarantor", "coauthor"} & set(c.get("positions") or [])]
    if not authors:
        return
    last = authors[-1]
    for i, c in enumerate(people[:last]):
        if c.get("type") == "agent":
            r.warn("W51", f"contributors:{c.get('id')}", "an agent listed before the published paper's authors: list "
                                                          "them first, in the order of its byline, then anyone else, "
                                                          "agents last (§3.11)")
            return


#: Warning 45 (§3.1): the most words a claimset's summary has (150 until the amendment of 2026-11-17).
MAX_SUMMARY_WORDS = 250
#: Rule 101 (§3.3): the most characters a claim's name has.
MAX_NAME_CHARS = 100
#: Warning 52 (§3.3): the most words a claim's summary has.
MAX_CLAIM_SUMMARY_WORDS = 50
#: Rule 103 (§3.2): a symbol is one inline formula and nothing else.
SYMBOL_RE = re.compile(r"^\$[^$\s](?:[^$]*[^$\s])?\$$")


def check_number_format(r, claims):
    """Warning 50 (v0.44): a number in a claim's statement written with thousands separators (§8 rule 10)."""
    for cid, c in claims.items():
        stmt = NUMBER_SKIP.sub(" ", _text(c.get("statement")))
        found = [m.group(0) for m in THOUSANDS.finditer(stmt)]
        if found:
            shown = ", ".join(repr(x) for x in found[:3])
            r.warn("W50", f"claims:{cid}.statement", f"{shown} written with thousands separators: write numbers as they "
                                                     f"are recorded ({re.sub(r'[, ]', '', found[0])}; §8 rule 10)")


def check_summary(r, head):
    """Rule 94: `study.summary`, when present, is a string with text. Warning 45: more than 250 words. Warning 60
    (v0.44 as amended on 2026-11-20): no summary."""
    if "summary" not in head:
        r.warn("W60", "study.summary", "no summary: give the study in a few sentences of plain language, at most "
                                       f"{MAX_SUMMARY_WORDS} words, for a reader outside its field (§3.1)")
        return
    text = head["summary"]
    if not isinstance(text, str) or not text.strip():
        r.err("94", "study.summary", "a text: the study in a few sentences of plain language, for a reader outside "
                                     "its field (§3.1)")
        return
    words = len(text.split())
    if words > MAX_SUMMARY_WORDS:
        r.warn("W45", "study.summary", f"{words} words: keep the summary to {MAX_SUMMARY_WORDS} words or fewer; "
                                       "a reader outside the field reads it whole, and the claims carry the detail")


def check_evidence_names(r, evidence):
    """Rule 130 (v0.50 as amended on 2026-12-10): an evidence object's `name`, when present, is a non-empty string on
    one line of at most 100 characters, and no two evidence objects share one."""
    named = {}
    for e in as_list(evidence):
        e = as_dict(e)
        if "name" not in e:
            continue
        w, name = f"evidence:{e.get('id')}.name", e["name"]
        if not isinstance(name, str) or not name.strip():
            r.err("130", w, "a short name: what the evidence is, in a few words (§3.4)")
        elif "\n" in name.strip() or "\r" in name.strip():
            r.err("130", w, "a name is on one line")
        elif len(name.strip()) > MAX_NAME_CHARS:
            r.err("130", w, f"{len(name.strip())} characters: a name has at most {MAX_NAME_CHARS}; the description "
                            f"carries the detail")
        else:
            key = " ".join(name.split()).casefold()
            if key in named:
                r.err("130", w, f"{named[key]} has the same name: a name tells one evidence object from the others")
            else:
                named[key] = e.get("id")



#: What a stochastic simulation draws its random numbers for (§3.4, rule 136, v0.51 as amended on 2026-12-20).
RANDOMNESS = ("repetitions", "test_cases")


def check_randomness(r, evidence):
    """Rule 136 (v0.51 as amended on 2026-12-20): an evidence object's `randomness`, when present, is `repetitions`
    (its results estimate averages over the draws, each with its Monte Carlo error) or `test_cases` (the draws only
    choose the cases a deterministic computation is run on), and only simulation evidence gives it."""
    for e in as_list(evidence):
        e = as_dict(e)
        if "randomness" not in e:
            continue
        w = f"evidence:{e.get('id')}.randomness"
        if e.get("randomness") not in RANDOMNESS:
            r.err("136", w, "repetitions (the results estimate averages over the random draws, each with its Monte "
                            "Carlo error) or test_cases (the draws only choose the cases a deterministic computation "
                            "is run on) (§3.4, Profile simulation)")
        elif e.get("profile") != "simulation":
            r.err("136", w, "only simulation evidence says what its random numbers are for")

#: Fields a prescriptive claim does not have (§3.3.1, rule 135, from v0.51): a choice is made, not tested.
NOT_PRESCRIPTIVE = ("test", "estimate", "hypothesis", "plan", "rules")


def check_choices(r, claims):
    """Rules 134 and 135 (from v0.51; this validator checks files of v0.51 only): a claim's `alternatives`, the
    options considered and not chosen, each `{option, reason}`; a prescriptive claim has no test, estimate,
    hypothesis, plan or rules."""
    for cid, c in claims.items():
        w = f"claims:{cid}"
        if "alternatives" in c:
            alts = c["alternatives"]
            if not isinstance(alts, list) or not alts:
                r.err("134", f"{w}.alternatives", "a non-empty list of {option, reason}: the options considered and "
                                                  "not chosen, and why (§3.3)")
                alts = []
            seen = set()
            for i, a in enumerate(alts):
                aw = f"{w}.alternatives[{i}]"
                if not isinstance(a, dict) or set(a) != {"option", "reason"} or not all(
                        isinstance(a.get(k), str) and a[k].strip() for k in ("option", "reason")):
                    r.err("134", aw, "{option, reason}: the alternative, and why it was not chosen, both non-empty "
                                     "text and nothing else")
                    continue
                key = " ".join(a["option"].split()).casefold()
                if key in seen:
                    r.err("134", f"{aw}.option", "this option is given twice")
                seen.add(key)
        if c.get("type") == "prescriptive":
            for f in NOT_PRESCRIPTIVE:
                if f in c:
                    r.err("135", f"{w}.{f}", "a prescriptive claim states a choice, which is made, not tested: it has "
                                             "no test, estimate, hypothesis, plan or rules (§3.3.1). A test of whether "
                                             "the choice works is a claim of its own")


def check_reading(r, claims, definitions, by_id):
    """What a reader finds their way by (v0.44 as amended on 2026-11-17). Rule 101: a claim's `name` is a non-empty
    string on one line of at most 100 characters, and no two claims share one. Rule 102: a claim's `summary` is a
    string with text; warning 52: more than 50 words. Rule 103: a definition's `symbol` is one inline formula;
    warning 53: two definitions give the same symbol. Rule 104: `results` in a relation, only within the claimset,
    resolve in evidence the claim's own support points to."""
    named, unnamed = {}, []
    for cid, c in claims.items():
        w = f"claims:{cid}"
        if "name" not in c and not all(as_dict(s).get("kind") == "assumption" for s in as_list(c.get("support")) or [{}]):
            unnamed.append(cid)
        if "name" in c:
            name = c["name"]
            if not isinstance(name, str) or not name.strip():
                r.err("101", f"{w}.name", "a short name: what the statement says in a few words (§3.3)")
            elif "\n" in name.strip() or "\r" in name.strip():
                r.err("101", f"{w}.name", "a name is on one line")
            elif len(name.strip()) > MAX_NAME_CHARS:
                r.err("101", f"{w}.name", f"{len(name.strip())} characters: a name has at most {MAX_NAME_CHARS}; the "
                                          f"statement carries the detail")
            else:
                key = " ".join(name.split()).casefold()
                if key in named:
                    r.err("101", f"{w}.name", f"{named[key]} has the same name: a name tells one claim from the "
                                              f"others")
                else:
                    named[key] = cid
        if "summary" in c:
            text = c["summary"]
            if not isinstance(text, str) or not text.strip():
                r.err("102", f"{w}.summary", "a text: the claim in one or two sentences of plain language (§3.3)")
            elif len(text.split()) > MAX_CLAIM_SUMMARY_WORDS:
                r.warn("W52", f"{w}.summary", f"{len(text.split())} words: keep a claim's summary to "
                                              f"{MAX_CLAIM_SUMMARY_WORDS} words or fewer; the statement carries the "
                                              f"detail")
        own = []
        for sp in as_list(c.get("support")):
            sp = as_dict(sp)
            if isinstance(sp.get("evidence"), str):
                e = by_id(sp["evidence"], "evidence")
                if e is not None:
                    own.append((sp["evidence"], e))
        for i, rel in enumerate(as_list(c.get("relations"))):
            rel = as_dict(rel)
            if "results" not in rel:
                continue
            rw = f"{w}.relations[{i}].results"
            if rel.get("id_type") != "local":
                r.err("104", rw, "only a relation to another claim of this claimset (id_type local) names results: the "
                                 "observations of this claim that bear on that claim (§3.7)")
                continue
            results = rel["results"]
            if not isinstance(results, list) or not results or not all(isinstance(x, str) for x in results):
                r.err("104", rw, "a non-empty list of references to results, tables, table rows or bulk data rows")
                continue
            for x in results:
                m = re.match(r"^(E\d+)\.", x)
                if not any(result_ref_resolves(x, m.group(1) if m else eid, e, by_id) for eid, e in own
                           if not m or eid == m.group(1)):
                    r.err("104", rw, f"'{x}' does not resolve to a result, table, table row or bulk data rows of "
                                     f"evidence this claim's support points to")
    if unnamed:         # warning 61 (v0.44 as amended on 2026-11-20)
        r.warn("W61", "claims", f"{', '.join(str(x) for x in unnamed)} {'has' if len(unnamed) == 1 else 'have'} no name: give each "
                                f"claim a name, what its statement says in a few words, as the heading of a result "
                                f"does (§3.3); readers find their way by them")
    seen = {}
    for d in definitions:
        d = as_dict(d)
        if "symbol" not in d:
            continue
        w = f"definitions:{_h(d.get('id'))}.symbol"
        sym = d["symbol"]
        if not isinstance(sym, str) or not SYMBOL_RE.match(sym.strip()) or sym.strip().startswith("$$"):
            r.err("103", w, "one inline formula and nothing else, as the claimset writes the term: \"$s(y,f)$\" (§3.2)")
            continue
        key = re.sub(r"\s+", "", sym)
        if key in seen:
            r.warn("W53", w, f"{seen[key]} gives the same symbol: one symbol, one meaning; give each quantity its "
                             f"own symbol, or define the term once")
        else:
            seen[key] = _h(d.get("id"))


#: Rule 109 and warning 69 (§3.2, from v0.45): the longest short label, and the length of a term above which a term
#: that a table or a result names wants a symbol or a short label.
MAX_SHORT_CHARS = 30
DEF_ID = re.compile(r"D\d+")


def _named_definitions(evidence, ids):
    """The definitions an evidence object's tables and results name by identifier, in order of first use: a value or
    a key of a column, condition, row label or cell, or a result's variable, that is a definition's ID. Descriptions
    and notes are texts, whose term markers carry their own words, and are not read."""
    found = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("description", "note", "read_from", "statistic", "id"):
                    continue
                if isinstance(k, str) and k in ids and k not in found:
                    found.append(k)
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and DEF_ID.fullmatch(x) and x in ids and x not in found:
            found.append(x)
    for e in evidence:
        e = as_dict(e)
        walk(as_list(e.get("results")))
        walk(as_list(e.get("tables")))
    return found


#: Shortening a term (§3.2, from v0.45 as amended on 2026-11-29): the words an abbreviation of a term's initials leaves
#: out, and the common words written short, whole words only, longest first. The reading view (render.key_labels) and
#: warning 69 read them here.
SHORT_SMALL_WORDS = frozenset("of the a an and or for in on with to by at from".split())
SHORT_WORDS = (("moving average", "MA"), ("standard deviation", "SD"), ("confidence interval", "CI"),
               ("non-seasonal", "non-seas."), ("autoregressive", "AR"), ("automatic", "auto"),
               ("parameters", "params"), ("parameter", "param."), ("estimation", "est."), ("estimates", "est."),
               ("estimate", "est."), ("probability", "prob."), ("distribution", "distr."), ("temperature", "temp."),
               ("seasonal", "seas."), ("regression", "regr."), ("simulations", "sims"), ("simulation", "sim."),
               ("observations", "obs."), ("observation", "obs."), ("covariance", "cov."), ("variance", "var."),
               ("average", "avg."), ("maximum", "max."), ("minimum", "min."), ("number", "no."),
               ("coefficients", "coefs"), ("coefficient", "coef."), ("information", "info."))


def claimset_text(doc):
    """Every text of a claimset, joined: where shortening a term looks for an abbreviation the claimset uses."""
    out = []

    def walk(x):
        if isinstance(x, str):
            out.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(doc)
    return "\n".join(out)


def shorten_term(term, text=""):
    """A term of more than 30 characters shortened by the rules of §3.2 (*Shortening a term*), each step applied to
    what the step before left, or None when none brings it to 30 characters. `text`: the claimset's text
    (claimset_text), where an abbreviation the claimset uses is looked for. Never cuts a term short, never invents an
    abbreviation the claimset does not use."""
    if not isinstance(term, str):
        return None
    t = " ".join(term.split())
    if len(t) <= MAX_SHORT_CHARS:
        return t
    own = re.search(r"\(([A-Z][A-Za-z0-9\-]{1,11})\)$", t)                  # 1. its own abbreviation: (FDP)
    if own:
        return own.group(1)
    words = [w for w in re.sub(r"\([^)]*\)", " ", t).split() if w.lower() not in SHORT_SMALL_WORDS]
    initials = "".join(w[0] for w in words).upper()
    if len(initials) >= 2 and re.search(rf"(?<![\w-]){re.escape(initials)}(?![\w-])", text or ""):
        return initials                                                     # 2. an abbreviation the claimset uses
    t = re.sub(r"\s*\([^()]*\)$", "", re.sub(r"^(the|a|an)\s+", "", t, flags=re.I))   # 3. article, parenthesis
    if len(t) <= MAX_SHORT_CHARS:
        return t
    t = re.sub(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b",                    # 4. a capitalised name as its initials
               lambda m: "".join(w[0] for w in m.group(0).split()), t)
    if len(t) <= MAX_SHORT_CHARS:
        return t
    t = re.sub(r"\s+the\s+", " ", re.sub(r"\s+and\s+", " & ", t))         # 5. &, inner the, common words
    for word, short in SHORT_WORDS:
        t = re.sub(rf"(?<![\w-]){re.escape(word)}(?![\w-])", short, t, flags=re.I)
    return t if len(t) <= MAX_SHORT_CHARS else None


def check_short_labels(r, definitions, evidence, text=""):
    """Rule 109: a definition's `short`, when present, is a non-empty string on one line of at most 30 characters,
    plain text with no formula. Warning 69: definitions that a table, a result's variable or a condition names have
    terms longer than 30 characters, neither a `symbol` nor a `short` label, and a term that shortening (§3.2,
    shorten_term; `text`, the claimset's text) cannot bring to 30 characters, listed in one warning."""
    defs = {}
    for d in definitions:
        d = as_dict(d)
        if isinstance(d.get("id"), str):
            defs.setdefault(d["id"], d)
        if "short" not in d:
            continue
        w = f"definitions:{_h(d.get('id'))}.short"
        short = d["short"]
        if not isinstance(short, str) or not short.strip():
            r.err("109", w, "a short label for the term, plain text of at most 30 characters (§3.2)")
        elif "\n" in short.strip() or "\r" in short.strip():
            r.err("109", w, "a short label is on one line")
        elif len(short.strip()) > MAX_SHORT_CHARS:
            r.err("109", w, f"{len(short.strip())} characters: a short label has at most {MAX_SHORT_CHARS}")
        elif "$" in short:
            r.err("109", w, "plain text, no formula: a term's notation is its `symbol` (§3.2)")
    long = [k for k in _named_definitions(evidence, set(defs))
            if isinstance(defs[k].get("term"), str) and len(defs[k]["term"].strip()) > MAX_SHORT_CHARS
            and not defs[k].get("symbol") and not defs[k].get("short") and shorten_term(defs[k]["term"], text) is None]
    if long:
        r.warn("W69", "definitions", f"{', '.join(long)} {'is' if len(long) == 1 else 'are'} named in a table or a "
                                     f"result and {'has' if len(long) == 1 else 'have'} a term longer than "
                                     f"{MAX_SHORT_CHARS} characters, no symbol, and no shorter form the rules of §3.2 "
                                     f"can make: give each a `short` label, at most "
                                     f"{MAX_SHORT_CHARS} characters, so that the key under a table names it briefly "
                                     f"(§3.2)")


#: Rule 105 (§3.1): the longest title of a section.
MAX_SECTION_TITLE_CHARS = 80


def check_sections(r, head, claims):
    """The sections the claims are read in (§3.1; v0.44 as amended on 2026-11-18). Rule 105: `study.sections`, when
    present, is a non-empty list of `{title, claims}`: a title on one line of at most 80 characters, different from
    every other; a non-empty list of IDs of claims of the file that are not assumptions; no claim in two sections.
    Warning 57: a claim that is not an assumption is in no section."""
    if "sections" not in head:
        return
    sections = head["sections"]
    if not isinstance(sections, list) or not sections:
        r.err("105", "study.sections", "a non-empty list of sections, each {title, claims}, in the order they are "
                                       "read; leave the field out for a claimset without sections (§3.1)")
        return
    titles, placed = {}, {}
    for i, sec in enumerate(sections):
        w = f"study.sections[{i}]"
        if not isinstance(sec, dict):
            r.err("105", w, "a section is an object {title, claims}")
            continue
        extra = sorted(set(sec) - {"title", "claims"})
        if extra:
            r.err("105", w, f"a section has a title and its claims, and nothing else (found {', '.join(extra)})")
        title = sec.get("title")
        if not isinstance(title, str) or not title.strip():
            r.err("105", f"{w}.title", "the section's title: a few words that say what its claims are about")
        elif "\n" in title or "\r" in title or len(title.strip()) > MAX_SECTION_TITLE_CHARS:
            r.err("105", f"{w}.title", f"one line of at most {MAX_SECTION_TITLE_CHARS} characters "
                                       f"({len(title.strip())} here)")
        else:
            key = " ".join(title.split()).casefold()
            if key in titles:
                r.err("105", f"{w}.title", f"section {titles[key]} has the same title: each section has its own")
            else:
                titles[key] = i + 1
        ids = sec.get("claims")
        if not isinstance(ids, list) or not ids:
            r.err("105", f"{w}.claims", "a non-empty list of the IDs of the section's claims, in reading order")
            continue
        for cid in ids:
            c = claims.get(cid) if isinstance(cid, str) else None
            if c is None:
                r.err("105", f"{w}.claims", f"{cid!r} is not a claim of this file")
            elif is_assumption(c):
                r.err("105", f"{w}.claims", f"{cid} is an assumption: sections hold the claimset's claims; its "
                                            f"assumptions are read with the claims that rest on them")
            elif cid in placed:
                r.err("105", f"{w}.claims", f"{cid} is already in section {placed[cid]}: a claim is read once")
            else:
                placed[cid] = i + 1
    left = [cid for cid, c in claims.items() if cid not in placed and not is_assumption(c)]
    if left and placed:
        r.warn("W57", "study.sections", f"{', '.join(left)} {'is' if len(left) == 1 else 'are'} in no section: a "
                                        f"reader of the claimset by sections does not meet "
                                        f"{'it' if len(left) == 1 else 'them'} under a heading; place each claim in "
                                        f"the section it belongs to (§3.1)")


#: Rule 108 (§3.2): the fields of a definition's table.
DEFINITION_TABLE_FIELDS = ("description", "columns", "rows")


def check_definition_tables(r, definitions, ids):
    """The tables by which a claimset specifies a term (§3.2; v0.44 as amended on 2026-11-23). Rule 108: a definition's
    `tables`, when present, is a non-empty list of `{description, columns, rows}`: a description with text, a
    non-empty list of column headings with text, and a non-empty list of rows, each a list of strings, one per column.
    Their text is checked as a definition's is (term markers, rule 1)."""
    def text(s):
        return isinstance(s, str) and bool(s.strip())
    for d in definitions:
        d = as_dict(d)
        if "tables" not in d:
            continue
        dw = f"definitions:{_h(d.get('id'))}.tables"
        tables = d["tables"]
        if not isinstance(tables, list) or not tables:
            r.err("108", dw, "a non-empty list of tables, each {description, columns, rows}; leave the field out for "
                             "a term the claimset specifies by no table (§3.2)")
            continue
        for i, t in enumerate(tables):
            w = f"{dw}[{i}]"
            if not isinstance(t, dict):
                r.err("108", w, "a table is an object {description, columns, rows}")
                continue
            extra = sorted(str(k) for k in set(t) - set(DEFINITION_TABLE_FIELDS))
            if extra:
                r.err("108", w, f"a table has a description, columns and rows, and nothing else (found "
                                f"{', '.join(extra)})")
            if not text(t.get("description")):
                r.err("108", f"{w}.description", "what the table defines, as a caption says it: a sentence of text")
            else:
                text_checks(r, f"{w}.description", t["description"], ids)
            cols = t.get("columns")
            if not isinstance(cols, list) or not cols or not all(text(c) for c in cols):
                r.err("108", f"{w}.columns", "a non-empty list of the column headings, each a string with text")
                cols = None
            else:
                for c in cols:
                    text_checks(r, f"{w}.columns", c, ids)
            rows = t.get("rows")
            if not isinstance(rows, list) or not rows:
                r.err("108", f"{w}.rows", "a non-empty list of rows, each a list of cells, one per column")
                continue
            for j, row in enumerate(rows):
                rw = f"{w}.rows[{j}]"
                if not isinstance(row, list) or not all(isinstance(x, str) for x in row):
                    r.err("108", rw, "a row is a list of cells, each a string (text, or mathematics in $…$; an "
                                     "empty string for an empty cell)")
                    continue
                if cols is not None and len(row) != len(cols):
                    r.err("108", rw, f"{len(row)} cells for {len(cols)} columns: a row has one cell per column")
                for x in row:
                    text_checks(r, rw, x, ids)


def check_definition_order(r, definitions):
    """Warning 58 (§3.2; v0.44 as amended on 2026-11-18): a definition names, by `[[D4:term]]`, a definition that is
    listed after it. Definitions are listed in the order a reader needs them: what the claimset is about first, defined
    in full, and a term built on another after it."""
    at = {as_dict(d).get("id"): i for i, d in enumerate(definitions) if isinstance(as_dict(d).get("id"), str)}
    for i, d in enumerate(definitions):
        d = as_dict(d)
        if not isinstance(d.get("definition"), str) or not isinstance(d.get("id"), str):
            continue
        later = sorted({x for x in TERM_RE.findall(d["definition"]) if at.get(x, -1) > i}, key=lambda x: at[x])
        if later:
            r.warn("W58", f"definitions:{d['id']}.definition",
                   f"names {', '.join(later)}, defined after it: list definitions in the order a reader needs them, "
                   f"what the claimset is about first and in full, a term built on another after it (§3.2)")


#: Rule 90 (§3.1): the most highlights a claimset has.
MAX_HIGHLIGHTS = 5


def check_highlights(r, head, claims, definitions):
    """Rule 90: `study.highlights` is a list of one to five distinct IDs, each a claim listed in
    `study.contributions` or a definition the study introduces (no `source`)."""
    if "highlights" not in head:
        return
    hl = head["highlights"]
    if not isinstance(hl, list) or not hl or len(hl) > MAX_HIGHLIGHTS:
        r.err("90", "study.highlights", f"a list of 1 to {MAX_HIGHLIGHTS} IDs of principal claims and of the "
                                        f"study's own terms, in order of priority")
        return
    contributions = as_list(head.get("contributions"))
    defs = {_h(as_dict(d).get("id")): as_dict(d) for d in definitions}
    seen = set()
    for i, x in enumerate(hl):
        where = f"study.highlights[{i}]"
        if not isinstance(x, str) or not x:
            r.err("90", where, "the ID of a principal claim or of a definition")
            continue
        if x in seen:
            r.err("90", where, f"{x} is highlighted twice")
        seen.add(x)
        if x in claims:
            if x not in contributions:
                r.err("90", where, f"{x} is not a contribution: only principal claims are highlighted (make it "
                                   f"principal and list it in study.contributions, or highlight another claim)")
        elif x in defs:
            if defs[x].get("source") is not None:
                r.err("90", where, f"{x} is a borrowed term (it has a source): only terms the study introduces "
                                   f"are highlighted")
        else:
            r.err("90", where, f"{x} is neither a claim nor a definition of this claimset")


#: Rule 77: the limits on a submission package (§2.5), applied alike by the platform, `claimset validate` and
#: `claimset package`.
PACKAGE_MAX_FILES = 200
PACKAGE_MAX_FILE_BYTES = 50 * 1024 * 1024
PACKAGE_MAX_TOTAL_BYTES = 200 * 1024 * 1024
PACKAGE_EXTENSIONS = frozenset("""
    csv tsv json jsonl ndjson txt md xml yaml yml toml parquet feather arrow nc h5 hdf5 rds rda rdata dta sav xlsx ods
    pdf tex bib png jpg jpeg gif webp tif tiff svg wav mp3 flac ogg m4a mp4 webm mov
    r py jl m ipynb sql do sas stan c cpp h hpp f90 java js ts rs go sh""".split())
PACKAGE_PATH_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
#: The files a bag may hold beside data/ (RFC 8493 §2).
BAG_TAG_FILE_RE = re.compile(r"^(?:bagit\.txt|bag-info\.txt|manifest-[a-z0-9]+\.txt|tagmanifest-[a-z0-9]+\.txt)$")


def package_file_problems(name, size):
    """Rule 77: what is wrong with one payload file, by its path inside data/ and its size in bytes."""
    out = []
    if not PACKAGE_PATH_RE.match(name) or any(part in (".", "..") for part in name.split("/")):
        out.append("a path of letters, digits, '.', '-', '_' and '/', with no '..' (§2.5)")
        return out
    parts = name.rsplit("/", 1)[-1].lower().split(".")
    ext = parts[-2] if len(parts) > 2 and parts[-1] == "gz" else (parts[-1] if len(parts) > 1 else "")
    if ext not in PACKAGE_EXTENSIONS:
        out.append(f"file type '{ext or '(none)'}' is not accepted in a package; archives and executables are "
                   f"refused, and each file is packaged by itself (§2.5)")
    if size > PACKAGE_MAX_FILE_BYTES:
        out.append(f"{size} bytes; a packaged file is at most {PACKAGE_MAX_FILE_BYTES} bytes (§2.5)")
    return out


def package_problems(files):
    """Rule 77: [(where, message)] for a payload given as [(path inside data/, size in bytes)]."""
    out = []
    if len(files) > PACKAGE_MAX_FILES:
        out.append(("data/", f"{len(files)} files; a package holds at most {PACKAGE_MAX_FILES} (§2.5)"))
    total = sum(size for _, size in files)
    if total > PACKAGE_MAX_TOTAL_BYTES:
        out.append(("data/", f"{total} bytes in all; a package holds at most {PACKAGE_MAX_TOTAL_BYTES} (§2.5)"))
    for name, size in files:
        out += [(f"data/{name}", m) for m in package_file_problems(name, size)]
    return out


def _zip_problems(z):
    """Rule 77, before a zip is unpacked: its entries' paths, links and sizes. [(where, message)]."""
    out, payload = [], []
    names = [i.filename for i in z.infolist() if not i.is_dir()]
    tops = {n.split("/", 1)[0] for n in names}
    strip = len(tops) == 1 and all("/" in n for n in names)
    for info in z.infolist():
        name = info.filename
        if name.startswith("/") or "\\" in name or ".." in name.split("/"):
            out.append((name, "a zip entry with an absolute path or '..' (§2.5)"))
            continue
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            out.append((name, "a link; a package holds only regular files (§2.5)"))
            continue
        if info.is_dir():
            continue
        rel = name.split("/", 1)[1] if strip else name
        if rel.startswith("data/"):
            payload.append((rel[len("data/"):], info.file_size))
        elif not BAG_TAG_FILE_RE.match(rel):
            out.append((name, "outside data/; a bag holds bagit.txt, its manifests and data/ (§2.5)"))
    return out + package_problems(payload)


# ---------- Values written once (v0.48; spec §2.2 and *Changes since v0.47*) ----------
#
# From v0.48 a value that other fields of the file determine is not written by authors: the platform assigns it at
# publication (§2.2), or nothing writes it and readers compute it. The functions below compute each value for a
# file of v0.48, and read it from a file of an earlier version, where the authors wrote it; every reader of this
# package reads the values through them.

#: The first version in which these values are derived.
DERIVED_FROM = (0, 48)
#: The fields of a claim the platform assigns in files of v0.48 (§2.2): `novelty` only when a relation to another
#: work gives it (`claim_novelty`).
PLATFORM_CLAIM_FIELDS = ("role", "planning", "novelty", "limitations", "verification", "verifiability",
                         "verifiability_flags")
#: The novelty a relation to another work gives (§3.7), in order of precedence.
NOVELTY_RELATIONS = (("refutation", ("contradicts", "fails_to_replicate")), ("replication", ("replicates",)),
                     ("extension", ("extends",)))
#: The values of `novelty` authors write in files of v0.48: those no relation gives.
AUTHOR_NOVELTY = ("no_prior_found", "synthesis", "not_applicable")
OUTCOMES = ("supported", "not_supported", "inconclusive")
HYPOTHESIS_COUNTS = ("supported", "not_supported", "inconclusive", "revised", "abandoned", "open")


def is_published(doc):
    """Whether a claimset is a published file (§2.2): its entry has the version the platform assigns at publication.
    A correction or revision submission names its entry's ID, but has no version yet."""
    version = as_dict(as_dict(doc).get("entry")).get("version")
    return isinstance(version, int) and not isinstance(version, bool)


def derives(doc):
    """Whether a claimset follows v0.48 or later, where the values above are derived; a file whose version is unknown
    is read as the current version."""
    v = schema_version_tuple(as_dict(doc).get("schema_version"))
    return v is None or v >= DERIVED_FROM


def _claims_by_id(doc):
    return {c["id"]: c for c in as_list(as_dict(doc).get("claims")) if isinstance(c, dict) and isinstance(c.get("id"), str)}


def _objects_by_id(doc, key):
    return {x["id"]: x for x in as_list(as_dict(doc).get(key)) if isinstance(x, dict) and isinstance(x.get("id"), str)}


def _affected(doc):
    """claim ID -> the IDs of the limitations that affect it, in the order of `limitations` (§3.9)."""
    out = {}
    for lim in as_list(as_dict(doc).get("limitations")):
        if isinstance(lim, dict) and isinstance(lim.get("id"), str):
            for cid in as_list(lim.get("affects")):
                if isinstance(cid, str) and lim["id"] not in out.setdefault(cid, []):
                    out[cid].append(lim["id"])
    return out


def _deviated(doc):
    """The IDs of the claims a limitation of category `deviation` affects (§3.9)."""
    return {cid for lim in as_list(as_dict(doc).get("limitations")) if as_dict(lim).get("category") == "deviation"
            for cid in as_list(as_dict(lim).get("affects")) if isinstance(cid, str)}


def claim_limitations(doc, c):
    """The IDs of the limitations of a claim (§3.9): those whose `affects` names it and, in a file before v0.48, those
    its own `limitations` lists, in that order, each once."""
    cid = as_dict(c).get("id")
    out = list(_affected(doc).get(cid, [])) if isinstance(cid, str) else []
    if not derives(doc):
        out += [x for x in as_list(as_dict(c).get("limitations")) if isinstance(x, str) and x not in out]
    return out


#: From this version a formal claim, and an interpretive claim with no test or estimate, has no planning (§3.3.3,
#: *Epistemic status*): a proof is checked, not sampled, and an interpretation is argued, not tested.
UNPLANNED_KINDS_FROM = (0, 50)


def _version_at_least(doc, version):
    """Whether a claimset follows `version` or later; a file whose version is unknown is read as the current one."""
    v = schema_version_tuple(as_dict(doc).get("schema_version"))
    return v is None or v >= version


def has_no_planning(doc, c):
    """Whether a claim has no planning (§3.3.3): an assumption; and in a file of v0.50 or later a formal claim, and an
    interpretive claim with no test and no estimate (it is argued, and its checks say how far it was confirmed); in a
    file of v0.51 a prescriptive claim (a choice is made, not tested)."""
    c = as_dict(c)
    if is_assumption(c):
        return True
    if not _version_at_least(doc, UNPLANNED_KINDS_FROM):
        return False
    if c.get("type") in ("formal", "prescriptive"):        # prescriptive: from v0.51, a choice is not tested
        return True
    return c.get("type") == "interpretive" and claim_test(doc, c) is None and claim_estimate(doc, c) is None


def derived_planning(doc, c, deviated=None):
    """How a claim was planned, from its record (§3.3.3): `confirmatory` when its plan fixed a `test` or an
    `estimate` before the evidence; otherwise `exploratory`. None for a claim that has no planning
    (`has_no_planning`: an assumption, a formal claim, and an interpretive claim with no test or estimate).
    `deviated` is no longer read: a departure from the plan is the claim's limitation of category `deviation`."""
    c = as_dict(c)
    if has_no_planning(doc, c):
        return None
    if claim_estimate(doc, c) is not None or claim_test(doc, c) is not None:
        return "confirmatory"
    return "exploratory"


#: The two values of `planning` before v0.60 that said, beside confirmatory, what another field records (§3.3.3),
#: each with the words it adds to "confirmatory".
PLANNING_BEFORE_V060 = {"planned_estimate": " estimate", "confirmatory_with_deviations": " with deviations"}


def planning_words(doc, c):
    """A claim's planning as a reader is told it (reading view §2.3), for a file of any version: `exploratory`;
    `confirmatory`, with `estimate` when its plan fixed an estimate and not a test, and `with deviations` when a
    limitation of category `deviation` affects it. None for a claim with no planning. A file of v0.51 or earlier
    says the same in its `planning` (`planned_estimate`, `confirmatory_with_deviations`)."""
    c = as_dict(c)
    version = schema_version_tuple(as_dict(doc).get("schema_version"))
    if version is not None and version < schema_version_tuple(BASELINE_VERSION):
        # a file of an earlier version says it in `planning`: what it wrote, or was published with, is the record,
        # and is not derived again from its estimate and limitations
        planning = c.get("planning") if isinstance(c.get("planning"), str) else claim_planning(doc, c)
        return "confirmatory" + PLANNING_BEFORE_V060[planning] if planning in PLANNING_BEFORE_V060 else planning
    planning = claim_planning(doc, c)
    if planning != "confirmatory":
        return planning
    return ("confirmatory" + (" estimate" if claim_estimate(doc, c) is not None and claim_test(doc, c) is None else "")
            + (" with deviations" if c.get("id") in _deviated(doc) else ""))


UNPUBLISHED_RE = re.compile(r"\bunpublished\b", re.IGNORECASE)


def unpublished(target):
    """Whether a printed reference is of an unpublished work, which has no identifier to give: its text says
    "Unpublished" (§3.13, as amended on 2026-12-10)."""
    return isinstance(target, str) and bool(UNPUBLISHED_RE.search(target))


def claim_planning(doc, c):
    """A claim's planning (§3.3.3): derived from its record in a file of v0.48 or later, as written before."""
    return derived_planning(doc, c) if derives(doc) else as_dict(c).get("planning")


def _rests_on(c, claims, defs, evidence):
    """The claims a claim rests on: `depends_on`, `assumptions`, the assumptions of the evidence it cites and those
    it inherits from the terms it rests on (§3.2)."""
    out = list(as_list(c.get("depends_on"))) + list(as_list(c.get("assumptions")))
    for s in as_list(c.get("support")):
        e = evidence.get(_h(as_dict(s).get("evidence")))
        if e is not None:
            out += list(as_list(e.get("assumptions")))
    out += inherited_assumptions(c, defs, evidence)
    return [x for x in out if isinstance(x, str) and x in claims]


def derived_roles(doc):
    """claim ID -> role (§3.3, from v0.48): `principal` when `study.contributions` lists the claim; `supporting` when
    a principal claim rests on it, directly or through other claims (`depends_on`, `assumptions`, the assumptions of
    the evidence a claim cites and of the terms it rests on); otherwise `secondary`."""
    claims = _claims_by_id(doc)
    defs, evidence = _objects_by_id(doc, "definitions"), _objects_by_id(doc, "evidence")
    principal = {x for x in as_list(study_of(doc).get("contributions")) if isinstance(x, str) and x in claims}
    reached, stack = set(), list(principal)
    while stack:
        for nxt in _rests_on(claims[stack.pop()], claims, defs, evidence):
            if nxt not in reached:
                reached.add(nxt)
                stack.append(nxt)
    return {cid: "principal" if cid in principal else "supporting" if cid in reached else "secondary"
            for cid in claims}


def claim_roles(doc):
    """claim ID -> role, for a file of any version: derived from v0.48, as written before."""
    if derives(doc):
        return derived_roles(doc)
    return {cid: c.get("role") for cid, c in _claims_by_id(doc).items()}


def claim_role(doc, c):
    """A claim's role (§3.3); `claim_roles` gives every claim's at once."""
    if not derives(doc):
        return as_dict(c).get("role")
    return derived_roles(doc).get(as_dict(c).get("id"))


def relation_novelty(c):
    """The novelty a claim's relations to other works give (§3.7, from v0.48): `refutation` with `contradicts` or
    `fails_to_replicate`, else `replication` with `replicates`, else `extension` with `extends`; None without them.
    A relation within the claimset (`id_type: local`) gives none."""
    types = {as_dict(x).get("type") for x in as_list(as_dict(c).get("relations"))
             if as_dict(x).get("id_type") != "local"}
    return next((label for label, given in NOVELTY_RELATIONS if types & set(given)), None)


def claim_novelty(doc, c):
    """A claim's novelty (§3.7): in a file of v0.48 or later, what its relations give, else the authors' value
    (`no_prior_found`, `synthesis`, `not_applicable`); as written before. None for an assumption."""
    c = as_dict(c)
    if derives(doc) and not is_assumption(c):
        return relation_novelty(c) or c.get("novelty")
    return c.get("novelty")


def verified(c, doc=None):
    """Whether a claim carries `verification` (§5): it rests on `formal_proof` support, or is `formal` and argued; and,
    in a file of v0.50 or later (`doc`), it is `interpretive` and argued (support `argument`)."""
    kinds = {_h(support_kind(doc or {}, s)) for s in as_list(as_dict(c).get("support"))}
    if "formal_proof" in kinds or (as_dict(c).get("type") == "formal" and "argument" in kinds):
        return True
    return (doc is not None and _version_at_least(doc, UNPLANNED_KINDS_FROM)
            and as_dict(c).get("type") == "interpretive" and "argument" in kinds)


def derived_verification(doc, c):
    """A claim's verification, from its checks and evidence (§5, from v0.48; from v0.50 also an interpretive claim's
    that the claimset argues): `disputed` with an unresolved disputed check; else `machine_checked` when the formal
    evidence it cites has `proof_artefact` and `checker`; else `peer_checked` with a full confirmed check by a person,
    `agent_checked` with one by an agent; else `unchecked`. None for a claim that needs none."""
    c = as_dict(c)
    if not verified(c, doc):
        return None
    people = _objects_by_id(doc, "contributors")
    evidence = _objects_by_id(doc, "evidence")
    full = set()
    for ck in as_list(c.get("checks")):
        ck = as_dict(ck)
        if ck.get("outcome") == "disputed" and not ck.get("resolution"):
            return "disputed"
        if ck.get("outcome") == "confirmed" and ck.get("extent") == "full":
            full.add(as_dict(people.get(_h(ck.get("by")))).get("type"))
    if any(as_dict(e).get("proof_artefact") and as_dict(e).get("checker")
           for e in (evidence.get(_h(as_dict(s).get("evidence"))) for s in as_list(c.get("support"))
                     if support_kind(doc, s) == "formal_proof")):
        return "machine_checked"
    return "peer_checked" if "human" in full else "agent_checked" if "agent" in full else "unchecked"


def claim_verification(doc, c):
    """A claim's verification (§5): derived in a file of v0.48 or later, as written before."""
    return derived_verification(doc, c) if derives(doc) else as_dict(c).get("verification")


def study_origin(doc):
    """Whether the claimset is `native` or `converted` (§3.1): from v0.48, `converted` exactly when the study gives
    `converted_from`; as written before."""
    study = study_of(doc)
    if derives(doc):
        return "converted" if study.get("converted_from") is not None else "native"
    return study.get("origin")


def converter(doc):
    """The ID of the converting agent of a converted claimset (§3.1, §3.11): the contributor with position
    `converter` (from v0.48, the only place it is written), or `converted_from.converter` in earlier files."""
    if not derives(doc):
        named = as_dict(study_of(doc).get("converted_from")).get("converter")
        if named is not None:
            return named
    return next((p.get("id") for p in as_list(as_dict(doc).get("contributors"))
                 if isinstance(p, dict) and "converter" in as_list(p.get("positions"))), None)


def model_weights(doc, m):
    """Whether a model's weights are `open` or `api_only` (§3.12): from v0.48, `open` when the model gives
    `weights_uri`, else `api_only`; as written before (None when not given)."""
    m = as_dict(m)
    if derives(doc):
        return "open" if m.get("weights_uri") else "api_only"
    return m.get("weights")


def test_verdict(test):
    """How a test's outcome was reached (§3.3.3): `computed` when its rules are expressions over `quantities`,
    `judged` otherwise; a file before v0.48 may say so in `verdict`."""
    test = as_dict(test)
    if test.get("verdict") in ("computed", "judged"):
        return test["verdict"]
    return "computed" if test.get("quantities") else "judged"


def assumption_check(c):
    """How an assumption was checked (§3.8): `untestable` for an axiom (from v0.48 not written), else its `check`."""
    c = as_dict(c)
    if c.get("assumption_category") == "axiom" and c.get("check") is None:
        return "untestable"
    return c.get("check")


def claim_warrants(c):
    """The warrants behind a claim (§3.3, §4): its argument support entries' and its own `warrant`, each once."""
    c = as_dict(c)
    out = [as_dict(s).get("warrant") for s in as_list(c.get("support"))
           if as_dict(s).get("kind", "argument") == "argument"]            # a warrant gives the kind (§4)
    out.append(c.get("warrant"))
    return list(dict.fromkeys(x for x in out if isinstance(x, str) and x))


#: Plans (§3.3.3, *Plans*; from v0.48): a plan's ID, its bodies, and the fields of each.
PLAN_ID_RE = re.compile(r"^G[1-9]\d*$")
PLAN_BODIES = ("test", "estimate", "exploration")
PLAN_FIELDS = ("id", "planned_at", "planned_at_anchor") + PLAN_BODIES + ("ext",)       # ext: from v0.49 (§2.7)
PLAN_TEST_FIELDS = ("framework", "parameters", "quantities", "supported", "not_supported", "runs", "lab_plan",
                    "registration", "addresses", "flags")
CLAIM_RULE_FIELDS = ("framework", "parameters", "supported", "not_supported")
#: What a claim of v0.48 leaves to its plan (rule 128).
PLANNED_CLAIM_FIELDS = ("test", "estimate", "exploration", "planned_at", "planned_at_anchor")


def plans_of(doc):
    """{id: plan} of a claimset's `plans` (§3.3.3, from v0.48), the first of each ID."""
    out = {}
    for p in as_list(as_dict(doc).get("plans")):
        if isinstance(p, dict) and isinstance(p.get("id"), str):
            out.setdefault(p["id"], p)
    return out


def rule_names(test):
    """The names a test's two rules use (quantities and numeric parameters); none for text rules."""
    out = set()
    for k in ("supported", "not_supported"):
        try:
            tree = ast.parse(str(as_dict(test).get(k) or "").strip(), mode="eval")
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        out |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    return out


def with_rules(test, rules):
    """A plan's test with a claim's own `rules` (§3.3.3, *Rules per hypothesis*): its framework, its parameters
    added to the plan's (a parameter named in both taking the claim's value) and its two rules; and, of the plan's
    quantities, only those its rules use. Without `rules`, the plan's test as it is."""
    out = json.loads(json.dumps(test))
    if not isinstance(rules, dict):
        return out
    if rules.get("framework") is not None:
        out["framework"] = rules["framework"]
    if isinstance(rules.get("parameters"), dict):
        out["parameters"] = dict(as_dict(out.get("parameters")), **rules["parameters"])
    for k in ("supported", "not_supported"):
        if rules.get(k) is not None:
            out[k] = rules[k]
    if isinstance(out.get("quantities"), dict):
        used = rule_names(out)
        out["quantities"] = {k: v for k, v in out["quantities"].items() if k in used}
    return out


def _names_plan(doc, c):
    return derives(doc) and isinstance(as_dict(c).get("plan"), str)


def claim_plan(doc, c):
    """The plan a claim was planned under (§3.3.3): `{id, planned_at, planned_at_anchor, test | estimate |
    exploration}`. From v0.48 the item of `plans` its `plan` names (None when the file has no such plan); before,
    made from the claim's own fields, without an `id`. None for a claim planned under none."""
    c = as_dict(c)
    if _names_plan(doc, c):
        return plans_of(doc).get(c["plan"])
    out = {k: c[k] for k in ("planned_at", "planned_at_anchor") if k in c}
    for k in PLAN_BODIES:
        if isinstance(c.get(k), dict):
            out[k] = c[k]
            return out
    return None


def plan_test(doc, plan):
    """A plan's test as read (§3.3.3): with the quantities an extension the file declares derives from its block on
    the plan (from v0.49, §2.7: qualitative 0.2's counts), after those the test writes. None when the plan's body is
    not a test."""
    t = as_dict(plan).get("test")
    if not isinstance(t, dict):
        return None
    extra = {}
    for _name, mod in declared_extensions(doc):
        derive = getattr(mod, "test_quantities", None)
        if derive is not None and isinstance(as_dict(plan).get("ext"), dict):
            extra.update(derive(plan))
    if not extra:
        return t
    quantities = t.get("quantities")
    if quantities is not None and not isinstance(quantities, dict):
        return t                                   # malformed: rule 47 says so
    out = dict(t)
    out["quantities"] = dict(quantities or {}, **{k: v for k, v in extra.items() if k not in (quantities or {})})
    return out


def claim_test(doc, c):
    """A claim's test (§3.3.3): from v0.48 its plan's `test` with the claim's `rules`, and with the quantities an
    extension derives (`plan_test`, from v0.49); before, the claim's `test`. None for a claim without one."""
    c = as_dict(c)
    if _names_plan(doc, c):
        t = plan_test(doc, claim_plan(doc, c))
        return with_rules(t, c.get("rules")) if isinstance(t, dict) else None
    return c.get("test") if isinstance(c.get("test"), dict) else None


def test_quantities(doc, c):
    """The quantities of a claim's test, {name: quantity}, with those an extension derives (from v0.49: qualitative
    0.2 gives one for each count of the plan, `{"variable": "count: <name>"}`); empty without a test or quantities.
    A file of qualitative 0.1 writes them in the test."""
    return dict(as_dict(as_dict(claim_test(doc, c)).get("quantities")))


def claim_estimate(doc, c):
    """A claim's planned estimate (§3.3.3): from v0.48 its plan's `estimate`; before, the claim's own."""
    c = as_dict(c)
    if _names_plan(doc, c):
        e = as_dict(claim_plan(doc, c)).get("estimate")
        return e if isinstance(e, dict) else None
    return c.get("estimate") if isinstance(c.get("estimate"), dict) else None


def claim_exploration(doc, c):
    """The plan of a designed exploration a claim was drawn from (§3.3.3): from v0.48 its plan's `exploration`;
    before, the claim's own."""
    c = as_dict(c)
    if _names_plan(doc, c):
        e = as_dict(claim_plan(doc, c)).get("exploration")
        return e if isinstance(e, dict) else None
    return c.get("exploration") if isinstance(c.get("exploration"), dict) else None


def plan_lab_plan(plan):
    """The lab-record plan a plan was recorded as (its body's `lab_plan`), or None."""
    for k in PLAN_BODIES:
        lp = as_dict(as_dict(plan).get(k)).get("lab_plan")
        if isinstance(lp, str) and lp:
            return lp
    return None


def _with_plans(out):
    """A file of v0.48 or later read with its plans, in place (§3.3.3): each claim that names a plan gets its
    test, estimate or exploration and the plan's time and anchor, where files before v0.48 wrote them, with `plan`
    kept beside them and its `rules` merged into its test; each entry of `not_claimed` that names a plan gets the
    plan's `lab_plan`."""
    plans = plans_of(out)
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict) or not isinstance(c.get("plan"), str) or c["plan"] not in plans:
            continue
        p = plans[c["plan"]]
        for k in ("planned_at", "planned_at_anchor"):
            if k in p:
                _placed(c, k, p[k], ("plan", "planning_changed", "hypothesis"))
        for k in PLAN_BODIES:
            if isinstance(p.get(k), dict):
                body = claim_test(out, c) if k == "test" else json.loads(json.dumps(p[k]))
                _placed(c, k, body, ("planned_at_anchor", "planned_at", "plan"))
        c.pop("rules", None)
    for x in as_list(as_dict(as_dict(study_of(out)).get("exploration")).get("not_claimed")):
        if isinstance(x, dict) and isinstance(x.get("plan"), str) and plan_lab_plan(plans.get(x["plan"])):
            _placed(x, "lab_plan", plan_lab_plan(plans[x["plan"]]), ("plan", "lab_event"))
    return out


def check_plans_v048(r, doc, ids):
    """Rules 126 to 128 (§3.3.3, *Plans*; from v0.48): the plans of a claimset, each written once, named by the
    claims and `not_claimed` entries they decided, and nothing of a plan written on a claim."""
    plans = doc.get("plans")
    if "plans" in doc and not isinstance(plans, list):
        r.err("126", "plans", "a list of plans {id, planned_at, planned_at_anchor, test | estimate | exploration}")
        plans = []
    seen, lab_plans = set(), {}
    for i, p in enumerate(as_list(plans)):
        if not isinstance(p, dict):
            r.err("126", f"plans[{i}]", "an object {id, planned_at, planned_at_anchor, test | estimate | exploration}")
            continue
        pid = p.get("id")
        w = f"plans:{pid}" if isinstance(pid, str) else f"plans[{i}]"
        if not (isinstance(pid, str) and PLAN_ID_RE.match(pid)):
            r.err("126", f"{w}.id", "G followed by a number (G1, G2, …)")
        elif pid in seen:
            r.err("126", f"{w}.id", f"{pid} is the ID of another plan")
        seen.add(_h(pid))
        for f in p:
            if f not in PLAN_FIELDS:
                r.err("126", f"{w}.{f}", f"not a field of a plan ({', '.join(PLAN_FIELDS)})")
        if "planned_at" in p and not (isinstance(p["planned_at"], str) and DATETIME_RE.match(p["planned_at"])):
            r.err("126", f"{w}.planned_at", "when the plan was recorded (ISO 8601, UTC)")
        if "planned_at_anchor" in p:
            check_enum(r, "126", f"{w}.planned_at_anchor", p["planned_at_anchor"], "anchor")
        bodies = [k for k in PLAN_BODIES if k in p]
        if len(bodies) != 1:
            r.err("126", w, "exactly one of test, estimate and exploration: what the plan fixed")
        # what a body gives is checked of the claims that name the plan, as their own (rules 47, 81, 95, 112, 117)
        for k in bodies:
            body = p[k]
            bw = f"{w}.{k}"
            if not isinstance(body, dict):
                r.err("126", bw, "an object")
                continue
            if k == "test":
                for f in body:
                    if f not in PLAN_TEST_FIELDS and f != "verdict":                  # a verdict: rule 118
                        r.err("126", f"{bw}.{f}", f"not a field of a test ({', '.join(PLAN_TEST_FIELDS)})")
            lp = body.get("lab_plan")
            if isinstance(lp, str) and lp:
                if lp in lab_plans:
                    r.err("126", f"{bw}.lab_plan", f"{lp} is the lab-record plan of {lab_plans[lp]} too: a plan "
                                                   f"is written once, and each claim it decided names it")
                else:
                    lab_plans[lp] = pid
    plans = plans_of(doc)
    named = set()
    claims = [as_dict(c) for c in as_list(doc.get("claims"))]
    by_plan = {}
    for c in claims:
        w = f"claims:{c.get('id')}"
        for f in PLANNED_CLAIM_FIELDS:
            if f in c:
                r.err("128", f"{w}.{f}", f"its plan holds it: list the plan in plans and name it in the claim's "
                                         f"plan (from v0.48, §3.3.3). `claimset migrate` converts a file of v0.47")
        if "plan" in c:
            pid = c["plan"]
            if not (isinstance(pid, str) and pid in plans):
                r.err("127", f"{w}.plan", f"{pid!r} is not the ID of a plan of plans")
            else:
                named.add(pid)
                by_plan.setdefault(pid, []).append(c)
        if "rules" in c:
            check_claim_rules(r, c, w, plans)
    for pid, cs in by_plan.items():
        test = plans[pid].get("test")
        own = [c for c in cs if "rules" in c]
        if own and len(own) != len(cs):
            r.err("127", f"claims:{','.join(str(c.get('id')) for c in cs if 'rules' not in c)}.rules",
                  f"the other claims of {pid} give their own rules: when its hypotheses are decided by rules of "
                  f"their own, every claim of the plan gives them")
        if own and isinstance(test, dict):
            for k in ("supported", "not_supported"):
                if k in test:
                    r.err("127", f"plans:{pid}.test.{k}", "its claims give their own rules: the plan's test gives "
                                                          "only what its hypotheses share")
    exp = as_dict(as_dict(doc.get("study")).get("exploration"))
    for i, x in enumerate(as_list(exp.get("not_claimed"))):
        x = as_dict(x)
        w = f"study.exploration.not_claimed[{i}]"
        if "lab_plan" in x:
            r.err("128", f"{w}.lab_plan", "its plan holds it: name the plan in plan (from v0.48, §3.1.1)")
        if "plan" in x:
            p = plans.get(x["plan"]) if isinstance(x["plan"], str) else None
            if p is None:
                r.err("127", f"{w}.plan", f"{x['plan']!r} is not the ID of a plan of plans")
            else:
                named.add(x["plan"])
                if not (isinstance(p.get("test"), dict) or isinstance(p.get("estimate"), dict)) \
                        or not plan_lab_plan(p):
                    r.err("127", f"{w}.plan", f"{x['plan']} is not a test or an estimate of a lab-record plan")
        elif "lab_plan" not in x:
            r.err("127", f"{w}.plan", "the plan whose verdict or estimate this is: the ID of an item of plans")
    for pid in plans:
        if pid not in named:
            r.err("127", f"plans:{pid}", "named by no claim and by no entry of not_claimed: name it where it "
                                         "decided a claim, or remove it")


def check_claim_rules(r, c, w, plans):
    """Rule 127: a claim's own rules, over its plan's test (§3.3.3, *Rules per hypothesis*)."""
    rules = c.get("rules")
    if not isinstance(rules, dict):
        r.err("127", f"{w}.rules", "an object {framework, parameters, supported, not_supported}")
        return
    for f in rules:
        if f not in CLAIM_RULE_FIELDS:
            r.err("127", f"{w}.rules.{f}", f"not a field of a claim's rules ({', '.join(CLAIM_RULE_FIELDS)})")
    for f in ("supported", "not_supported"):
        if not (isinstance(rules.get(f), str) and rules[f].strip()):
            r.err("127", f"{w}.rules.{f}", "the rule for this outcome")
    if "parameters" in rules and not isinstance(rules["parameters"], dict):
        r.err("127", f"{w}.rules.parameters", "an object {name: value}")
    p = plans.get(c.get("plan")) if isinstance(c.get("plan"), str) else None
    if p is None:
        return
    test = p.get("test")
    if not isinstance(test, dict):
        r.err("127", f"{w}.rules", f"{c.get('plan')} is not a test: only a test has rules")
        return
    if "framework" in rules and rules["framework"] == test.get("framework"):
        r.err("127", f"{w}.rules.framework", f"the framework of {c.get('plan')}: give it there only")
    shared = as_dict(test.get("parameters"))
    for k, v in as_dict(rules.get("parameters")).items():
        if k in shared and shared[k] == v:
            r.err("127", f"{w}.rules.parameters.{k}", f"the value {c.get('plan')} gives: give it there only")


def figure_data(a):
    """The bulk data a figure is drawn from (§3.6): the artefacts its `shows` names, and, in a file before v0.48,
    its `underlying_data`."""
    a = as_dict(a)
    out = [x for x in as_list(a.get("shows")) if isinstance(x, str) and re.match(r"^A\d+$", x)]
    if isinstance(a.get("underlying_data"), str) and a["underlying_data"] not in out:
        out.insert(0, a["underlying_data"])
    return out


def read_off(doc, aid):
    """The results read off an artefact (§3.4, `read_from`), as references `E2.R1`, in the order of the file."""
    out = []
    for e in as_list(as_dict(doc).get("evidence")):
        e = as_dict(e)
        for x in as_list(e.get("results")):
            x = as_dict(x)
            if as_dict(x.get("read_from")).get("artefact") == aid and isinstance(e.get("id"), str) \
                    and isinstance(x.get("id"), str):
                out.append(f"{e['id']}.{x['id']}")
    return out


def figure_shows(doc, a):
    """What a figure shows (§3.6): the observations its `shows` names and the results read off it (`read_from`).
    From v0.48 `shows` names only the former (rule 67); a file before v0.48 may name a result in both, given once
    here."""
    a = as_dict(a)
    out = [x for x in as_list(a.get("shows")) if isinstance(x, str)]
    return out + [x for x in read_off(doc, a.get("id")) if x not in out]


def evidence_preregistered(doc, e):
    """Whether an evidence object's analysis was registered before the data were seen (§3.4): from v0.48, whether a
    claim citing it names a registration in its `test` or `estimate`; in earlier files, its `preregistered`."""
    e = as_dict(e)
    if not derives(doc):
        return e.get("preregistered")
    eid = e.get("id")
    for c in as_list(as_dict(doc).get("claims")):
        c = as_dict(c)
        if any(as_dict(s).get("evidence") == eid for s in as_list(c.get("support"))) and (
                as_dict(claim_test(doc, c)).get("registration") or
                as_dict(claim_estimate(doc, c)).get("registration")):
            return True
    return False


def definition_unit(doc, variable):
    """The unit of a variable named by a definition's ID (§3.2), or None."""
    if not isinstance(variable, str):
        return None
    d = _objects_by_id(doc, "definitions").get(variable)
    u = as_dict(d).get("unit")
    return u if isinstance(u, str) and u.strip() else None


def observation_unit(doc, variable, unit=None):
    """The unit of an observation (§3.4): its own `unit`, else (from v0.48) its variable's definition's."""
    if isinstance(unit, str) and unit.strip():
        return unit
    return definition_unit(doc, variable) if derives(doc) else unit


DEPARTURE_KINDS = ("misprint", "correction", "inferred")


def departures(doc):
    """Where a claimset departs from the source it restates (§3.1): the entries of `study.departures`, each
    `{kind, field, where, printed, recorded, reason, found_by, against}`; `against` is `source` (a converted
    claimset's source) or `published` (the published paper a native claimset restates). `kind`: `misprint` (an
    evident error of the source, corrected), `correction` (the authors correct their published paper) or `inferred`
    (a field the conversion inferred, which the source does not state)."""
    study = study_of(doc)
    against = "source" if study.get("converted_from") is not None else "published"
    return [dict(x, against=against) for x in as_list(study.get("departures")) if isinstance(x, dict)]


def corrections(doc):
    """The departures that correct the source (§3.1): those of kind `misprint` or `correction`."""
    return [x for x in departures(doc) if x.get("kind") != "inferred"]


def inferred_fields(doc, c):
    """The field paths of a claim that a conversion inferred (§3.1): the `field` of each departure of kind `inferred`
    or `misprint` that names the claim, without the claim's ID (`statement`, `about.subject`)."""
    cid = as_dict(c).get("id")
    return [x["field"].split(".", 1)[1] for x in departures(doc)
            if x["against"] == "source" and isinstance(x.get("field"), str) and x["field"].split(".")[0] == cid
            and "." in x["field"]]


def support_kind(doc, s, evidence=None):
    """The kind of a support entry (§4): what it writes, or the kind that what it points to gives: its evidence's
    profile, `argument` for a warrant, `cited` for a reference or a target with its ID type. None when neither."""
    s = as_dict(s)
    if "kind" in s:
        return s["kind"]
    return derived_support_kind(doc, s, evidence)


def with_support_kinds(doc):
    """`doc`, or a copy of it in which each support entry that writes no `kind` has the kind that what it points to
    gives (§4), for the code that reads a support entry's kind."""
    evidence = _objects_by_id(doc, "evidence")
    if not any(isinstance(s, dict) and "kind" not in s and derived_support_kind(doc, s, evidence)
               for c in as_list(as_dict(doc).get("claims")) for s in as_list(as_dict(c).get("support"))):
        return doc
    out = dict(doc)
    out["claims"] = []
    for c in as_list(doc.get("claims")):
        if isinstance(c, dict) and isinstance(c.get("support"), list):
            c = dict(c, support=[dict({"kind": derived_support_kind(doc, s, evidence)}, **s)
                                 if isinstance(s, dict) and "kind" not in s and derived_support_kind(doc, s, evidence)
                                 else s for s in c["support"]])
        out["claims"].append(c)
    return out


def derived_support_kind(doc, s, evidence=None):
    """The kind that what a support entry points to gives (§4), or None: the authors then write `kind`."""
    s = as_dict(s)
    if "evidence" in s:
        if evidence is None:
            evidence = _objects_by_id(doc, "evidence")
        profile = as_dict(evidence.get(_h(s.get("evidence")))).get("profile")
        return next((k for k, p in SUPPORT_PROFILE.items() if p == profile), None)
    if "warrant" in s:
        return "argument"
    if "reference" in s or ("target" in s and "id_type" in s):
        return "cited"
    return None


def _counted(counts, keys):
    """A count object with its `total`: the sum of `keys`, each 0 when not an integer."""
    counts = dict(as_dict(counts))
    counts["total"] = sum(v for v in (counts.get(k, 0) for k in keys)
                          if isinstance(v, int) and not isinstance(v, bool))
    return counts


def derived_tests(doc):
    """The planned tests of the lab record that ran, by verdict (§3.1.1, from v0.48): the claims whose test names a
    lab-record plan, by outcome, and the verdicts of `exploration.not_claimed`."""
    out = dict.fromkeys(OUTCOMES, 0)
    for c in as_list(as_dict(doc).get("claims")):
        c = as_dict(c)
        oc = _h(as_dict(c.get("hypothesis")).get("outcome"))
        if as_dict(claim_test(doc, c)).get("lab_plan") and oc in out:
            out[oc] += 1
    for x in as_list(as_dict(study_of(doc).get("exploration")).get("not_claimed")):
        if _h(as_dict(x).get("outcome")) in out:
            out[x["outcome"]] += 1
    return out


def stage_questions(exploration):
    """The study's questions in `exploration.stages` (§3.1.1), in order."""
    return [x["question"] for x in as_list(as_dict(exploration).get("stages"))
            if isinstance(x, dict) and isinstance(x.get("question"), str)]


def exploration_counts(doc):
    """The exploration summary (§3.1.1) with every count a reader shows, for a file of any version: a copy of
    `exploration` with `questions` (a number), `hypotheses`, `tests` and `runs` with their `total`, and, with
    `covers`, its `questions` (a list) and the lab's totals. From v0.48 the totals are sums, `tests` comes from the
    claims and `not_claimed`, and the questions are those of `stages` (or, without `stages`, counted in
    `questions`); before, as written. None without `exploration`."""
    exp = study_of(doc).get("exploration")
    if not isinstance(exp, dict):
        return None
    out = json.loads(json.dumps(exp))
    if not derives(doc):
        return out
    if "stages" in exp or not isinstance(exp.get("questions"), int):
        out["questions"] = len(stage_questions(exp))
    out["hypotheses"] = _counted(exp.get("hypotheses"), HYPOTHESIS_COUNTS)
    out["tests"] = _counted(derived_tests(doc), OUTCOMES)
    runs = as_dict(exp.get("runs"))
    out["runs"] = _counted(runs, ("confirmatory", "exploratory"))
    if isinstance(exp.get("covers"), dict):
        cov = out["covers"]
        cov["questions"] = stage_questions(exp)
        lab = as_dict(cov.get("lab"))
        if lab:
            lab["hypotheses"] = _counted(lab.get("hypotheses"), HYPOTHESIS_COUNTS)
            lab["tests"] = _counted(lab.get("tests"), OUTCOMES)
            cov["lab"] = lab
    return out


def estimate_result(e):
    """The single estimate of a `quant` evidence object written in its own fields (`estimand`, `estimate`,
    `interval`, `uncertainty`; files before v0.48) as a result entry `{id, variable, value, interval, uncertainty}`
    with the next free result ID; None when it has none. From v0.48 it is a result. (`n`, the number of
    observations, stays the evidence's.)"""
    e = as_dict(e)
    if e.get("profile") != "quant" or all(e.get(k) is None for k in ("estimand", "estimate", "interval",
                                                                       "uncertainty")):
        return None
    taken = {as_dict(x).get("id") for x in as_list(e.get("results"))}
    n = 1
    while f"R{n}" in taken:
        n += 1
    out = {"id": f"R{n}", "variable": e.get("estimand") if e.get("estimand") is not None else "estimate"}
    for k, to in (("estimate", "value"), ("interval", "interval"), ("uncertainty", "uncertainty")):
        if e.get(k) is not None:
            out[to] = e[k]
    return out


def evidence_results(doc, e):
    """An evidence object's result entries (§3.4), for a file of any version: its `results`, and, in a file before
    v0.48, its single estimate as one more result (`estimate_result`)."""
    e = as_dict(e)
    out = [x for x in as_list(e.get("results")) if isinstance(x, dict)]
    extra = None if derives(doc) else estimate_result(e)
    return out + ([extra] if extra else [])


def platform_values(doc):
    """What the platform writes into a claimset of v0.48 or later at publication besides `entry` (§2.2): for each
    claim its `role`, `planning`, `limitations` (when any limitation affects it), `verification` (when it needs
    one) and `novelty` (when a relation gives it); the study's `origin`; each model's `weights`. Computed from the
    file. {"claims": {id: {field: value}}, "origin": …, "weights": {model ID: …}}."""
    doc = with_support_kinds(doc)
    roles, affected, deviated = derived_roles(doc), _affected(doc), _deviated(doc)
    claims = {}
    for cid, c in _claims_by_id(doc).items():
        values = {"role": roles.get(cid)}
        for k, v in (("planning", derived_planning(doc, c, deviated)), ("novelty", None if is_assumption(c) else
                     relation_novelty(c)), ("limitations", affected.get(cid)),
                     ("verification", derived_verification(doc, c))):
            if v:
                values[k] = v
        claims[cid] = values
    return {"claims": claims, "origin": study_origin(doc),
            "weights": {mid: model_weights(doc, m) for mid, m in _objects_by_id(doc, "models").items()}}


#: Where each value the platform writes goes in a claim: after the first of these fields the claim has.
_CLAIM_PLACE = {"role": ("type", "about", "summary", "name", "statement"), "novelty": ("role", "type"),
                "planning": ("hypothesis", "checks", "verification", "relations", "depends_on", "warrant",
                             "strength", "support"),
                "limitations": ("assumptions", "support"), "verification": ("relations", "depends_on", "warrant",
                                                                            "strength", "support"),
                "verifiability": ("strength", "limitations", "assumptions", "support"),
                "verifiability_flags": ("verifiability",)}


def _placed(obj, key, value, after):
    """`obj` with `key` set to `value`: where it was, or after the first of `after` that `obj` has, or at the end."""
    if key in obj:
        obj[key] = value
        return obj
    at = next((k for k in after if k in obj), None)
    if at is None:
        obj[key] = value
        return obj
    out = {}
    for k, v in obj.items():
        out[k] = v
        if k == at:
            out[key] = value
    obj.clear()
    obj.update(out)
    return obj


def with_platform_values(doc, computed=None):
    """A copy of a claimset with what the platform writes at publication (§2.2) besides `entry`: in a file of v0.48
    or later, the values of `platform_values`, and no `entry.based_on`, which a published file does not keep (§9:
    `previous_version` names the version); in a file of any version, each claim's `verifiability` and
    `verifiability_flags`, from a validation report's `computed` (validated here when not given). The file as it
    would be published, for scoring it or drawing its pages; nothing else changes. A published file keeps the values
    it carries, the record, and gets only those it lacks; a submission gets all of them (it may carry none, rule 24).
    A claim bundle is copied as it is."""
    out = json.loads(json.dumps(doc))
    if "bundle_of" in as_dict(out):              # part of a claimset (§2.3): nothing can be computed from it
        return out
    keep = is_published(out)                     # a published file's values are the record: only absent ones added
    if computed is None:
        computed = validate(out).computed
    values = platform_values(out) if derives(out) else None
    if values and isinstance(out.get("entry"), dict):
        out["entry"].pop("based_on", None)       # published, previous_version names the version before (§9, v0.48)
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        given = dict(as_dict(values["claims"].get(_h(c.get("id"))))) if values else {}
        v = computed.get(c.get("id")) if isinstance(computed, dict) else None
        if isinstance(v, dict):
            given.update({k: v[k] for k in ("verifiability", "verifiability_flags") if k in v})
        for k in PLATFORM_CLAIM_FIELDS:
            if k in given and not (keep and k in c):
                _placed(c, k, given[k], _CLAIM_PLACE.get(k, ()))
        if values:
            for i, sup in enumerate(as_list(c.get("support"))):     # the kind what the entry points to gives (§4)
                if isinstance(sup, dict) and "kind" not in sup and derived_support_kind(out, sup):
                    c["support"][i] = dict({"kind": derived_support_kind(out, sup)}, **sup)
    if values:
        study = out.get("study")
        if isinstance(study, dict) and not (keep and "origin" in study):
            _placed(study, "origin", values["origin"], ("contribution_record", "autonomy", "published_as",
                                                        "contributions"))
        for m in as_list(out.get("models")):
            if isinstance(m, dict) and m.get("id") in values["weights"] and not (keep and "weights" in m):
                _placed(m, "weights", values["weights"][m["id"]], ("identifier", "version"))
    return out


def with_verifiability(doc, computed=None):
    """`with_platform_values`, by its earlier name: the file as it would be published."""
    return with_platform_values(doc, computed)


def without_platform_values(doc):
    """A copy of a published claimset without what the platform writes into its claims, study and models (§2.2):
    each claim's `verifiability` and `verifiability_flags`, and, in a file of v0.48 or later, the values of
    `platform_values` (a claim's `novelty` only when a relation gives it). The start of a correction or revision."""
    out = json.loads(json.dumps(doc))
    later = derives(out)
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        for k in ("verifiability", "verifiability_flags") + (("role", "planning", "limitations", "verification")
                                                               if later else ()):
            c.pop(k, None)
        if later and relation_novelty(c) and not is_assumption(c):
            c.pop("novelty", None)
        for sup in as_list(c.get("support")):                # the kind what the entry points to gives (§4)
            if isinstance(sup, dict) and "kind" in sup and derived_support_kind(out, sup) == sup["kind"]:
                del sup["kind"]
    if later:
        as_dict(out.get("study")).pop("origin", None)
        for m in as_list(out.get("models")):
            if isinstance(m, dict):
                m.pop("weights", None)
    return out


#: Fields v0.48 removed (rule 118): where each fact is now written. (object kind, field) -> what to do instead.
REMOVED_V048 = {
    "exploration.hypotheses.total": "the sum of the other hypothesis counts",
    "exploration.tests": "counted from the claims whose test names a lab-record plan and from not_claimed",
    "exploration.runs.total": "confirmatory + exploratory",
    "exploration.questions": "the number of questions stages lists; give it only without stages",
    "exploration.covers.questions": "the study's questions are those stages lists",
    "exploration.covers.lab.hypotheses.total": "the sum of the other hypothesis counts",
    "exploration.covers.lab.tests.total": "the sum of the verdict counts",
    "converted_from.converter": "the contributor with position converter",
    "converted_from.corrections": "study.departures",
    "published_as.corrections": "study.departures",
    "study.corrections": "study.departures (the same entries; a field a conversion inferred is one of kind inferred)",
    "claim.provenance": "a native claimset is its authors' own, a converted one gives source_spans; a field the "
                        "conversion inferred is a departure of kind inferred (study.departures)",
    "claim.field_provenance": "a departure of kind inferred naming the field (study.departures)",
    "claim.assessments": "strength: {level, rationale}, the authors' one judgement",
    "test.verdict": "computed when the test has quantities, judged when its rules are text",
    "evidence.preregistered": "a claim citing the evidence names its registration in its plan's test or estimate",
    "evidence.estimand": "a result: {variable, value, interval, uncertainty}",
    "artefact.underlying_data": "the figure's shows names the data artefact",
}
QUANT_SHORTCUT = ("estimand", "estimate", "interval", "uncertainty")


def _removed(r, where, key):
    r.err("118", where, f"not written: {REMOVED_V048[key]} (`claimset migrate` converts it)")


def check_removed_v048(r, doc):
    """Rule 118 (from v0.48): fields whose value other fields determine, or that repeat another field, are not
    written: each fact is written once (§2.6, *Changes since v0.47*)."""
    study = study_of(doc)
    exp = study.get("exploration")
    if isinstance(exp, dict):
        if "total" in as_dict(exp.get("hypotheses")):
            _removed(r, "study.exploration.hypotheses.total", "exploration.hypotheses.total")
        if "tests" in exp:
            _removed(r, "study.exploration.tests", "exploration.tests")
        if "total" in as_dict(exp.get("runs")):
            _removed(r, "study.exploration.runs.total", "exploration.runs.total")
        if "questions" in exp and "stages" in exp:
            _removed(r, "study.exploration.questions", "exploration.questions")
        cov = as_dict(exp.get("covers"))
        if "questions" in cov:
            _removed(r, "study.exploration.covers.questions", "exploration.covers.questions")
        for part in ("hypotheses", "tests"):
            if "total" in as_dict(as_dict(cov.get("lab")).get(part)):
                _removed(r, f"study.exploration.covers.lab.{part}.total", f"exploration.covers.lab.{part}.total")
    cf = study.get("converted_from")
    for f in ("converter", "corrections"):
        if f in as_dict(cf):
            _removed(r, f"study.converted_from.{f}", f"converted_from.{f}")
    if "corrections" in as_dict(study.get("published_as")):
        _removed(r, "study.published_as.corrections", "published_as.corrections")
    if "corrections" in study:
        _removed(r, "study.corrections", "study.corrections")
    for c in as_list(doc.get("claims")):
        c = as_dict(c)
        for f in ("provenance", "field_provenance", "assessments"):
            if f in c:
                _removed(r, f"claims:{c.get('id')}.{f}", f"claim.{f}")
        if "verdict" in as_dict(c.get("test")):
            _removed(r, f"claims:{c.get('id')}.test.verdict", "test.verdict")
    for i, p in enumerate(as_list(doc.get("plans"))):
        if "verdict" in as_dict(as_dict(p).get("test")):
            pid = as_dict(p).get("id")
            _removed(r, f"plans:{pid}.test.verdict" if isinstance(pid, str) else f"plans[{i}].test.verdict",
                     "test.verdict")
    for e in as_list(doc.get("evidence")):
        e = as_dict(e)
        if "preregistered" in e:
            _removed(r, f"evidence:{e.get('id')}.preregistered", "evidence.preregistered")
        if e.get("profile") == "quant":
            for f in QUANT_SHORTCUT:
                if f in e:
                    _removed(r, f"evidence:{e.get('id')}.{f}", "evidence.estimand")
    for a in as_list(doc.get("artefacts")):
        if "underlying_data" in as_dict(a):
            _removed(r, f"artefacts:{a.get('id')}.underlying_data", "artefact.underlying_data")


def check_platform_values(r, doc, published):
    """Rules 24, 27 and 13 for what the platform writes into a claimset of v0.48 (§2.2): absent from a submission;
    in a published file present where computed, and equal to what is computed."""
    values = platform_values(doc)
    evidence = _objects_by_id(doc, "evidence")
    for c in as_list(doc.get("claims")):
        if not isinstance(c, dict):
            continue
        w = f"claims:{c.get('id')}"
        mine = as_dict(values["claims"].get(_h(c.get("id"))))
        if not published:
            for f in ("role", "planning", "limitations", "verification", "verifiability", "verifiability_flags"):
                if f in c:
                    r.err("137", f"{w}.{f}", f"assigned by the platform (§2.2): {DERIVED_WHY[f]}; remove it")
            if "novelty" in c and not is_assumption(c) and (c.get("novelty") not in AUTHOR_NOVELTY or "novelty" in mine):
                r.err("137", f"{w}.novelty", "assigned by the platform when a relation to another work gives it (§3.7): "
                                            "contradicts or fails_to_replicate make a refutation, replicates a "
                                            "replication, extends an extension; remove it" + (
                                                "" if "novelty" in mine else
                                                f" and give the relation, or write one of {', '.join(AUTHOR_NOVELTY)}"))
        for i, s in enumerate(as_list(c.get("support"))):
            given = derived_support_kind(doc, s, evidence)
            if given is None or not isinstance(s, dict):
                continue
            sw = f"{w}.support[{i}].kind"
            if not published and "kind" in s:
                r.err("137", sw, f"assigned by the platform (§4): what the entry points to gives it ({given}); "
                                 f"remove it")
            elif published and "kind" not in s:
                r.err("27", sw, "platform-assigned field missing from published file")
            elif published and s["kind"] != given:
                r.err("13", sw, f"expected {json.dumps(given)}, found {json.dumps(s['kind'])}")
        if not published:
            continue
        for f in ("role", "planning", "limitations", "verification", "novelty"):
            expected, got = mine.get(f), c.get(f)
            if f == "novelty" and expected is None:
                continue
            if expected is not None and f not in c:
                r.err("27", f"{w}.{f}", "platform-assigned field missing from published file")
            elif expected != got:
                r.err("13", f"{w}.{f}", f"expected {json.dumps(expected)}, found {json.dumps(got)}")
    study = as_dict(doc.get("study"))
    models = [m for m in as_list(doc.get("models")) if isinstance(m, dict)]
    if not published:
        if "origin" in study:
            r.err("137", "study.origin", f"assigned by the platform (§2.2): {DERIVED_WHY['origin']}; remove it")
        for m in models:
            if "weights" in m:
                r.err("137", f"models:{m.get('id')}.weights", f"assigned by the platform (§2.2): "
                                                            f"{DERIVED_WHY['weights']}; remove it")
        return
    for where, got, expected, present in [("study.origin", study.get("origin"), values["origin"], "origin" in study)] + [
            (f"models:{m.get('id')}.weights", m.get("weights"), values["weights"].get(_h(m.get("id"))), "weights" in m)
            for m in models]:
        if not present:
            r.err("27", where, "platform-assigned field missing from published file")
        elif got != expected:
            r.err("13", where, f"expected {json.dumps(expected)}, found {json.dumps(got)}")


DERIVED_WHY = {
    "role": "principal when study.contributions lists the claim, supporting when a principal claim rests on it, "
            "otherwise secondary",
    "planning": "confirmatory with a test or an estimate (a departure from the plan is a limitation of "
                "category deviation); otherwise exploratory; none for a formal claim, or an "
                "interpretive claim with no test or estimate (from v0.50)",
    "limitations": "the limitations whose affects names the claim",
    "support.kind": "the kind what the entry points to gives: its evidence's profile, argument for a warrant, cited "
                    "for a reference or a target",
    "verification": "computed from the claim's checks and its formal evidence (§5), for a proof and (from v0.50) "
                    "an argued interpretation",
    "verifiability": "computed from the availability of what the claim rests on (§5)",
    "verifiability_flags": "computed with verifiability (§5)",
    "origin": "converted when the study gives converted_from, otherwise native",
    "weights": "open when the model gives weights_uri, otherwise api_only",
}


def check_departures(r, doc, ids):
    """Rule 119: `study.departures`, the one list of where a claimset departs from its source (§3.1)."""
    study = study_of(doc)
    if "departures" not in study:
        return
    cs, w = study.get("departures"), "study.departures"
    converted = study.get("converted_from") is not None
    if not converted and study.get("published_as") is None:
        r.err("119", w, "departures from a source: from a converted claimset's source (converted_from) or from the "
                        "published paper a native claimset restates (published_as)")
    if not isinstance(cs, list) or not cs:
        r.err("119", w, "a non-empty list of {kind, field, where, printed, recorded, reason, found_by}")
        return
    allowed = ("misprint", "inferred") if converted else ("misprint", "correction")
    for i, x in enumerate(cs):
        xw = f"{w}[{i}]"
        if not isinstance(x, dict):
            r.err("119", xw, "an object {kind, field, where, printed, recorded, reason, found_by}")
            continue
        for f in x:
            if f not in ("kind", "field", "where", "printed", "recorded", "reason", "found_by"):
                r.err("119", f"{xw}.{f}", "not a field of a departure (kind, field, where, printed, recorded, "
                                          "reason, found_by)")
        kind = x.get("kind")
        if _h(kind) not in DEPARTURE_KINDS:
            r.err("119", f"{xw}.kind", "misprint, correction or inferred")
        elif kind not in allowed:
            r.err("119", f"{xw}.kind", "a conversion corrects only evident errors of its source (misprint) and says "
                                       "what it inferred (inferred); a correction of the source's findings is its "
                                       "authors' to make" if converted else
                                       "a native claimset infers nothing from a source: misprint or correction")
        inferred = kind == "inferred"
        for f in ("field", "where", "reason") + (() if inferred else ("printed", "recorded")):
            if not (isinstance(x.get(f), str) and x[f].strip()):
                r.err("119", f"{xw}.{f}", "non-empty text")
        if inferred:
            if "printed" in x:
                r.err("119", f"{xw}.printed", "an inferred field has no printed text: the source does not state it")
            if "recorded" in x and not (isinstance(x["recorded"], str) and x["recorded"].strip()):
                r.err("119", f"{xw}.recorded", "non-empty text when given")
        fld = x.get("field")
        if isinstance(fld, str) and fld.split(".")[0] not in ids:
            r.err("119", f"{xw}.field", f"'{fld}' does not begin with the ID of an object in the file")
        elif converted and isinstance(fld, str) and "." not in fld and kind == "misprint":
            r.err("119", f"{xw}.field", "the corrected field: an object ID and a field path (C28.statement)")
        if "found_by" in x and not any(as_dict(p).get("id") == x["found_by"] for p in as_list(doc.get("contributors"))):
            r.err("119", f"{xw}.found_by", "the ID of a contributor")


def check_units_v048(r, doc):
    """Rule 120 and warning 72 (from v0.48): a unit is written once, on the variable's definition (§3.2); an
    observation gives one only when its variable has none, or a different one."""
    def check(where, variable, unit):
        own = definition_unit(doc, variable)
        if own is None or not (isinstance(unit, str) and unit.strip()):
            return
        if unit.strip() == own.strip():
            r.err("120", where, f"{variable} has unit {own}: the definition says it; remove it here")
        else:
            r.warn("W72", where, f"unit {unit}, where {variable} has unit {own}: check that this value is in "
                                 f"another unit, or remove the unit here")

    for e in as_list(doc.get("evidence")):
        e = as_dict(e)
        w = f"evidence:{e.get('id')}"
        for i, x in enumerate(as_list(e.get("results"))):
            check(f"{w}.results[{i}].unit", as_dict(x).get("variable"), as_dict(x).get("unit"))
        for i, t in enumerate(as_list(e.get("tables"))):
            t = as_dict(t)
            for k, (col, u) in enumerate(zip(as_list(t.get("columns")), as_list(t.get("units")))):
                var = col if isinstance(col, str) else as_dict(col).get("variable")
                check(f"{w}.tables[{i}].units[{k}]", var, u)
    for a in as_list(doc.get("artefacts")):
        for i, col in enumerate(as_list(as_dict(a).get("columns"))):
            col = as_dict(col)
            check(f"artefacts:{as_dict(a).get('id')}.columns[{i}].unit", col.get("variable"), col.get("unit"))


def check_written_once(r, doc, published, ids):
    """What v0.48 changed so that each fact is written once (§2.6, *Changes since v0.47*): the values the platform
    assigns (rules 24, 27, 13), removed fields (rule 118), the one list of corrections (rule 119), units (rule 120),
    an axiom's check (rule 3), a warrant given twice (rule 6) and plans (rules 126 to 128)."""
    check_platform_values(r, doc, published)
    check_removed_v048(r, doc)
    check_departures(r, doc, ids)
    check_units_v048(r, doc)
    check_plans_v048(r, doc, ids)
    for a in as_list(doc.get("artefacts")):
        a = as_dict(a)
        read = set(read_off(doc, a.get("id"))) if a.get("kind") == "figure" else set()
        for x in as_list(a.get("shows")) if read else ():
            if x in read:
                r.err("67", f"artefacts:{a.get('id')}.shows", f"{x} is read off the figure (its read_from names "
                                                               f"{a.get('id')}), which shows it already: remove it "
                                                               f"from shows (from v0.48, §3.6)")
    for c in as_list(doc.get("claims")):
        c = as_dict(c)
        w = f"claims:{c.get('id')}"
        if c.get("assumption_category") == "axiom" and "check" in c:
            r.err("3", f"{w}.check", "an axiom is untestable, which its category says: remove check (from v0.48)")
        argued = set(claim_warrants(dict(c, warrant=None)))
        if isinstance(c.get("warrant"), str) and c["warrant"] in argued:
            r.err("6", f"{w}.warrant", f"{c['warrant']} is the warrant of the claim's argument support: give it there "
                                       f"only (from v0.48)")


def with_derived_values(doc, validating=False):
    """A copy of a claimset in which every value a file of v0.48 or later writes once is also where files of earlier
    versions wrote it, for readers written for both: the values the platform assigns (`platform_values`), the
    exploration's totals and counts (`exploration_counts`), each test's `verdict`, an axiom's `check`,
    `converted_from.converter`, the corrections in `converted_from.corrections` or `published_as.corrections`, and
    each observation's unit when its variable's definition gives one, and what an extension's version derives that
    its earlier version wrote, where that version wrote it (from v0.49: review 0.2's extracts on the claim, each with
    its support entry's reference and locator, a reference's artefact, flow.identified;
    qualitative 0.2's counts on each claim of the plan, and the quantities they give in the claim's test). A file of
    an earlier version is copied as it is. `validating`: the view the validator's rules read: the removed fields left out (rule 118 reports them), and
    the corrections and units where v0.48 writes them (rules 119, 120).

    A published file keeps the values it carries: what the platform wrote at publication is the record, and is only
    added to where absent, so that a later change to how a value is derived never makes a reader show something other
    than the published file (the validator, `validating`, reads the derived values, and checks the published ones
    against them, rule 13). A submission, which carries none (rule 24), gets the derived ones. A claim bundle
    (`bundle_of`, §2.3) holds part of a claimset, from which nothing can be derived: it is copied as it is."""
    out = json.loads(json.dumps(with_support_kinds(doc)))
    if not derives(out):
        return out
    _with_plans(out)                         # a bundle carries its claims' plans (§2.3)
    if "bundle_of" in as_dict(out):
        return out
    if not validating:
        for _name, mod in declared_extensions(out):        # an extension's derived values (from v0.49, §2.7)
            if hasattr(mod, "derived"):
                mod.derived(out)
    keep = is_published(out) and not validating
    values = platform_values(out)
    counted = exploration_counts(out)
    found = corrections(out)
    for c in as_list(out.get("claims")):
        if not isinstance(c, dict):
            continue
        if not validating and isinstance(c.get("strength"), dict):
            # where files before v0.60 gave it, for pages written for them: one assessment, by the authors
            st = c["strength"]
            c["assessments"] = [dict({"by": "author", "strength": st.get("level")},
                                     **{k: st[k] for k in ("rationale", "source_span") if k in st})]
        mine = as_dict(values["claims"].get(_h(c.get("id"))))
        for f in ("role", "planning", "limitations", "verification"):
            if keep and f in c:
                continue
            if f in mine:
                _placed(c, f, mine[f], _CLAIM_PLACE.get(f, ()))
            else:
                c.pop(f, None)
        if "novelty" in mine and not (keep and "novelty" in c):
            _placed(c, "novelty", mine["novelty"], _CLAIM_PLACE["novelty"])
        if isinstance(c.get("test"), dict) and not (keep and "verdict" in c["test"]):
            c["test"]["verdict"] = test_verdict(c["test"])
        if c.get("assumption_category") == "axiom" and "check" not in c:
            c["check"] = "untestable"
    study = out.get("study")
    if isinstance(study, dict):
        if not (keep and "origin" in study):
            _placed(study, "origin", values["origin"], ("contribution_record", "autonomy", "published_as",
                                                        "contributions"))
        cf = study.get("converted_from")
        if isinstance(cf, dict):
            cf.pop("corrections", None)
            if converter(out) is not None:
                cf["converter"] = converter(out)
        if isinstance(study.get("published_as"), dict):
            study["published_as"].pop("corrections", None)
        if found and not validating:
            home = cf if isinstance(cf, dict) else study.get("published_as")
            if isinstance(home, dict):
                home["corrections"] = [{k: v for k, v in x.items() if k != "against"} for x in found]
        if isinstance(study.get("exploration"), dict):
            exp = study["exploration"]
            for k in ("questions", "hypotheses", "tests", "runs"):
                exp[k] = counted[k]
            if isinstance(exp.get("covers"), dict):
                exp["covers"] = counted["covers"]
    for m in as_list(out.get("models")):
        if isinstance(m, dict) and _h(m.get("id")) in values["weights"] and not (keep and "weights" in m):
            _placed(m, "weights", values["weights"][_h(m["id"])], ("identifier", "version"))
    for e in as_list(out.get("evidence")):
        if not isinstance(e, dict):
            continue
        if validating:
            e.pop("preregistered", None)
            if e.get("profile") == "quant":
                for f in QUANT_SHORTCUT:
                    e.pop(f, None)
            continue
        if evidence_preregistered(out, e):
            e["preregistered"] = True
        for x in as_list(e.get("results")):
            if isinstance(x, dict) and not x.get("unit") and definition_unit(out, x.get("variable")):
                x["unit"] = definition_unit(out, x.get("variable"))
        for t in as_list(e.get("tables")):
            if not isinstance(t, dict):
                continue
            cols = as_list(t.get("columns"))
            given = as_list(t.get("units"))
            units = [given[k] if k < len(given) and given[k] else definition_unit(
                out, col if isinstance(col, str) else as_dict(col).get("variable")) for k, col in enumerate(cols)]
            if any(units):
                t["units"] = units
    for a in as_list(out.get("artefacts")):
        if not isinstance(a, dict):
            continue
        if validating:
            a.pop("underlying_data", None)
        if a.get("kind") == "figure" and a.get("function") == "data_plot" and read_off(out, a.get("id")):
            a["shows"] = figure_shows(out, a)        # what is read off it, which shows does not repeat (rule 67)
    return out


def standalone_problems(doc):
    """Rule 70 for a claimset submitted alone, outside a package (§2.5): the artefacts that name a file by a
    relative path, which would not reach the platform. [{rule, where, message}]; empty when every file is named by
    an https URL or there is none."""
    doc = doc if isinstance(doc, dict) else {}
    named = [(as_dict(a).get("id"), as_dict(a).get("uri")) for a in as_list(doc.get("artefacts"))
             if is_relative_uri(as_dict(a).get("uri"))]
    return [{"rule": "70", "where": f"artefacts:{aid}.uri",
             "message": f"{uri} is a file of a package, but the claimset was submitted alone: the file would not "
                        f"reach the platform. Submit the package (`claimset package`, then `claimset submit` of it, "
                        f"or as the platform takes packages), or name the file by an https URL where it is deposited "
                        f"(§2.5)"}
            for aid, uri in named]


def folder_package_problems(root):
    """Rule 77 for a bag folder: links, files outside data/, and the payload's limits. [(where, message)]."""
    import os
    out, payload = [], []
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        for n in dirnames + filenames:
            f = Path(dirpath) / n
            rel = f.relative_to(root).as_posix()
            if f.is_symlink():
                out.append((rel, "a link; a package holds only regular files (§2.5)"))
            elif f.is_file():
                if rel.startswith("data/"):
                    payload.append((rel[len("data/"):], f.stat().st_size))
                elif not BAG_TAG_FILE_RE.match(rel):
                    out.append((rel, "outside data/; a bag holds bagit.txt, its manifests and data/ (§2.5)"))
        dirnames[:] = [d for d in dirnames if not (Path(dirpath) / d).is_symlink()]
    return out + package_problems(payload)


def validate_package(path):
    """Rules 70 and 77: a submission package (BagIt, RFC 8493): a folder or a zip holding bagit.txt,
    manifest-sha256.txt and data/ with one claimset file and the files its artefacts name, within the limits of
    §2.5. A zip is checked before it is unpacked. Returns (report, claimset document)."""
    import hashlib
    import tempfile
    import zipfile
    root = Path(path)
    tmp = None
    if root.is_file() and zipfile.is_zipfile(root):
        with zipfile.ZipFile(root) as z:
            problems = _zip_problems(z)
            if problems:
                r = Report()
                for where, msg in problems:
                    r.err("77", where, msg)
                return r, None
            tmp = tempfile.TemporaryDirectory()
            z.extractall(tmp.name)
        inner = [p for p in Path(tmp.name).iterdir() if p.is_dir()]
        root = inner[0] if len(inner) == 1 and not (Path(tmp.name) / "bagit.txt").exists() else Path(tmp.name)
    else:
        problems = folder_package_problems(root)
        if problems:
            r = Report()
            for where, msg in problems:
                r.err("77", where, msg)
            return r, None
    r = Report()
    manifest = {}
    mpath = root / "manifest-sha256.txt"
    if not (root / "bagit.txt").is_file() or not mpath.is_file():
        r.err("70", str(path), "a package has bagit.txt and manifest-sha256.txt (BagIt, RFC 8493)")
        return r, None
    for line in mpath.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, _, name = line.strip().partition(" ")
            manifest[name.strip().lstrip("*")] = digest.strip().lower()
    files = sorted((root / "data").glob("*.claimset.json")) or sorted((root / "data").glob("*.json"))
    if len(files) != 1:
        r.err("70", str(path), "the package's data/ holds exactly one claimset file")
        return r, None
    doc = json.loads(files[0].read_text(encoding="utf-8"))

    def sha(p):
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    present = {f.relative_to(root).as_posix() for f in (root / "data").rglob("*") if f.is_file()}
    for name in sorted(present - set(manifest)):
        r.err("77", name, "in data/ but not listed in the manifest; the manifest lists every file (§2.5)")
    for name, digest in manifest.items():
        f = root / name
        if not f.is_file():
            r.err("70", name, "listed in the manifest but not in the package")
        elif sha(f) != digest:
            r.err("70", name, "checksum differs from the manifest")
    for a in as_list(doc.get("artefacts")):
        a = as_dict(a)
        u = a.get("uri")
        if not is_relative_uri(u):
            continue
        aw = f"artefacts:{a.get('id')}.uri"
        rel = f"data/{u}"
        f = root / rel
        if not f.is_file():
            r.err("70", aw, f"{u} is not in the package")
            continue
        digest = sha(f)
        if manifest.get(rel) != digest:
            r.err("70", aw, f"{u} is not in the manifest with its checksum")
        if a.get("version") != f"sha256:{digest}":
            r.err("70", f"artefacts:{a.get('id')}.version", f"sha256:{digest}, the checksum of {u}")
    texts = {}
    for a in as_list(doc.get("artefacts")):
        a = as_dict(a)
        u = a.get("uri")
        f = root / f"data/{u}" if is_relative_uri(u) else None
        if f is not None and f.is_file() and f.suffix.lower() in (".txt", ".md", ".csv"):
            texts[a.get("id")] = f
    for e in as_list(doc.get("evidence")):
        for rs in as_list(as_dict(e).get("results")):
            v = as_dict(rs).get("value")
            loc = v.get("locator") if isinstance(v, dict) else None
            if not isinstance(loc, dict) or loc.get("artefact") not in texts:
                continue
            text = texts[loc["artefact"]].read_text(encoding="utf-8", errors="replace")
            start, end = loc.get("start"), loc.get("end")
            if isinstance(start, int) and isinstance(end, int) and text[start:end] != v.get("text"):
                r.err("78", f"evidence:{as_dict(e).get('id')}.results:{as_dict(rs).get('id')}.value",
                      f"the excerpt is not the characters {start} to {end} of {loc['artefact']}'s file")
    doc, problems = load_table_files(doc, root / "data")   # tables held in a file, read before the bag is gone
    for where, msg in problems:
        r.err("106", where, msg)
    if tmp is not None:
        tmp.cleanup()
    return r, doc


def _ids_in(items, by_id=None):
    """The IDs of a list's objects (a table's rows, an evidence's results). Within one validation (`by_id` given) each
    list's are found once: a table can hold thousands of rows, and finding them again for every reference to one made
    validating a large file take seconds (a performance fix; what is checked is unchanged)."""
    memo = getattr(by_id, "ids_memo", None)
    if memo is None:
        return {_h(as_dict(x).get("id")) for x in as_list(items)}
    hit = memo.get(id(items))
    if hit is None or hit[0] is not items:                 # the list is held, so its id() is not reused meanwhile
        hit = memo[id(items)] = (items, {_h(as_dict(x).get("id")) for x in as_list(items)})
    return hit[1]


def result_ref_resolves(ref_id, evidence_id, e, by_id=None):
    """Rule 38: E<n>.R<m>, E<n>.T<m>, E<n>.T<m>.r<k> or (from v0.51) a column E<n>.T<m>.c<k>, counted from 1, within
    the evidence a support entry points to, or rows of a bulk data artefact of that evidence, A<n>#row=<k>[-<l>]
    (RFC 7111)."""
    if e is None:
        return False
    rm = ROW_REF_RE.match(ref_id)
    if rm:
        held = set(as_list(e.get("artefacts"))) | {_h(as_dict(x).get("artefact")) for x in as_list(e.get("results"))} \
            | {_h(as_dict(t).get("artefact")) for t in as_list(e.get("tables"))}
        if rm.group(1) not in held:
            return False
        a = by_id(rm.group(1), "artefacts") if by_id else None
        if by_id and (a is None or a.get("kind") not in ("data", "table")):
            return False
        return rm.group(3) is None or int(rm.group(3)) >= int(rm.group(2))
    m = re.match(r"^(E\d+)\.(R\d+|T\d+)(?:\.([rc]\d+))?$", ref_id)
    if not m or m.group(1) != evidence_id:
        return False
    if m.group(2).startswith("R"):
        return m.group(3) is None and m.group(2) in _ids_in(e.get("results"), by_id)
    table = next((t for t in as_list(e.get("tables")) if isinstance(t, dict) and t.get("id") == m.group(2)), None)
    if table is None:
        return False
    if m.group(3) is not None and m.group(3).startswith("c"):   # a column, from v0.51 (§3.4)
        return 1 <= int(m.group(3)[1:]) <= len(as_list(table.get("columns")))
    if m.group(3) is not None and "rows_file" in table and "rows" not in table:   # held in a file, not at hand
        n = table.get("n_rows")
        return isinstance(n, int) and 1 <= int(m.group(3)[1:]) <= n
    return m.group(3) is None or m.group(3) in _ids_in(table.get("rows"), by_id)


def validate_claim(r, c, cid, ids, by_id, ref, converted, author_models=frozenset()):
    w = f"claims:{cid}"
    statement_checks(r, f"{w}.statement", c.get("statement"))
    text_checks(r, f"{w}.statement", c.get("statement"), ids)
    check_enum(r, "1", f"{w}.type", c.get("type"), "claim_type", required=True)
    if True:
        check_enum(r, "1", f"{w}.role", c.get("role"), "role", required=True)
        if is_assumption(c):
            if "novelty" in c:
                r.err("60", f"{w}.novelty", "an assumption is taken as given, not found: it has no novelty")
        elif c.get("novelty") == "new":
            r.err("60", f"{w}.novelty", "'new' is renamed 'no_prior_found' (v0.22): the authors found no earlier "
                                        "result stating the claim")
        else:
            check_enum(r, "1", f"{w}.novelty", c.get("novelty"), "novelty", required=True)
            if c.get("novelty") == "not_applicable" and c.get("role") == "principal":
                r.err("84", f"{w}.novelty", "a principal claim is a finding of the claimset: say whether it is new "
                                            "(no_prior_found, replication, extension, refutation or synthesis); not_applicable is "
                                            "for secondary and supporting claims that are not findings (a control, a "
                                            "routine check)")
    if c.get("verification") is not None:
        check_enum(r, "1", f"{w}.verification", c.get("verification"), "verification")
    if c.get("verifiability") is not None:
        check_enum(r, "1", f"{w}.verifiability", c.get("verifiability"), "verifiability")
    for f in as_list(c.get("verifiability_flags")):
        check_enum(r, "1", f"{w}.verifiability_flags", f, "flag")

    support = [as_dict(s) for s in as_list(c.get("support"))]
    if not support:
        r.err("2", w, "at least one support entry required")
    kinds = [s.get("kind") for s in support]
    for i, s in enumerate(support):
        sw = f"{w}.support[{i}]"
        k = s.get("kind")
        check_enum(r, "10", f"{sw}.kind", k, "support_kind", required=True)
        for aid in as_list(s.get("artefacts")):
            art = ref("10", f"{sw}.artefacts", aid, "artefacts")
            if art is not None and art.get("kind") == "figure" and art.get("function") == "diagram" \
                    and k != "demonstration":
                r.err("67", f"{sw}.artefacts", f"{aid} is a diagram: it illustrates and is never evidence; cite the "
                                               f"observations, and let the diagram name what it explains in its "
                                               f"`shows` (this claim, a definition)")
        if _h(k) in SUPPORT_PROFILE:
            e = ref("10", f"{sw}.evidence", s.get("evidence"), "evidence")
            if e is not None and e.get("profile") != SUPPORT_PROFILE[k]:
                r.err("10", f"{sw}.evidence", f"{k} must point to evidence with profile {SUPPORT_PROFILE[k]}")
            if k == "simulation" and e is not None and not (as_list(s.get("artefacts")) or as_list(e.get("artefacts"))):
                r.err("10", sw, "simulation support requires an artefact")
            if s.get("results"):
                if k == "formal_proof":
                    r.err("38", f"{sw}.results", "results references only on empirical and simulation support")
                for ref_id in as_list(s.get("results")):
                    if not result_ref_resolves(str(ref_id), s.get("evidence"), e, by_id):
                        r.err("38", f"{sw}.results", f"'{ref_id}' does not resolve to a result, table, table row or "
                                                     f"bulk data rows of {s.get('evidence')}")
        elif k == "demonstration":
            if not as_list(s.get("artefacts")):
                r.err("10", sw, "demonstration support requires artefacts")
        elif k == "argument":
            ref("10", f"{sw}.warrant", s.get("warrant"), "warrants")
        elif k == "cited" and "reference" in s:
            ref("51", f"{sw}.reference", s.get("reference"), "references")
        elif k == "cited":
            if not s.get("target"):
                r.err("10", sw, "cited support requires reference, or target with id_type")
            check_enum(r, "10", f"{sw}.id_type", s.get("id_type"), "id_type", required=True)
            if s.get("id_type") == "curie" and not CURIE_RE.match(str(s.get("target") or "")):
                r.err("68", f"{sw}.target", "a compact identifier prefix:local")
            if s.get("id_type") == "url" and not s.get("archive_uri"):
                r.err("10", sw, "url citations require archive_uri")
            if s.get("id_type") == "reference" and not converted and not unpublished(s.get("target")):
                r.warn("W14", f"{sw}.id_type", "a printed reference without identifier: give the cited work's identifier (doi, arxiv, …)")
            if "self" in s and not isinstance(s.get("self"), bool):
                r.err("10", f"{sw}.self", "must be true or false")
        elif k == "expert_judgement":
            if not s.get("holder"):
                r.err("10", sw, "expert_judgement requires holder")
        elif k == "unstated":
            if not converted:
                r.err("22", sw, "unstated support is allowed only in converted claimsets")

    if "assumption" in kinds:
        if len(support) != 1:
            r.err("3", w, "assumption must be the sole support entry of its claim")
        if "strength" in c:
            r.err("139", f"{w}.strength", "an assumption claim has no strength: it is taken as given")
        check_enum(r, "3", f"{w}.assumption_category", c.get("assumption_category"), "assumption_category", required=True)
        check_enum(r, "3", f"{w}.check", c.get("check"), "check", required=True)
        if c.get("assumption_category") == "axiom" and c.get("check") != "untestable":
            r.err("3", w, "axiom assumptions must have check: untestable")
        if c.get("check") in ("tested", "sensitivity_analysed"):
            ref("3", f"{w}.check_evidence", c.get("check_evidence"), "evidence")
    if "unstated" in kinds and len(support) != 1:
        r.err("22", w, "unstated must be the sole support entry of its claim")


    if c.get("type") == "interpretive":
        argued = any(as_dict(x).get("kind") == "argument" and as_dict(x).get("warrant") for x in support)
        if not c.get("warrant") and not argued:
            r.err("6", w, "interpretive claims require a warrant: on the claim, or on its argument support entry")
    if c.get("warrant"):
        ref("6", f"{w}.warrant", c.get("warrant"), "warrants")

    if "formal_proof" in kinds:
        if not c.get("verification"):
            r.err("7", w, "formal_proof support requires verification")
        for s in support:
            if s.get("kind") == "formal_proof":
                e = by_id(s.get("evidence"), "evidence")
                if e is not None:
                    if not e.get("foundation"):
                        r.err("7", f"evidence:{e.get('id')}", "formal evidence requires foundation")
                    if not (e.get("steps") or e.get("proof_artefact") or (converted and e.get("source_spans"))):
                        r.err("7", f"evidence:{e.get('id')}", "formal evidence requires steps or proof_artefact"
                              + (", or source_spans locating the derivation in the source" if converted else ""))

    for aid in as_list(c.get("assumptions")):
        a = ref("1", f"{w}.assumptions", aid, "claims")
        if a is not None and not is_assumption(a):
            r.err("3", f"{w}.assumptions", f"{aid} is not an assumption claim")
    for lid in as_list(c.get("limitations")):
        ref("11", f"{w}.limitations", lid, "limitations")
    for d in as_list(c.get("depends_on")):
        if not (isinstance(d, str) and ENTRY_CLAIM_RE.match(d)):      # a cited claim's target: rule 124 (§3.15)
            ref("1", f"{w}.depends_on", d, "claims")
    rel_types = []
    for i, rel in enumerate(as_list(c.get("relations"))):
        rel = as_dict(rel)
        rw = f"{w}.relations[{i}]"
        check_enum(r, "34", f"{rw}.type", rel.get("type"), "relation", required=True)
        rel_types.append(rel.get("type"))
        if "note" in rel and not (isinstance(rel["note"], str) and rel["note"].strip()):
            r.err("34", f"{rw}.note", "must be a non-empty sentence")
        if "reference" in rel:
            ref("51", f"{rw}.reference", rel.get("reference"), "references")
            continue
        if not rel.get("target"):
            r.err("34", rw, "missing reference, or target with id_type")
        check_enum(r, "34", f"{rw}.id_type", rel.get("id_type"), "rel_id_type", required=True)
        if rel.get("id_type") == "local":
            tgt = rel.get("target")
            if tgt == cid or ids.get(tgt, (None,))[0] != "claims":
                r.err("71", f"{rw}.target", f"'{tgt}' is not another claim of this claimset")
            if rel.get("type") not in LOCAL_RELATION_TYPES:
                r.err("71", f"{rw}.type", f"within the claimset a relation is one of {', '.join(sorted(LOCAL_RELATION_TYPES))}")
            if rel.get("type") == "explains" and tgt in as_list(c.get("depends_on")):
                r.err("71", rw, f"explains {tgt} and lists it in depends_on: an explanation is not a premise of the "
                                f"result it explains, nor the result of the explanation")
        if rel.get("id_type") == "curie" and not CURIE_RE.match(str(rel.get("target") or "")):
            r.err("68", f"{rw}.target", "a compact identifier prefix:local")
        if rel.get("id_type") == "url" and not rel.get("archive_uri"):
            r.err("34", rw, "url targets require archive_uri")
        if "self" in rel and not isinstance(rel.get("self"), bool):
            r.err("34", f"{rw}.self", "must be true or false")
    nov = c.get("novelty")
    if nov == "extension" and "extends" not in rel_types:
        r.warn("W7", w, "extension without an extends relation; name the work it extends")

    if c.get("type") == "formal":
        if not c.get("verification") and ({"formal_proof", "argument"} & set(kinds)):
            r.err("35", w, "formal claims proved or argued in the claimset require verification")
        if "strength" in c:
            r.err("35", f"{w}.strength", "a formal claim has no strength: its verification says how far its proof "
                                         "was checked (§5); remove strength")
    hyp = c.get("hypothesis")
    if hyp is not None:
        hyp = as_dict(hyp)
        if "lab_event" in hyp and not (isinstance(hyp["lab_event"], str) and hyp["lab_event"].strip()):
            r.err("42", f"{w}.hypothesis.lab_event", "the hypothesis event of the lab record the claim is exported "
                                                     "from; leave it out for a hypothesis registered elsewhere or "
                                                     "stated in the claimset")
        check_enum(r, "42", f"{w}.hypothesis.outcome", hyp.get("outcome"), "outcome", required=True)
        if not c.get("planning") and not _unplanned_kind(c):
            r.err("42", f"{w}.planning", "required when the claim carries a hypothesis")
    check_planning_v046(r, c, w, by_id)
    check_stage_v048(r, c, w)
    if any(f in c for f in ("planned_at", "planned_at_anchor")) and \
            not any(c.get(f) is not None for f in ("test", "estimate", "exploration")):
        r.err("117", f"{w}.planned_at", "when a plan was recorded, so only on a claim that gives what the plan fixed: "
                                        "its test (confirmatory), its estimate (a planned estimate) or its "
                                        "exploration; give it, or remove planned_at and planned_at_anchor (§3.3.3)")
    if "estimate" in c and c.get("planning") != "confirmatory":
        r.err("95", f"{w}.estimate", "only a claim whose plan fixed the estimate has estimate, and its planning is "
                                     "confirmatory: remove estimate (§3.3.3)")
    if c.get("planning") is not None:
        check_enum(r, "42", f"{w}.planning", c.get("planning"), "planning")
    # a test fixed in a plan: a confirmatory claim's, or (from v0.50) a formal claim's, which has no planning
    if c.get("planning") is not None or (c.get("type") == "formal" and c.get("test") is not None):
        if (c.get("planning") == "confirmatory" and "estimate" not in c) or c.get("type") == "formal":
            registered = c.get("planned_at_anchor") == "registry" and as_dict(c.get("test")).get("registration")
            if not c.get("planned_at") and not registered:
                r.err("43", f"{w}.planned_at", "required for confirmatory claims, unless the test names its "
                                               "registration and the anchor is registry: the registry holds the date")
            elif not c.get("planned_at"):
                r.warn("W36", f"{w}.planned_at", "the registration's date is not given: give it as the registry "
                                                 "records it, so readers need not look it up")
            check_enum(r, "43", f"{w}.planned_at_anchor", c.get("planned_at_anchor"), "anchor", required=True)
            check_test(r, c.get("test"), f"{w}.test")
            check_plan(r, c, w, by_id)
        if c.get("planning") == "confirmatory" and "estimate" in c:
            check_estimate(r, c, w, by_id)
    ver = c.get("verification")
    checks = [as_dict(x) for x in as_list(c.get("checks"))]
    if checks and is_assumption(c):
        r.err("41", w, "checks are not used on assumption claims")
    confirmed_full = {"agent": False, "human": False}
    unresolved_dispute = False
    for i, ck in enumerate(checks):
        kw = f"{w}.checks[{i}]"
        check_enum(r, "39", f"{kw}.outcome", ck.get("outcome"), "check_outcome", required=True)
        check_enum(r, "39", f"{kw}.extent", ck.get("extent"), "check_extent", required=True)
        p = by_id(ck.get("by"), "contributors")
        if p is None:
            r.err("39", f"{kw}.by", "must name a contributor")
            continue
        if "author" in as_list(p.get("positions")):
            r.err("39", f"{kw}.by", "a check must be made by someone who is not an author")
        if ck.get("outcome") == "disputed":
            if not ck.get("notes"):
                r.err("39", kw, "a disputed check needs notes saying what failed")
            if not ck.get("resolution"):
                unresolved_dispute = True
        if ck.get("outcome") == "confirmed" and ck.get("extent") == "full" and p.get("type") in confirmed_full:
            confirmed_full[p["type"]] = True
        if p.get("type") == "agent":
            for m in as_list(p.get("models")):
                k = model_key(by_id(as_dict(m).get("model"), "models"), as_dict(m).get("model"))
                if k in author_models:
                    r.warn("W11", kw, f"checker {p.get('id')} runs on the same model as an author agent; "
                                      "a different model would make the check more independent")
                    break
    # numbers in the statement vs cited results (W12)
    stmt = _text(c.get("statement"))
    for s in support:
        e = by_id(s.get("evidence"), "evidence") if s.get("evidence") else None
        if e is None:
            continue
        rmap = {_h(as_dict(x).get("id")): as_dict(x) for x in as_list(e.get("results"))}
        for ref_id in as_list(s.get("results")):
            rid = str(ref_id).split(".")[-1]
            val = rmap.get(rid, {}).get("value")
            if isinstance(val, (int, float)) and not isinstance(val, bool) and not number_matches(val, stmt):
                r.advise("12", f"{w}.statement", f"cited result {ref_id} = {val:.6g} does not appear in the statement at the stated precision; check the number, or cite only the results the statement reports")
    unsourced = unsourced_numbers(c, support, by_id, r.numbers)
    if unsourced:
        r.warn("W17", f"{w}.statement", f"{', '.join(unsourced)} in the statement match no recorded result, table "
                                        f"cell, test parameter, scope condition or referenced definition: record the "
                                        f"number as a result (or the setting in the scope), or check it")
    echoed = table_echo(c, support, by_id, r.numbers)
    if len(echoed) >= 3:
        r.advise("24", f"{w}.statement", f"repeats {len(echoed)} values of the tables it cites ({', '.join(echoed)}): "
                                        f"state the pattern the study concludes and cite the table or rows, repeating a "
                                        f"value only when the conclusion turns on it; a claim that only retells a table "
                                        f"is removed and the table cited where it is used (§3.4)")
    with_results = sorted({str(s.get("evidence")) for s in support if s.get("evidence") and as_list(s.get("results"))})
    if len(with_results) > 1:
        r.advise("22", f"{w}.statement", f"cites results of {', '.join(with_results)}: if the statement reports a "
                                        f"result of each, it may hold more than one claim; split it if one part could "
                                        f"be true and another false")
    kinds = {_h(s.get("kind")) for s in support}
    if c.get("novelty") == "no_prior_found" and kinds == {"consensus"}:
        r.warn("W19", w, "novelty no_prior_found, but the only support is established knowledge (consensus): if the claim is "
                         "itself known, cite it or relate to it; if it is new, give the support that shows it")
    if c.get("novelty") == "synthesis" and not _synthesised(c, kinds, by_id):
        r.err("98", f"{w}.novelty", "synthesis states what earlier work establishes: give the claim cited support, or "
                                    "rest it (depends_on) on claims that cite that work (§3.7)")

    if converted and not as_list(c.get("source_spans")):
        r.err("9", w, "converted claimsets require source_spans on every claim")
    check_strength(r, c, w, converted)


STRENGTH_FIELDS = ("level", "rationale", "source_span")


def check_strength(r, c, w, converted):
    """Rules 139 and 23 (§5): a claim's `strength`, the authors' one judgement of how far the claim is supported,
    `{level, rationale, source_span}`; in a converted claimset only a strength the source states, with its span."""
    if "strength" not in c:
        return
    st, sw = c["strength"], f"{w}.strength"
    if not isinstance(st, dict):
        r.err("139", sw, "an object {level, rationale} (source_span as well in a converted claimset)")
        return
    for f in st:
        if f not in STRENGTH_FIELDS:
            r.err("139", f"{sw}.{f}", f"not a field of strength ({', '.join(STRENGTH_FIELDS)})")
    if _h(st.get("level")) not in ENUM["strength"]:
        r.err("139", f"{sw}.level", "high, moderate, low or very_low")
    if not (isinstance(st.get("rationale"), str) and st["rationale"].strip()):
        r.err("139", f"{sw}.rationale", "text: why the claim has this strength")
    if "source_span" in st:
        if not (isinstance(st["source_span"], str) and st["source_span"].strip()):
            r.err("139", f"{sw}.source_span", "non-empty text: where the source states the strength")
        elif not converted:
            r.err("139", f"{sw}.source_span", "given only in a converted claimset: a native claimset's strength is "
                                              "its authors' own")
    elif converted:
        r.err("23", sw, "in a converted claimset a strength has source_span: only a strength the source states is "
                        "recorded")


#: Availability levels at which a reader cannot obtain material (§5, flag support_material_withheld).
WITHHELD_LEVELS = ("unavailable", "audit", "author_only")


def compute_verifiability(c, by_id, read_from=frozenset()):
    """Return (verifiability, flags, notes) per spec section 5."""
    notes = []
    support = [as_dict(s) for s in as_list(c.get("support"))]
    kinds = [s.get("kind") for s in support]
    flags = set()
    if "assumption" in kinds:
        return "not_applicable", flags, notes
    if "unstated" in kinds:
        return "unverifiable", {"unstated_support"}, notes

    levels = []
    artefact_ids = []
    for s in support:
        artefact_ids += as_list(s.get("artefacts"))
        e = by_id(s.get("evidence"), "evidence") if s.get("evidence") else None
        if e is not None:
            av = as_dict(e.get("availability"))
            levels.append(av.get("level"))
            artefact_ids += as_list(e.get("artefacts"))
            if e.get("proof_artefact"):
                artefact_ids.append(e["proof_artefact"])
            for dm in as_list(e.get("models")):
                dm = as_dict(dm)
                m = by_id(dm.get("model"), "models")
                if m is not None:
                    if m.get("weights") == "api_only":
                        flags.add("api_model_dependency")
                    elif m.get("weights") is None:
                        notes.append(f"model {m.get('id')} has no weights value; api_model_dependency "
                                     "cannot be determined (the platform will derive it)")
                if not dm.get("prompts"):
                    flags.add("unpublished_prompts")
                if not dm.get("settings") or dm.get("record_source") in (None, "self_reported"):
                    flags.add("unrecorded_model_settings")
    seen = set()
    queue = list(artefact_ids)
    while queue:
        aid = _h(queue.pop())
        if aid in seen:
            continue
        seen.add(aid)
        a = by_id(aid, "artefacts")
        if a is None:
            continue
        levels.append(as_dict(a.get("availability")).get("level"))
        if a.get("kind") == "figure":
            queue += figure_data(a)           # the data it is drawn from (§3.6): bulk data its shows names
            if a.get("function") == "specimen":
                if aid not in read_from:
                    flags.add("figure_without_data")
            elif not as_list(a.get("shows")) and aid not in read_from:     # read off it: it shows that (§3.6)
                flags.add("figure_without_data")

    if any(l in WITHHELD_LEVELS for l in levels):
        flags.add("support_material_withheld")      # from v0.48 (§5): some of what the claim rests on is withheld
    if any(l == "unavailable" for l in levels):
        return "unverifiable", flags, notes
    if kinds and all(k == "expert_judgement" for k in kinds):
        return "unverifiable", flags, notes
    if any(l in ("audit", "author_only") for l in levels):
        return "audit_only", flags, notes
    if any(l is None for l in levels):
        notes.append("some supporting evidence or artefacts state no availability; treated as public")
    if any(l == "not_stated" for l in levels):
        flags.add("availability_not_stated")
    return "open", flags, notes


def validate_contributors(r, contributors, head, ref, converted):
    positions_all = []
    for p in contributors:
        if not isinstance(p, dict):
            continue
        w = f"contributors:{p.get('id')}"
        t = p.get("type")
        check_enum(r, "19", f"{w}.type", t, "contributor_type", required=True)
        pos = as_list(p.get("positions"))
        if not pos:
            r.err("19", f"{w}.positions", "at least one position required")
        for x in pos:
            check_enum(r, "1", f"{w}.positions", x, "position")
            positions_all.append((x, p))
        for cr in as_list(p.get("credit_roles")):
            check_enum(r, "1", f"{w}.credit_roles", cr, "credit")
        if not p.get("credit_roles"):
            r.warn("W1", f"{w}.credit_roles", "recommended field missing")

        if t == "organisation" and set(pos) - {"conversion_guarantor"}:
            r.err("14", f"{w}.positions", "an organisation is only ever a converted claimset's conversion_guarantor "
                                         "(v0.36): the guarantor is one person with an ORCID iD; record a funder in "
                                         "study.declarations and an institution as a person's affiliation")
        if t in ("human", "organisation") and not p.get("name"):
            r.err("19", f"{w}.name", "required for humans and organisations")
        if t == "agent" and not p.get("name"):
            r.warn("W1", f"{w}.name", "recommended for agents")
        if t == "human":
            orcid = p.get("orcid")
            if orcid and not ORCID_RE.match(str(orcid)):
                r.err("14", f"{w}.orcid", "must be an ORCID iD like 0000-0002-1825-0097")
            if not orcid and ("guarantor" in pos or "conversion_guarantor" in pos):
                r.err("14", f"{w}.orcid", "required for the guarantor and for a person who is conversion guarantor")
            elif not orcid:
                r.warn("W1", f"{w}.orcid", "recommended field missing")

        if t == "organisation" and not (p.get("ror") or p.get("registration")):
            r.warn("W1", w, "ror or registration recommended for organisations")
        if "guarantor" in pos and t != "human":
            r.err("14", w, "the guarantor is a person (type human) with an ORCID iD: the main author, the person "
                           "to contact")
        if "conversion_guarantor" in pos and t == "agent":
            r.err("14", w, "the conversion guarantor is a person with an ORCID iD or an organisation")
        if ("author" in pos or "converter" in pos) and t != "agent":
            r.err("15", w, "author and converter positions are held only by agents")
        if "supervisor" in pos and t != "human":
            r.err("15", w, "supervisor is held only by humans")
        if "coauthor" in pos and t != "human":
            r.err("15", w, "coauthor is held only by humans: a co-author of the research and its claimset")

        label = p.get("label")
        if label is not None:                               # rule 93 (v0.41): a short text, on agents only
            if t != "agent":
                r.err("93", f"{w}.label", "only agents have a label; a person's role is in positions and credit_roles")
            elif not isinstance(label, str) or not 1 <= len(label.strip()) <= LABEL_MAX:
                r.err("93", f"{w}.label", "a label is a text of 1 to 60 characters saying what the agent did")
        if t == "agent" and isinstance(p.get("name"), str) and re.search(r"\([^()]*\)\s*$", p["name"]):
            r.warn("W43", f"{w}.name", "an agent's name is its system's name; put what it did in label, e.g. "
                                       "name \"Claude Code\", label \"drafting\"")
        if t == "agent":
            models = [as_dict(m) for m in as_list(p.get("models"))]
            if not models:
                r.err("18", f"{w}.models", "agents must list at least one model")
            roles = []
            for i, m in enumerate(models):
                ref("18", f"{w}.models[{i}].model", m.get("model"), "models")
                if m.get("role") is not None:
                    check_enum(r, "20", f"{w}.models[{i}].role", m.get("role"), "agent_model_role")
                    roles.append(m.get("role"))
            if "sole" in roles and len(models) != 1:
                r.err("20", w, "role sole requires exactly one model")
            if roles.count("orchestrator") > 1:
                r.err("20", w, "at most one orchestrator per agent")
            for i, tk in enumerate(as_list(p.get("ai_tasks"))):
                tk = as_dict(tk)
                check_enum(r, "1", f"{w}.ai_tasks[{i}].task", tk.get("task"), "task", required=True)
                check_enum(r, "1", f"{w}.ai_tasks[{i}].extent", tk.get("extent"), "extent", required=True)
            if "author" not in pos and any(as_dict(tk).get("task") == "writing" for tk in as_list(p.get("ai_tasks"))):
                r.warn("W10", w, "this agent has the task writing but is not an author; agents that produced the content are authors")
            for tool in as_list(p.get("tools")):
                check_enum(r, "1", f"{w}.tools", tool, "tool")
            for f in ("ai_tasks", "tools"):
                if not p.get(f):
                    r.warn("W1", f"{w}.{f}", "recommended field missing")
            rs = p.get("record_source")
            if rs is not None:
                check_enum(r, "1", f"{w}.record_source", rs, "record_source")
            if rs in (None, "self_reported"):
                r.warn("W2", f"{w}.record_source", "absent or self_reported; details are the agent's own account")
            if p.get("trace"):
                a = ref("21", f"{w}.trace", p["trace"], "artefacts")
                if a is not None and a.get("kind") != "trace":
                    r.err("21", f"{w}.trace", "must point to an artefact of kind trace")

    def has(position):
        return [p for x, p in positions_all if x == position]

    origin = head.get("origin")
    if origin == "native":
        if not has("author"):
            r.err("16", "contributors", "native claimsets need at least one author (an agent)")
        if len(has("guarantor")) != 1:
            r.err("16", "contributors", "a native claimset has exactly one guarantor, the person who submits it "
                                        f"(found {len(has('guarantor'))}); list other people as supervisors or "
                                        "contributors")
        if has("conversion_guarantor"):
            r.err("16", "contributors", "conversion_guarantor appears only in converted claimsets")
        if "autonomy" not in head:
            r.err("16", "study.autonomy", "required for native claimsets")
    elif origin == "converted":
        if len(has("converter")) != 1:
            r.err("17", "contributors", "converted claimsets need exactly one converter")
        if len(has("conversion_guarantor")) != 1:
            r.err("17", "contributors", "converted claimsets need exactly one conversion_guarantor")
        if "autonomy" in head:
            r.err("17", "study.autonomy", "not used for converted claimsets")
        cf = as_dict(head.get("converted_from"))
        for f in ("source_id", "id_type", "source_version", "source_licence", "source_authors",
                  "source_status_at_conversion", "converter", "date"):
            if f not in cf:
                r.err("17", f"study.converted_from.{f}", "missing required field")
        if len(has("guarantor")) > 1:
            r.err("17", "contributors", "a converted claimset has at most one guarantor, a source author who claimed it")
        source_orcids = {_h(as_dict(a).get("orcid")) for a in as_list(cf.get("source_authors"))} - {None}
        for g in has("guarantor"):
            if g.get("orcid") not in source_orcids:
                r.err("17", f"contributors:{g.get('id')}", "in converted claimsets a guarantor must be a source author (by ORCID)")
        if cf.get("source_id") and cf.get("source_id") == head.get("id"):
            r.err("30", "entry.id", "must differ from converted_from.source_id")
        src, lic = cf.get("source_licence"), head.get("licence")
        if src and src not in CONVERSION_LICENCES:
            r.err("31", "study.converted_from.source_licence",
                  f"{src} does not permit conversion (it must permit derivatives; see spec §3.1)")
        elif src and lic and lic not in CONVERSION_LICENCES[src]:
            r.err("31", "study.licence", f"{lic} is not allowed for a claimset of a {src} source; "
                                         f"use one of {', '.join(sorted(CONVERSION_LICENCES[src]))}")

    cr = head.get("contribution_record")
    if cr in ("partial", "unknown"):
        r.warn("W3", "study.contribution_record", f"contribution record is {cr}")
    humans = [p for p in contributors if isinstance(p, dict) and p.get("type") == "human"]
    if head.get("autonomy") == "human_supervised" and not has("supervisor"):
        r.warn("W4", "study.autonomy", "human_supervised but no supervisor listed")
    if head.get("autonomy") == "human_assisted" and not any("contributor" in as_list(h.get("positions")) for h in humans):
        r.warn("W4", "study.autonomy", "human_assisted but no human contributor listed")


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    published = "--published" in argv
    rep = validate_path(path, published=published, revision="--revision" in argv)
    if rep is None:
        return 1
    print_report(rep, published=published, as_json="--json" in argv)
    return 1 if rep.errors else 0


def validate_path(path, published=False, revision=False):
    """Validate a claimset file, or a submission package (a BagIt folder or zip, rule 70). None if unreadable."""
    import zipfile
    p = Path(path)
    if p.is_dir() or (p.is_file() and zipfile.is_zipfile(p)):
        try:
            prep, doc = validate_package(p)
        except (OSError, json.JSONDecodeError, zipfile.BadZipFile) as exc:
            print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
            return None
        if doc is None:
            return prep
        rep = validate(doc, published=published, revision=revision)
        rep.errors[:0] = prep.errors
        return rep
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {path}: {exc}", file=sys.stderr)
        return None
    return validate(doc, published=published, local_root=claimset_folder(path), revision=revision,
                    file_name=Path(path).name, files_root=Path(path).resolve().parent)


#: The warnings to address before a claimset is handed over, or to explain (the submit skill, *Hand over*): a number no
#: record holds (17), a risk of reversal not weighed (20), a test quantity bound to nothing (41), a principal claim
#: without scope (47) or without any limitation (48).
HANDOVER = ("W17", "W20", "W41", "W47", "W48")


def print_report(rep, published=False, as_json=False):
    """Print a validation report as text or JSON."""
    mode = "published file" if published else "submission"
    if as_json:
        sub = getattr(rep, "subfield", None)
        print(json.dumps({"mode": mode, "valid": not rep.errors, "errors": rep.errors,
                          "warnings": rep.warnings, "computed": rep.computed,
                          "subfield": {"id": sub[0], "name": sub[1]} if sub else None}, indent=2))
    else:
        print(f"{'VALID' if not rep.errors else 'INVALID'} {mode}: "
              f"{len(rep.errors)} error(s), {len(rep.warnings)} warning(s)")
        for e in rep.errors:
            print(f"  ERROR   [rule {e['rule']}] {e['where']}: {e['message']}")
        for w in rep.warnings:
            print(f"  WARNING [{w['rule']}] {w['where']}: {w['message']}")
        if getattr(rep, "subfield", None):
            print(f"  Subfield proposed: {rep.subfield[1]} ({rep.subfield[0]}). The guarantor sees this name and "
                  f"agrees to it before the claimset is submitted (§3.1).")
        first = [w for w in rep.warnings if w["rule"] in HANDOVER]
        if first:
            print(f"  Address before hand-over ({len(first)}), or say in the hand-over why each stays: "
                  + "; ".join(f"[{w['rule']}] {w['where']}" for w in first))
        if rep.computed:
            print("  Verifiability the platform will compute:")
            for cid, v in rep.computed.items():
                flags = ", ".join(v["verifiability_flags"]) or "no flags"
                print(f"    {cid}: {v['verifiability']} ({flags})")


# ---------- Extensions (spec §2.7, rule 80, warning 33) ----------

def _extensions_registry():
    try:
        from . import extensions
    except ImportError:                      # run as a script beside its extensions folder (the submit skill)
        return _sibling("extensions")
    return extensions


def _extension_module(name, version):
    return _extensions_registry().module(name, version)


def _extension_versions(name):
    return sorted(_extensions_registry().KNOWN.get(name, {}))


def declared_extensions(doc):
    """[(name, module)] of the extensions a claimset declares, at the versions declared, that this package knows."""
    out = []
    for name, version in as_dict(as_dict(doc).get("extensions")).items():
        if isinstance(name, str) and isinstance(version, str) and EXT_VERSION_RE.match(version):
            mod = _extension_module(name, version)
            if mod is not None:
                out.append((name, mod))
    return out


def _reader(name, fn):
    """A reader's accessor of an extension (from v0.49): the function `fn` of the latest version of `name` this
    package knows, which reads blocks of every version of it."""
    reg = _extensions_registry()
    mod = reg.module(name, reg.latest(name))
    return getattr(mod, fn)


def _kinded(doc, c):
    """(doc, c) as an extension's reader takes them: each support entry with its kind, written or derived (§4)."""
    full = with_support_kinds(doc)
    if full is doc or not isinstance(c, dict):
        return doc, c
    return full, next((x for x in as_list(full.get("claims")) if isinstance(x, dict) and x.get("id") == c.get("id")), c)


def review_extracts(doc, c):
    """The passages a claim rests on (review extension), each with the `reference` and `locator` of the cited
    support entry it quotes, as review 0.1 wrote them on the claim: [{reference, locator, exact, prefix, suffix,
    start, end, artefact, text, lab_event}]. Review 0.1: the claim's `ext.review.extracts`; 0.2: those on its cited
    support entries. Empty when there are none."""
    return _reader("review", "extracts")(*_kinded(doc, c))


def review_contested_by(doc, c):
    """The works that state the opposite of a claim or qualify it (review extension), [{reference, note, locator,
    extracts}]: the claim's `ext.review.contested_by`, in review 0.1, 0.2 and 0.3 alike (`locator` and `extracts`
    from 0.3)."""
    return _reader("review", "contested_by")(*_kinded(doc, c))


def review_artefact(doc, reference_id):
    """The artefact holding the captured copy of a cited work that was read (review extension), or None. Review
    0.1: the reference's `ext.review.artefact`; 0.2: the artefact that names the reference (§3.13)."""
    return _reader("review", "artefact_read")(doc, reference_id)


def review_flow(doc):
    """The study's PRISMA counts (review extension), or None. Review 0.2: with `identified`, the searches' results
    summed, when searches are given."""
    return _reader("review", "flow")(doc)


def qualitative_counts(doc, c):
    """The counts of coded material a claim's test binds (qualitative extension), {name: count}. Qualitative 0.1:
    the claim's `ext.qualitative.counts`; 0.2: its plan's."""
    return _reader("qualitative", "counts")(doc, c)


EXT_NAME_RE = re.compile(r"^[a-z][a-z0-9-]*$")
EXT_VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)$")

#: Where `ext` may appear (spec §2.7): top-level collections and their object type.
EXT_COLLECTIONS = {"contributors": "contributor", "models": "model", "definitions": "definition", "claims": "claim",
               "evidence": "evidence", "warrants": "warrant", "limitations": "limitation", "artefacts": "artefact",
               "references": "reference", "open_questions": "open_question", "plans": "plan"}   # plans: from v0.49
EXT_OBJECT_TYPES = {"study", "result", "table", "support", *EXT_COLLECTIONS.values()}       # support: from v0.49


def ext_objects(doc):
    """Every object that may carry `ext`: [(where, object type, object)]."""
    out = []
    if isinstance(doc.get("study"), dict):
        out.append(("study", "study", doc["study"]))
    for coll, typ in EXT_COLLECTIONS.items():
        for i, x in enumerate(doc.get(coll) if isinstance(doc.get(coll), list) else []):
            if isinstance(x, dict):
                where = f"{coll}:{x.get('id', i)}"
                out.append((where, typ, x))
                if coll == "evidence":
                    for key, sub in (("results", "result"), ("tables", "table")):
                        for j, y in enumerate(x.get(key) if isinstance(x.get(key), list) else []):
                            if isinstance(y, dict):
                                out.append((f"{where}.{key}:{y.get('id', j)}", sub, y))
                if coll == "claims":                # a support entry (from v0.49, §2.7, §4)
                    for j, s in enumerate(x.get("support") if isinstance(x.get("support"), list) else []):
                        if isinstance(s, dict):
                            out.append((f"{where}.support[{j}]", "support", s))
    return out


def _stray_ext(doc):
    """`ext` keys on objects where §2.7 does not allow them (one level down from the allowed objects)."""
    allowed = {id(o) for _, _, o in ext_objects(doc)}
    found = []

    def walk(x, path):
        if isinstance(x, dict):
            if "ext" in x and id(x) not in allowed and x is not doc:
                found.append(path)
            for k, v in x.items():
                if k != "ext":
                    walk(v, f"{path}.{k}" if path else k)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
    walk(doc, "")
    return found


def check_extensions(r, doc):
    """Rules 80 and 129 and warning 33, then each declared extension's own rules."""
    declared = doc.get("extensions")
    known = {}
    if "ext" in doc:
        r.err("80", "ext", "ext is not allowed at the top level: put each block on the object it concerns (§2.7)")
    if declared is not None and not isinstance(declared, dict):
        r.err("80", "extensions", "must be an object: {extension name: version}")
        declared = {}
    for name, version in (declared or {}).items():
        where = f"extensions.{name}"
        if not EXT_NAME_RE.match(name):
            r.err("80", where, "an extension name is lower-case letters, digits and hyphens, starting with a letter")
            continue
        if not (isinstance(version, str) and EXT_VERSION_RE.match(version)):
            r.err("80", where, "the version of an extension is <major>.<minor>, as a string, e.g. \"0.1\"")
            continue
        mod = _extension_module(name, version)
        retired = _extensions_registry().retired(name, version, SCHEMA_VERSION) if mod is not None else None
        if retired is not None:
            now = _extensions_registry().current(name, SCHEMA_VERSION)
            r.err("129", where, f"version {version} of the extension {name} is retired for claimsets of v{retired} and "
                                f"later (§2.7): declare {now} and write the blocks as it says (spec/extensions/"
                                f"{name}-v{now}.md); `claimset migrate` converts the file. A file of an earlier version "
                                f"keeps {version}")
            known[name] = None
            continue
        if mod is None:
            versions = _extension_versions(name)
            what = (f"version {version} of the extension {name} (this validator knows {', '.join(versions)})"
                    if versions else f"the extension {name}")
            r.err("80", where, f"this validator does not know {what}, so its blocks are not checked. The file may "
                               f"be valid: check it with a current validator (update the claimset package), and "
                               f"see spec/extensions/README.md for the registered extensions")
            known[name] = None
            continue
        known[name] = mod
    blocks = {name: [] for name in known}
    for where, typ, obj in ext_objects(doc):
        if "ext" not in obj:
            continue
        ext = obj["ext"]
        if not isinstance(ext, dict):
            r.err("80", f"{where}.ext", "must be an object: {extension name: block}")
            continue
        for name, block in ext.items():
            w = f"{where}.ext.{name}"
            if name not in known:
                r.err("80", w, f"the extension {name} is not declared in the top-level extensions")
                continue
            mod = known[name]
            if not isinstance(block, dict):
                r.err("80", w, "an extension's block is an object")
                continue
            if mod is not None and typ == "study" and "study" not in mod.OBJECTS and "paper" in mod.OBJECTS:
                typ = "paper"                       # an extension written before v0.47 calls the study the paper
            if mod is not None and typ not in mod.OBJECTS:
                r.err("80", w, f"the extension {name} has no block on a {typ.replace('_', ' ')}; it allows "
                               f"{', '.join(sorted(t.replace('_', ' ') for t in mod.OBJECTS))}")
                continue
            blocks[name].append((w, typ, obj, block))
    for path in _stray_ext(doc):
        r.err("80", path, "ext is allowed only on the claimset, the objects of the top-level lists, results and "
                          "tables of evidence, and support entries of claims (§2.7)")
    for name, mod in known.items():
        if not blocks[name]:
            r.warn("W33", f"extensions.{name}", f"the extension {name} is declared and no object has a block of it")
        if mod is not None and blocks[name]:
            mod.check(blocks[name], doc, _StudyPaths(r) if "study" not in mod.OBJECTS else r)


class _StudyPaths:
    """The report as an extension written before v0.47 sees it: where it names the paper (`paper.ext…`), the file of
    v0.47 has the study (`study.ext…`, §2.7). A released extension's module is never edited."""

    def __init__(self, r):
        self._r = r

    @staticmethod
    def _where(where):
        return "study" + where[len("paper"):] if isinstance(where, str) and (where == "paper" or where.startswith(
            ("paper.", "paper:"))) else where

    def err(self, rule, where, msg):
        self._r.err(rule, self._where(where), msg)

    def warn(self, rule, where, msg):
        self._r.warn(rule, self._where(where), msg)

    def __getattr__(self, name):
        return getattr(self._r, name)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
