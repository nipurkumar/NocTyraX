"""Curated synthetic scenarios; no live event or organization data is referenced."""

EXTRA_SCENARIOS = {
    "lab-spray": ("Password spraying", "Several accounts report a single failed login from the same synthetic source in ten minutes.", [
        ("Which pattern matters?", ["Failures distributed across accounts", "One user's password length", "The UI theme"], 0),
        ("What should be checked next?", ["Delete all accounts", "Successful logins, source history and MFA events", "Assume every failure is compromise"], 1),
        ("What is a defensible action?", ["Publish credentials", "Disable all monitoring", "Escalate with correlated evidence and approved controls"], 2),
    ]),
    "lab-powershell": ("Suspicious script activity", "A synthetic endpoint records an encoded PowerShell invocation by an unfamiliar parent process.", [
        ("What is the first evidence to examine?", ["Execute the script", "Process lineage and authorized command metadata", "Only the file extension"], 1),
        ("Does encoding prove maliciousness?", ["No, assess context and provenance", "Yes, always", "No, ignore all scripts"], 0),
        ("How should analysis proceed?", ["Run it on the analyst workstation", "Email it externally", "Use approved isolated analysis procedures"], 2),
    ]),
    "lab-phishing": ("Phishing investigation", "A synthetic employee reports an unexpected message asking them to sign in through a link.", [
        ("Which evidence is useful?", ["Message headers, sender and URL metadata", "Only the sender display name", "The employee's password"], 0),
        ("How should a link be handled?", ["Open it in a production session", "Use approved safe URL analysis", "Forward it to all staff"], 1),
        ("What should the report distinguish?", ["All recipients are compromised", "The message is safe if it has a logo", "Delivery, interaction and confirmed compromise"], 2),
    ]),
    "lab-malware": ("Endpoint malware alert", "A synthetic endpoint security product reports a suspicious file hash with medium confidence.", [
        ("What should be verified?", ["The user's private messages", "Hash, detection provenance and execution evidence", "The desktop wallpaper"], 1),
        ("How should the file be preserved?", ["Record hash and acquisition provenance", "Modify its bytes", "Delete all copies before recording"], 0),
        ("What requires approval?", ["Reading the alert", "Recording timestamps", "External containment actions"], 2),
    ]),
    "lab-ransom": ("Possible ransomware", "A synthetic server reports rapid file changes and unusual extension patterns.", [
        ("What raises urgency?", ["The possibility of ongoing destructive impact", "The filename alone", "The time zone"], 0),
        ("What should be preserved?", ["Nothing until encryption stops", "Authorized event, process and file-change evidence", "Only a verbal summary"], 1),
        ("What is the safe response path?", ["Run arbitrary recovery commands", "Disable backups", "Escalate and request authorized containment"], 2),
    ]),
    "lab-dns": ("Unusual DNS activity", "A synthetic resolver records many queries to newly observed domains from one host.", [
        ("Which comparison is useful?", ["Host baseline and query timing", "Monitor brightness", "Only domain length"], 0),
        ("What does a newly observed domain mean?", ["Confirmed maliciousness", "A lead requiring context", "Always benign"], 1),
        ("How should indicators be documented?", ["Without timestamps", "As confirmed attribution", "With provenance and confidence"], 2),
    ]),
    "lab-beacon": ("Possible periodic beacon", "A synthetic network sensor records periodic outbound connections to an unfamiliar destination.", [
        ("What should be correlated?", ["The UI version", "Process, destination and timing", "Only port number"], 1),
        ("What alternative explanation exists?", ["Legitimate scheduled software traffic", "All periodic traffic is malicious", "No alternative"], 0),
        ("What should the case state?", ["Confirmed attribution without evidence", "Nothing happened", "Observed pattern and unresolved hypotheses"], 2),
    ]),
    "lab-privilege": ("Unexpected privilege change", "A synthetic audit log shows an account added to a privileged group outside the expected change window.", [
        ("What should be checked?", ["Approved change records and initiating identity", "Only the group name", "The employee's unrelated files"], 0),
        ("What evidence matters?", ["A guessed motive", "Actor, target, timestamp and subsequent activity", "A random screenshot"], 1),
        ("What is the appropriate next step?", ["Grant more privileges", "Remove all audit logs", "Escalate unauthorized changes through approved response"], 2),
    ]),
    "lab-account": ("Unusual account activity", "A synthetic user session appears from a new device after a recent MFA enrollment.", [
        ("What is the first check?", ["Device and session context with enrollment history", "Assume theft", "Ignore because MFA exists"], 0),
        ("What can support the conclusion?", ["A username alone", "Authorized identity verification and related events", "A guessed location"], 1),
        ("What is appropriate if suspicious?", ["Publish the session token", "Reset every user's password", "Request scoped session containment and record evidence"], 2),
    ]),
    "lab-egress": ("Unusual outbound transfer", "A synthetic server shows a large outbound transfer outside its normal backup window.", [
        ("What should be checked?", ["Destination, service identity and expected backup schedule", "Only packet count", "The administrator's personal files"], 0),
        ("Does volume alone prove exfiltration?", ["Yes", "No, compare context and authorization", "No, never investigate"], 1),
        ("How should impact be described?", ["Invent the file contents", "Claim confirmed theft", "State observed volume and uncertainty"], 2),
    ]),
    "lab-loggap": ("Monitoring gap", "A synthetic endpoint stops reporting telemetry shortly after a configuration change.", [
        ("What is the first investigation?", ["Delete the sensor", "Check health, change history and other data sources", "Assume the host is offline forever"], 1),
        ("What does missing telemetry imply?", ["Reduced visibility, not proof of compromise", "Confirmed malware", "Complete safety"], 0),
        ("What should the handover include?", ["A fake count", "No mention of the gap", "Last seen time, affected scope and recovery owner"], 2),
    ]),
    "lab-cloud": ("Cloud access policy change", "A synthetic cloud audit event records a storage access policy becoming more permissive.", [
        ("What should be reviewed?", ["Policy diff, actor and authorized change ticket", "Only storage name", "Unrelated accounts"], 0),
        ("How is exposure established?", ["By assuming all data was downloaded", "By checking effective access and relevant access logs", "By deleting the policy history"], 1),
        ("What should be requested if unauthorized?", ["Public disclosure of secrets", "An unreviewed global policy change", "Approved scoped remediation"], 2),
    ]),
    "lab-handover": ("Incident shift handover", "A synthetic open case has one unresolved evidence question and a pending response decision.", [
        ("What should the outgoing analyst record?", ["Observed facts, unresolved questions and next owner", "Only a case title", "A fabricated conclusion"], 0),
        ("Can the case be closed with a pending decision?", ["Always", "Resolve outstanding approvals and tasks first", "Delete the pending record"], 1),
        ("What belongs in the handover?", ["Passwords and session tokens", "Speculative attribution", "Authorized evidence references and due times"], 2),
    ]),
}
