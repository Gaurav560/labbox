package com.setu;

/** Setu, described as a Java interface. LangChain4j writes the implementation. */
public interface Assistant {

    // TODO (task system_annotation): the model does not know that it is Setu. Its instructions are in
    //   src/main/resources/setu-system.txt: attach that file to this method with an annotation.
    String chat(String question);
}
