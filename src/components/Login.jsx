import React, { useState } from "react";
import { forgotPassword as apiForgotPassword, getGoogleLoginUrl, getGoogleOAuthConfig, login as apiLogin, register as apiRegister } from "../api.js";
import { ArrowLeft, Eye, EyeOff, ShieldCheck, UserCheck, Sparkles, X } from "lucide-react";

/* Credentials are verified by the API against hashed passwords — there is no
   password in this file any more. The seeded development accounts are
   admin@ventureorbital.com and founder@ventureorbital.com; change them before this is
   exposed to anything real. */

export default function Login({ onLogin, onBack, initialError = "" }) {
  // isAdmin: false -> Executive Sign in, true -> Admin Sign in (Triggers 3D Card Flip)
  const [isAdmin, setIsAdmin] = useState(false);

  // isSignUp: inside Executive Sign in card, toggle for users without account
  const [isSignUp, setIsSignUp] = useState(false);

  const [showPassword, setShowPassword] = useState(false);
  const [agreedToTerms, setAgreedToTerms] = useState(false);

  // Form states
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(initialError);
  const [notice, setNotice] = useState("");
  const [showTermsModal, setShowTermsModal] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [oauthLoading, setOauthLoading] = useState(false);

  const handleForgotPassword = async (e) => {
    e.preventDefault();
    setError("");
    setNotice("");
    const targetEmail = email.trim().toLowerCase();
    if (!targetEmail || !targetEmail.includes("@")) {
      setError("Enter your client email above first, then click Forgot? to recover access.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiForgotPassword(targetEmail);
      setNotice(res?.message || "Recovery instructions processed. Check your inbox or sign in with Google.");
    } catch (err) {
      setError(
        err?.name === "ApiUnavailable"
          ? "Cannot reach the server. Start the backend or contact dywebixtechnologies@gmail.com."
          : err?.message || "Could not process password recovery."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleGoogleSignIn = async () => {
    setOauthLoading(true);
    setError("");
    try {
      const cfg = await getGoogleOAuthConfig();
      if (!cfg?.enabled) {
        setError(
          `Google OAuth is not configured yet. Add GOOGLE_CLIENT_ID & GOOGLE_CLIENT_SECRET in server_python/.env (Redirect URI: ${cfg?.redirectUri || "http://localhost:8000/api/auth/google/callback"}).`
        );
        setOauthLoading(false);
        return;
      }
      window.location.assign(getGoogleLoginUrl());
    } catch (err) {
      setError(
        err?.name === "ApiUnavailable"
          ? "Cannot reach the server. Start the backend and try again."
          : err?.message || "Could not start Google sign-in."
      );
      setOauthLoading(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isAdmin && isSignUp && !agreedToTerms) {
      setError("Please agree to the Terms & Privacy Policy to proceed.");
      return;
    }

    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const data = !isAdmin && isSignUp
        ? await apiRegister(fullName.trim(), email.trim(), password)
        : await apiLogin(email.trim(), password, isAdmin ? "admin" : "client");
      const role = data?.user?.role === "admin" ? "admin" : "executive";
      if (onLogin) onLogin(role, data?.user?.email || email.trim().toLowerCase(), data?.user?.fullName || fullName.trim());
    } catch (err) {
      setError(
        err?.name === "ApiUnavailable"
          ? "Cannot reach the server. Start the backend and try again."
          : err?.message || (isSignUp ? "Could not create account. Check your details." : "Sign in failed. Check your email and password.")
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className={`relative min-h-screen h-screen w-full flex flex-col justify-between items-center p-4 sm:p-6 overflow-hidden selection:bg-[#D4AF37] selection:text-[#0B1B36] transition-colors duration-700 ${
        isAdmin ? "bg-[#FBFCFE] text-[#0B1B36]" : "bg-[#0B1B36] text-[#FBFCFE]"
      }`}
    >
      {/* Soft Ambient Radial Background Glow */}
      <div
        className={`pointer-events-none absolute inset-0 transition-opacity duration-700 ${
          isAdmin
            ? "bg-[radial-gradient(circle_at_50%_50%,rgba(11,27,54,0.08)_0%,transparent_65%)]"
            : "bg-[radial-gradient(circle_at_50%_50%,rgba(212,175,55,0.15)_0%,transparent_65%)]"
        }`}
      />

      {/* Top Navigation Header */}
      <header className="relative z-10 w-full max-w-4xl flex items-center justify-between">
        <button
          onClick={onBack}
          type="button"
          className={`group flex items-center gap-1.5 text-xs font-bold transition-all cursor-pointer px-3.5 py-1.5 rounded-full border shadow-xs ${
            isAdmin
              ? "bg-[#FBFCFE] hover:bg-[#EDF2F9] text-[#0B1B36] border-[#0B1B36]/30"
              : "bg-[#050E1D] hover:bg-[#050E1D]/80 text-[#F5D77F] border-[#D4AF37]/30"
          }`}
        >
          <ArrowLeft size={14} className="group-hover:-translate-x-0.5 transition" />
          <span>Home</span>
        </button>

        <div className="cursor-pointer" onClick={onBack}>
          <span
            className={`font-mono text-xs font-extrabold uppercase tracking-[0.2em] transition-colors ${
              isAdmin ? "text-[#0B1B36]" : "text-[#F5D77F]"
            }`}
          >
            Venture Orbital
          </span>
        </div>
      </header>

      {/* Centered Main Container */}
      <main className="relative z-10 w-full max-w-[370px] my-auto flex flex-col items-center justify-center">
        
        {/* Toggle Switcher: ONLY 2 OPTIONS (Sign in vs Admin Sign in) */}
        <div
          className={`relative mb-6 flex items-center justify-center gap-5 select-none px-4 py-2 rounded-full border shadow-md transition-colors duration-700 ${
            isAdmin
              ? "bg-[#FBFCFE]/90 border-[#0B1B36]/40 text-[#0B1B36]"
              : "bg-[#050E1D]/80 border-[#D4AF37]/40 text-[#FBFCFE]"
          }`}
        >
          <span
            onClick={() => { setIsAdmin(false); setError(""); }}
            className={`text-xs font-bold cursor-pointer transition-colors ${
              !isAdmin
                ? "text-[#F5D77F]"
                : "text-[#0B1B36]/60 hover:text-[#0B1B36]"
            }`}
          >
            Sign in
          </span>

          <label className="relative inline-flex items-center cursor-pointer">
            <input
              type="checkbox"
              checked={isAdmin}
              onChange={(e) => { setIsAdmin(e.target.checked); setError(""); }}
              className="sr-only peer"
            />
            <div
              className={`w-10 h-5.5 rounded-full border peer transition-colors relative ${
                isAdmin
                  ? "bg-[#FBFCFE] border-[#0B1B36]/60"
                  : "bg-[#0B1B36] border-[#D4AF37]/60"
              }`}
            >
              <div
                className={`absolute top-[2px] left-[2px] w-4 h-4 rounded-full transition-transform duration-500 ${
                  isAdmin
                    ? "translate-x-[18px] bg-[#0B1B36]"
                    : "translate-x-0 bg-[#F5D77F]"
                }`}
              />
            </div>
          </label>

          <span
            onClick={() => { setIsAdmin(true); setError(""); }}
            className={`text-xs font-bold cursor-pointer transition-colors ${
              isAdmin
                ? "text-[#0B1B36]"
                : "text-[#FBFCFE]/60 hover:text-[#FBFCFE]"
            }`}
          >
            Admin Sign in
          </span>
        </div>

        {/* 3D FLIP CARD CONTAINER */}
        <div className="w-full h-[535px] [perspective:1000px]">
          <div
            className={`relative w-full h-full transition-transform duration-700 [transform-style:preserve-3d] ${
              isAdmin ? "[transform:rotateY(180deg)]" : ""
            }`}
          >
            
            {/* ============================================================ */}
            {/* FRONT FACE: SIGN IN (Executive Profile) — CARD COLOUR = IVORY */}
            {/* ============================================================ */}
            <div className="absolute inset-0 w-full h-full [backface-visibility:hidden] bg-[#FBFCFE] text-[#0B1B36] rounded-3xl border border-[#D4AF37] p-6 shadow-2xl flex flex-col justify-between items-center text-center overflow-y-auto">
              
              {/* Card Header */}
              <div className="space-y-1 w-full">
                <div className="inline-flex items-center gap-1 text-[0.68rem] font-bold text-[#B8860B] uppercase font-mono tracking-wider">
                  {isSignUp ? <Sparkles size={13} /> : <UserCheck size={13} />}
                  <span>{isSignUp ? "New Account" : "Executive Profile"}</span>
                </div>
                <h2 className="font-serif italic text-2xl sm:text-3xl font-extrabold text-[#0B1B36]">
                  {isSignUp ? "Sign up" : "Sign in"}
                </h2>
                <p className="text-[0.72rem] text-[#3D5A80] font-medium">
                  {isSignUp
                    ? "Start your intelligence journey"
                    : "Welcome back to Venture Orbital"}
                </p>
              </div>

              {/* Form */}
              <form onSubmit={handleSubmit} className="w-full space-y-3.5 my-auto">
                {isSignUp && (
                  <div className="space-y-1 text-left">
                    <label className="font-mono text-[0.65rem] uppercase font-bold text-[#B8860B] tracking-wider">
                      Full Name
                    </label>
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="John Doe"
                      className="w-full rounded-xl border border-[#D4AF37]/60 bg-[#FBFCFE] px-3.5 py-2 text-xs text-[#0B1B36] placeholder-[#3D5A80]/45 focus:border-[#0B1B36] focus:outline-none transition shadow-xs"
                    />
                  </div>
                )}

                <div className="space-y-1 text-left">
                  <label className="font-mono text-[0.65rem] uppercase font-bold text-[#B8860B] tracking-wider">
                    Email
                  </label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@company.com"
                    className="w-full rounded-xl border border-[#D4AF37]/60 bg-[#FBFCFE] px-3.5 py-2.5 text-xs text-[#0B1B36] placeholder-[#3D5A80]/45 focus:border-[#0B1B36] focus:outline-none transition shadow-xs"
                  />
                </div>

                <div className="space-y-1 text-left">
                  <div className="flex items-center justify-between">
                    <label className="font-mono text-[0.65rem] uppercase font-bold text-[#B8860B] tracking-wider">
                      Password
                    </label>
                    {!isSignUp && (
                      <button
                        type="button"
                        onClick={handleForgotPassword}
                        className="text-[0.65rem] font-bold text-[#2E4E8F] hover:underline cursor-pointer"
                      >
                        Forgot?
                      </button>
                    )}
                  </div>
                  <div className="relative">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full rounded-xl border border-[#D4AF37]/60 bg-[#FBFCFE] px-3.5 py-2.5 pr-8 text-xs text-[#0B1B36] placeholder-[#3D5A80]/45 focus:border-[#0B1B36] focus:outline-none transition shadow-xs"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#3D5A80]/60 hover:text-[#0B1B36] transition cursor-pointer"
                    >
                      {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  </div>
                </div>

                {isSignUp && (
                  <div className="flex items-center gap-2 pt-0.5 text-left">
                    <input
                      type="checkbox"
                      id="terms"
                      checked={agreedToTerms}
                      onChange={(e) => setAgreedToTerms(e.target.checked)}
                      className="h-3 w-3 rounded border-[#D4AF37] text-[#0B1B36] focus:ring-[#0B1B36] cursor-pointer"
                    />
                    <label
                      htmlFor="terms"
                      className="text-[0.68rem] text-[#0B1B36] cursor-pointer font-medium"
                    >
                      I agree to the{" "}
                      <button
                        type="button"
                        onClick={() => setShowTermsModal(true)}
                        className="text-[#2E4E8F] underline font-bold cursor-pointer"
                      >
                        Terms & Privacy
                      </button>
                    </label>
                  </div>
                )}

                {notice && !isAdmin && (
                  <p className="text-[0.68rem] font-semibold text-[#0B1B36] bg-[#FAF5E6] border border-[#D4AF37] rounded-xl px-3 py-2 text-left">
                    {notice}
                  </p>
                )}

                {error && !isAdmin && (
                  <p className="text-[0.7rem] font-bold text-[#B3261E] bg-[#FDECEA] border border-[#B3261E]/30 rounded-xl px-3 py-2">
                    {error}
                  </p>
                )}

                <button
                  type="submit"
                  disabled={submitting || oauthLoading}
                  className="w-full rounded-full border border-[#D4AF37] bg-[#0B1B36] hover:bg-[#16294D] active:scale-[0.98] py-2.5 text-xs font-bold text-[#F5D77F] shadow-md transition cursor-pointer mt-1 disabled:opacity-60"
                >
                  {submitting ? "Signing in…" : isSignUp ? "Sign up & Create Account" : "Sign in"}
                </button>

                {/* Google OAuth Divider & Button for real clients */}
                <div className="relative flex items-center py-0.5">
                  <div className="flex-grow border-t border-[#D4AF37]/30" />
                  <span className="mx-2.5 text-[0.62rem] font-mono uppercase tracking-wider text-[#3D5A80]">
                    or
                  </span>
                  <div className="flex-grow border-t border-[#D4AF37]/30" />
                </div>

                <button
                  type="button"
                  onClick={handleGoogleSignIn}
                  disabled={submitting || oauthLoading}
                  className="w-full inline-flex items-center justify-center gap-2.5 rounded-full border border-[#0B1B36]/25 bg-white hover:bg-[#EDF2F9] active:scale-[0.98] py-2.5 text-xs font-bold text-[#0B1B36] shadow-xs transition cursor-pointer disabled:opacity-60"
                >
                  <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
                    <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z" />
                    <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z" />
                    <path fill="#FBBC05" d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z" />
                    <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z" />
                  </svg>
                  <span>{oauthLoading ? "Redirecting to Google…" : "Continue with Google"}</span>
                </button>
              </form>

              {/* Bottom Sign up / Sign in link */}
              <div className="text-[0.7rem] text-[#3D5A80] font-medium pt-2">
                {isSignUp ? (
                  <>
                    Already have an account?{" "}
                    <button
                      type="button"
                      onClick={() => { setIsSignUp(false); setError(""); }}
                      className="font-bold text-[#2E4E8F] hover:underline cursor-pointer"
                    >
                      Sign in
                    </button>
                  </>
                ) : (
                  <>
                    Need an account?{" "}
                    <button
                      type="button"
                      onClick={() => { setIsSignUp(true); setError(""); }}
                      className="font-bold text-[#2E4E8F] hover:underline cursor-pointer"
                    >
                      Sign up
                    </button>
                  </>
                )}
              </div>
            </div>

            {/* ============================================================ */}
            {/* BACK FACE: ADMIN SIGN IN — CARD COLOUR = MAROON              */}
            {/* ============================================================ */}
            <div className="absolute inset-0 w-full h-full [backface-visibility:hidden] [transform:rotateY(180deg)] bg-[#0B1B36] text-[#FBFCFE] rounded-3xl border border-[#D4AF37] p-6 shadow-2xl flex flex-col justify-between items-center text-center">
              
              {/* Card Header */}
              <div className="space-y-1 w-full">
                <div className="inline-flex items-center gap-1 text-[0.68rem] font-bold text-[#F5D77F] uppercase font-mono tracking-wider bg-[#050E1D] px-2.5 py-0.5 rounded-full border border-[#D4AF37]/40">
                  <ShieldCheck size={13} className="text-[#D4AF37]" />
                  <span>System Governance</span>
                </div>
                <h2 className="font-serif italic text-2xl sm:text-3xl font-extrabold text-[#FBFCFE]">
                  Admin Sign in
                </h2>
                <p className="text-[0.72rem] text-[#F5D77F]/80 font-medium">
                  Master Control & Governance Portal
                </p>
              </div>

              {/* Form */}
              <form onSubmit={handleSubmit} className="w-full space-y-3 my-auto">
                <div className="space-y-1 text-left">
                  <label className="font-mono text-[0.65rem] uppercase font-bold text-[#F5D77F] tracking-wider">
                    Admin Email / ID
                  </label>
                  <input
                    type="text"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="ventureorbital.com"
                    className="w-full rounded-xl border border-[#D4AF37]/50 bg-[#050E1D] px-3.5 py-2 text-xs text-[#FBFCFE] placeholder-[#F5D77F]/40 focus:border-[#D4AF37] focus:outline-none transition shadow-xs font-sans"
                  />
                </div>

                <div className="space-y-1 text-left">
                  <label className="font-mono text-[0.65rem] uppercase font-bold text-[#F5D77F] tracking-wider">
                    Master Password
                  </label>
                  <div className="relative">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full rounded-xl border border-[#D4AF37]/50 bg-[#050E1D] px-3.5 py-2 pr-8 text-xs text-[#FBFCFE] placeholder-[#F5D77F]/40 focus:border-[#D4AF37] focus:outline-none transition shadow-xs font-sans"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#F5D77F]/60 hover:text-[#FBFCFE] transition cursor-pointer"
                    >
                      {showPassword ? <EyeOff size={14} /> : <Eye size={14} />}
                    </button>
                  </div>
                </div>

                {error && isAdmin && (
                  <p className="text-[0.7rem] font-bold text-[#FFB4A9] bg-[#16294D] border border-[#FFB4A9]/40 rounded-xl px-3 py-2">
                    {error}
                  </p>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full rounded-full border border-[#F5D77F] bg-gradient-to-r from-[#D4AF37] to-[#C89B3C] hover:from-[#E6C260] hover:to-[#D4AF37] active:scale-[0.98] py-2.5 text-xs font-extrabold text-[#0B1B36] shadow-lg transition cursor-pointer mt-1 disabled:opacity-60"
                >
                  {submitting ? "Authenticating…" : "Authenticate Admin"}
                </button>
              </form>

              {/* Bottom Switch Link */}
              <div className="text-[0.7rem] text-[#F5D77F]/80 font-medium pt-2">
                Need Executive Access?{" "}
                <button
                  type="button"
                  onClick={() => { setIsAdmin(false); setError(""); }}
                  className="font-bold text-[#F5D77F] hover:underline cursor-pointer"
                >
                  Sign in
                </button>
              </div>
            </div>

          </div>
        </div>

      </main>

      {/* Footer */}
      <footer className="relative z-10 py-2 text-center text-[0.68rem] font-mono transition-colors duration-700">
        <span className={isAdmin ? "text-[#0B1B36]/75" : "text-[#F5D77F]/75"}>
          © 2026 Venture Orbital · Executive &amp; System Governance
        </span>
      </footer>

      {showTermsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#081428]/70 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border border-[#D4AF37] bg-[#FBFCFE] p-6 text-[#0B1B36] shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-[#D4AF37]/30 pb-3">
              <h3 className="font-serif text-lg font-bold text-[#0B1B36]">Terms &amp; Privacy Policy</h3>
              <button
                type="button"
                onClick={() => setShowTermsModal(false)}
                className="rounded-lg p-1 text-[#3D5A80] hover:bg-[#EDF2F9] cursor-pointer"
                aria-label="Close Terms"
              >
                <X size={16} />
              </button>
            </div>
            <div className="space-y-2.5 text-xs text-[#3D5A80] leading-relaxed">
              <p><strong>Data Isolation:</strong> Your venture intakes, uploaded documents, and query threads are scoped exclusively to your authenticated email account.</p>
              <p><strong>Evaluation Reports:</strong> Automated module scores and AI recommendations support — and never replace — final human administrator review.</p>
              <p><strong>Email Delivery:</strong> Preliminary intake scoring and approved strategy reports are emailed solely to your registered address. Contact dywebixtechnologies@gmail.com for data removal.</p>
            </div>
            <button
              type="button"
              onClick={() => { setAgreedToTerms(true); setShowTermsModal(false); }}
              className="w-full rounded-full bg-[#0B1B36] py-2.5 text-xs font-bold text-[#F5D77F] hover:bg-[#16294D] transition cursor-pointer"
            >
              Accept &amp; Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
