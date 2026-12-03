package com.opsdesk.check;

import java.io.ByteArrayInputStream;
import java.time.Duration;
import java.util.Base64;
import java.util.Map;

import javax.imageio.ImageIO;

import io.modelcontextprotocol.client.McpClient;
import io.modelcontextprotocol.client.McpSyncClient;
import io.modelcontextprotocol.client.transport.HttpClientStreamableHttpTransport;
import io.modelcontextprotocol.spec.McpError;
import io.modelcontextprotocol.spec.McpSchema;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

/** Chapter 9: binary content, decoded as a client decodes it. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class Ch09Check {

    @LocalServerPort
    int port;

    McpSyncClient client() {
        var transport = HttpClientStreamableHttpTransport.builder("http://127.0.0.1:" + port).endpoint("/mcp").build();
        McpSyncClient c = McpClient.sync(transport).requestTimeout(Duration.ofSeconds(10)).build();
        c.initialize();
        return c;
    }

    /** Width and height of a base64 PNG, or null if it is not one. */
    static int[] png(String base64) {
        try {
            byte[] b = Base64.getDecoder().decode(base64);
            if (b.length < 8 || (b[0] & 0xff) != 0x89 || b[1] != 'P' || b[2] != 'N' || b[3] != 'G') return null;
            var img = ImageIO.read(new ByteArrayInputStream(b));
            return img == null ? null : new int[]{img.getWidth(), img.getHeight()};
        } catch (Exception e) {
            return null;
        }
    }

    @Test
    void chartImage() {
        R.task("chart_image", () -> {
            try (McpSyncClient c = client()) {
                var tool = c.listTools().tools().stream().filter(t -> t.name().equals("error_rate_chart")).findFirst().orElse(null);
                if (tool == null) {
                    R.fail("chart_image", "no tool named error_rate_chart yet.");
                    return;
                }
                if (tool.annotations() == null || !Boolean.TRUE.equals(tool.annotations().readOnlyHint())) {
                    R.fail("chart_image", "a chart only reads data: label error_rate_chart read-only, like the other read tools.");
                    return;
                }
                var r = c.callTool(new McpSchema.CallToolRequest("error_rate_chart", Map.of("service", "CHECKOUT")));
                var image = r.content().stream().filter(x -> x instanceof McpSchema.ImageContent).map(x -> (McpSchema.ImageContent) x).findFirst().orElse(null);
                if (image == null) {
                    R.fail("chart_image", "the result should contain the chart as an image: new McpSchema.ImageContent(null, base64, \"image/png\").",
                            "an ImageContent", r.content().stream().map(x -> x.getClass().getSimpleName()).toList().toString());
                    return;
                }
                int[] size = png(image.data());
                if (!"image/png".equals(image.mimeType()) || size == null) {
                    R.fail("chart_image", "the image should be PNG bytes in base64, with mimeType image/png (Base64.getEncoder().encodeToString(...)).",
                            "a PNG", image.mimeType() + ", " + (size == null ? "not a PNG" : "a PNG"));
                    return;
                }
                if (image.data().length() > 200_000) {
                    R.fail("chart_image", "the image is too large: every byte goes into the model's context. Keep it small, like Charts.lineChart's 480 by 200.");
                    return;
                }
                String text = r.content().stream().filter(x -> x instanceof McpSchema.TextContent).map(x -> ((McpSchema.TextContent) x).text()).findFirst().orElse("");
                if (!text.contains("3.8") || !text.contains("4.6") || !text.contains("09:00")) {
                    R.fail("chart_image", "add a text alternative before the image: the rate now, the peak and when, so a model that cannot see "
                            + "images (and a person using a screen reader) gets the same facts.", "now 3.8%, peak 4.6% at 09:00", text);
                    return;
                }
                R.pass("chart_image", "error_rate_chart returns a " + size[0] + " by " + size[1] + " PNG chart and the same facts in words: "
                        + "checkout is at 3.8% now, after a 4.6% peak at 09:00.");
            }
        });
    }

    @Test
    void blobResource() {
        R.task("blob_resource", () -> {
            try (McpSyncClient c = client()) {
                var template = c.listResourceTemplates().resourceTemplates().stream()
                        .filter(t -> t.uriTemplate().equals("opsdesk://incidents/{id}/screenshot")).findFirst().orElse(null);
                if (template == null) {
                    R.fail("blob_resource", "no resource template opsdesk://incidents/{id}/screenshot yet.");
                    return;
                }
                if (!"image/png".equals(template.mimeType())) {
                    R.fail("blob_resource", "the screenshot template's mimeType should be image/png.", "image/png", template.mimeType());
                    return;
                }
                var r = c.readResource(new McpSchema.ReadResourceRequest("opsdesk://incidents/INC-2041/screenshot"));
                var blob = r.contents().stream().filter(x -> x instanceof McpSchema.BlobResourceContents).map(x -> (McpSchema.BlobResourceContents) x).findFirst().orElse(null);
                if (blob == null || png(blob.blob()) == null || !"image/png".equals(blob.mimeType())) {
                    R.fail("blob_resource", "reading INC-2041's screenshot should return BlobResourceContents: base64 PNG bytes with mimeType image/png.",
                            "a PNG blob", r.contents().stream().map(x -> x.getClass().getSimpleName()).toList().toString());
                    return;
                }
                String miss;
                try {
                    c.readResource(new McpSchema.ReadResourceRequest("opsdesk://incidents/INC-2030/screenshot"));
                    miss = null;
                } catch (McpError e) {
                    miss = e.getJsonRpcError().message() + " " + e.getJsonRpcError().data();
                } catch (Exception e) {
                    miss = String.valueOf(e.getMessage());
                }
                if (miss == null || !miss.contains("INC-2041") || !miss.contains("INC-2043")) {
                    R.fail("blob_resource", "INC-2030 has no screenshot: fail with a message listing the incidents that have one.",
                            "a message naming INC-2041 and INC-2043", String.valueOf(miss));
                    return;
                }
                R.pass("blob_resource", "INC-2041's screenshot is now a binary resource: base64 PNG bytes a client can show, or pass to a model "
                        + "that reads images. A missing one names the incidents that have a screenshot.");
            }
        });
    }
}
