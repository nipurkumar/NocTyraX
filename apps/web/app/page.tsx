
import Link from "next/link";
import { SignalField } from "../components/signal-field";
import { InvestigationStory } from "../components/investigation-story";
import { DemoLink, PublicFooter } from "../components/public-ui";

export default function Landing() {
  return (
    <div className="public-page">
      <section
        className="hero wrap"
        aria-labelledby="hero-title"
      >
        <div className="hero-copy">
          <p className="eyebrow">
            <span className="signal-dot" />
            SECURITY OPERATIONS / DEVELOPMENT PREVIEW
          </p>

          <h1 id="hero-title">
            Detect the unseen.
            <br />
            <span>
              Investigate
              <br />
              the unknown.
            </span>
          </h1>

          <p className="hero-lead">
            From isolated signals to a coherent investigation.
            NocTyraX is an investigation-first security
            operations platform, built around analyst decisions.
          </p>

          <div className="row hero-actions">
            <DemoLink />

            <Link
              className="button"
              href="/architecture"
            >
              Explore architecture
            </Link>
          </div>

          <p className="microcopy">
            No account needed for the isolated synthetic demo.
            {" "}
            <a href="#workflow">
              Explore investigation sequence
            </a>
          </p>
        </div>

        <SignalField />
      </section>

      <div className="public-band">
        <div className="wrap band-inner">
          <span className="eyebrow">
            DESIGN PRINCIPLES
          </span>

          <span>Evidence before assumptions</span>
          <span>Human-controlled response</span>
          <span>Environment isolation</span>
        </div>
      </div>

      <InvestigationStory />

      <section className="wrap launch-section">
        <div>
          <p className="eyebrow">
            03 / ENTER THE WORKSPACE
          </p>

          <h2>
            See the signal.
            <br />
            Make the decision.
          </h2>

          <p>
            Explore Mission Control, threat intelligence,
            investigation graphs, detection engineering,
            evidence verification and simulated response
            workflows. All demonstration records are fictional.
          </p>
        </div>

        <DemoLink />
      </section>

      <PublicFooter />
    </div>
  );
}
