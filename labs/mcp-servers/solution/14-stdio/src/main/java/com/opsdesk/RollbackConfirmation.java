package com.opsdesk;

/** The form an engineer fills in before a production rollback: one checkbox. */
public record RollbackConfirmation(boolean confirm) {
}
