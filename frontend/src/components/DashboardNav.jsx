import { NavLink, useLocation } from "react-router-dom";

// Each link opens a page from App.jsx.
const navigation = [
  { label: "Repository Hub", path: "/repositories", alias: "/repository-hub" },
  { label: "Remediation Audit", path: "/audit", alias: "/audits" },
  { label: "Scan Centre", path: "/scan-centre", alias: "/scans" },
  { label: "Vulnerabilities History", path: "/vulnerabilities" },
  {
    label: "AI Recommendations",
    path: "/ai-recommendation",
    alias: "/ai-recommendations",
  },
  { label: "Vulnerability Workbench", path: "/workbench" },
  { label: "Validation", path: "/validation" },
  {
    label: "Approval Requests",
    path: "/approval",
    alias: "/approvals",
    adminOnly: true,
  },
];

export default function DashboardNav() {
  const { pathname } = useLocation();
  const currentPath = pathname.replace(/\/$/, "");

  // Only admins see Approval Requests in the sidebar.
  const isAdmin = sessionStorage.getItem("role") === "admin";
  const visibleLinks = navigation.filter((link) => !link.adminOnly || isAdmin);

  return (
    <nav aria-label="Dashboard navigation">
      {visibleLinks.map(({ label, path, alias }) => (
        <NavLink
          key={path}
          to={currentPath === alias ? alias : path}
          end={path !== "/workbench"}
        >
          {label}
        </NavLink>
      ))}
    </nav>
  );
}