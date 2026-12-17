import type { CanUseTool } from "@anthropic-ai/claude-agent-sdk";

export const PUPPETEER_TOOL_PREFIX = "mcp__puppeteer__";
export const XTRA_TOOL_PREFIX = "mcp__xtra__";

export const PUPPETEER_ALLOWED_TOOLS = ["ToolSearch", "mcp__puppeteer__*"];

export const AGENTIC_RECIPE_ALLOWED_TOOLS = [
  "ToolSearch",
  "mcp__puppeteer__*",
  "mcp__xtra__*",
];

export const AGENTIC_CRAWL_ALLOWED_TOOLS = [
  "ToolSearch",
  "mcp__puppeteer__*",
  "mcp__xtra__xtra_register_page_content",
  "mcp__xtra__xtra_report_progress",
];

export function mcpToolDisplayName(toolName: string): string | null {
  if (toolName.startsWith(PUPPETEER_TOOL_PREFIX)) {
    return toolName.slice(PUPPETEER_TOOL_PREFIX.length) || null;
  }
  if (toolName.startsWith(XTRA_TOOL_PREFIX)) {
    return toolName.slice(XTRA_TOOL_PREFIX.length) || null;
  }
  if (toolName.startsWith("puppeteer_") || toolName.startsWith("xtra_")) {
    return toolName;
  }
  return null;
}

export const allowPuppeteerTools: CanUseTool = async (toolName) => {
  if (toolName === "ToolSearch" || toolName.startsWith(PUPPETEER_TOOL_PREFIX)) {
    return { behavior: "allow" };
  }
  return {
    behavior: "deny",
    message: "This agent session only permits Puppeteer MCP tools.",
  };
};

export const allowAgenticRecipeTools: CanUseTool = async (toolName) => {
  if (
    toolName === "ToolSearch" ||
    toolName.startsWith(PUPPETEER_TOOL_PREFIX) ||
    toolName.startsWith(XTRA_TOOL_PREFIX)
  ) {
    return { behavior: "allow" };
  }
  return {
    behavior: "deny",
    message: "This agent session only permits Puppeteer and xTRA MCP tools.",
  };
};

export const allowAgenticCrawlTools: CanUseTool = async (toolName) => {
  if (toolName === "ToolSearch" || toolName.startsWith(PUPPETEER_TOOL_PREFIX)) {
    return { behavior: "allow" };
  }
  if (
    toolName === `${XTRA_TOOL_PREFIX}xtra_register_page_content` ||
    toolName === `${XTRA_TOOL_PREFIX}xtra_report_progress`
  ) {
    return { behavior: "allow" };
  }
  return {
    behavior: "deny",
    message:
      "This agent session only permits Puppeteer tools and xtra_register_page_content / xtra_report_progress.",
  };
};
