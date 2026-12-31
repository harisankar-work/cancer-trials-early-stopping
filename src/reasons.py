"""Group the free-text stop reason with keyword rules.

A reason can fall in several groups. Used only to describe why trials stopped,
never as a model feature. The rules were developed on reasons outside the
200-trial check sample.
"""
import re

RECRUIT, FUNDING, BUSINESS, SAFETY, NO_EFFECT, POSITIVE, SUPPLY, SITE, COVID, OTHER, NOT_STATED = GROUPS = [
    "slow recruitment", "funding", "sponsor or business decision", "safety", "lack of effect",
    "positive result", "drug supply", "investigator or site issue", "COVID-19", "other", "not stated"]

# "Not due to safety concerns" must not count as a safety stop.
_DENIAL = re.compile(
    r"\b(?:not|unrelated|neither|rather than)\b(?:\W+\w+){0,4}?\W+(?:related|due|based|because|driven|linked|"
    r"result|reason|for|to|on|any)\b[^.;]*?\b(?:safety|efficacy|toxicit\w*|risk)\b[^.;]*"
    r"|\b(?:no|without)\b(?:\W+\w+){0,4}?\W+(?:safety|efficacy|toxicity)(?:\W+\w+){0,3}?\W+"
    r"(?:concern|issue|reason|signal|finding|problem)\w*"
    r"|\bno (?:safety|efficacy)[^.;]*?(?:concern|issue|reason)\w*[^.;]*")

# Words that name a committee, or say enrolment was closed without saying why.
_NEUTRAL = re.compile(
    r"data(?: and |,? ?& ?| )?safety(?: and)? (?:monitoring|review)?(?: board| committee)?|safety (?:monitoring|review) (?:board|committee)"
    r"|(?:good|acceptable|favou?rable|manageable) safety(?: profile)?|safety and tolerability profile|phase \w+ safety"
    r"|(?:clos|halt|stop|terminat|suspend|discontinu)\w* (?:(?:to|the|further|study|new|patient|its|of|all) ){0,3}(?:enrol\w*|accrual|recruitment|inclusions?)(?! (?:due|because|issue|problem))"
    r"|(?:enrol\w*|accrual|recruitment) (?:\w+ ){0,4}(?:was|were|has been|is) (?:\w+ )?(?:clos|halt|stopp|terminat|suspend|discontinu|achiev|reach|complet)\w*"
    r"|(?:first|all|\d+) (?:\w+ )?(?:patients?|participants|subjects) (?:were |was )?enrolled")

