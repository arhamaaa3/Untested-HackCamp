
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import DashboardNav from "./components/DashboardNav.jsx";
import "./App.css";

const API =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api";

// Authentication session

function clearSession() {
  sessionStorage.removeItem("authToken");
  sessionStorage.removeItem("username");
  sessionStorage.removeItem("role");
  sessionStorage.removeItem("userEmail");
}

// Authenticated API requests

export async function request(path, options = {}) {
  const token = sessionStorage.getItem("authToken");
  const headers = new Headers(options.headers);

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API}${path}`, {
    ...options,
    headers,
  });

  const body = await response.json().catch(() => null);

  if (
    response.status === 401 &&
    token === sessionStorage.getItem("authToken")
  ) {
    clearSession();
    window.location.replace("/login");
  }

  if (!response.ok) {
    const detail = body?.detail;

    const message =
      typeof detail === "string"
        ? detail
        : `Request failed (${response.status}).`;

    throw new Error(message);
  }

  return body;
}

export function post(path, body) {
  const options = { method: "POST" };

  if (body !== undefined) {
    options.headers = {
      "Content-Type": "application/json",
    };

    options.body = JSON.stringify(body);
  }

  return request(path, options);
}

// Load backend data and automatically refresh when required

function useData(path, pollScans = false, pollInterval = 1500) {
  const [result, setResult] = useState({});
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    if (!path) return;

    const controller = new AbortController();
    let timer;

    async function load() {
      try {
        const data = await request(path, {
          signal: controller.signal,
        });

        if (controller.signal.aborted) return;

        setResult({ path, data });
      } catch (error) {
        if (!controller.signal.aborted) {
          setResult({
            path,
            error: error.message,
          });
        }
      } finally {
        if (pollScans && !controller.signal.aborted) {
          timer = window.setTimeout(load, pollInterval);
        }
      }
    }

    load();

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [path, pollScans, pollInterval, revision]);

  return {
    data: result.path === path ? result.data : undefined,

    error: result.path === path ? result.error : undefined,

    reload: () => setRevision((value) => value + 1),
  };
}

// Available scan types

const SCAN_TYPES = {
  open_source: "Dependency scan",
  source_only: "Source code scan",
  full: "Full scan",
};

const GITHUB_URL =
  /^https:\/\/github\.com\/[\w.-]+\/([\w.-]+?)(?:\.git)?\/?$/;

// Determine the colour of a status

function toneFor(value) {
  const text = String(value ?? "").toLowerCase();

  if (/fail|error|reject/.test(text)) {
    return "danger";
  }

  if (/pass|success|complete|approv|closed|resolved|fixed/.test(text)) {
    return "success";
  }

  if (/running|queued|progress|validat/.test(text)) {
    return "info";
  }

  if (/pending|review|waiting|open|changes/.test(text)) {
    return "warning";
  }

  return "neutral";
}

// Format approval decisions

function decisionLabel(decision) {
  if (decision === "approve") return "Approved";
  if (decision === "reject") return "Rejected";

  return decision || "Unknown";
}

// Keep progress percentages between 0 and 100

function percent(value) {
  const number = Number(value);

  return Number.isFinite(number)
    ? Math.min(100, Math.max(0, Math.round(number)))
    : 0;
}

// Format scan error messages

function scanMessage(error) {
  if (!error) return "";

  if (typeof error === "object") {
    return error.error || error.message || JSON.stringify(error);
  }

  const text = String(error);

  try {
    const parsed = JSON.parse(text);

    if (parsed && typeof parsed === "object") {
      return parsed.error || parsed.message || text;
    }
  } catch {
    // Continue if the response is not JSON.
  }

  const match = text.match(
    /"error"\s*:\s*"((?:[^"\\]|\\.)*)"/
  );

  return match ? match[1] : text;
}

// Format dates

function formatDate(value) {
  if (!value) return "Not recorded";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Not recorded"
    : date.toLocaleString("en-GB");
}

// Shared pagination logic

function usePagination(records) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  const total = records.length;

  const totalPages = Math.max(
    1,
    Math.ceil(total / pageSize)
  );

  const currentPage = Math.min(page, totalPages);

  const start = (currentPage - 1) * pageSize;
  const end = Math.min(start + pageSize, total);

  // Keep the current page valid when records change.

  useEffect(() => {
    setPage((previous) => Math.min(previous, totalPages));
  }, [totalPages]);

  function changePageSize(value) {
    setPageSize(Number(value));
    setPage(1);
  }

  return {
    rows: records.slice(start, end),
    page: currentPage,
    pageSize,
    total,
    totalPages,
    start,
    end,
    setPage,
    changePageSize,
    reset: () => setPage(1),
  };
}

// Shared pagination buttons

function Pagination({ pagination }) {
  const {
    page,
    pageSize,
    total,
    totalPages,
    start,
    end,
    setPage,
    changePageSize,
  } = pagination;

  if (total === 0) return null;

  // Display a maximum of five page numbers.

  const firstPage = Math.max(
    1,
    Math.min(page - 2, totalPages - 4)
  );

  const lastPage = Math.min(totalPages, firstPage + 4);

  const pageNumbers = Array.from(
    { length: lastPage - firstPage + 1 },
    (_, index) => firstPage + index
  );

  return (
    <nav
      className="dash-pagination"
      aria-label="Table pagination"
    >
      <span
        className="dash-pagination-info"
        aria-live="polite"
      >
        Showing {start + 1}–{end} of {total} records
      </span>

      <label className="dash-pagination-size">
        Rows per page

        <select
          value={pageSize}
          onChange={(event) =>
            changePageSize(event.target.value)
          }
        >
          {[5, 10, 25, 50].map((size) => (
            <option key={size} value={size}>
              {size}
            </option>
          ))}
        </select>
      </label>

      <div className="dash-pagination-buttons">
        <button
          type="button"
          disabled={page === 1}
          onClick={() => setPage(page - 1)}
        >
          Previous
        </button>

        {pageNumbers.map((number) => (
          <button
            key={number}
            type="button"
            className={number === page ? "is-active" : ""}
            aria-label={`Page ${number}`}
            aria-current={
              number === page ? "page" : undefined
            }
            onClick={() => setPage(number)}
          >
            {number}
          </button>
        ))}

        <button
          type="button"
          disabled={page === totalPages}
          onClick={() => setPage(page + 1)}
        >
          Next
        </button>
      </div>
    </nav>
  );
}

// Display loading messages and errors

function Notice({ resource }) {
  if (resource.error) {
    return (
      <p className="dash-alert" role="alert">
        {resource.error}
      </p>
    );
  }

  if (resource.data === undefined) {
    return (
      <p className="dash-note" role="status">
        Loading…
      </p>
    );
  }

  return null;
}

// Shared progress bar

function ProgressBar({ value }) {
  const width = percent(value);

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
      }}
    >
      <div
        style={{
          width: 120,
          height: 8,
          borderRadius: 999,
          background: "#dbe7ff",
          overflow: "hidden",
          flex: "none",
        }}
      >
        <div
          style={{
            width: `${width}%`,
            height: "100%",
            background: "#1d4ed8",
          }}
        />
      </div>

      <span
        style={{
          fontSize: 13,
          fontWeight: 600,
        }}
      >
        {width}%
      </span>
    </div>
  );
}

// Shared dashboard icons

const ICONS = {
  shield: (
    <>
      <path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
};

export function Icon({ name }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="26"
      height="26"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {ICONS[name]}
    </svg>
  );
}

// Shared status labels

export function Pill({ children, tone }) {
  if (
    children === undefined ||
    children === null ||
    children === ""
  ) {
    return <span className="dash-muted">—</span>;
  }

  return (
    <span
      className="dash-pill"
      data-tone={tone ?? toneFor(children)}
    >
      {children}
    </span>
  );
}

// Vulnerability severity label

export function Severity({ level }) {
  if (!level) {
    return (
      <span className="dash-muted">
        Not recorded
      </span>
    );
  }

  return (
    <span
      className="dash-sev"
      data-severity={String(level).toLowerCase()}
    >
      {level}
    </span>
  );
}

// Shared summary card

export function Hero({
  icon,
  title,
  action,
  children,
  dark = false,
}) {
  return (
    <section
      className={
        dark ? "dash-hero" : "dash-card dash-summary"
      }
    >
      {dark && (
        <span className="dash-hero-icon">
          <Icon name={icon} />
        </span>
      )}

      <div className="dash-hero-text">
        <h2>{title}</h2>

        {children && (
          <div className="dash-hero-sub">
            {children}
          </div>
        )}
      </div>

      {action && (
        <div className="dash-hero-action">
          {action}
        </div>
      )}
    </section>
  );
}

// Monitor background security scans

function BackgroundScanStatus() {
  const active = useData(
    "/scans?active_only=true",
    true,
    3000
  );

  const scans = active.data ?? [];

  if (scans.length === 0) return null;

  return (
    <section
      className="dash-card"
      aria-label="Background scans"
    >
      <h2>Background scans</h2>

      <p className="dash-muted">
        Scans continue on the server while you
        use other dashboard pages.
      </p>

      {scans.map((scan) => (
        <div key={scan.id} style={{ marginTop: 12 }}>
          <Link
            to={`/scans?repository=${encodeURIComponent(
              scan.repository_id
            )}`}
          >
            Scan #{scan.id} · {scan.status}
          </Link>

          <ProgressBar value={scan.progress} />
        </div>
      ))}
    </section>
  );
}

// Monitor background validation checks

function BackgroundValidationStatus() {
  const active = useData(
    "/proposals/validations/active",
    true,
    3000
  );

  const validations = active.data ?? [];

  if (validations.length === 0) return null;

  return (
    <section
      className="dash-card"
      aria-label="Background validations"
    >
      <h2>Background validations</h2>

      <p className="dash-muted">
        Validation checks continue on the server while
        you use other dashboard pages.
      </p>

      {validations.map((validation) => (
        <div
          key={validation.id}
          style={{ marginTop: 12 }}
        >
          <Link
            to={`/validation?proposalId=${encodeURIComponent(
              validation.proposal_id
            )}`}
          >
            Proposal #{validation.proposal_id}
            {" · "}
            {validation.overall}
          </Link>
        </div>
      ))}
    </section>
  );
}

// Shared dashboard layout and logout

export function Page({ prefix, title, children }) {
  const [loggingOut, setLoggingOut] = useState(false);

  async function logout(event) {
    event.preventDefault();

    if (loggingOut) return;

    setLoggingOut(true);

    try {
      if (sessionStorage.getItem("authToken")) {
        await post("/auth/logout");
      }
    } catch (error) {
      if (sessionStorage.getItem("authToken")) {
        window.alert(
          "Server logout could not be confirmed. You will be signed out locally."
        );
      }
    } finally {
      clearSession();
      window.location.replace("/login");
    }
  }

  return (
    <div className={`dash-page ${prefix}-page`}>
      <aside className="dash-sidebar">
        <p className="dash-brand">
          Remediation
        </p>

        <DashboardNav />
      </aside>

      <main className="dash-main">
        <header className="dash-header">
          <h1>{title}</h1>

          <Link
            className="dash-logout"
            to="/login"
            onClick={logout}
            aria-disabled={loggingOut}
          >
            {loggingOut ? "Logging out…" : "Log out"}
          </Link>
        </header>

        <BackgroundScanStatus />

        <BackgroundValidationStatus />

        {children}
      </main>
    </div>
  );
}

// Shared repository selector

function RepositorySelect({
  repositories,
  value,
  onChange,
  allowAll = false,
}) {
  return (
    <label className="dash-field">
      <span>Repository</span>

      <select
        value={value}
        onChange={(event) =>
          onChange(event.target.value)
        }
      >
        {allowAll && (
          <option value="">
            All repositories
          </option>
        )}

        {repositories.map((repo) => (
          <option
            key={repo.id}
            value={String(repo.id)}
          >
            {repo.name}
          </option>
        ))}
      </select>
    </label>
  );
}

// Repository Hub page

export function RepositoryHub() {
  const repos = useData("/repositories");

  const [params, setParams] = useSearchParams();

  const [registering, setRegistering] = useState(false);

  const [error, setError] = useState("");

  const selected =
    repos.data?.find(
      (repo) =>
        String(repo.id) === params.get("repository")
    ) ?? repos.data?.[0];

  // Register and clone a GitHub repository.

  async function registerRepository(event) {
    event.preventDefault();

    const form = event.currentTarget;
    const fields = new FormData(form);

    const url = fields.get("url").trim();
    const match = url.match(GITHUB_URL);

    if (!match) {
      setError(
        "Enter a GitHub link like https://github.com/owner/repo"
      );

      return;
    }

    setRegistering(true);
    setError("");

    try {
      const repo = await post("/repositories", {
        name: fields.get("name").trim(),
        url,
        path: match[1],
      });

      form.reset();

      setParams({
        repository: String(repo.id),
      });

      repos.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setRegistering(false);
    }
  }

  return (
    <Page prefix="hub" title="Repository Hub">
      <Notice resource={repos} />

      {selected && (
        <>
          <section className="dash-card dash-toolbar">
            <RepositorySelect
              repositories={repos.data}
              value={String(selected.id)}
              onChange={(id) =>
                setParams({ repository: id })
              }
            />
          </section>

          <Hero
            title={selected.name}
            action={
              <>
                <Link
                  className="dash-btn dash-btn-ghost"
                  to={`/vulnerabilities?repository=${selected.id}`}
                >
                  View vulnerabilities
                </Link>

                <Link
                  className="dash-btn dash-btn-accent"
                  to={`/scans?repository=${selected.id}`}
                >
                  Go to Scan Centre
                </Link>
              </>
            }
          >
            <code>
              {selected.url || selected.path}
            </code>

            {" · "}Repository ID {selected.id}
          </Hero>

          <section className="dash-stats">
            <div className="dash-card dash-stat">
              <span>Status</span>
              <Pill>{selected.status}</Pill>
            </div>

            <div className="dash-card dash-stat">
              <span>Last scan</span>

              <strong className="dash-stat-text">
                {formatDate(selected.last_scan_at)}
              </strong>
            </div>

            <div className="dash-card dash-stat">
              <span>Open findings</span>

              <strong>
                {selected.open_vulnerabilities}
              </strong>
            </div>
          </section>

          <section className="dash-card">
            <h2>Open findings by severity</h2>

            <div className="dash-sev-cards">
              {Object.entries(
                selected.by_severity ?? {}
              ).map(([level, count]) => (
                <div
                  className="dash-sev-card"
                  data-severity={level.toLowerCase()}
                  key={level}
                >
                  <span>{level}</span>
                  <strong>{count}</strong>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {repos.data?.length === 0 && (
        <p className="dash-note">
          No repositories registered yet.
        </p>
      )}

      <details className="dash-card hub-register">
        <summary>
          Register a repository
        </summary>

        <form onSubmit={registerRepository}>
          <label className="dash-field">
            <span>Repository name</span>

            <input
              name="name"
              placeholder="My project"
              required
            />
          </label>

          <label className="dash-field">
            <span>GitHub repository URL</span>

            <input
              name="url"
              type="url"
              placeholder="https://github.com/owner/repo"
              required
            />
          </label>

          <button
            type="submit"
            className="dash-btn dash-btn-primary"
            disabled={registering}
          >
            {registering
              ? "Cloning and registering…"
              : "Register repository"}
          </button>

          {error && (
            <p className="dash-alert" role="alert">
              {error}
            </p>
          )}
        </form>
      </details>
    </Page>
  );
}

// Scan Centre scan history and background execution

function RepositoryScans({
  repositoryId,
  repositoryName,
}) {
  const scans = useData(
    `/scans?repository_id=${repositoryId}`,
    true
  );

  const [scanType, setScanType] = useState("open_source");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  const pagination = usePagination(scans.data ?? []);

  const current = scans.data?.find((scan) =>
    ["Queued", "Running"].includes(scan.status)
  );

  const active = Boolean(current);

  // Submit a scan to the Python background worker.

  async function startScan() {
    setStarting(true);
    setError("");

    try {
      await post("/scans", {
        repository_id: Number(repositoryId),
        scan_type: scanType,
      });

      pagination.reset();
    } catch (err) {
      setError(err.message);
    } finally {
      scans.reload();
      setStarting(false);
    }
  }

  return (
    <>
      <Hero
        title={
          active
            ? "Scan in progress"
            : "Start a new scan"
        }
        action={
          <button
            type="button"
            className="dash-btn dash-btn-accent"
            aria-busy={starting || active}
            disabled={
              starting || active || !scans.data
            }
            onClick={startScan}
          >
            {starting
              ? "Starting…"
              : active
                ? "Running…"
                : "Start scan"}
          </button>
        }
      >
        <label className="sc-type">
          Scan type

          <select
            value={scanType}
            onChange={(event) =>
              setScanType(event.target.value)
            }
          >
            <option value="open_source">
              Dependency scan
            </option>

            <option value="source_only">
              Source code scan
            </option>

            <option value="full">
              Full scan
            </option>
          </select>
        </label>

        {" · "}{repositoryName}

        {current && (
          <div style={{ marginTop: 8 }}>
            <ProgressBar value={current.progress} />
          </div>
        )}
      </Hero>

      {error && (
        <p className="dash-alert" role="alert">
          {error}
        </p>
      )}

      <section className="dash-card">
        <div className="dash-card-head">
          <h2>Scan history</h2>

          <Link
            to={`/vulnerabilities?repository=${repositoryId}`}
          >
            View findings for this repository →
          </Link>
        </div>

        <Notice resource={scans} />

        {scans.data?.length === 0 && (
          <p className="dash-muted">
            No scans recorded.
          </p>
        )}

        {scans.data?.length > 0 && (
          <div className="dash-table-wrap">
            <table className="dash-table">
              <thead>
                <tr>
                  <th>Scan</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Progress</th>
                  <th>Started</th>
                  <th>Findings</th>
                </tr>
              </thead>

              <tbody>
                {pagination.rows.map((scan) => {
                  const warning =
                    Boolean(scan.error) &&
                    scan.status === "Complete";

                  return (
                    <tr key={scan.id}>
                      <td>{scan.id}</td>

                      <td>
                        {SCAN_TYPES[scan.scan_type] ??
                          scan.scan_type}
                      </td>

                      <td>
                        {warning
                          ? "Complete with warnings"
                          : scan.status}

                        {scan.error && (
                          <small
                            style={{
                              display: "block",
                              maxWidth: 360,
                              marginTop: 4,
                              fontSize: 13,
                              color: warning
                                ? "#a16207"
                                : "#b3122a",
                            }}
                          >
                            {scanMessage(scan.error)}
                          </small>
                        )}
                      </td>

                      <td>
                        <ProgressBar
                          value={scan.progress}
                        />
                      </td>

                      <td>
                        {formatDate(scan.started_at)}
                      </td>

                      <td>
                        {scan.status === "Complete"
                          ? scan.issues_found
                          : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <Pagination pagination={pagination} />
      </section>
    </>
  );
}

// Scan Centre page

export function ScanCentre() {
  const repos = useData("/repositories");

  const [params, setParams] = useSearchParams();

  const id =
    params.get("repository") ||
    String(repos.data?.[0]?.id ?? "");

  const selected = repos.data?.find(
    (repo) => String(repo.id) === id
  );

  return (
    <Page prefix="sc" title="Scan Centre">
      <Notice resource={repos} />

      {repos.data && (
        <section className="dash-card dash-toolbar">
          <RepositorySelect
            repositories={repos.data}
            value={id}
            onChange={(value) =>
              setParams({ repository: value })
            }
          />
        </section>
      )}

      {selected && (
        <RepositoryScans
          key={id}
          repositoryId={id}
          repositoryName={selected.name}
        />
      )}

      {repos.data && !selected && (
        <section className="dash-card">
          <p>Choose a registered repository.</p>

          <Link to="/repositories">
            Open Repository Hub
          </Link>
        </section>
      )}
    </Page>
  );
}

// Vulnerabilities table and filters

function FindingsTable({
  repositoryId,
  repositorySelect,
}) {
  const suffix = repositoryId
    ? `?repository_id=${encodeURIComponent(repositoryId)}`
    : "";

  const findings = useData(
    `/vulnerabilities${suffix}`
  );

  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [source, setSource] = useState("");
  const [status, setStatus] = useState("");
  const [owasp, setOwasp] = useState("");

  const all = findings.data ?? [];

  const query = search.trim().toLowerCase();

  // Retrieve available filter options.

  function options(field) {
    return [
      ...new Set(
        all.map((item) => item[field]).filter(Boolean)
      ),
    ].sort();
  }

  // Apply filters before pagination.

  const rows = all.filter((item) => {
    const text = [
      item.id,
      item.snyk_id,
      item.title,
      item.file_path,
      item.package,
    ].join(" ").toLowerCase();

    return (
      text.includes(query) &&
      (!severity || item.severity === severity) &&
      (!source || item.source === source) &&
      (!status || item.status === status) &&
      (!owasp || item.owasp_category === owasp)
    );
  });

  const pagination = usePagination(rows);

  function dropdown(label, field, value, update) {
    return (
      <label className="dash-field">
        <span>{label}</span>

        <select
          value={value}
          onChange={(event) => {
            update(event.target.value);
            pagination.reset();
          }}
        >
          <option value="">All</option>

          {options(field).map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      </label>
    );
  }

  return (
    <>
      <section className="dash-card dash-toolbar vuln-filters">
        {repositorySelect}

        <label className="dash-field">
          <span>Search</span>

          <input
            type="search"
            placeholder="Name, file, package or ID"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              pagination.reset();
            }}
          />
        </label>

        {dropdown(
          "Severity",
          "severity",
          severity,
          setSeverity
        )}

        {dropdown(
          "Type",
          "source",
          source,
          setSource
        )}

        {dropdown(
          "Status",
          "status",
          status,
          setStatus
        )}

        {dropdown(
          "OWASP",
          "owasp_category",
          owasp,
          setOwasp
        )}
      </section>

      <Notice resource={findings} />

      {findings.data && (
        <section className="dash-card">
          <h2>Findings ({rows.length})</h2>

          {rows.length === 0 ? (
            <p className="dash-muted">
              {all.length
                ? "No findings match these filters."
                : "No findings recorded."}
            </p>
          ) : (
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Vulnerability</th>
                    <th>Repository ID</th>
                    <th>Severity</th>
                    <th>First detected</th>
                    <th>File / package</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>

                <tbody>
                  {pagination.rows.map((item) => (
                    <tr key={item.id}>
                      <td>{item.id}</td>

                      <td>{item.title}</td>

                      <td>{item.repository_id}</td>

                      <td>{item.severity}</td>

                      <td>
                        {formatDate(item.created_at)}
                      </td>

                      <td>
                        {item.file_path ||
                          item.package ||
                          "Not recorded"}
                      </td>

                      <td>{item.status}</td>

                      <td>
                        <Link to={`/workbench/${item.id}`}>
                          Open in Workbench
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <Pagination pagination={pagination} />
        </section>
      )}
    </>
  );
}

// Vulnerabilities History page

export function Vulnerabilities() {
  const repos = useData("/repositories");

  const [params, setParams] = useSearchParams();

  const id = params.get("repository") || "";

  return (
    <Page
      prefix="vuln"
      title="Vulnerabilities History"
    >
      <Notice resource={repos} />

      <FindingsTable
        key={id}
        repositoryId={id}
        repositorySelect={
          repos.data && (
            <RepositorySelect
              repositories={repos.data}
              value={id}
              allowAll
              onChange={(value) =>
                setParams(
                  value ? { repository: value } : {}
                )
              }
            />
          )
        }
      />
    </Page>
  );
}

// AI recommendations for the selected vulnerability

function FindingRecommendation({ id, finding }) {
  const path =
    `/vulnerabilities/${encodeURIComponent(id)}/recommendations`;

  const history = useData(path);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const latest = history.data?.[0];
  const payload = latest?.payload;
  const fixes = payload?.fixes ?? [];

  const [provider, setProvider] = useState("gemini");

  // Generate an AI recommendation.

  async function generate() {
    setBusy(true);
    setError("");

    try {
      const result = await post(
        '$(post)?providers=$(provider)&force=true'
      );

      if (result.status !== "success") {
        throw new Error(
          result.error_message || result.status
        );
      }

      history.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Hero
        title={finding?.title ?? `Finding ${id}`}
        action={
          history.data && (
            latest ? (
              <Link
                className="dash-btn dash-btn-accent"
                to={`/workbench/${id}`}
              >
                Select a fix in Workbench
              </Link>
            ) : (
              <button
                type="button"
                className="dash-btn dash-btn-accent"
                aria-busy={busy}
                disabled={busy}
                onClick={generate}
              >
                {busy
                  ? "Generating…"
                  : "Generate recommendation"}
              </button>
            )
          )
        }
      >
        Finding {id}

        {finding?.severity && (
          <> · {finding.severity}</>
        )}

        {(finding?.file_path || finding?.package) && (
          <>
            {" · "}
            <code>
              {finding.file_path || finding.package}
            </code>
          </>
        )}
      </Hero>

      {error && (
        <p className="dash-alert" role="alert">
          {error}
        </p>
      )}

      <Notice resource={history} />

      <label>
        Choose AI provider

        <select
          value={provider}
          onChange={(event) =>
            setProvider(event.target.value)
          }
        >
          <option value="gemini">
            Google Gemini
          </option>

          <option value="openai">
            OpenAI
          </option>
        </select>
      </label>

      {history.data && !latest && !busy && (
        <p className="dash-note">
          No recommendation saved yet. Generate one
          to see the fix options.
        </p>
      )}

      {payload && (
        <section className="dash-card">
          <h2>Recommendation {latest.id}</h2>

          <div className="ai-summary">
            <div>
              <h3>What is wrong</h3>
              <p>{payload.issue_explanation}</p>
            </div>

            <div>
              <h3>Why it matters</h3>
              <p>{payload.risk_description}</p>
            </div>
          </div>
        </section>
      )}

      {payload && fixes.map((fix, index) => (
        <article
          className="dash-card ai-fix"
          key={index}
        >
          <h3>
            Option {index + 1} · {fix.title}
          </h3>

          {fix.explanation && (
            <p>{fix.explanation}</p>
          )}

          {fix.why_recommended && (
            <p className="ai-why">
              {fix.why_recommended}
            </p>
          )}

          {(fix.original_code_snippet ||
            fix.recommended_code_snippet) && (
            <div className="dash-diff">
              {fix.original_code_snippet && (
                <div data-kind="old">
                  <span className="dash-diff-label">
                    Original
                  </span>

                  <pre>
                    {fix.original_code_snippet}
                  </pre>
                </div>
              )}

              {fix.recommended_code_snippet && (
                <div data-kind="new">
                  <span className="dash-diff-label">
                    Recommended
                  </span>

                  <pre>
                    {fix.recommended_code_snippet}
                  </pre>
                </div>
              )}
            </div>
          )}
        </article>
      ))}
    </>
  );
}

// AI Recommendations page

export function AIRecommendation() {
  const findings = useData("/vulnerabilities");

  const [params, setParams] = useSearchParams();

  const id = params.get("vulnerabilityId") || "";

  const finding = findings.data?.find(
    (item) => String(item.id) === id
  );

  return (
    <Page prefix="ai" title="AI Recommendations">
      <Notice resource={findings} />

      <section className="dash-card dash-toolbar">
        <label className="dash-field">
          <span>Choose a vulnerability</span>

          <select
            value={id}
            onChange={(event) =>
              setParams({
                vulnerabilityId: event.target.value,
              })
            }
          >
            <option value="">
              Select a finding
            </option>

            {findings.data?.map((item) => (
              <option
                key={item.id}
                value={item.id}
              >
                {item.id} · {item.title}
              </option>
            ))}
          </select>
        </label>
      </section>

      {id && (
        <FindingRecommendation
          key={id}
          id={id}
          finding={finding}
        />
      )}
    </Page>
  );
}

// Validation checks and background execution

function ProposalValidation({ id }) {
  const path =
    `/proposals/${encodeURIComponent(id)}`;

  // Retrieve the latest proposal and validation results.

  const proposal = useData(path, true, 2000);

  const history = useData(
    `${path}/validations`,
    true,
    2000
  );

  const [submitting, setSubmitting] = useState(false);
  const [submittedRun, setSubmittedRun] = useState(null);
  const [error, setError] = useState("");

  const savedRun = history.data?.[0];

  const latest =
    submittedRun &&
    (!savedRun || submittedRun.id > savedRun.id)
      ? submittedRun
      : savedRun;

  // Retrieve the actual validation status from the backend.

  const overall =
    latest?.overall || "Not validated";

  const running =
    submitting ||
    ["Queued", "Running"].includes(latest?.overall) ||
    proposal.data?.status === "Validating";

  const canValidate =
    !running &&
    Boolean(history.data) &&
    !history.error &&
    !proposal.error &&
    proposal.data?.status === "Pending review";

  // The four existing validation checks.

  const checkNames = [
    "Build validation",
    "Unit tests",
    "Dependency validation",
    "Security re-validation",
  ];

  const checks = checkNames.map((name) => {
    return latest?.checks?.find(
      (check) => check.name === name
    ) || {
      name,
      status: "Waiting",
      detail: running
        ? "Waiting for background validation results."
        : latest
          ? "No result recorded for this check."
          : "Validation has not been completed.",
    };
  });

  const passed = checks.filter(
    (check) => check.status === "Passed"
  ).length;

  const percentage = Math.round(
    (passed / checks.length) * 100
  );

  const displayStatus = submitting
    ? "Starting"
    : running
      ? overall === "Queued"
        ? "Queued"
        : "Running"
      : overall;

  // Submit validation to the Python background worker.

  async function validate() {
    if (!canValidate) return;

    setSubmitting(true);
    setError("");

    try {
      const result = await post(`${path}/validate`);

      setSubmittedRun(result);
    } catch (err) {
      setError(err.message);
    } finally {
      history.reload();
      proposal.reload();
      setSubmitting(false);
    }
  }

  return (
    <>
      <Notice resource={proposal} />

      <Notice resource={history} />

      {proposal.data && (
        <>
          <section className="validation-overview">
            <div className="validation-overview-info">
              <h2>Validate fix</h2>

              <div className="validation-meta">
                <span>
                  Proposal {proposal.data.id}
                </span>

                <span>
                  Option {proposal.data.fix_index + 1}
                </span>

                <span>
                  Recommendation{" "}
                  {proposal.data.recommendation_id}
                </span>

                <span
                  className="validation-status"
                  data-status={proposal.data.status}
                >
                  {proposal.data.status}
                </span>
              </div>
            </div>

            <div className="validation-actions">
              {sessionStorage.getItem("role") === "admin" &&
                !running &&
                proposal.data.status === "Pending review" && (
                  <Link
                    className="validation-secondary-button"
                    to={`/approval?proposalId=${id}`}
                  >
                    Open approval review
                  </Link>
                )}

              <button
                className="validation-primary-button"
                onClick={validate}
                disabled={!canValidate}
              >
                {running
                  ? "Running in background..."
                  : latest
                    ? "Run again"
                    : "Run validation"}
              </button>
            </div>
          </section>

          {error && (
            <p
              className="validation-error"
              role="alert"
            >
              {error}
            </p>
          )}

          {latest?.checks
            ?.filter(
              (check) => !checkNames.includes(check.name)
            )
            .map((check, index) => (
              <p
                key={index}
                className="validation-error"
                role="alert"
              >
                {check.name}: {check.detail}
              </p>
            ))}

          <section className="validation-summary">
            <div className="validation-summary-card">
              <p>Result</p>

              <span
                className="validation-status"
                data-status={displayStatus}
              >
                {displayStatus}
              </span>
            </div>

            <div className="validation-summary-card">
              <p>Checks passed</p>

              <strong>
                {passed} of {checks.length}
              </strong>
            </div>

            <div className="validation-summary-card">
              <p>Pass rate</p>

              <strong>
                {percentage}%
              </strong>
            </div>
          </section>

          <section className="validation-progress-panel">
            <div className="validation-progress-heading">
              <h2>Overall progress</h2>

              <span>
                {passed} of {checks.length} checks passed
              </span>
            </div>

            <div
              className="validation-progress-track"
              role="progressbar"
              aria-label="Validation checks passed"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percentage}
            >
              <div
                className="validation-progress-fill"
                style={{
                  width: `${percentage}%`,
                }}
              />
            </div>

            {running && (
              <p role="status">
                Validation is running in the background.
                You can navigate to other pages and
                return for the results.
              </p>
            )}
          </section>

          <section className="validation-results-panel">
            <h2>Validation checks</h2>

            <div className="validation-results-grid">
              {checks.map((check, index) => (
                <article
                  className="validation-result-card"
                  data-status={check.status}
                  key={check.name}
                >
                  <div className="validation-result-heading">
                    <span className="validation-result-icon">
                      {check.status === "Passed"
                        ? "✓"
                        : check.status === "Failed"
                          ? "✕"
                          : index + 1}
                    </span>

                    <h3>{check.name}</h3>
                  </div>

                  <span
                    className="validation-status"
                    data-status={check.status}
                  >
                    {check.status}
                  </span>

                  <p>{check.detail}</p>
                </article>
              ))}
            </div>
          </section>
        </>
      )}
    </>
  );
}

// Validation page

export function Validation() {
  const [params] = useSearchParams();

  const id = params.get("proposalId");

  return (
    <Page prefix="validation" title="Validation">
      {id ? (
        <ProposalValidation
          key={id}
          id={id}
        />
      ) : (
        <section className="dash-card">
          <h2>No proposal selected</h2>

          <Link to="/workbench">
            Choose a fix in Workbench to open its proposal
          </Link>
        </section>
      )}
    </Page>
  );
}

// Proposal approval and rejection

function ProposalApproval({ id }) {
  const path =
    `/proposals/${encodeURIComponent(id)}`;

  // Refresh proposal status to detect background validation.

  const proposal = useData(path, true, 2000);

  const history = useData(`${path}/approvals`);

  const [comments, setComments] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const reviewer =
    sessionStorage.getItem("username");

  // Submit the administrator's decision.

  async function decide(decision) {
    setSaving(true);
    setError("");

    try {
      await post(`${path}/approval`, {
        decision,
        reviewer,
        comments,
      });

      proposal.reload();
      history.reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const item = proposal.data;

  const pending =
    item?.status === "Pending review" &&
    !history.data?.length;

  return (
    <>
      <Notice resource={proposal} />

      {item && (
        <>
          <Hero
            title={`Proposal ${item.id}`}
            action={
              <Link
                className="dash-btn dash-btn-ghost"
                to={`/validation?proposalId=${id}`}
              >
                View validation results
              </Link>
            }
          >
            Option {item.fix_index + 1}

            {" · "}

            <code>{item.file_path}</code>

            {" · "}

            {item.status}
          </Hero>

          <section className="dash-card">
            <h2>Proposed change</h2>

            <div className="dash-diff">
              <div data-kind="old">
                <span className="dash-diff-label">
                  Original
                </span>

                <pre>{item.original_code}</pre>
              </div>

              <div data-kind="new">
                <span className="dash-diff-label">
                  Proposed
                </span>

                <pre>{item.proposed_code}</pre>
              </div>
            </div>
          </section>

          {pending && (
            <section className="dash-card approval-review">
              <h2>Your decision</h2>

              <label className="dash-field">
                <span>Review comments</span>

                <textarea
                  value={comments}
                  onChange={(event) =>
                    setComments(event.target.value)
                  }
                />
              </label>

              <div className="approval-actions">
                <button
                  type="button"
                  className="dash-btn dash-btn-success"
                  disabled={saving || !reviewer}
                  onClick={() => decide("approve")}
                >
                  Approve
                </button>

                <button
                  type="button"
                  className="dash-btn dash-btn-danger"
                  disabled={saving || !reviewer}
                  onClick={() => decide("reject")}
                >
                  Reject
                </button>
              </div>

              {!reviewer && (
                <p className="dash-muted">
                  Log in again to record a decision.
                </p>
              )}
            </section>
          )}

          {error && (
            <p className="dash-alert" role="alert">
              {error}
            </p>
          )}
        </>
      )}

      <Notice resource={history} />

      {history.data && (
        <section className="dash-card">
          <h2>Decision history</h2>

          {history.data.length === 0 && (
            <p className="dash-muted">
              No decision recorded.
            </p>
          )}

          {history.data.length > 0 && (
            <ul className="approval-history">
              {history.data.map((entry) => (
                <li key={entry.id}>
                  <Pill>
                    {decisionLabel(entry.decision)}
                  </Pill>

                  <span className="approval-reviewer">
                    {entry.reviewer}
                  </span>

                  <span className="dash-muted">
                    {formatDate(entry.created_at)}
                  </span>

                  {entry.comments && (
                    <p>{entry.comments}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </>
  );
}

// Approval Requests page

export function Approval() {
  const [params] = useSearchParams();

  const id = params.get("proposalId");

  return (
    <Page prefix="approval" title="Approval Requests">
      {id ? (
        <ProposalApproval
          key={id}
          id={id}
        />
      ) : (
        <section className="dash-card">
          <h2>Choose a proposal</h2>

          <p>
            Open a proposal in Validation, then click
            “Open approval review”.
          </p>

          <Link to="/workbench">
            Open Workbench
          </Link>
        </section>
      )}
    </Page>
  );
}

// Remediation Audit page

export function RemediationAudit() {
  const history = useData("/approvals");

  const [search, setSearch] = useState("");
  const [decision, setDecision] = useState("");
  const [month, setMonth] = useState("");

  // Filter saved approval decisions.

  const filtered = (history.data ?? []).filter(
    (entry) => {
      const text = [
        entry.proposal_id,
        entry.reviewer,
        entry.comments,
      ].join(" ").toLowerCase();

      return (
        text.includes(
          search.trim().toLowerCase()
        ) &&
        (!decision || entry.decision === decision) &&
        (!month || entry.created_at?.startsWith(month))
      );
    }
  );

  const pagination = usePagination(filtered);

  return (
    <Page prefix="rh" title="Remediation Audit">
      <section className="dash-card dash-toolbar rh-filters">
        <label className="dash-field">
          <span>Search</span>

          <input
            type="search"
            placeholder="Proposal ID, reviewer or feedback"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              pagination.reset();
            }}
          />
        </label>

        <label className="dash-field">
          <span>Decision</span>

          <select
            value={decision}
            onChange={(event) => {
              setDecision(event.target.value);
              pagination.reset();
            }}
          >
            <option value="">All</option>

            <option value="approve">
              Approved
            </option>

            <option value="reject">
              Rejected
            </option>
          </select>
        </label>

        <label className="dash-field">
          <span>Month</span>

          <input
            type="month"
            value={month}
            onChange={(event) => {
              setMonth(event.target.value);
              pagination.reset();
            }}
          />
        </label>
      </section>

      <Notice resource={history} />

      {history.data && (
        <section className="dash-card">
          <h2>Saved decisions</h2>

          {filtered.length === 0 ? (
            <p className="dash-muted">
              No matching decisions.
            </p>
          ) : (
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>Proposal</th>
                    <th>Decision</th>
                    <th>Feedback</th>
                    <th>Reviewed by</th>
                    <th>Date</th>
                  </tr>
                </thead>

                <tbody>
                  {pagination.rows.map((entry) => (
                    <tr key={entry.id}>
                      <td>
                        <Link
                          to={`/validation?proposalId=${entry.proposal_id}`}
                        >
                          {entry.proposal_id}
                        </Link>
                      </td>

                      <td>
                        {decisionLabel(entry.decision)}
                      </td>

                      <td>{entry.comments}</td>

                      <td>{entry.reviewer}</td>

                      <td>
                        {formatDate(entry.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <Pagination pagination={pagination} />
        </section>
      )}
    </Page>
  );
}
