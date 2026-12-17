"""Starter matching library: what a policy has to say to meet each requirement.

For every requirement there are:
  * keywords - words that show a passage is about this topic
  * elements - the specific things a good policy states. Covered means every
    element was found; Partial means some were.

Patterns are lowercase regular expressions matched at the start of a word, so
"monitor" also finds "monitoring". They are written for this project and are a
starting point: an overnight model run (planned) proposes additions for review.

Set `ai=False` for requirements that don't need to mention AI to be met.
"""

import re
from dataclasses import dataclass, field

LIBRARY_VERSION = "starter-1"

AI_TERMS = re.compile(
    r"\b(ai|a\.i\.|artificial intelligence|machine learning|ml model|language model|llms?|generative|genai|"
    r"chatbots?|copilot|neural network|automated decision|algorithmic|ai[- ]based|ai[- ]powered|model output)",
    re.I,
)

WEAK_LANGUAGE = re.compile(
    r"\b(where possible|where practical|where feasible|if feasible|as appropriate|when appropriate|"
    r"may consider|should consider|could consider|is encouraged|are encouraged|encouraged to|best effort|"
    r"to the extent possible|ideally|if time permits)\b",
    re.I,
)

# A gap in one of these is rated Critical: other controls depend on them.
FOUNDATIONAL = {
    "Clause 5", "Clause 6", "A.2.2", "A.3.2", "A.5.2", "A.6.2.4", "A.8.4", "A.9.2",
    "CC1.3", "CC3.2", "CC5.3", "CC7.4",
}


@dataclass
class Entry:
    keywords: list
    elements: list  # (label, pattern)
    ai: bool = True
    compiled_keywords: list = field(default_factory=list, repr=False)
    compiled_elements: list = field(default_factory=list, repr=False)

    def __post_init__(self):
        self.compiled_keywords = [_rx(k) for k in self.keywords]
        self.compiled_elements = [(label, _rx(p)) for label, p in self.elements]


def _rx(pattern: str) -> re.Pattern:
    return re.compile(r"\b(?:" + pattern + ")", re.I)


def _split_top(pattern: str) -> list[str]:
    """Split "a|b(c|d)" into ["a", "b(c|d)"]: only bars outside parentheses separate keywords."""
    parts, depth, current = [], 0, ""
    for ch in pattern:
        if ch == "|" and depth == 0:
            parts.append(current)
            current = ""
            continue
        depth += (ch == "(") - (ch == ")")
        current += ch
    parts.append(current)
    return [p for p in parts if p]


def E(keywords: str, *elements, ai: bool = True) -> Entry:
    return Entry(_split_top(keywords), list(elements), ai)


