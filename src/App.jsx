import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import './App.css';
import Homepage from './components/Homepage.jsx';
import Login from './components/Login.jsx';
import Contact from './components/Contact.jsx';
import ExecutiveDashboard from './components/ExecutiveDashboard.jsx';
import AdminDashboard from './components/AdminDashboard.jsx';
import { fetchCurrentUser, getAuthToken, logout as apiLogout, onUnauthorized, setAuthToken } from './api.js';

/* ============================================================
   THE VENTURE ORBITAL — application shell.

   There is no router: a single `page` string decides what renders.
   That string and the signed-in email are persisted so a refresh
   keeps the user where they were, and the stored session is
   revalidated against the API before a dashboard is shown.
   ============================================================ */

const PAGE_KEY = 'co.page';
const EMAIL_KEY = 'co.userEmail';
const NAME_KEY = 'co.userName';
const ROLE_KEY = 'co.userRole';
const EXEC_TAB_KEY = 'co.execTab';
const ADMIN_TAB_KEY = 'co.adminTab';
const VALID_PAGES = new Set(['home', 'contact', 'login', 'dashboard', 'admin-dashboard']);
const PAGE_PATHS = {
  home: '/',
  contact: '/#contact',
  login: '/login',
  dashboard: '/dashboard',
  'admin-dashboard': '/admin-dashboard',
};
const PATH_TO_PAGE = {
  '/login': 'login',
  '/dashboard': 'dashboard',
  '/admin-dashboard': 'admin-dashboard',
};

