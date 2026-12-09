// Shared demo findings for Vulnerabilities History, Workbench,
// AI Recommendations, Validation, Approval and Remediation Audit.
//
// repositoryId matches the ID used in Repository Hub.
// firstDetected and dateFixed are displayed by the page that uses them.
// A missing date means the demo does not have that information.

export const vulnerabilities = [
  {
    id: "VULN-001",
    repositoryId: "sample-1",
    title: "SQL injection in product search",
    severity: "Critical",
    type: "Code",
    owasp: "A05 Injection",
    file: "api/search.py",
    status: "Open",
    firstDetected: "2026-12-02T14:35:00Z",
    dateFixed: null,
  },
  {
    id: "VULN-002",
    repositoryId: "sample-1",
    title: "Outdated package with known CVE",
    severity: "High",
    type: "Package",
    owasp: "A03 Supply Chain",
    file: "requirements.txt",
    status: "In progress",
    firstDetected: "2026-12-02T14:36:00Z",
    dateFixed: null,
  },
  {
    id: "VULN-003",
    repositoryId: "sample-1",
    title: "Missing access check on orders",
    severity: "Medium",
    type: "Code",
    owasp: "A01 Access Control",
    file: "api/orders.py",
    status: "Pending approval",
    firstDetected: "2026-12-01T10:20:00Z",
    dateFixed: null,
  },
  {
    id: "VULN-004",
    repositoryId: "sample-1",
    title: "Error page shows stack trace",
    severity: "Low",
    type: "Quality",
    owasp: "A10 Exceptions",
    file: "app.py",
    status: "Open",
    firstDetected: "2026-11-30T09:15:00Z",
    dateFixed: null,
  },
  {
    id: "VULN-005",
    repositoryId: "sample-1",
    title: "Missing validation on order quantity",
    severity: "Medium",
    type: "Code",
    owasp: "A05 Injection",
    file: "api/orders.py",
    status: "Closed",
    firstDetected: "2026-11-26T10:15:00Z",
    dateFixed: "2026-12-01T14:20:00Z",
  },
  {
    id: "VULN-006",
    repositoryId: "sample-2",
    title: "Internal error details shown to users",
    severity: "Low",
    type: "Quality",
    owasp: "A10 Exceptions",
    file: "app.py",
    status: "Closed",
    firstDetected: "2026-11-27T09:30:00Z",
    dateFixed: "2026-12-02T11:45:00Z",
  },

  // Approval demo: the order reference can be empty.
  {
    id: "VULN-007",
    repositoryId: "sample-1",
    title: "Missing input validation",
    severity: "Medium",
    type: "Code",
    owasp: "Unclassified",
    file: "OrderForm.jsx",
    status: "Pending approval",
    firstDetected: "2026-12-01T09:00:00Z",
    dateFixed: null,
  },

  // Approval demo: this is the frontend quantity form.
  // VULN-005 above refers to a separate finding in api/orders.py.
  {
    id: "VULN-008",
    repositoryId: "sample-1",
    title: "Missing quantity check",
    severity: "Low",
    type: "Code",
    owasp: "Unclassified",
    file: "QuantityForm.jsx",
    status: "Pending approval",
    firstDetected: "2026-12-01T09:10:00Z",
    dateFixed: null,
  },

  // Audit demo: the review supplied a decision but no affected file or fix date.
  {
    id: "VULN-009",
    repositoryId: "sample-1",
    title: "Missing file type check",
    severity: "Unspecified",
    type: "Code",
    owasp: "Unclassified",
    file: "Not recorded",
    status: "Closed",
    firstDetected: "2026-10-21T10:00:00Z",
    dateFixed: null,
  },
];

// Used by Workbench to look up the finding selected on another page.
// For example, /workbench/VULN-008 opens the quantity form finding.
export function getVulnerabilityById(id) {
  return vulnerabilities.find((finding) => finding.id === id);
}