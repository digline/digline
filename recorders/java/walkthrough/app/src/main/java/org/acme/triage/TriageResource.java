package org.acme.triage;

import dev.digline.DiglineRecorder;
import jakarta.inject.Inject;
import jakarta.ws.rs.Consumes;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.function.Supplier;
import software.amazon.awssdk.core.SdkBytes;
import software.amazon.awssdk.core.document.Document;
import software.amazon.awssdk.services.bedrockruntime.model.ContentBlock;
import software.amazon.awssdk.services.bedrockruntime.model.ConversationRole;
import software.amazon.awssdk.services.bedrockruntime.model.ConverseResponse;
import software.amazon.awssdk.services.bedrockruntime.model.Message;
import software.amazon.awssdk.services.bedrockruntime.model.StopReason;
import software.amazon.awssdk.services.bedrockruntime.model.SystemContentBlock;
import software.amazon.awssdk.services.bedrockruntime.model.Tool;
import software.amazon.awssdk.services.bedrockruntime.model.ToolConfiguration;
import software.amazon.awssdk.services.bedrockruntime.model.ToolInputSchema;
import software.amazon.awssdk.services.bedrockruntime.model.ToolResultBlock;
import software.amazon.awssdk.services.bedrockruntime.model.ToolResultContentBlock;
import software.amazon.awssdk.services.bedrockruntime.model.ToolSpecification;

/**
 * The page's endpoints: a ticket through the Converse turn, a ticket through
 * one {@code invokeModel} call with Anthropic's Messages, and one
 * {@code invokeModel} on Titan, which the recorder does not record. The
 * blocks marked "page" are the page's Java blocks, as written.
 */
@Path("/triage")
@Consumes(MediaType.WILDCARD)
@Produces(MediaType.TEXT_PLAIN)
public class TriageResource {

    /** StoryTest's MODEL, HooksTest.MODEL. */
    static final String MODEL = "anthropic.claude-3-5-haiku-20241022-v1:0";

    static final String TITAN = "amazon.titan-text-express-v1";

    /** The Node story's system prompt and tools, recorders/node/test/story.test.mjs. */
    static final String SYSTEM =
            "Answer with the ticket's category as JSON, {\"category\": \"refund\" | \"delivery\" | \"other\"}.";

    static final ToolConfiguration TOOLS = ToolConfiguration.builder().tools(
            tool("lookup_order", "An order's state, by its number.", Document.fromMap(Map.of(
                    "type", Document.fromString("object"),
                    "properties", Document.fromMap(Map.of(
                            "order", Document.fromMap(Map.of("type", Document.fromString("string"))))),
                    "required", Document.fromList(List.of(Document.fromString("order")))))),
            tool("escalate", "Hand the ticket to a person.", Document.fromMap(Map.of(
                    "type", Document.fromString("object"),
                    "properties", Document.fromMap(Map.of())))))
            .build();

    static final String TOOLS_MESSAGES = "[{\"name\":\"lookup_order\",\"description\":\"An order's state, by its number.\","
            + "\"input_schema\":{\"type\":\"object\",\"properties\":{\"order\":{\"type\":\"string\"}},\"required\":[\"order\"]}},"
            + "{\"name\":\"escalate\",\"description\":\"Hand the ticket to a person.\","
            + "\"input_schema\":{\"type\":\"object\",\"properties\":{}}}]";

    @Inject
    BedrockClients bedrock;

    static Tool tool(String name, String description, Document schema) {
        return Tool.fromToolSpec(ToolSpecification.builder().name(name).description(description)
                .inputSchema(ToolInputSchema.fromJson(schema)).build());
    }

    static Document lookupOrder(Document input) {
        String order = input.asMap().get("order").asString();
        return Document.fromMap(Map.of("order", Document.fromString(order), "state", Document.fromString("shipped")));
    }

    /** A turn of the agent: Converse until the model stops asking for a tool. */
    String turn(String ticket) {
        List<Message> messages = new ArrayList<>();
        messages.add(Message.builder().role(ConversationRole.USER).content(ContentBlock.fromText(ticket)).build());
        while (true) {
            ConverseResponse reply = bedrock.client().converse(r -> r.modelId(MODEL)
                    .system(SystemContentBlock.fromText(SYSTEM)).messages(messages).toolConfig(TOOLS));
            Message said = reply.output().message();
            messages.add(said);
            if (reply.stopReason() != StopReason.TOOL_USE) {
                return said.content().stream().filter(block -> block.text() != null).findFirst().orElseThrow().text();
            }
            List<ContentBlock> results = new ArrayList<>();
            for (ContentBlock block : said.content()) {
                if (block.toolUse() != null) {
                    results.add(ContentBlock.fromToolResult(ToolResultBlock.builder()
                            .toolUseId(block.toolUse().toolUseId())
                            .content(ToolResultContentBlock.fromJson(lookupOrder(block.toolUse().input())))
                            .build()));
                }
            }
            messages.add(Message.builder().role(ConversationRole.USER).content(results).build());
        }
    }

    @POST
    @Path("/converse")
    public String converse(String ticket) {
        // page:
        try (var episode = bedrock.recorder().episode("triage", Map.of("ticket", ticket));
                var calls = DiglineRecorder.suite("triage")) {
            try {
                String answer = turn(ticket);
                episode.output(answer);
                return answer;
            } catch (RuntimeException failed) {
                episode.interrupted();
                throw failed;
            }
        }
        // end
    }

    // page:
    <T> T ask(String feature, Supplier<T> call) {
        try (var suite = DiglineRecorder.suite(feature)) {
            return call.get();
        }
    }
    // end

    @POST
    @Path("/invoke")
    public String invoke(String ticket) {
        String body = "{\"anthropic_version\":\"bedrock-2023-05-31\",\"max_tokens\":256,\"system\":" + json(SYSTEM)
                + ",\"messages\":[{\"role\":\"user\",\"content\":" + json(ticket) + "}],\"tools\":" + TOOLS_MESSAGES + "}";
        // page:
        return ask("triage", () -> bedrock.client().invokeModel(r -> r
                .modelId(MODEL)
                .body(SdkBytes.fromString(body, StandardCharsets.UTF_8)))
                .body().asUtf8String());
        // end
    }

    @POST
    @Path("/titan")
    public String titan(String ticket) {
        String body = "{\"inputText\":" + json(ticket) + "}";
        return ask("triage", () -> bedrock.client().invokeModel(r -> r
                .modelId(TITAN)
                .body(SdkBytes.fromString(body, StandardCharsets.UTF_8)))
                .body().asUtf8String());
    }

    /** A string as a JSON string. */
    static String json(String text) {
        StringBuilder out = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            switch (c) {
                case '"' -> out.append("\\\"");
                case '\\' -> out.append("\\\\");
                case '\n' -> out.append("\\n");
                case '\r' -> out.append("\\r");
                case '\t' -> out.append("\\t");
                default -> {
                    if (c < 0x20) {
                        out.append(String.format("\\u%04x", (int) c));
                    } else {
                        out.append(c);
                    }
                }
            }
        }
        return out.append('"').toString();
    }
}
