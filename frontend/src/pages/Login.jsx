
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import "./Login.css";

const API =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api";


// ==========================================
// PASSWORD REQUIREMENTS
// ==========================================

const passwordRule =
  "Password must contain 12 to 256 characters.";

function meetsPasswordRule(value) {
  return value.length >= 12 && value.length <= 256;
}


// ==========================================
// AUTHENTICATION API
// ==========================================

async function authRequest(path, body) {
  const response = await fetch(`${API}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : `Request failed (${response.status})`
    );
  }

  return data;
}


// ==========================================
// LOGIN PAGE
// ==========================================

export default function Login() {
  const navigate = useNavigate();
  const dialogRef = useRef(null);

  // Login fields
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  // Login messages
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  // Loading states
  const [loggingIn, setLoggingIn] = useState(false);
  const [registering, setRegistering] = useState(false);

  // Registration popup fields
  const [accountName, setAccountName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [popupError, setPopupError] = useState("");


  // ==========================================
  // LOGIN EXISTING USER
  // ==========================================

  async function handleLogin(event) {
    event.preventDefault();

    setError("");
    setMessage("");

    if (!username.trim() || !password) {
      setError("Enter your username and password.");
      return;
    }

    setLoggingIn(true);

    try {
      const account = await authRequest("/auth/login", {
        username: username.trim(),
        password,
      });

      // Remove previous login information
      sessionStorage.removeItem("userEmail");
      sessionStorage.removeItem("username");
      sessionStorage.removeItem("role");
      sessionStorage.removeItem("authToken");

      // Save the authenticated session
      sessionStorage.setItem(
        "authToken",
        account.token
      );

      sessionStorage.setItem(
        "username",
        account.username
      );

      sessionStorage.setItem(
        "role",
        account.role
      );

      // Clear password from the login form
      setPassword("");

      // Open Repository Hub
      navigate("/repositories", {
        replace: true,
      });

    } catch (err) {
      setError(
        err instanceof TypeError
          ? "Unable to connect to the backend."
          : err.message
      );

    } finally {
      setLoggingIn(false);
    }
  }


  // ==========================================
  // OPEN REGISTRATION POPUP
  // ==========================================

  function openPopup() {
    setAccountName("");
    setNewPassword("");
    setConfirmPassword("");
    setPopupError("");
    setError("");
    setMessage("");

    dialogRef.current.showModal();
  }


  // ==========================================
  // CLEAR REGISTRATION POPUP
  // ==========================================

  function clearPopup() {
    setAccountName("");
    setNewPassword("");
    setConfirmPassword("");
    setPopupError("");
  }


  // ==========================================
  // REGISTER NEW USER
  // ==========================================

  async function handleSave(event) {
    event.preventDefault();

    setPopupError("");

    const name = accountName.trim().toLowerCase();

    if (name.length < 3 || name.length > 100) {
      setPopupError(
        "Username must contain 3 to 100 characters."
      );
      return;
    }

    if (/\s/.test(name)) {
      setPopupError(
        "Username cannot contain spaces."
      );
      return;
    }

    if (!meetsPasswordRule(newPassword)) {
      setPopupError(passwordRule);
      return;
    }

    if (newPassword !== confirmPassword) {
      setPopupError("The passwords must match.");
      return;
    }

    setRegistering(true);

    try {
      const account = await authRequest(
        "/auth/register",
        {
          username: name,
          password: newPassword,
        }
      );

      setMessage(
        "Account created successfully. You can now log in."
      );

      setUsername(account.username);
      setPassword("");
      setShowPassword(false);

      dialogRef.current.close();

    } catch (err) {
      setPopupError(
        err instanceof TypeError
          ? "Unable to connect to the backend."
          : err.message
      );

    } finally {
      setRegistering(false);
    }
  }


  // ==========================================
  // FORGOT PASSWORD
  // ==========================================

  function handleForgotPassword() {
    setError("");
    setMessage(
      "Please contact your administrator to reset your password."
    );
  }


  // ==========================================
  // LOGIN PAGE DESIGN
  // ==========================================

  return (
    <main className="login-page">

      <h1>Login</h1>

      <form onSubmit={handleLogin}>

        <p>
          <label htmlFor="login-username">
            Username:{" "}
          </label>

          <input
            id="login-username"
            name="username"
            type="text"
            autoComplete="username"
            placeholder="Enter your username"
            value={username}
            onChange={(event) =>
              setUsername(event.target.value)
            }
            disabled={loggingIn}
            required
          />
        </p>

        <p>
          <label htmlFor="login-password">
            Password:{" "}
          </label>

          <input
            id="login-password"
            name="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            onChange={(event) =>
              setPassword(event.target.value)
            }
            disabled={loggingIn}
            required
          />

          <button
            type="button"
            onClick={() =>
              setShowPassword((visible) => !visible)
            }
          >
            {showPassword
              ? "Hide Password"
              : "Show Password"}
          </button>
        </p>

        {error && (
          <p role="alert">
            {error}
          </p>
        )}

        {message && (
          <p role="status">
            {message}
          </p>
        )}

        <div className="login-actions">

          <button
            type="submit"
            disabled={loggingIn}
          >
            {loggingIn
              ? "Logging in..."
              : "Login"}
          </button>

          <button
            type="button"
            onClick={openPopup}
            disabled={loggingIn}
          >
            Register
          </button>

          <button
            className="forgot-link"
            type="button"
            onClick={handleForgotPassword}
          >
            Forgot password?
          </button>

        </div>

      </form>


      {/* Registration popup */}

      <dialog
        ref={dialogRef}
        className="forgot-dialog"
        aria-labelledby="account-popup-title"
        onClose={clearPopup}
        onCancel={(event) => {
          if (registering) {
            event.preventDefault();
          }
        }}
      >

        <h2 id="account-popup-title">
          Register
        </h2>

        <form
          onSubmit={handleSave}
          onChange={() => setPopupError("")}
        >

          <label htmlFor="account-username">
            Username
          </label>

          <input
            id="account-username"
            type="text"
            autoComplete="username"
            value={accountName}
            onChange={(event) =>
              setAccountName(event.target.value)
            }
            minLength={3}
            maxLength={100}
            disabled={registering}
            required
          />

          <label htmlFor="account-password">
            Password
          </label>

          <input
            id="account-password"
            type="password"
            autoComplete="new-password"
            aria-describedby="password-rule"
            value={newPassword}
            onChange={(event) =>
              setNewPassword(event.target.value)
            }
            minLength={12}
            maxLength={256}
            disabled={registering}
            required
          />

          <small id="password-rule">
            {passwordRule}
          </small>

          <label htmlFor="account-confirm-password">
            Confirm password
          </label>

          <input
            id="account-confirm-password"
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(event) =>
              setConfirmPassword(event.target.value)
            }
            disabled={registering}
            required
          />

          {popupError && (
            <p role="alert">
              {popupError}
            </p>
          )}

          <div className="forgot-actions">

            <button
              type="button"
              onClick={() =>
                dialogRef.current.close()
              }
              disabled={registering}
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={registering}
            >
              {registering
                ? "Registering..."
                : "Register"}
            </button>

          </div>

        </form>

      </dialog>

    </main>
  );
}
