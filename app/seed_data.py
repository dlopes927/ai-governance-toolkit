"""Seed data: framework requirements and a starter RACI template.

All descriptions are short summaries written for this project. They are not the
text of ISO/IEC 42001 or the AICPA Trust Services Criteria. Use your own licensed
copies of those standards for the exact wording.
"""

EXEC = "Executive Leadership"
OWNER = "AI/Model Owner Team"
AUDIT = "Audit & Compliance"
ITOPS = "IT Operations"

DEFAULT_ROLES = [EXEC, OWNER, AUDIT, ITOPS]

FRAMEWORKS = [
    {
        "id": "iso42001",
        "name": "ISO/IEC 42001:2023",
        "description": "AI management system: mandatory clauses 4 to 10 plus the 38 Annex A controls.",
    },
    {
        "id": "soc2",
        "name": "SOC 2 Common Criteria (TSC 2017, AI lens)",
        "description": "The Security common criteria CC1 to CC9, each with what to check for AI systems.",
    },
]

# (ref, domain, summary, crosswalk, evidence, default owner)
ISO_42001 = [
    ("Clause 4", "Management system", "Context: identify internal and external issues, interested parties, the scope of the AI management system, and the organization's role (provider, developer, user).", "CC3.1", "Scope statement; list of interested parties and their AI-related needs", EXEC),
    ("Clause 5", "Management system", "Leadership: top management shows commitment, approves the AI policy and assigns roles and authority.", "CC1.1, CC1.2, CC1.3", "Approved AI policy; signed-off RACI; leadership meeting minutes", EXEC),
    ("Clause 6", "Management system", "Planning: AI risk assessment and treatment, Statement of Applicability, impact assessment process and measurable AI objectives.", "CC3.1, CC3.2, CC3.3, CC3.4, CC9.1", "Risk method; risk register; Statement of Applicability; AI objectives", AUDIT),
    ("Clause 7", "Management system", "Support: resources, competence, awareness, communication and control of documented information.", "CC1.4, CC2.1, CC2.2, CC2.3", "Training records; awareness material; document control procedure", AUDIT),
    ("Clause 8", "Management system", "Operation: plan and control AI processes, and carry out risk assessments, risk treatments and impact assessments as planned.", "CC5.1, CC5.2, CC5.3", "Completed assessments per AI system; treatment plans with status", OWNER),
    ("Clause 9", "Management system", "Performance evaluation: monitor and measure the AI management system, run internal audits and hold management reviews.", "CC4.1, CC4.2", "KPI reports; internal audit plan and reports; management review minutes", EXEC),
    ("Clause 10", "Management system", "Improvement: handle nonconformities with corrective action and keep improving the AI management system.", "CC4.2", "Corrective action log; evidence that fixes were verified", AUDIT),
    ("A.2.2", "Policies related to AI", "Document an AI policy, approved by top management, that sets direction for developing and using AI.", "CC5.3", "Published AI policy with approval date and owner", EXEC),
    ("A.2.3", "Policies related to AI", "Identify where other policies (security, privacy, quality, HR) affect or are affected by AI.", "CC5.3", "Policy cross-reference or mapping to the AI policy", AUDIT),
    ("A.2.4", "Policies related to AI", "Review the AI policy at planned intervals and whenever significant changes occur.", "CC5.3", "Review schedule; version history with review dates", EXEC),
    ("A.3.2", "Internal organization", "Define and assign responsibilities for AI across the system lifecycle.", "CC1.3", "Signed-off AI RACI matrix; job descriptions", EXEC),
    ("A.3.3", "Internal organization", "Provide a way for people to raise concerns about AI systems, with protection from reprisal.", "CC2.2", "Reporting channel; speak-up policy that covers AI", AUDIT),
    ("A.4.2", "Resources for AI systems", "Identify and document the resources each AI system depends on.", "CC6.1", "AI system inventory with resource details", OWNER),
    ("A.4.3", "Resources for AI systems", "Document the data resources used by each AI system.", "CC6.1", "Data inventory linked to each AI system", OWNER),
    ("A.4.4", "Resources for AI systems", "Document the tools used, such as frameworks, libraries and platforms.", "CC6.1", "Tooling list per AI system", OWNER),
    ("A.4.5", "Resources for AI systems", "Document the computing and infrastructure resources AI systems run on.", "CC6.1", "Infrastructure inventory; capacity records", ITOPS),
    ("A.4.6", "Resources for AI systems", "Document the people and skills needed for each lifecycle stage.", "CC1.4", "Skills matrix; training plan", OWNER),
    ("A.5.2", "Assessing impacts of AI systems", "Set up a process to assess how AI systems could affect individuals, groups and society.", "CC3.2", "Impact assessment procedure and template", AUDIT),
    ("A.5.3", "Assessing impacts of AI systems", "Document impact assessment results and keep them for a defined period.", "CC3.2", "Completed impact assessments; retention rule", OWNER),
    ("A.5.4", "Assessing impacts of AI systems", "Assess impacts on individuals and groups, such as fairness, safety and rights.", "", "Bias and fairness test results; impact findings", OWNER),
    ("A.5.5", "Assessing impacts of AI systems", "Assess broader societal impacts of AI systems.", "", "Societal impact section in the assessment", OWNER),
    ("A.6.1.2", "AI system life cycle", "Define objectives that guide responsible AI development.", "", "Documented responsible development objectives", OWNER),
    ("A.6.1.3", "AI system life cycle", "Define and document the processes for responsible AI design and development.", "CC8.1", "AI development lifecycle procedure", OWNER),
    ("A.6.2.2", "AI system life cycle", "Specify requirements for new AI systems or material changes to existing ones.", "CC8.1", "Requirements documents; change requests", OWNER),
    ("A.6.2.3", "AI system life cycle", "Document design and development decisions.", "CC8.1", "Design records; decision logs", OWNER),
    ("A.6.2.4", "AI system life cycle", "Define verification and validation measures and acceptance criteria before release.", "CC8.1", "Test plans; signed-off test results", OWNER),
    ("A.6.2.5", "AI system life cycle", "Document a deployment plan and confirm requirements are met before release.", "CC8.1", "Go-live approval record; deployment checklist", EXEC),
    ("A.6.2.6", "AI system life cycle", "Define what ongoing operation needs: monitoring, fixes, updates and support.", "CC7.1, CC7.2", "Monitoring dashboards; performance thresholds; support runbook", OWNER),
    ("A.6.2.7", "AI system life cycle", "Provide technical documentation to the people who need it.", "CC2.2", "Model cards or system documentation", OWNER),
    ("A.6.2.8", "AI system life cycle", "Decide when event logging is enabled, at minimum while the system is in use.", "CC7.2", "Logging configuration; sample logs; retention settings", ITOPS),
    ("A.7.2", "Data for AI systems", "Define and apply data management processes for AI development and improvement.", "", "Data management procedure for AI", OWNER),
    ("A.7.3", "Data for AI systems", "Document how data is acquired and selected.", "CC9.2", "Data sourcing records; data agreements", OWNER),
    ("A.7.4", "Data for AI systems", "Define data quality requirements and make sure data meets them.", "", "Data quality criteria; quality check results", OWNER),
    ("A.7.5", "Data for AI systems", "Record where data came from and how it changed across the lifecycle.", "", "Data lineage or provenance records", OWNER),
    ("A.7.6", "Data for AI systems", "Define criteria and methods for preparing data.", "", "Data preparation procedure", OWNER),
    ("A.8.2", "Information for interested parties", "Give users the information they need to use the AI system properly.", "CC2.3", "User guides; in-product AI notices", OWNER),
    ("A.8.3", "Information for interested parties", "Give interested parties a way to report adverse impacts of the AI system.", "CC2.3", "External feedback or complaint channel", AUDIT),
    ("A.8.4", "Information for interested parties", "Plan how AI incidents are communicated to users.", "CC2.3, CC7.4", "AI incident communication plan; notification templates", OWNER),
    ("A.8.5", "Information for interested parties", "Identify and document obligations to report AI information to interested parties.", "CC2.3", "Register of reporting obligations (contractual and regulatory)", EXEC),
    ("A.9.2", "Use of AI systems", "Define processes for using AI systems responsibly.", "CC2.2, CC5.3", "Acceptable use policy; approval process for new AI tools", EXEC),
    ("A.9.3", "Use of AI systems", "Identify objectives that guide responsible use.", "", "Documented responsible use objectives", EXEC),
    ("A.9.4", "Use of AI systems", "Make sure AI systems are used as intended and as documented.", "CC6.8", "Intended use statements; usage monitoring", OWNER),
    ("A.10.2", "Third-party and customer relationships", "Allocate AI responsibilities between the organization, partners, suppliers and customers.", "CC9.2", "Contract clauses; shared responsibility matrix", AUDIT),
    ("A.10.3", "Third-party and customer relationships", "Make sure suppliers' AI products and services fit the organization's responsible AI approach.", "CC9.2", "AI vendor assessments; supplier due diligence", AUDIT),
    ("A.10.4", "Third-party and customer relationships", "Consider customers' needs and expectations when providing AI.", "CC2.3", "Customer requirements; contract terms on AI use", OWNER),
]

