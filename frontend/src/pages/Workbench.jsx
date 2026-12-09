
import { useEffect, useState } from "react";

import {
  Link,
  useNavigate,
  useParams,
} from "react-router-dom";

import {
  Hero,
  Page,
  Pill,
  Severity,
  request,
  post,
} from "../LiveDashboard.jsx";

import "./Workbench.css";


// ==========================================
// REMEDIATION STAGES
// ==========================================

const stages = [
  "Detected",
  "Analysed",
  "Fix selected",
  "Validated",
  "Submitted",
  "Approval",
];


// ==========================================
// FORMAT DATE AND TIME
// ==========================================

function formatTime(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Not recorded";
  }

  return date.toLocaleString("en-GB", {
    timeZone: "UTC",
  });
}


// ==========================================
// WORKBENCH CONTENT
// ==========================================

function WorkbenchContent({ vulnerabilityId }) {

  const navigate = useNavigate();

  const [data, setData] = useState(null);

  const [loadError, setLoadError] = useState("");

  const [savingIndex, setSavingIndex] = useState(null);

  const [saveError, setSaveError] = useState("");


  // ==========================================
  // LOAD AUTHENTICATED VULNERABILITY DATA
  // ==========================================

  useEffect(() => {

    const controller = new AbortController();

    const path = vulnerabilityId
      ? `/vulnerabilities/${encodeURIComponent(vulnerabilityId)}/workbench`
      : "/vulnerabilities";

    async function loadData() {

      try {

        const result = await request(path, {
          signal: controller.signal,
        });

        if (!controller.signal.aborted) {
          setData(result);
        }

      } catch (error) {

        if (!controller.signal.aborted) {
          setLoadError(error.message);
        }

      }
    }

    loadData();

    return () => controller.abort();

  }, [vulnerabilityId]);


  // ==========================================
  // SELECT FIX AND CREATE PROPOSAL
  // ==========================================

  async function selectFix(
    recommendationId,
    fixIndex
  ) {

    if (savingIndex !== null) return;

    setSavingIndex(fixIndex);
    setSaveError("");

    try {

      const proposal = await post("/proposals", {
        recommendation_id: recommendationId,
        fix_index: fixIndex,
      });

      if (proposal.id == null) {

        throw new Error(
          "The backend returned no proposal ID."
        );

      }

      navigate(
        `/validation?proposalId=${encodeURIComponent(proposal.id)}`
      );

    } catch (error) {

      setSaveError(error.message);
      setSavingIndex(null);

    }
  }


  // ==========================================
  // ERROR STATE
  // ==========================================

  if (loadError) {

    return (

      <section className="dash-card">

        <h2>Could not load Workbench</h2>

        <p className="dash-alert" role="alert">
          {loadError}
        </p>

        <Link to="/workbench">
          Choose another finding
        </Link>

      </section>

    );
  }


  // ==========================================
  // LOADING STATE
  // ==========================================

  if (data === null) {

    return (

      <p className="dash-note" role="status">
        Loading Workbench…
      </p>

    );
  }


  // ==========================================
  // VULNERABILITY SELECTOR
  // ==========================================

  if (!vulnerabilityId) {

    return (

      <section className="dash-card wb-picker">

        <h2>Choose a vulnerability</h2>

        {data.length === 0 ? (

          <p className="wb-picker-empty">
            No findings have been recorded.
          </p>

        ) : (

          <ul>

            {data.map((finding) => (

              <li key={finding.id}>

                <Link
                  className="wb-picker-row"
                  to={`/workbench/${encodeURIComponent(finding.id)}`}
                >

                  <span className="wb-picker-id">
                    #{finding.id}
                  </span>

                  <span className="wb-picker-title">

                    {finding.title}

                    <small>
                      Repository {finding.repository_id}
                    </small>

                  </span>

                  <Severity level={finding.severity} />

                  <Pill>
                    {finding.status}
                  </Pill>

                  <span
                    className="wb-picker-arrow"
                    aria-hidden="true"
                  >
                    ›
                  </span>

                </Link>

              </li>

            ))}

          </ul>

        )}

      </section>

    );
  }


  // ==========================================
  // VULNERABILITY INFORMATION
  // ==========================================

  const finding = data.vulnerability;

  const recommendation = data.recommendation;

  const fixes =
    recommendation?.payload?.fixes ?? [];

  const proposals = data.proposals ?? [];

  const status = String(
    finding.status ?? ""
  )
    .toLowerCase()
    .replaceAll("_", " ");

  const closed =
    status === "closed" ||
    status === "approved";

  const awaitingApproval =
    status === "pending approval" ||
    status === "submitted";


  // ==========================================
  // DETERMINE CURRENT REMEDIATION STAGE
  // ==========================================

  let stage = "Detected";

  if (awaitingApproval) {

    stage = "Approval";

  } else if (status === "validated") {

    stage = "Validated";

  } else if (proposals.length > 0) {

    stage = "Fix selected";

  } else if (recommendation) {

    stage = "Analysed";

  }

  const stageIndex = stages.indexOf(stage);

  const aiPath =
    `/ai-recommendation?vulnerabilityId=${encodeURIComponent(finding.id)}`;


  // ==========================================
  // WORKBENCH PAGE DESIGN
  // ==========================================

  return (

    <>

      {/* Selected vulnerability */}

      <Hero
        icon="wrench"
        title={finding.title}
        action={

          <Link
            className="dash-btn dash-btn-accent"
            to={aiPath}
          >
            View AI recommendations
          </Link>

        }
      >

        <span className="dash-mono">
          #{finding.id}
        </span>

        {" · "}

        <Severity level={finding.severity} />

        {" "}

        <Pill>
          {finding.status}
        </Pill>

      </Hero>


      {/* Remediation progress */}

      {!closed && (

        <section className="dash-card">

          <h2>Remediation process</h2>

          <ol className="wb-steps">

            {stages.map((name, index) => {

              let state = "todo";

              if (index < stageIndex) {
                state = "done";
              }

              if (index === stageIndex) {
                state = "current";
              }

              return (

                <li
                  key={name}
                  data-state={state}
                  aria-current={
                    state === "current"
                      ? "step"
                      : undefined
                  }
                >

                  <span className="wb-step-dot">

                    {state === "done"
                      ? "✓"
                      : index + 1}

                  </span>

                  {name}

                </li>

              );

            })}

          </ol>

        </section>

      )}


      {/* Finding details and available fixes */}

      <div
        className={`wb-columns${closed ? " is-single" : ""}`}
      >

        <section className="dash-card">

          <h2>Finding details</h2>

          <dl className="wb-details">

            <div>

              <dt>Repository ID</dt>

              <dd>
                {finding.repository_id}
              </dd>

            </div>

            <div>

              <dt>Type</dt>

              <dd>
                {finding.source || "Not recorded"}
              </dd>

            </div>

            <div>

              <dt>OWASP category</dt>

              <dd>
                {finding.owasp_category || "Not recorded"}
              </dd>

            </div>

            <div>

              <dt>Package</dt>

              <dd>
                {finding.package || "Not recorded"}
              </dd>

            </div>

            <div className="wb-wide">

              <dt>Affected file</dt>

              <dd>

                <code>
                  {finding.file_path || "Not recorded"}
                </code>

              </dd>

            </div>

            <div>

              <dt>First detected (UTC)</dt>

              <dd>
                {formatTime(finding.created_at)}
              </dd>

            </div>

            {finding.resolved_at && (

              <div>

                <dt>Date fixed (UTC)</dt>

                <dd>
                  {formatTime(finding.resolved_at)}
                </dd>

              </div>

            )}

          </dl>

          <Link
            to={`/vulnerabilities?repository=${encodeURIComponent(finding.repository_id)}`}
          >
            View findings for this repository →
          </Link>

        </section>


        {/* Choose a remediation fix */}

        {!closed && (

          <section className="dash-card">

            <h2>Choose a fix</h2>

            {awaitingApproval ? (

              <p className="dash-note">
                This finding is awaiting approval.
              </p>

            ) : fixes.length === 0 ? (

              <p className="dash-muted">
                No saved fix options are available
                for this finding yet.
              </p>

            ) : (

              <div className="wb-options">

                {fixes.map((fix, index) => (

                  <button
                    key={index}
                    type="button"
                    className="wb-option"
                    disabled={savingIndex !== null}
                    onClick={() =>
                      selectFix(
                        recommendation.id,
                        index
                      )
                    }
                  >

                    <strong>

                      Option {index + 1} · {fix.title}

                    </strong>

                    {fix.explanation && (

                      <span>
                        {fix.explanation}
                      </span>

                    )}

                    {savingIndex === index && (

                      <span className="wb-saving">
                        Saving proposal…
                      </span>

                    )}

                  </button>

                ))}

              </div>

            )}

            {saveError && (

              <p
                className="dash-alert"
                role="alert"
              >
                {saveError}
              </p>

            )}

          </section>

        )}

      </div>

    </>

  );
}


// ==========================================
// MAIN WORKBENCH PAGE
// ==========================================

export default function Workbench() {

  const { vulnerabilityId } = useParams();

  return (

    <Page
      prefix="wb"
      title="Vulnerability Workbench"
    >

      <WorkbenchContent
        key={vulnerabilityId ?? "picker"}
        vulnerabilityId={vulnerabilityId}
      />

    </Page>

  );
}
