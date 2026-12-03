package org.acme.triage;

import dev.digline.DiglineAws;
import dev.digline.DiglineRecorder;
import jakarta.annotation.PostConstruct;
import jakarta.enterprise.context.ApplicationScoped;
import java.nio.file.Path;
import org.eclipse.microprofile.config.inject.ConfigProperty;
import software.amazon.awssdk.services.bedrockruntime.BedrockRuntimeClient;

// The page's first Java block, as written.
@ApplicationScoped
public class BedrockClients {

    @ConfigProperty(name = "digline.root")
    Path root;

    DiglineRecorder recorder;
    BedrockRuntimeClient client;

    @PostConstruct
    void build() {
        recorder = DiglineRecorder.development(root, "acme", "triage-app");
        client = BedrockRuntimeClient.builder()
                .overrideConfiguration(c -> c.addExecutionInterceptor(new DiglineAws(recorder)))
                .build();
    }

    public DiglineRecorder recorder() {
        return recorder;
    }

    public BedrockRuntimeClient client() {
        return client;
    }
}