_RULES = {
    RECRUIT: r"accru|ac?cural|rec?r?uit|rectruit|enrol|inclusion(?!\s*criteria)|\binclu(?:de|ding) patients"
             r"|participation|(?:no|few|lack of|not enough|insufficient|limited|only \w+|difficult\w* (?:to|in) \w+)"
             r"(?:\s+\w+){0,3}\s+(?:patient|participant|subject|candidate|volunteer)s?(?! (?:were|was) (?:harm|expos))"
             r"|patients? (?:did not|didn't|do not) want|unavailability of (?:eligible )?(?:patient|subject)"
             r"|<\s*\d+\s*% ?partic",
    FUNDING: r"\bfund|financ|budget|\bgrant\b|sponsorship|monetary|\bmoney|lack of (?:\w+ )?resources|limited resources"
             r"|(?:no longer|unable|unwilling)(?: \w+){0,5} support|not (?:\w+ )?support (?:the |this |our )?(?:study|trial)|support(?:er)? (?:was |were )?(?:withdr|terminat|discontinu)"
             r"|(?:lack|loss|withdrawal) of (?:\w+ )?support|withdr\w+ (?:by|of|its|their) (?:\w+ )?support|lost support",
    SAFETY: r"safety|toxic|adverse|\bs?aes?\b|\bsusar|side.effect|\bdlts?\b|tolerab|risk.{0,3}benefit|benefit.{0,3}risk"
            r"|unexpected (?:sudden )?death|mortality|\bharm|patient\w*[^.;]{0,40} died",
    NO_EFFECT: r"futil|(?:lack|absence|no|limited|insufficient|low|poor|inadequate|modest|minimal|without|reduced|unlikely)\b"
               r"(?:\W+\w+){0,4}?\W+(?:efficacy|effect|effectiveness|benefit|activity|response|responses|improvement|advantage|difference)\b"
               r"|(?:not|n't|fail\w*|unlikely|negative)\b(?:\W+\w+){0,8}?\W+(?:end\s?points?|efficacy|benefit|improve\w*|respon\w+|activity|"
               r"objectives?|(?:statistical )?significance|superior\w*|effective)\b"
               r"|\bineff|inefficac|(?:primary )?(?:end\s?point|objective)s?(?: \w+){0,2} (?:not|n't) (?:be )?(?:met|reach|achiev)"
               r"|unmet (?:primary )?end|inferior|non-respon|negative (?:results?|ph|trial|data|outcome)|did not (?:show|demonstrate)|efficacy (?:concern|issue|reason)|no signals?\b[^.;]*efficacy|lacking effect|response rates? (?:\w+ )?not|disease progression|lack of response",
    POSITIVE: r"(?<!not )(?<!not be )(?:met|reached|achieved) (?:its |the |their )?(?:primary|main|study) (?:end\s?point|objective|goal)"
              r"|(?:primary|main)(?: \w+){0,2} (?:end\s?point|objective|goal)s?(?: of the study)? (?:(?:is|was|were|has been|have been|successfully) )*(?:met|reached|achieved)"
              r"|(?:early|overwhelming|positive|superior|proven) (?:\w+ )?(?:efficacy|benefit|results?)\b|efficacy (?:was )?(?:demonstrated|established|proven)"
              r"|(?<!in)sufficient (?:data|evidence)|data (?:\w+ )?(?:were|was|is|are) sufficient",
    SUPPLY: r"shortage|(?:drug|agent|imp|medication|product|supply|supplies|antibod\w+|vaccine|device|isotope|compound)s?\b(?:\W+\w+){0,5}?\W+"
            r"(?:unavailab\w*|not available|no longer (?:be )?(?:available|supplied|manufactured|produced|provided)|discontinued by)"
            r"|(?:drug|medication|agent|product|antibody|vaccine|study|treatment|imp)\s+(?:supply|supplies|availability|unavailable|unavailability|production)"
            r"|(?:drug|agent)s? unavailab|suppl(?:y|ies) (?:issue|problem|of)|unavailability of (?:\w+ ){0,3}(?:drug|agent|product)"
            r"|(?:obtain|provide|supply|receive|availability of|support for|sponsorship for)(?: \w+){0,3} (?:drug|agent|medication|imp)\b|(?:stop|halt|ceas|discontinu|no longer|shortage|issue|problem|delay|unable)\w*[^.;]{0,30}(?:manufactur|production)"
            r"|(?:manufactur|production)[^.;]{0,30}(?:stop|halt|ceas|discontinu|shortage|issue|problem|delay)"
            r"|(?:drug|agent|product|imp)\w*[^.;]{0,20}expir|expir\w* (?:of )?(?:\w+ ){0,2}(?:drug|agent|product|imp)\b"
            r"|^(?!.*(?:patient|subject|participant|fund)).*\bunavailable|obtaining (?:the )?(?:study )?(?:drug|product)",
    SITE: r"(?:\bpi\b|investigator|\bdr\b|chair|personnel|staff)[^.;]{0,60}?(?:\bleft|leav|depart|mov(?:ed|ing)|relocat|transfer|transition|"
          r"resign|retir|death|died|deceased|no longer|went to|chang|decision|unable|discretion|did not|conflict)"
          r"|(?:loss|departure|death|decision|absence|lack|discretion|retirement|request|change) (?:of |in |by )(?:the )?(?:principal |primary |lead |study )?(?:investigator|\bpi\b|staff|personnel)"
          r"|\b(?:site|institution|hospital|center|centre)s?\b[^.;]{0,20}(?:clos|problem|issue|withdr)|staffing|no other pi|new site|(?:\bpi\b|investigator)(?:'s)? (?:request|choice)",
    COVID: r"covid|corona|pandemic|sars-cov",
}
_BUSINESS = (r"business|strateg|commercial|portfolio|priorit|re-?align|marketing|merger|acqui(?:red|sition)|restructur|bankrupt"
             r"|(?:clinical |product )?development (?:plan|program|of|was|has|is|stopp|discontinu|terminat)|(?:discontinu|terminat|stop|ceas)\w*(?: \w+){0,4} (?:development|program(?:me)?)\b"
             r"|company|corporate|internal (?:decision|review|reason)|collaboration")
# A bare "sponsor decided" counts only when no real reason is given with it.
_WEAK_BUSINESS = r"sponsor|\bby (?:merck|novartis|pfizer|bayer|roche|lilly|gsk|astrazeneca|bms)|(?:novartis|pfizer|merck|bayer|roche|lilly) (?:decided|decision)|decided not to pursue|\b(?:per|eli) (?:lilly|merck|bayer|novartis|pfizer|roche)"
_EMPTY = re.compile(r"^(?:study |trial |the study was |the trial was |was )*(?:early )?(?:terminat(?:ed|ion)|withdrawn|stopped|closed|others?|n/?a|none|unknown|"
                    r"see (?:termination reason in )?(?:the )?detailed description|early terminat(?:ed|ion)|(?:trial|study|protocol) (?:was )?(?:never |not )(?:initiated|opened|started|activated)|"
                    r"abandoned|study halted prematurely and will not resume; participants are no longer being examined or receiving intervention)[.\s]*$")
_RX = {g: re.compile(r) for g, r in _RULES.items()}
_BIZ, _WEAK = re.compile(_BUSINESS), re.compile(_WEAK_BUSINESS)


def classify(text):
    t = " ".join((text or "").lower().replace("\\", "").replace("p.i.", "pi").replace("’", "'").split())
    if not t or _EMPTY.match(t):
        return [NOT_STATED]
    t = _NEUTRAL.sub(" ", _DENIAL.sub(" ", t))
    found = {g for g, rx in _RX.items() if rx.search(t)}
    if NO_EFFECT in found:
        found.discard(POSITIVE)
    if _BIZ.search(t) or (not found and _WEAK.search(t)):
        found.add(BUSINESS)
    return [g for g in GROUPS if g in found] or [OTHER]
