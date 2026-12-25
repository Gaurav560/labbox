package com.opsdesk;

import org.springframework.stereotype.Component;

/** The rollback for clients without a session. Which versions run, and what is approved, is where it was in chapter 7. */
@Component
public class ModernRollback {

    private final DeployStore deploys;
    private final ApprovalStore approvals;

    public ModernRollback(DeployStore deploys, ApprovalStore approvals) {
        this.deploys = deploys;
        this.approvals = approvals;
    }

    // TODO (task modern_rollback): the tool rollback_deploy, as the table of the lesson describes it. The way is up to you.
}
