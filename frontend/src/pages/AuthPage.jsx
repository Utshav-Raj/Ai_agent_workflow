import { useCallback, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";

import { GoogleLoginButton } from "../components/GoogleLoginButton";
import { useAuth } from "../context/AuthContext";

const INITIAL_REGISTER = { full_name: "", email: "", password: "" };
const INITIAL_LOGIN = { email: "", password: "" };

export function AuthPage() {
  const { isAuthenticated, login, register, verifyOtp, signInWithGoogle } = useAuth();
  const [mode, setMode] = useState("login");
  const [registerForm, setRegisterForm] = useState(INITIAL_REGISTER);
  const [loginForm, setLoginForm] = useState(INITIAL_LOGIN);
  const [otpState, setOtpState] = useState(null);
  const [otpCode, setOtpCode] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const handleGoogleError = useCallback((googleError) => setError(googleError.message), []);

  const headline = useMemo(
    () =>
      otpState
        ? `Verify the 6-digit code sent to ${otpState.masked_email}`
        : "Secure workflow automation with MFA, traceability, and queue-backed AI execution",
    [otpState],
  );

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  async function handleRegister(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setMessage("");
    try {
      await register(registerForm);
      setMessage("Account created. Sign in to receive your email OTP.");
      setRegisterForm(INITIAL_REGISTER);
      setMode("login");
    } catch (registerError) {
      setError(registerError.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setMessage("");
    try {
      const challenge = await login(loginForm);
      setOtpState(challenge);
      setMessage("OTP sent successfully. Check your inbox or Mailpit.");
    } catch (loginError) {
      setError(loginError.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleVerifyOtp(event) {
    event.preventDefault();
    if (!otpState) return;
    setSubmitting(true);
    setError("");
    try {
      await verifyOtp({ challenge_id: otpState.challenge_id, otp_code: otpCode });
    } catch (otpError) {
      setError(otpError.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen px-4 py-6 md:px-8">
      <div className="mx-auto grid min-h-[calc(100vh-3rem)] max-w-6xl items-center gap-8 lg:grid-cols-[1.1fr_0.9fr]">
        <section className="space-y-6">
          <div className="inline-flex rounded-full bg-white/80 px-4 py-2 text-xs font-semibold uppercase tracking-[0.24em] text-accent shadow-sm">
            DeepFrog AI Solutions Track
          </div>
          <div>
            <h1 className="max-w-3xl font-display text-5xl leading-tight text-ink md:text-6xl">
              Build workflows in plain English. Let the stack prove every step.
            </h1>
            <p className="mt-4 max-w-2xl text-lg text-slate-600">{headline}</p>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {[
              "Claude intent recognition with dynamic tool-use",
              "RabbitMQ workers running in parallel with atomic task claims",
              "Encrypted PII, OTP MFA, JWT refresh tokens, and admin controls",
            ].map((item) => (
              <div key={item} className="glass-panel p-5 text-sm leading-6 text-slate-600">
                {item}
              </div>
            ))}
          </div>
        </section>

        <section className="glass-panel p-6 md:p-8">
          <div className="mb-6 flex gap-2 rounded-full bg-slate-100 p-1">
            {["login", "register"].map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => {
                  setMode(tab);
                  setError("");
                  setMessage("");
                  setOtpState(null);
                }}
                className={`flex-1 rounded-full px-4 py-2 text-sm font-semibold capitalize ${
                  mode === tab ? "bg-white text-ink shadow-sm" : "text-slate-500"
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          {message ? <div className="mb-4 rounded-2xl bg-emerald-50 p-3 text-sm text-emerald-700">{message}</div> : null}
          {error ? <div className="mb-4 rounded-2xl bg-rose-50 p-3 text-sm text-rose-700">{error}</div> : null}

          {otpState ? (
            <form className="space-y-4" onSubmit={handleVerifyOtp}>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">One-time password</span>
                <input
                  value={otpCode}
                  onChange={(event) => setOtpCode(event.target.value)}
                  placeholder="123456"
                  maxLength={6}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 text-lg tracking-[0.35em] outline-none focus:border-accent"
                />
              </label>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-2xl bg-ink px-4 py-3 font-semibold text-white"
              >
                {submitting ? "Verifying..." : "Verify OTP"}
              </button>
            </form>
          ) : mode === "login" ? (
            <form className="space-y-4" onSubmit={handleLogin}>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">Email</span>
                <input
                  type="email"
                  required
                  value={loginForm.email}
                  onChange={(event) => setLoginForm((current) => ({ ...current, email: event.target.value }))}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-accent"
                />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">Password</span>
                <input
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(event) => setLoginForm((current) => ({ ...current, password: event.target.value }))}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-accent"
                />
              </label>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-2xl bg-ink px-4 py-3 font-semibold text-white"
              >
                {submitting ? "Sending OTP..." : "Login with OTP"}
              </button>
            </form>
          ) : (
            <form className="space-y-4" onSubmit={handleRegister}>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">Full name</span>
                <input
                  required
                  value={registerForm.full_name}
                  onChange={(event) => setRegisterForm((current) => ({ ...current, full_name: event.target.value }))}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-accent"
                />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">Email</span>
                <input
                  type="email"
                  required
                  value={registerForm.email}
                  onChange={(event) => setRegisterForm((current) => ({ ...current, email: event.target.value }))}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-accent"
                />
              </label>
              <label className="block">
                <span className="mb-2 block text-sm font-semibold text-slate-600">Password</span>
                <input
                  type="password"
                  required
                  value={registerForm.password}
                  onChange={(event) => setRegisterForm((current) => ({ ...current, password: event.target.value }))}
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none focus:border-accent"
                />
              </label>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-2xl bg-ink px-4 py-3 font-semibold text-white"
              >
                {submitting ? "Creating account..." : "Create account"}
              </button>
            </form>
          )}

          <div className="my-6 flex items-center gap-3 text-xs uppercase tracking-[0.24em] text-slate-400">
            <div className="h-px flex-1 bg-slate-200" />
            Bonus
            <div className="h-px flex-1 bg-slate-200" />
          </div>

          <GoogleLoginButton
            onCredential={signInWithGoogle}
            onError={handleGoogleError}
          />
        </section>
      </div>
    </div>
  );
}