LIBRARY = {
    # ---------- ISO/IEC 42001 clauses ----------
    "Clause 4": E("scope|context|interested part|stakeholder|external issue|internal issue|applies to",
                  ("Scope: which AI systems, teams or uses it covers", r"scope|applies to|applicable to|covers all|in scope"),
                  ("Interested parties and what they need", r"interested part|stakeholder|customers?|regulators?|suppliers?"),
                  ("The organization's role: AI provider, developer or user", r"provider|developer|deployer|we use|we develop|we build|procure|third-party ai")),
    "Clause 5": E("leadership|top management|senior management|executive|board|commitment|accountab",
                  ("Leadership approves the policy", r"approved by|approval of|endorsed by|signed by|owned by"),
                  ("Roles, responsibilities and authority assigned", r"responsib|accountab|authority|roles?\b"),
                  ("Leadership commitment and resources", r"commit|resourc|support|sponsor")),
    "Clause 6": E("risk assessment|risk treatment|risk management|objective|statement of applicability|impact assessment|planning",
                  ("AI risk assessment method", r"risk assessment|assess.{0,20}risks?|risk identification|identify.{0,20}risks?"),
                  ("Risk treatment plan", r"risk treatment|treat.{0,15}risks?|mitigat|risk acceptance|accept.{0,15}risk"),
                  ("Measurable AI objectives", r"objectives?|targets?|kpis?|metrics?|measurable"),
                  ("A Statement of Applicability", r"statement of applicability|soa\b|applicable controls")),
    "Clause 7": E("training|awareness|competen|communicat|documented information|records?|resources",
                  ("Competence and training", r"training|competen|skills?|qualif"),
                  ("Awareness of the AI policy", r"awareness|aware of|acknowledg"),
                  ("Communication", r"communicat|inform staff|publish"),
                  ("Control of documents and records", r"document control|version|records?|retain|retention")),
    "Clause 8": E("operation|operational|process|control|implement|risk assessment|impact assessment",
                  ("Planned and controlled AI processes", r"operational|process|procedure|controls?\b"),
                  ("Risk assessments carried out as planned", r"risk assessment|assess.{0,20}risk"),
                  ("Impact assessments carried out", r"impact assessment|assess.{0,20}impact"),
                  ("Risk treatments tracked", r"treatment|remediat|action plan|track")),
    "Clause 9": E("monitor|measur|internal audit|audit|management review|evaluat|kpi|metric",
                  ("Monitoring and measurement", r"monitor|measur|metrics?|kpis?"),
                  ("Internal audit", r"internal audit|audit"),
                  ("Management review", r"management review|review.{0,30}(management|leadership|executive|board)|leadership review")),
    "Clause 10": E("improv|nonconform|non-conform|corrective|lessons learned|root cause",
                   ("Nonconformities handled", r"nonconform|non-conform|deviation|breach of (this )?policy|exception"),
                   ("Corrective action", r"corrective|root cause|remediat"),
                   ("Continual improvement", r"continual|continuous|improv|lessons learned")),

    # ---------- ISO/IEC 42001 Annex A ----------
    "A.2.2": E("polic|principle|purpose|acceptable use|responsible ai|direction",
               ("Approved by leadership", r"approved by|approval|endorsed|signed by|owned by"),
               ("Principles or direction for AI", r"principles?|responsib|ethic|direction|commit"),
               ("Covers both building and using AI", r"develop|build|design|use of|using|procure")),
    "A.2.3": E("related polic|other polic|information security polic|privacy polic|data protection|code of conduct|aligns? with|in conjunction",
               ("Links to the security policy", r"security polic|information security"),
               ("Links to privacy or data protection", r"privacy|data protection|personal (data|information)"),
               ("Links to other policies (HR, quality, procurement)", r"code of conduct|hr polic|human resources|quality|procurement|acceptable use polic|related polic|other polic")),
    "A.2.4": E("review|revis|update|version",
               ("Planned review interval", r"annual|every (year|\w+ months)|at least once|periodic|review cycle|reviewed (each|every)|yearly"),
               ("Review after significant change", r"significant change|material change|when .{0,40}change|as needed|new regulation|ad hoc"),
               ("Named owner or version history", r"owner|version|revision history|document history")),
    "A.3.2": E("roles?\\b|responsib|accountab|raci|owner|steward|committee",
               ("Named roles for AI", r"roles?\b|owner|steward|officer|committee|team"),
               ("Accountability assigned", r"accountab|responsib|raci"),
               ("Responsibilities across the AI lifecycle", r"lifecycle|life cycle|develop|deploy|monitor|retire")),
    "A.3.3": E("concern|whistleblow|speak up|speak-up|retaliat|reprisal|hotline|raise",
               ("A channel to raise AI concerns", r"raise.{0,20}concerns?|report.{0,30}concerns?|speak.?up|hotline|whistleblow|ethics line"),
               ("Protection from reprisal", r"retaliat|reprisal|without fear|protect|confidential|anonym")),
    "A.4.2": E("inventory|register|resources?|depend|assets?|catalog",
               ("AI system inventory", r"inventory|register|catalog|list of (ai|approved)"),
               ("Resources documented per system", r"resources?|components?|depend|assets?")),
    "A.4.3": E("data|datasets?|training data|data sources?|data inventory",
               ("Data used by each AI system documented", r"data (inventory|register|catalog|sources?)|datasets?|training data|document.{0,30}data"),
               ("Data classification or sensitivity", r"classif|sensitiv|confidential|personal")),
    "A.4.4": E("tools?|frameworks?|librar|platforms?|software|vendors?",
               ("Tools, libraries and platforms documented", r"(list|inventory|register|catalog|document).{0,40}(tools?|librar|frameworks?|platforms?|software)|approved list")),
    "A.4.5": E("infrastructure|computing|compute|cloud|hosting|servers?|gpus?|capacity",
               ("Computing infrastructure documented", r"infrastructure|comput|cloud|hosting|servers?|gpus?|environments?"),
               ("Capacity planning", r"capacity|scal")),
    "A.4.6": E("skills?|competen|training|expertise|staff|people|human resources",
               ("Skills needed for AI work", r"skills?|competen|expertise|qualif"),
               ("Training for people building or using AI", r"training|courses?|learning|upskill")),
    "A.5.2": E("impact assessment|assess.{0,20}impact|individuals|societ|harm|affected",
               ("An impact assessment process", r"impact assessment|assess.{0,30}impact|algorithmic impact|aia\b|dpia"),
               ("When an assessment is required", r"before|prior to|new ai|significant change|high.?risk|trigger"),
               ("Who is considered (individuals, groups, society)", r"individuals?|groups?|societ|people|customers|affected")),
    "A.5.3": E("impact assessment|records?|document|retain|retention",
               ("Assessment results documented", r"document|records?|reports?|results"),
               ("Retention period", r"retain|retention|kept for|years")),
    "A.5.4": E("fairness|bias|discriminat|safety|rights|individuals?|equit|vulnerable",
               ("Fairness and bias", r"fair|bias|discriminat|equit"),
               ("Safety", r"safe|harm"),
               ("Rights and privacy of individuals", r"rights|privacy|consent|dignity|autonomy")),
    "A.5.5": E("societ|environment|public|communit|democra|sustainab|economic",
               ("Broader societal impacts", r"societ|public|communit|democra"),
               ("Environmental impact", r"environment|energy|sustainab|carbon")),
    "A.6.1.2": E("objectives?|responsible development|principles?|trustworth",
                 ("Objectives for responsible development", r"objectives?|goals?|principles?"),
                 ("Trustworthiness qualities (fairness, transparency, safety)", r"transparen|fair|safe|robust|explainab|accountab|reliab|secur")),
    "A.6.1.3": E("development process|lifecycle|life cycle|sdlc|design|develop",
                 ("A defined AI development process", r"lifecycle|life cycle|sdlc|development (process|procedure|methodolog)"),
                 ("Stages from design to retirement", r"design|develop|test|deploy|retire|decommission")),
    "A.6.2.2": E("requirements?|specification|use case|business need|change request",
                 ("Requirements specified for new AI systems", r"requirements?|specification|use case|business case"),
                 ("Applies to material changes too", r"changes?|modif|updates?")),
    "A.6.2.3": E("design|decisions?|architecture|document",
                 ("Design and development decisions recorded", r"design (decision|document)|decision log|architecture|record.{0,30}decisions?|document.{0,30}design")),
    "A.6.2.4": E("test|validat|verif|acceptance|evaluat|accuracy|performance",
                 ("Testing and validation before release", r"test|validat|verif|evaluat"),
                 ("Acceptance criteria", r"acceptance criteria|thresholds?|accuracy|metrics?|pass"),
                 ("Sign-off of results", r"sign.?off|approv")),
    "A.6.2.5": E("deploy|release|go-live|go live|production|rollout|launch",
                 ("Deployment plan", r"deploy|release|rollout|launch|go.?live"),
                 ("Approval before release", r"approv|sign.?off|authori[sz]")),
    "A.6.2.6": E("monitor|operation|maintenance|support|drift|performance|update",
                 ("Ongoing monitoring of performance", r"monitor|drift|performance"),
                 ("Fixes, updates and support", r"maintenan|support|update|patch|retrain|fix"),
                 ("Thresholds or alerts", r"thresholds?|alerts?|triggers?")),
    "A.6.2.7": E("documentation|model card|system card|technical document|datasheet",
                 ("Technical documentation exists", r"documentation|model cards?|system cards?|datasheets?|technical document"),
                 ("Covers purpose and limitations", r"purpose|intended use|limitations?|known issues?|constraints?")),
    "A.6.2.8": E("logs?\\b|logging|audit trail|event",
                 ("Event logging enabled", r"logs?\b|logging|audit trail|event records?"),
                 ("Log retention", r"retain|retention|kept for|stored for")),
    "A.7.2": E("data management|data governance|data handling|data lifecycle",
               ("Data management process for AI", r"data management|data governance|data handling|data lifecycle|data stewardship")),
    "A.7.3": E("data acquisition|data collection|data sourcing|data sources?|acqui|collect|third.party data|licen",
               ("How data is acquired and selected", r"acqui|collect|sourc|select|obtain"),
               ("Rights to use the data", r"licen|consent|permission|rights|agreements?|terms")),
    "A.7.4": E("data quality|quality of (the )?data|training data|representative",
               ("Data quality requirements", r"data quality|quality of (the )?data|(accura|complete|representative).{0,30}data|data.{0,30}(accura|complete|representative)")),
    "A.7.5": E("provenance|lineage|origin|traceab",
               ("Data provenance or lineage recorded", r"provenance|lineage|origin|traceab|source.{0,20}record")),
    "A.7.6": E("data prep|preprocess|pre-process|cleans|cleaning|label|annotat|transform|anonymi",
               ("Data preparation methods", r"prepar|preprocess|pre-process|clean|label|annotat|transform|anonymi|pseudonym")),
    "A.8.2": E("users?|inform|notice|guidance|instruction|transparen|disclos",
               ("Users told when AI is used", r"disclos|notif|inform.{0,30}(users?|customers?)|notice|transparen|label"),
               ("Guidance on proper use and limitations", r"guidance|instructions?|user guide|limitations?|how to use")),
    "A.8.3": E("report|feedback|complain|adverse|contact|channel",
               ("A channel for others to report adverse impacts", r"complain|feedback|(customers?|users?|public|external).{0,40}(report|contact|raise)|report.{0,40}(customers?|users?|public)|contact us")),
    "A.8.4": E("incident|breach|harm|failure|escalat|response",
               ("AI incidents defined", r"ai incidents?|incidents?.{0,60}\b(ai|models?|outputs?)\b|(harmful|wrong|incorrect|unexpected|inaccurate) outputs?"),
               ("How incidents are communicated to users", r"communicat|notif|inform.{0,30}(users?|customers?|affected)"),
               ("Escalation path", r"escalat|report to|respond|response")),
    "A.8.5": E("report|obligation|regulat|contract|disclos|notif",
               ("Reporting obligations identified", r"obligation|regulat|legal|contract|law"),
               ("Who reports and to whom", r"report to|notify|disclos")),
    "A.9.2": E("acceptable use|permitted|prohibited|approved tool|use of ai|responsible use|employee",
               ("Acceptable and prohibited uses", r"acceptable use|permitted|allowed|prohibit|must not|not permitted|forbidden"),
               ("Approval process for new AI tools", r"approv|request|intake|register|review")),
    "A.9.3": E("objectives?|responsible use|principles?|goals?",
               ("Objectives for responsible use", r"objectives?|goals?|principles?|commit")),
    "A.9.4": E("intended use|intended purpose|as documented|misuse|monitor.{0,20}use|use case",
               ("Intended use defined", r"intended (use|purpose)|approved use cases?|(only|solely) for"),
               ("Use outside the intended purpose prevented or monitored", r"misuse|outside.{0,30}(purpose|use)|unauthori[sz]ed use|not intended|monitor.{0,30}(use|usage)")),
    "A.10.2": E("suppliers?|vendors?|third part|partners?|customers?|contract|shared responsib",
                ("Responsibilities split with third parties", r"shared responsib|responsibilit.{0,40}(suppliers?|vendors?|third|partners?|customers?)|(contracts?|agreements?)\b.{0,40}\b(ai|responsib)")),
    "A.10.3": E("suppliers?|vendors?|third part|procure|due diligence",
                ("AI suppliers assessed before use", r"due diligence|assess|evaluat|review|vet"),
                ("Suppliers held to the organization's AI standards", r"contract|requirements?|standards?|align|comply")),
    "A.10.4": E("customers?|clients?|expectation|contract",
                ("Customer needs and expectations considered", r"customers?|clients?|expectation|needs|requirements?")),

    # ---------- SOC 2 common criteria (AI lens) ----------
    "CC1.1": E("code of conduct|ethic|integrity|values|conduct",
               ("Code of conduct or ethics", r"code of conduct|ethic|integrity|values"),
               ("Staff acknowledge it", r"acknowledg|attest|sign|agree")),
    "CC1.2": E("board|committee|oversight|governance|independent",
               ("Oversight body", r"board|committee|council|oversight"),
               ("AI risk reported to it", r"report|agenda|review|brief")),
    "CC1.3": E("roles?\\b|responsib|accountab|reporting line|authority|organi[sz]ation chart",
               ("Roles and reporting lines", r"roles?\b|reporting lines?|reports? to|structure|org"),
               ("Authority and accountability", r"authorit|accountab|responsib")),
    "CC1.4": E("training|competen|skills?|qualif",
               ("Training", r"training|courses?|learning"),
               ("Competence requirements", r"competen|skills?|qualif|expertise")),
    "CC1.5": E("accountab|performance|consequence|disciplin|enforce|violation",
               ("People held accountable", r"accountab|performance (review|objective)|objectives?"),
               ("Consequences for violations", r"disciplin|consequence|violation|sanction|enforce|termination")),
    "CC2.1": E("inventory|information|logs?\\b|records?|data quality",
               ("AI inventory or register", r"inventory|register|catalog"),
               ("Logs or records kept", r"logs?\b|records?|retain")),
    "CC2.2": E("communicat|publish|intranet|aware|concern",
               ("Policy communicated to staff", r"communicat|publish|distribut|intranet|aware|acknowledg"),
               ("Way to raise concerns", r"concerns?|speak.?up|whistleblow|report")),
    "CC2.3": E("customers?|external|disclos|transparen|notice|public",
               ("External parties told how AI is used", r"disclos|transparen|notice|inform.{0,30}(customers?|users?|public)|label")),
    "CC3.1": E("objectives?|goals?|kpis?|targets?",
               ("Clear objectives", r"objectives?|goals?|targets?|kpis?")),
    "CC3.2": E("risks?|threats?|risk register|risk assessment",
               ("Risk assessment", r"risk assessment|assess.{0,20}risks?|risk register"),
               ("AI-specific risks named (bias, drift, hallucination, prompt injection, poisoning)", r"bias|drift|hallucinat|prompt injection|poison|model risk|inaccura")),
    "CC3.3": E("fraud|misuse|deepfake|synthetic|impersonat|abuse",
               ("Fraud or misuse risk considered", r"fraud|misuse|abuse|deepfake|synthetic|impersonat|forg")),
    "CC3.4": E("changes?|new tools?|new vendors?|new models?|intake",
               ("Changes assessed for risk", r"assess.{0,40}changes?|changes?.{0,40}(assess|review|risk)|intake|before (adopting|introducing|onboarding)")),
    "CC4.1": E("monitor|audit|test|evaluat|assurance",
               ("Control testing or audit", r"audit|control testing|test.{0,20}controls?|assurance|independent review"),
               ("Regular schedule", r"annual|quarterly|periodic|regular|ongoing|monthly")),
    "CC4.2": E("deficien|findings?|issues?|remediat|corrective",
               ("Deficiencies tracked", r"deficien|findings?|issues?|gaps?|nonconform"),
               ("Reported to the people who fix them", r"report|communicat|escalat|assign|owner")),
    "CC5.1": E("controls?\\b|mitigat|treat|safeguard",
               ("Controls chosen to reduce risk", r"controls?\b|mitigat|safeguard|treat")),
    "CC5.2": E("technology controls?|general controls?|it controls?|ai platforms?|infrastructure",
               ("Technology controls over AI platforms", r"access controls?|change (management|control)|backup|security controls?|configuration management|patch")),
    "CC5.3": E("polic|procedures?|acceptable use|standards?",
               ("Policies and procedures", r"polic|procedures?|standards?"),
               ("Acceptable use", r"acceptable use|permitted|prohibit|must not")),
    "CC6.1": E("access|protect|assets?|inventory|encrypt|confidential",
               ("AI assets inventoried", r"inventory|assets?|register"),
               ("Access protections", r"access control|restrict|encrypt|authenticat|protect|least privilege")),
    "CC6.2": E("access request|provision|authori[sz]|approv|onboard",
               ("Access approved before use", r"approv|authori[sz]|request|provision")),
    "CC6.3": E("least privilege|role.based|rbac|permission|access review|service accounts?|agents?",
               ("Least privilege or role-based access", r"least privilege|role.based|rbac|need.to.know|minimum"),
               ("Access reviews", r"access reviews?|recertif|review.{0,20}access"),
               ("AI agents and service accounts limited", r"service accounts?|agents?|api keys?|tokens?|non.?human")),
    "CC6.4": E("physical|facilit|premises|data cent|badge",
               ("Physical access restricted", r"physical|facilit|premises|data cent|badge|visitor"), ai=False),
    "CC6.5": E("dispos|delet|destroy|retire|decommission|retention",
               ("Secure disposal", r"dispos|delet|destr|wipe|decommission|retire"),
               ("Retention schedule", r"retention|retain")),
    "CC6.6": E("prompt injection|external threats?|firewall|filter|malicious input|attack|endpoint",
               ("Protection at the boundary", r"firewall|filter|waf|boundary|perimeter|endpoint"),
               ("Prompt injection or malicious input addressed", r"prompt injection|jailbreak|malicious (input|prompt)|input validation|adversarial")),
    "CC6.7": E("transmi|in transit|third.party (ai|service)|share|upload|dlp|data loss|confidential",
               ("What data may go to external AI services", r"(must not|may not|do not|never|prohibit).{0,60}(enter|paste|upload|share|input|send)|confidential.{0,60}(ai|tools?|services?)|data classification"),
               ("Protection in transit", r"encrypt|tls|in transit|dlp|data loss")),
    "CC6.8": E("unauthori[sz]ed software|approved (software|tools?|list)|malware|shadow|install|unapproved|ai tools?",
               ("Approved AI tool list", r"approved (list|tools?|software)|allow.?list|whitelist|sanctioned"),
               ("Unapproved tools detected or blocked", r"unapproved|unsanctioned|shadow|block|detect|monitor.{0,30}(tools?|software|usage)")),
    "CC7.1": E("vulnerab|scan|configuration|patch|detect",
               ("Vulnerability or configuration monitoring", r"vulnerab|scan|configuration|patch|detect")),
    "CC7.2": E("monitor|anomal|alerts?|drift|usage",
               ("Monitoring for anomalies", r"monitor|anomal|alerts?|unusual"),
               ("AI-specific signals (drift, output quality, usage spikes)", r"drift|outputs?|usage|hallucinat|accuracy")),
    "CC7.3": E("triage|events?|classif|incident",
               ("Events triaged to decide if they are incidents", r"triage|evaluat|classif|assess.{0,30}(events?|incidents?)|severity")),
    "CC7.4": E("incident|respon|escalat|contain",
               ("Incident response plan", r"incident response|respon.{0,20}incidents?|incident (management|procedure|plan)"),
               ("Harmful or wrong AI outputs count as incidents", r"ai incidents?|incidents?.{0,60}\b(ai|models?|outputs?)\b|(harmful|wrong|incorrect|inaccurate) outputs?"),
               ("Escalation and roles", r"escalat|notify|report to|roles?\b")),
    "CC7.5": E("recover|rollback|roll back|restore|continuity|pause|disable",
               ("Recovery steps", r"recover|restore|continuity"),
               ("Rolling back or pausing a model", r"roll.?back|revert|pause|disable|kill switch|switch off|previous version")),
    "CC8.1": E("changes?|test|approv|release|version",
               ("Changes authorized and approved", r"approv|authori[sz]|change (request|control|management)|cab\b"),
               ("Changes tested", r"test|validat"),
               ("Covers model, prompt and configuration changes", r"models?|prompts?|configuration|parameters?|fine.?tun|retrain")),
    "CC9.1": E("continuity|disruption|outage|resilien|fallback|business continuity",
               ("Continuity plan", r"continuity|disaster|resilien|recover"),
               ("Fallback if an AI service is lost", r"fallback|manual|alternative|outage|unavailab")),
    "CC9.2": E("vendors?|suppliers?|third part|due diligence|contract|providers?",
               ("Vendor assessment", r"due diligence|assess|evaluat|review|vet|questionnaire"),
               ("Contract terms", r"contract|agreements?|terms|dpa\b|clauses?")),
}
