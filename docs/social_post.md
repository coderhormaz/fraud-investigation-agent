# Social post drafts (copy-paste; replace [links])

## X (short)

We built an agentic fraud investigator on @TigerGraphDB for Hacker House Goa:
alert → graph investigation → policy-gated action, live on Savanna (590k
txns, 6 GSQL queries). 20/20 cases, incl. a 0.05-score txn hiding a 23-card
device ring. Blog: [LINK] Demo: [LINK]

## LinkedIn (longer)

For the TigerGraph Hacker House Goa hackathon, we built an AI agent that
investigates card fraud and recommends the next-best action under uncertainty.

How it works: a fraud alert triggers graph traversals (card windows, device
rings, email fan-out via 6 installed GSQL queries on Savanna), deterministic
detectors score the risk, a policy engine (R1–R10) gates every action with
approval routes, and the agent gathers more evidence — customer validation,
step-up auth, analyst confirmation — before acting. The LLM writes prose only;
code decides the numbers. Every closed case is written back to the graph as
memory for the next investigation.

Results on the 20 benchmark cases: 10 fraud, 9 legitimate, 1 uncertain — with
full evidence trails and SARs where policy demanded them. My favorite: a case
the model scored 0.05 that unraveled into a 23-card shared-device ring the
agent correctly refused to force into a known pattern.

Blog with architecture + learnings: [LINK]
Demo: [LINK] | Code: [LINK]

@TigerGraphDB