function readOAuthCallback() {
  try {
    const raw = window.location.hash.replace(/^#/, '');
    if (!raw) return null;
    const params = new URLSearchParams(raw);
    const token = params.get('oauth_token');
    const error = params.get('oauth_error');
    if (!token && !error) return null;

    const email = (params.get('oauth_email') || '').trim().toLowerCase();
    const role = params.get('oauth_role') || 'client';
    const name = (params.get('oauth_name') || '').trim();
    if (token) {
      setAuthToken(token);
      if (email) localStorage.setItem(EMAIL_KEY, email);
      if (name) localStorage.setItem(NAME_KEY, name);
      else localStorage.removeItem(NAME_KEY);
      localStorage.setItem(ROLE_KEY, role === 'admin' ? 'admin' : 'client');
      localStorage.setItem(PAGE_KEY, role === 'admin' ? 'admin-dashboard' : 'dashboard');
    } else if (error) {
      localStorage.setItem(PAGE_KEY, 'login');
    }
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
    return { token, email, role, name, error };
  } catch { return null; }
}

const INITIAL_OAUTH = readOAuthCallback();

function isContactUrl() {
  try {
    return window.location.hash === '#contact' || window.location.pathname === '/contact';
  } catch { return false; }
}

function readStoredPage() {
  if (INITIAL_OAUTH?.token) {
    return INITIAL_OAUTH.role === 'admin' ? 'admin-dashboard' : 'dashboard';
  }
  if (INITIAL_OAUTH?.error) return 'login';
  if (isContactUrl()) return 'home';
  try {
    const path = window.location.pathname.replace(/\/+$/, '') || '/';
    const fromPath = PATH_TO_PAGE[path];
    if (fromPath) {
      if ((fromPath === 'dashboard' || fromPath === 'admin-dashboard') && !getAuthToken()) {
        return 'login';
      }
      if (fromPath === 'login' && getAuthToken()) {
        const storedRole = localStorage.getItem(ROLE_KEY);
        return storedRole === 'admin' ? 'admin-dashboard' : 'dashboard';
      }
      return fromPath;
    }
    const stored = localStorage.getItem(PAGE_KEY);
    if (VALID_PAGES.has(stored)) {
      if ((stored === 'dashboard' || stored === 'admin-dashboard') && !getAuthToken()) {
        return 'login';
      }
      return stored;
    }
    return 'home';
  } catch { return 'home'; }
}

function readStoredEmail() {
  if (INITIAL_OAUTH?.email) return INITIAL_OAUTH.email;
  try { return localStorage.getItem(EMAIL_KEY) || ''; } catch { return ''; }
}

function readStoredName() {
  if (INITIAL_OAUTH?.name) return INITIAL_OAUTH.name;
  try { return localStorage.getItem(NAME_KEY) || ''; } catch { return ''; }
}

function readStoredRole() {
  if (INITIAL_OAUTH?.role) return INITIAL_OAUTH.role === 'admin' ? 'admin' : 'client';
  try {
    const r = localStorage.getItem(ROLE_KEY);
    return r === 'admin' ? 'admin' : r === 'client' ? 'client' : '';
  } catch { return ''; }
}

/** Shared page transition. */
const fade = {
  initial: { opacity: 0 },
  animate: { opacity: 1 },
  exit: { opacity: 0 },
  transition: { duration: 0.4 },
};

function App() {
  const [page, setPageState] = useState(readStoredPage);
  const [userEmail, setUserEmailState] = useState(readStoredEmail);
  const [userName, setUserNameState] = useState(readStoredName);
  const [userRole, setUserRoleState] = useState(readStoredRole);
  const [isLoggedIn, setIsLoggedIn] = useState(() => Boolean(getAuthToken()));

  /* Wrap the setters so every navigation and login/logout persists. Never
     write from useEffect: React strict-mode double-mounts would clobber the
     stored value with the initial default on remount. */
  const setPage = React.useCallback((next) => {
    setPageState(next);
    try {
      if (next === 'home') localStorage.removeItem(PAGE_KEY);
      else localStorage.setItem(PAGE_KEY, next);
      const nextUrl = PAGE_PATHS[next] || '/';
      if (window.location.pathname + window.location.hash !== nextUrl) {
        window.history.replaceState(null, '', nextUrl);
      }
    } catch { /* storage disabled — in-memory only */ }
  }, []);

  const setUserEmail = React.useCallback((next) => {
    setUserEmailState(next || '');
    try {
      if (next) localStorage.setItem(EMAIL_KEY, next);
      else localStorage.removeItem(EMAIL_KEY);
    } catch { /* ignore */ }
  }, []);

  const setUserName = React.useCallback((next) => {
    setUserNameState(next || '');
    try {
      if (next) localStorage.setItem(NAME_KEY, next);
      else localStorage.removeItem(NAME_KEY);
    } catch { /* ignore */ }
  }, []);

  const setUserRole = React.useCallback((next) => {
    const normalized = next === 'admin' ? 'admin' : next ? 'client' : '';
    setUserRoleState(normalized);
    try {
      if (normalized) localStorage.setItem(ROLE_KEY, normalized);
      else localStorage.removeItem(ROLE_KEY);
    } catch { /* ignore */ }
  }, []);

  /* Whenever a session token exists, keep the user's email, name, and role
     synced with the backend — never log out on home/contact/network glitches. */
  React.useEffect(() => {
    const hasToken = Boolean(getAuthToken());
    if (!hasToken) {
      setIsLoggedIn(false);
      return undefined;
    }
    setIsLoggedIn(true);
    let cancelled = false;
    fetchCurrentUser()
      .then((data) => {
        if (cancelled) return;
        if (data?.user?.email) setUserEmail(data.user.email);
        if (data?.user?.fullName) setUserName(data.user.fullName);
        if (data?.user?.role) setUserRole(data.user.role);
        setIsLoggedIn(true);
      })
      .catch((err) => {
        // Only a real 401 invalidates the session; network errors leave it intact.
        if (!cancelled && err?.status === 401) {
          setIsLoggedIn(false);
          setUserRole('');
          if (page === 'dashboard' || page === 'admin-dashboard') setPage('login');
        }
      });
    return () => { cancelled = true; };
  }, [page, setPage, setUserEmail, setUserName, setUserRole]);

  // Any 401 mid-session (an expired token) returns the user to the login screen.
  React.useEffect(() => onUnauthorized(() => {
    setIsLoggedIn(false);
    setUserRole('');
    setPage('login');
  }), [setPage, setUserRole]);

  // If opened with #contact or /contact, scroll straight to the Home page Contact section;
  // otherwise keep the browser URL aligned with the current active page.
  React.useEffect(() => {
    if (page === 'home' && isContactUrl()) {
      requestAnimationFrame(() => {
        document.getElementById('contact')?.scrollIntoView({ behavior: 'smooth' });
      });
      return;
    }
    try {
      const target = PAGE_PATHS[page];
      if (target && page !== 'home' && window.location.pathname !== target) {
        window.history.replaceState(null, '', target);
      }
    } catch { /* ignore */ }
  }, [page]);

  const signOut = () => {
    apiLogout();
    setIsLoggedIn(false);
    setUserEmail('');
    setUserName('');
    setUserRole('');
    try {
      localStorage.removeItem(EXEC_TAB_KEY);
      localStorage.removeItem(ADMIN_TAB_KEY);
    } catch { /* ignore */ }
    setPage('home');
  };

  const goToDashboard = React.useCallback(() => {
    if (!getAuthToken()) {
      setPage('login');
      return;
    }
    setPage(userRole === 'admin' ? 'admin-dashboard' : 'dashboard');
  }, [setPage, userRole]);

  const goToPortal = React.useCallback(() => {
    if (getAuthToken()) {
      setPage(userRole === 'admin' ? 'admin-dashboard' : 'dashboard');
    } else {
      setPage('login');
    }
  }, [setPage, userRole]);

  // ---- Page routing ----
  if (page === 'home') {
    return (
      <AnimatePresence mode="wait">
        <motion.div key="home" {...fade}>
          <Homepage
            onEnter={goToPortal}
            onLogin={goToPortal}
            isLoggedIn={isLoggedIn}
            onDashboard={goToDashboard}
            onLogout={signOut}
          />
        </motion.div>
      </AnimatePresence>
    );
  }

  if (page === 'contact') {
    return (
      <AnimatePresence mode="wait">
        <motion.div key="contact" {...fade}>
          <Contact
            onBack={() => setPage('home')}
            isLoggedIn={isLoggedIn}
            onDashboard={goToDashboard}
            onLogout={signOut}
          />
        </motion.div>
      </AnimatePresence>
    );
  }

  if (page === 'login') {
    return (
      <AnimatePresence mode="wait">
        <motion.div key="login" {...fade}>
          <Login
            initialError={INITIAL_OAUTH?.error || ''}
            onLogin={(role, email, name) => {
              const normalizedRole = role === 'admin' ? 'admin' : 'client';
              setIsLoggedIn(true);
              setUserEmail(email || '');
              setUserName(name || '');
              setUserRole(normalizedRole);
              setPage(normalizedRole === 'admin' ? 'admin-dashboard' : 'dashboard');
            }}
            onBack={() => setPage('home')}
          />
        </motion.div>
      </AnimatePresence>
    );
  }

  if (page === 'admin-dashboard') {
    return (
      <AnimatePresence mode="wait">
        <motion.div key="admin-dashboard" {...fade}>
          <AdminDashboard onLogout={signOut} onGoHome={() => setPage('home')} />
        </motion.div>
      </AnimatePresence>
    );
  }

  return (
    <AnimatePresence mode="wait">
      <motion.div key="dashboard" {...fade}>
        <ExecutiveDashboard
          onLogout={signOut}
          onGoHome={() => setPage('home')}
          userEmail={userEmail}
          userName={userName}
        />
      </motion.div>
    </AnimatePresence>
  );
}

export default App;
