
import { useEffect, useState } from "react";

import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  Outlet,
} from "react-router-dom";

import Login from "./pages/Login.jsx";
import RepositoryHub from "./pages/RepositoryHub.jsx";
import RemediationAudit from "./pages/RemediationAudit.jsx";
import ScanCentre from "./pages/ScanCentre.jsx";
import Vulnerabilities from "./pages/Vulnerabilities.jsx";
import AIRecommendation from "./pages/AIRecommendation.jsx";
import Workbench from "./pages/Workbench.jsx";
import Validation from "./pages/Validation.jsx";
import Approval from "./pages/Approval.jsx";

import "./App.css";

const API =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api";


// ==========================================
// CLEAR LOGIN SESSION
// ==========================================

function clearSession() {
  sessionStorage.removeItem("authToken");
  sessionStorage.removeItem("username");
  sessionStorage.removeItem("role");
  sessionStorage.removeItem("userEmail");
}


// ==========================================
// PROTECTED DASHBOARD ROUTES
// ==========================================

function ProtectedRoute() {
  const token = sessionStorage.getItem("authToken");

  const [checking, setChecking] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [connectionError, setConnectionError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function checkSession() {

      if (!token) {
        clearSession();
        setAuthenticated(false);
        setChecking(false);
        return;
      }

      try {
        const response = await fetch(`${API}/auth/me`, {
          method: "GET",
          headers: {
            Authorization: `Bearer ${token}`,
          },
          signal: controller.signal,
        });

        if (
          response.status === 401 ||
          response.status === 403
        ) {
          clearSession();
          setAuthenticated(false);
          return;
        }

        if (!response.ok) {
          throw new Error("Unable to verify your session.");
        }

        const user = await response.json();

        // Use the verified identity returned by the backend.
        sessionStorage.setItem(
          "username",
          user.username
        );

        sessionStorage.setItem(
          "role",
          user.role
        );

        setAuthenticated(true);

      } catch (error) {

        if (error.name === "AbortError") {
          return;
        }

        setConnectionError(
          "Unable to connect to the authentication server."
        );

      } finally {

        if (!controller.signal.aborted) {
          setChecking(false);
        }

      }
    }

    checkSession();

    return () => controller.abort();

  }, [token]);


  if (!token) {
    return <Navigate to="/login" replace />;
  }

  if (checking) {
    return <p>Checking your login session...</p>;
  }

  if (connectionError) {
    return (
      <main>
        <p role="alert">{connectionError}</p>

        <button
          type="button"
          onClick={() => window.location.reload()}
        >
          Try again
        </button>
      </main>
    );
  }

  if (!authenticated) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}


// ==========================================
// ADMINISTRATOR APPROVAL ROUTE
// ==========================================

function AdminApprovalRoute() {
  const role = sessionStorage.getItem("role");

  if (role !== "admin") {
    return <Navigate to="/repositories" replace />;
  }

  return <Approval />;
}


// ==========================================
// APPLICATION ROUTES
// ==========================================

export default function App() {
  return (
    <BrowserRouter>

      <Routes>

        {/* PUBLIC PAGES */}

        <Route
          path="/"
          element={<Login />}
        />

        <Route
          path="/login"
          element={<Login />}
        />


        {/* PROTECTED DASHBOARD PAGES */}

        <Route element={<ProtectedRoute />}>

          {/* Repository Hub */}

          <Route
            path="/repositories"
            element={<RepositoryHub />}
          />

          <Route
            path="/repository-hub"
            element={<RepositoryHub />}
          />


          {/* Remediation Audit */}

          <Route
            path="/audit"
            element={<RemediationAudit />}
          />

          <Route
            path="/audits"
            element={<RemediationAudit />}
          />


          {/* Scan Centre */}

          <Route
            path="/scan-centre"
            element={<ScanCentre />}
          />

          <Route
            path="/scans"
            element={<ScanCentre />}
          />


          {/* Vulnerabilities */}

          <Route
            path="/vulnerabilities"
            element={<Vulnerabilities />}
          />


          {/* AI Recommendations */}

          <Route
            path="/ai-recommendation"
            element={<AIRecommendation />}
          />

          <Route
            path="/ai-recommendations"
            element={<AIRecommendation />}
          />


          {/* Workbench */}

          <Route
            path="/workbench"
            element={<Workbench />}
          />

          <Route
            path="/workbench/:vulnerabilityId"
            element={<Workbench />}
          />


          {/* Validation */}

          <Route
            path="/validation"
            element={<Validation />}
          />


          {/* Administrator-only Approval */}

          <Route
            path="/approval"
            element={<AdminApprovalRoute />}
          />

          <Route
            path="/approvals"
            element={<AdminApprovalRoute />}
          />

        </Route>


        {/* UNKNOWN PAGE */}

        <Route
          path="*"
          element={<Navigate to="/login" replace />}
        />

      </Routes>

    </BrowserRouter>
  );
}
