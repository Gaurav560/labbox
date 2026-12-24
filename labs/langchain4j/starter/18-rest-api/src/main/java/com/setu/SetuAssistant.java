package com.setu;

import dev.langchain4j.service.MemoryId;
import dev.langchain4j.service.SystemMessage;
import dev.langchain4j.service.UserMessage;

// TODO (task ai_service_bean): SetuController needs a SetuAssistant, and nothing implements this interface yet.
//   Mark it, so that LangChain4j's Spring Boot starter implements it and makes it a bean.
public interface SetuAssistant {

    @SystemMessage(fromResource = "setu-system.txt")
    String chat(@MemoryId String passenger, @UserMessage String message);
}
