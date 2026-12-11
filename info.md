Before you start (not on the clock)
Start the database: docker compose up -d --wait.
Open two terminal tabs, both in week7/day3-retrieval, with the font large.
Open these in VS Code, ready to jump to:
fusion.py:45
eligibility.py:24-29
support_service.py:127
Do one dry run of the commands so the first run isn't cold.

Part 1: The problem (0:00–0:40)
On day 3 of the deliverable, The ask was to build a support assistant that gives answers it can prove. Every answer has to cite its sources, and it can never leak someone else's order or quote an old policy. We had to do this using RAG, retrieval-augmented generation so that the assistant looks things up in its knowledge base before it answers and gives a more informed response."
Part 2: The approach (0:40–1:25)
[Switch to VS Code]


My approach uses reciprocal rank fusion:


Dense search finds chunks by meaning, and sparse search finds them by exact keywords. 


Each approach is good at something different, but together they would find the most similar chunk, right?


So I used Reciprocal Rank Fusion which gives each chunk a score for its rank in each search. 


[DO: switch to VS Code, open fusion.py, highlight line 45.]


This line is the whole formula. A chunk that ranks high in both dense search and sparse search is the most semantically similar to the query so it will be the one that will be retrieved.


[DO: click to eligibility.py, highlight lines 24–29.]


Then in this file, I have a gate. Anything that is archived, or not yet in effect, is thrown out before it can reach the answer. 




Then i have some rules set in place to protect the customer
[DO: click to support_service.py and highlight lines 98-104. ]


The first rule stops people reading orders that aren't theirs. 


This lookup needs both the customer ID, which comes from the logged-in session and the order ID. If either one doesn't match, you get nothing back, so nobody can read someone else's order. 


[highlight lines line 128.]


The second rule stops the answer being about a product they didn't buy.


The product comes from the order, not from the request. So even if a customer claims they bought a different product, the system tells them what they really bought.


Part 3: Live demo (1:25–2:50)
[DO: switch to the terminal and run:]
uv run python evaluation/run_day3.py | jq -c '.[] | {case_id, actual_state, citations}'
SAY (while it runs): "This runs ten fake customer conversations through the assistant. The second half just trims the output to three things: which case, what the assistant decided, and which sources it cited."


[DO: when output appears, point at CASE-06, then CASE-09.]


"Every answer lists exactly which order, product and policy it used. Everything else is pretty straightforward here like  2 things to point out here.


In CASE-06 a customer asks about someone else's order. The result is not found, with zero citations and nothing leaked. 


In CASE-09 the request says one product, but the customer's order says another. The system trusts the order and answers about the speaker they actually bought.


[DO: run:]
jq -c '.[] | select(.stage=="fused_candidates") | .details | {eligible_count, ineligible, candidates: [.candidates[] | {source_id, methods, eligible}]}' trace-output/day3-redacted-trace.json
SAY (while it runs): "That last run saved a trace, a step-by-step receipt of what the system did. This command opens it and shows only the step where the two search methods were merged."


[DO: when output appears, point at the ineligible list, then at POL-RET-2026.]


SAY: "Four policies were found. The 2024 one is ARCHIVED and the 2027 one is NOT_YET_EFFECTIVE, so both were thrown out before they could reach the answer. The 2026 return policy was found by both search methods, so it's the one cited."
[DO: run:]


