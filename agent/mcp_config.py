"""Single source of truth for the MCP tool subset served to the agent."""
# data = vertex/edge writes (InvestigationCase write-back); query = installed
# queries; schema/vector/discovery/utility = reads + graph introspection.
TOOL_SUBSET = "schema,data,query,vector,discovery,utility"
