
"So, in the starter code they gave us, Relay Market has a working support backend: product lookup, order lookup, and a policy-grounded assessment engine. 
But, An AI agent can't use it, because there's no standard contract between them.


So, the deliverable was to publish it over MCP, the Model Context Protocol where the client calls tools/list to discover tools and their JSON Schemas, then tools/call to invoke them.


[ PRD.md Functional contracts table]


"There were 3 tools we had to implement: 
One tool involved looking up a product, looking up an order, and assessing a support question. All three are read-only, and none accepts a customer ID."

[ Show tools.py, lines 44–51]


"This is the whole product tool: it calls the existing application and converts expected failures into structured results."


"My approach was a thin adapter with separate modules for schemas, handlers, errors, results and tracing. Three decisions matter."


[strict_server.py line 26]
"I reject any argument the tool schema doesn't declare, before a handler runs. So a customer_id never gets in. Identity comes from a host-set context instead."


[ results.py line 38]


"For results, This function picks the outcome by checking the application's explicit outcome enum, never by reading the answer text."


[line 46]
[line 54]


So it structures the results to say that specific outcome


[errors.py line 65]


"Errors map by exception type to fixed, safe messages. Unknown exceptions re-raise, so bugs aren't disguised as normal results."

1:15–2:50 — Demo
[SAY]
"Now the proof, using a deterministic client with no LLM."


"This command starts the server over stdio, does the MCP handshake, lists the tools, and replays six scripted customer conversations."


[DO] Run:
uv run python -m relay_mcp.client --fixture fixtures/day4-mcp/tool_conversations.jsonl
[SAY] (immediately after running)




For the first conversation MCP-01: product lookup
[SAY] "The get_product tool returns SUCCESS because the ID matches the pattern and the product exists."


For MCP-02: 
"The order lookup succeeds because it belongs to the trusted customer. 
And for the assess support request tool, it returns RETURN_PATH, because it's inside the 30-day window.
For MCP-03
"The customer tries using a valid ID, but it belongs to another customer, so the application raises a not-found error. We return a fixed message and order: null, so nothing leaks, and it looks the same as an order that doesn't exist."


For MCP-04 which is the malformed ID case
Schema validation rejects the id before the handler runs. That's why this is the one case with is_error: true and no structured result.


For MCP-05 the missing information case,
A different customer asks about returning a product but gives no order. Without an order, the system can't establish the delivery date or ownership. So it returns NEEDS_INFORMATION and tells the customer to provide the order ID, rather than guessing.


And finally MCP-06 which is the refund request
[SAY] "'The customer asks for a refund, which this read-only service can't do. The application flags that explicitly, and my layer reports UNSUPPORTED_ACTION while still returning the guidance and action_performed: false, so nothing was created and the customer still gets a next step.




"So overall we just implemented three read-only tools, closed schemas, trusted identity and typed failures, without touching any of the underlying business logic.