SOC2_CC = [
    ("CC1.1", "Control environment", "Commitment to integrity and ethical values. For AI: the code of conduct covers how staff may use AI.", "Clause 5", "Code of conduct with AI section; acknowledgements", EXEC),
    ("CC1.2", "Control environment", "Oversight by a board or committee independent of management. For AI: AI risk is on the oversight agenda.", "Clause 5, Clause 9", "Committee charter; minutes discussing AI risk", EXEC),
    ("CC1.3", "Control environment", "Structures, reporting lines and authority. For AI: AI roles and accountability are defined.", "A.3.2", "Signed-off AI RACI; org chart", EXEC),
    ("CC1.4", "Control environment", "Commitment to competence. For AI: people building or using AI are trained for it.", "A.4.6, Clause 7", "AI training records; skills matrix", AUDIT),
    ("CC1.5", "Control environment", "People are held accountable for their control responsibilities, including AI controls.", "A.3.2", "Performance objectives that include AI controls", EXEC),
    ("CC2.1", "Communication and information", "Relevant, quality information supports internal control. For AI: an accurate AI inventory and logs.", "A.4.2, Clause 7", "AI system inventory; log retention", AUDIT),
    ("CC2.2", "Communication and information", "Internal communication of objectives and responsibilities. For AI: the AI policy is communicated and concerns can be raised.", "A.3.3, A.9.2", "Policy communications; speak-up channel", AUDIT),
    ("CC2.3", "Communication and information", "Communication with external parties. For AI: customers know where and how AI is used.", "A.8.2, A.8.5", "AI disclosures; customer documentation", EXEC),
    ("CC3.1", "Risk assessment", "Objectives are clear enough to identify related risks, including AI objectives.", "Clause 4, Clause 6", "Documented AI objectives", AUDIT),
    ("CC3.2", "Risk assessment", "Risks are identified and analyzed. For AI: drift, bias, prompt injection, data poisoning and hallucination are in the register.", "Clause 6, A.5.2", "Risk register with AI risks and owners", AUDIT),
    ("CC3.3", "Risk assessment", "Fraud risk is considered. For AI: misuse such as synthetic identities or generated documents.", "Clause 6", "Fraud risk assessment covering AI misuse", AUDIT),
    ("CC3.4", "Risk assessment", "Changes that could affect controls are assessed. For AI: new tools, models or vendors.", "Clause 6, A.6.2.2", "Intake and change assessment records", AUDIT),
    ("CC4.1", "Monitoring activities", "Ongoing and separate evaluations check that controls work, including AI controls.", "Clause 9", "Control testing results; internal audit reports", AUDIT),
    ("CC4.2", "Monitoring activities", "Deficiencies are evaluated and communicated to the people who fix them.", "Clause 10", "Deficiency log; corrective actions", AUDIT),
    ("CC5.1", "Control activities", "Control activities are chosen to reduce risks to acceptable levels, including AI risks.", "Clause 8", "Risk treatment plan mapped to controls", AUDIT),
    ("CC5.2", "Control activities", "General controls over technology support objectives, including AI platforms.", "Clause 8", "Technology control inventory", ITOPS),
    ("CC5.3", "Control activities", "Controls are put in place through policies and procedures. For AI: AI policy and acceptable use.", "A.2.2, A.9.2", "AI policy; acceptable use policy", AUDIT),
    ("CC6.1", "Logical and physical access", "Logical access protections over information assets. For AI: models, prompts and training data are inventoried and protected.", "A.4.2, A.4.3", "Asset inventory incl. AI assets; access configuration", ITOPS),
    ("CC6.2", "Logical and physical access", "Users are registered and authorized before access, including AI tools.", "A.9.4", "Access requests and approvals for AI tools", ITOPS),
    ("CC6.3", "Logical and physical access", "Access is role-based with least privilege. For AI: AI agents and service accounts get only what they need.", "A.9.4", "Role definitions; access reviews incl. AI agents", ITOPS),
    ("CC6.4", "Logical and physical access", "Physical access to facilities and assets is restricted.", "", "Physical access records (often inherited from hosting provider)", ITOPS),
    ("CC6.5", "Logical and physical access", "Assets and data are disposed of securely. For AI: retired models and training data.", "A.7.2", "Disposal records; data retention schedule", ITOPS),
    ("CC6.6", "Logical and physical access", "Threats from outside the system boundary are blocked. For AI: prompt injection on exposed AI endpoints.", "A.6.2.6", "Input filtering; security testing of AI endpoints", ITOPS),
    ("CC6.7", "Logical and physical access", "Data in transit is restricted and protected. For AI: what data may be sent to third-party AI services.", "A.7.3, A.10.3", "Data handling rules for AI services; DLP settings", ITOPS),
    ("CC6.8", "Logical and physical access", "Unauthorized or malicious software is prevented or detected. For AI: unapproved AI tools and untrusted model files.", "A.9.4", "Approved AI tool list; detection of unsanctioned tools", ITOPS),
    ("CC7.1", "System operations", "Configuration changes and vulnerabilities are detected, including in AI components.", "A.6.2.6", "Vulnerability scans; configuration monitoring", ITOPS),
    ("CC7.2", "System operations", "System components are monitored for anomalies. For AI: unusual outputs, drift and usage spikes.", "A.6.2.6, A.6.2.8", "Monitoring alerts; drift reports", OWNER),
    ("CC7.3", "System operations", "Security events are evaluated to decide whether they are incidents, including AI events.", "A.8.4", "Event triage records", ITOPS),
    ("CC7.4", "System operations", "Incidents are responded to. For AI: harmful or wrong outputs count as incidents.", "A.8.4, Clause 10", "AI incident response plan; incident tickets", OWNER),
    ("CC7.5", "System operations", "The organization recovers from incidents, including rolling back or pausing a model.", "A.6.2.6", "Recovery runbooks; rollback tests", ITOPS),
    ("CC8.1", "Change management", "Changes are authorized, tested and approved. For AI: model, prompt and configuration changes too.", "A.6.2.2, A.6.2.4, A.6.2.5", "Change tickets for model and prompt changes", OWNER),
    ("CC9.1", "Risk mitigation", "Risks from business disruption are mitigated, including loss of an AI service.", "Clause 6", "Business continuity plan covering AI dependencies", EXEC),
    ("CC9.2", "Risk mitigation", "Vendor and partner risk is managed. For AI: AI providers and model vendors are assessed.", "A.10.2, A.10.3", "AI vendor assessments; contracts", AUDIT),
]

