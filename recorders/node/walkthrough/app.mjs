// The support desk of docs/walkthroughs/node.md, whole: the page's blocks, in
// one file, on node:http. Its functions are the page's, as
// test/story.test.mjs runs them; what is here and on no page is the server
// around them, the constants the story test declares, and the endpoints the
// page's tickets are sent to. story.sh copies it into a project of its own,
// beside digline/, and runs it against test/stand-in.mjs.
//
// SUBJECT_AWAITS=1 starts the second version of subjectOf, the one that
// returns `await` and so names itself as the call site.

import http from "node:http";
import { fileURLToPath } from "node:url";

import OpenAI from "openai";
import Anthropic from "@anthropic-ai/sdk";
import { BedrockRuntimeClient, ConverseCommand, ConverseStreamCommand } from "@aws-sdk/client-bedrock-runtime";
import { DiglineRecorder, suite } from "./digline/recorder.mjs";
import { diglineFetch } from "./digline/fetch.mjs";
import { diglineAws } from "./digline/aws.mjs";

const root = fileURLToPath(new URL(".", import.meta.url));
const MODEL = "us.anthropic.claude-haiku-4-5-20251001-v1:0";
const TOOLS = {
  tools: [
    { toolSpec: { name: "lookup_order", description: "An order's state, by its number.", inputSchema: { json: { type: "object", properties: { order: { type: "string" } }, required: ["order"] } } } },
    { toolSpec: { name: "escalate", description: "Hand the ticket to a person.", inputSchema: { json: { type: "object", properties: {} } } } },
  ],
};
const SYSTEM = [{ text: 'Answer with the ticket\'s category as JSON, {"category": "refund" | "delivery" | "other"}.' }];

async function lookupOrder({ order }) {
  return { order, state: "shipped" };
}

const recorder = DiglineRecorder.development(root, "acme", "desk");

const openai = new OpenAI({ fetch: diglineFetch(recorder) });
const anthropic = new Anthropic({ fetch: diglineFetch(recorder) });
const bedrock = new BedrockRuntimeClient({});
bedrock.middlewareStack.use(diglineAws(recorder));

async function turn(ticket) {
  const messages = [{ role: "user", content: [{ text: ticket }] }];
  for (;;) {
    const reply = await suite("triage", () =>
      bedrock.send(new ConverseCommand({ modelId: MODEL, system: SYSTEM, messages, toolConfig: TOOLS })),
    );
    messages.push(reply.output.message);
    if (reply.stopReason !== "tool_use") {
      return reply.output.message.content.find((block) => block.text !== undefined).text;
    }
    const results = [];
    for (const { toolUse } of reply.output.message.content.filter((block) => block.toolUse)) {
      const found = await lookupOrder(toolUse.input);
      results.push({ toolResult: { toolUseId: toolUse.toolUseId, content: [{ json: found }] } });
    }
    messages.push({ role: "user", content: results });
  }
}

function triage(ticket) {
  return recorder.episode("triage", { ticket }, async (episode) => {
    const answer = await turn(ticket);
    episode.output(answer);
    return answer;
  });
}

async function summary(ticket, out) {
  await suite("summaries", async () => {
    const stream = await anthropic.messages.create({
      model: "claude-haiku-4-5",
      max_tokens: 256,
      messages: [{ role: "user", content: ticket }],
      stream: true,
    });
    for await (const event of stream) {
      if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
        out.write(event.delta.text);
      }
    }
  });
}

async function apology(ticket, out) {
  await suite("apologies", async () => {
    const reply = await bedrock.send(new ConverseStreamCommand({
      modelId: MODEL,
      messages: [{ role: "user", content: [{ text: ticket }] }],
    }));
    for await (const event of reply.stream) {
      if (event.contentBlockDelta) {
        out.write(event.contentBlockDelta.delta.text);
      }
    }
  });
}

// The page's first version, and with SUBJECT_AWAITS=1 the one that returns
// `await`: named function expressions, so a stack names each `subjectOf`.
const subjectOf = process.env.SUBJECT_AWAITS === "1"
  ? async function subjectOf(ticket) {
    return await openai.chat.completions.create({
      model: "gpt-4o-mini",
      messages: [{ role: "system", content: "Write the subject line." }, { role: "user", content: ticket }],
    });
  }
  : function subjectOf(ticket) {
    return openai.chat.completions.create({
      model: "gpt-4o-mini",
      messages: [{ role: "system", content: "Write the subject line." }, { role: "user", content: ticket }],
    });
  };

async function subject(ticket) {
  const completion = await subjectOf(ticket);
  return completion.choices[0].message.content;
}

function body(request) {
  return new Promise((resolve) => {
    const chunks = [];
    request.on("data", (chunk) => chunks.push(chunk));
    request.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
  });
}

const server = http.createServer(async (request, response) => {
  const ticket = await body(request);
  try {
    if (request.url === "/triage") {
      response.end(await triage(ticket));
    } else if (request.url === "/summary") {
      await summary(ticket, response);
      response.end();
    } else if (request.url === "/apology") {
      await apology(ticket, response);
      response.end();
    } else if (request.url === "/subject") {
      response.end(await subject(ticket));
    } else {
      response.writeHead(404);
      response.end();
    }
  } catch (failed) {
    response.writeHead(500);
    response.end(String(failed));
  }
});

const port = Number(process.env.PORT ?? 8080);
server.listen(port, "127.0.0.1", () => console.log(`desk on http://127.0.0.1:${port}`));
