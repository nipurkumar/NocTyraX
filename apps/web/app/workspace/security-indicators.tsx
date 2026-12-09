
import type { Access } from "../../lib/organizations";

export function SecurityIndicators({
  access,
}: {
  access: Access;
}) {
  const verified =
    access.factor_level === "mfa" &&
    access.mfa_enrolled;

  return (
    <section
      className="ow-panel ow-security-panel"
      aria-label="Organization security status"
    >
      <header>
        <span className="ow-eyebrow">
          ACCESS CONTROL
        </span>
        <h3>Session security</h3>
      </header>

      <div className="ow-security-grid">
        <div className="ow-security-item">
          <span>Authentication level</span>
          <strong>
            {verified
              ? "MFA verified"
              : "Standard session"}
          </strong>
        </div>

        <div className="ow-security-item">
          <span>Multi-factor enrollment</span>
          <strong>
            {access.mfa_enrolled
              ? "Enabled"
              : "Not enrolled"}
          </strong>
        </div>

        <div className="ow-security-item">
          <span>Effective permissions</span>
          <strong>
            {access.permissions.length}
          </strong>
        </div>

        <div className="ow-security-item">
          <span>Privileged access</span>
          <strong>
            {access.privileged
              ? "Privileged membership"
              : "Standard membership"}
          </strong>
        </div>
      </div>

      {!verified && (
        <p>
          Privileged management operations require
          an MFA-verified session.
        </p>
      )}

      <a
        href="/account"
        className="button"
      >
        Manage account security
      </a>
    </section>
  );
}