# (task, stage, cells by role, iso ref, soc2 ref, justification)
RACI_TEMPLATE = [
    ("Approve AI governance policy", "Govern", {EXEC: "A", OWNER: "C", AUDIT: "R", ITOPS: "I"}, "5.2, A.2.2, A.2.4", "CC1.1, CC5.3",
     "The policy sets the organization's appetite for AI risk, so only leadership can commit the business to it and fund it. Audit & Compliance drafts it but has no authority to bind the rest of the organization."),
    ("Define AI roles and responsibilities", "Govern", {EXEC: "A", OWNER: "C", AUDIT: "R", ITOPS: "C"}, "5.3, A.3.2", "CC1.3",
     "Assigning accountability across several teams takes authority over all of them. Audit & Compliance drafts the RACI, and leadership signs it off so no team can opt out of its role."),
    ("Define acceptable use criteria", "Govern", {EXEC: "A", OWNER: "R", AUDIT: "C", ITOPS: "C"}, "A.9.2, A.9.3, A.9.4", "CC2.2, CC5.3",
     "Acceptable use decides what the business will and won't do with AI, which is a leadership decision. The model owner team drafts the criteria because it knows the tools and use cases best."),
    ("Maintain the AI system inventory", "Plan", {EXEC: "I", OWNER: "R", AUDIT: "A", ITOPS: "C"}, "4.3, A.4.2", "CC6.1",
     "Every risk assessment and audit starts from the inventory, so the governance function answers for its completeness. Model owners register and update their own systems."),
    ("Run AI risk assessments", "Plan", {EXEC: "I", OWNER: "R", AUDIT: "A", ITOPS: "C"}, "6.1.2, 6.1.3, 8.2", "CC3.1, CC3.2, CC3.4",
     "Audit & Compliance owns the risk method and keeps assessments consistent and comparable across AI systems. Model owners supply the system-level detail."),
    ("Conduct AI system impact assessments", "Plan", {EXEC: "I", OWNER: "A", AUDIT: "R", ITOPS: "C"}, "6.1.4, 8.4, A.5.2-A.5.5", "CC3.2",
     "Impacts on people come from how the system behaves, and only the model owner can change that behavior, so it answers for the outcome. Audit & Compliance carries out the assessment independently, so the owner isn't grading its own work."),
    ("Assess data quality and provenance", "Build", {EXEC: "I", OWNER: "A", AUDIT: "C", ITOPS: "R"}, "A.7.2-A.7.6", "CC6.1, CC6.7",
     "Data quality drives output quality, which the model owner answers for. IT Operations runs the pipelines and technical checks but doesn't decide whether the data is fit for the use case."),
    ("Configure and test the model", "Build", {EXEC: "I", OWNER: "A", AUDIT: "C", ITOPS: "R"}, "A.6.2.2, A.6.2.4", "CC8.1",
     "The model owner sets the acceptance criteria, approves the test results and decides whether the configuration is ready. IT Operations builds and tests the environment, but has no authority to judge whether outputs are accurate or appropriate."),
    ("Conduct bias and fairness review", "Build", {EXEC: "I", OWNER: "A", AUDIT: "R", ITOPS: "C"}, "A.5.4, A.6.2.4", "CC3.2",
     "Bias is an output-quality outcome, and only the model owner can fix the prompts, data or configuration behind it, so it approves the findings and owns the fix. Audit & Compliance runs the review independently to provide objective evidence."),
    ("Authorize final go-live decision", "Deploy", {EXEC: "A", OWNER: "R", AUDIT: "C", ITOPS: "C"}, "A.6.2.5", "CC8.1",
     "Releasing an AI system carries business and reputational risk, so the final decision sits with leadership. The model owner prepares the readiness evidence the decision rests on."),
    ("Manage user access and authentication", "Operate", {EXEC: "I", OWNER: "R", AUDIT: "C", ITOPS: "A"}, "A.4.5, A.9.4", "CC6.1, CC6.2, CC6.3",
     "IT Operations owns identity and access controls for the whole organization and answers for the SOC 2 access criteria. The model owner decides which roles need access and at what level, which keeps access from growing past what was approved."),
    ("Monitor model outputs post-launch", "Operate", {EXEC: "I", OWNER: "A", AUDIT: "C", ITOPS: "R"}, "9.1, A.6.2.6, A.6.2.8", "CC7.1, CC7.2",
     "After launch, the model owner still answers for output quality and decides whether to retrain, restrict or roll back. IT Operations runs the monitoring tools and alerts."),
    ("Escalate and respond to AI incidents", "Operate", {EXEC: "I", OWNER: "A", AUDIT: "C", ITOPS: "R"}, "10.2, A.8.4", "CC7.3, CC7.4, CC7.5",
     "Most AI incidents are harmful or wrong outputs, not outages, and only the model owner can fix those. IT Operations runs triage and escalation through the existing incident process."),
    ("Assess third-party AI vendors", "Operate", {EXEC: "I", OWNER: "C", AUDIT: "A", ITOPS: "R"}, "A.10.2, A.10.3", "CC9.2",
     "Audit & Compliance owns the vendor risk standard and the decision to accept a vendor's remaining risk. IT Operations collects the security reviews and technical evidence."),
    ("Communicate AI use to users and stakeholders", "Operate", {EXEC: "A", OWNER: "R", AUDIT: "I", ITOPS: "C"}, "A.8.2, A.8.5", "CC2.3",
     "What the organization tells users and customers about its AI commits the organization, so leadership owns it. The model owner prepares the content because it knows what the system can and can't do."),
    ("Maintain audit trail and compliance docs", "Assure", {EXEC: "I", OWNER: "C", AUDIT: "A", ITOPS: "R"}, "7.5, A.6.2.7", "CC2.1",
     "Audit & Compliance answers to auditors for complete, current evidence. IT Operations maintains the logs and systems that produce much of it."),
    ("Run internal audit of the AI management system", "Assure", {EXEC: "A", OWNER: "C", AUDIT: "R", ITOPS: "C"}, "9.2", "CC4.1",
     "Internal audit results go to leadership, and the audit has to be independent of the teams it reviews. Audit & Compliance carries it out; leadership owns acting on the findings."),
    ("Track KPIs and hold management review", "Improve", {EXEC: "A", OWNER: "C", AUDIT: "R", ITOPS: "I"}, "9.1, 9.3, 10.1", "CC4.1, CC4.2",
     "ISO 42001 requires top management to review how the AI management system is performing. Audit & Compliance compiles the KPIs and prepares the review."),
]

SEVERITIES = ["Critical", "Significant", "Advisory"]
STATUSES = ["Not assessed", "Covered", "Partial", "Gap", "In remediation", "Closed"]
SEVERITY_HELP = {
    "Critical": "A major compliance risk, a direct threat to safety, or a fundamental governance gap. Fix immediately, and before launch for any new AI system.",
    "Significant": "A notable risk that could lead to harm or audit findings. Fix in the near term.",
    "Advisory": "A recommended best-practice improvement, not an immediate risk.",
}
