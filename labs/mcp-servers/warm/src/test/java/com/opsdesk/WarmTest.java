package com.opsdesk;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

/** Runs once at image build so the test plugins and JUnit are fetched. */
class WarmTest {
    @Test
    void runs() {
        assertThat(new Warm()).isNotNull();
    }
}
