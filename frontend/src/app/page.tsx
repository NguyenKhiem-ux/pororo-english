"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import AdminDashboard from "@/features/admin/admin-dashboard";
import ConsultantDashboard from "@/features/consultant/consultant-dashboard";
import PortalDashboard from "@/features/portal/portal-dashboard";
import LoginScreen from "@/features/auth/login-screen";
import { apiRequest, ApiError } from "@/lib/api/admin-api";
import { loginSession, logoutSession, restoreSession, subscribeAuth } from "@/lib/api/auth-session";

type User = {
  id: string;
  full_name: string;
  email: string;
  role: string;
  status: string;
};

async function fetchProfile(accessToken: string): Promise<User> {
  return apiRequest<User>(accessToken, "/auth/me");
}

export default function Home() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [authReady, setAuthReady] = useState(false);
  const [restoreError, setRestoreError] = useState("");
  const [authRetry, setAuthRetry] = useState(0);
  const [authNotice, setAuthNotice] = useState("");
  const operation = useRef(0);
  const loggingOut = useRef(false);

  useEffect(() => {
    const current = ++operation.current;
    const unsubscribe = subscribeAuth((reason) => {
      operation.current += 1;
      setToken(""); setUser(null); setPassword("");
      setLoading(false); setRestoreError(""); setAuthNotice(""); setAuthReady(true);
      setMessage(reason === "expired" ? "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
        : reason === "disabled" ? "Tài khoản hiện không được phép truy cập. Vui lòng liên hệ Admin."
          : reason === "changed" ? "Phiên đăng nhập đã thay đổi ở tab khác. Vui lòng đăng nhập lại hoặc tải lại trang." : "");
    });
    void (async () => {
      try {
        const access = await restoreSession();
        if (current !== operation.current) return;
        if (!access) { setAuthReady(true); return; }
        const profile = await fetchProfile(access);
        if (current !== operation.current) return;
        setToken(access); setUser(profile); setPassword(""); setAuthReady(true);
      } catch (error) {
        if (current === operation.current) setRestoreError(error instanceof Error ? error.message : "Không thể kết nối máy chủ.");
      }
    })();
    return () => { unsubscribe(); operation.current += 1; };
  }, [authRetry]);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const current = ++operation.current;
    let issued = false;
    setLoading(true);
    setMessage("");

    try {
      const access = await loginSession(email, password);
      issued = true;
      const profile = await fetchProfile(access);
      if (current !== operation.current) return;
      setToken(access);
      setPassword("");
      setUser(profile);
    } catch (error) {
      if (current !== operation.current) return;
      if (issued && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500)) {
        setRestoreError(error instanceof Error ? error.message : "Không thể tải hồ sơ."); setAuthReady(false);
        return;
      }
      setToken("");
      setUser(null);
      setMessage(error instanceof ApiError && error.status === 401 ? "Email hoặc mật khẩu không đúng."
        : error instanceof Error ? error.message : "Lỗi kết nối");
    } finally {
      if (current === operation.current) setLoading(false);
    }
  }

  async function getProfile() {
    const current = operation.current;
    setLoading(true);
    try {
      const profile = await fetchProfile(token);
      if (current !== operation.current) return;
      setUser(profile);
      setMessage("Đã cập nhật thông tin tài khoản.");
    } catch (error) {
      if (current !== operation.current) return;
      setAuthNotice(error instanceof Error ? error.message : "Lỗi kết nối");
    } finally {
      if (current === operation.current) setLoading(false);
    }
  }

  async function logout() {
    if (loggingOut.current) return;
    const current = operation.current;
    loggingOut.current = true; setAuthNotice("");
    try {
      await logoutSession();
      const params = new URLSearchParams(window.location.search);
      params.delete("view");
      window.history.replaceState(null, "", `${window.location.pathname}${params.toString() ? `?${params}` : ""}`);
    } catch (error) {
      if (current === operation.current) setAuthNotice(error instanceof Error ? error.message : "Không thể đăng xuất; vui lòng thử lại.");
    } finally { loggingOut.current = false; }
  }

  if (!authReady) {
    return (
      <main className="grid min-h-svh place-items-center bg-[#D9F1F4] px-6 text-center text-[#064B60]">
        <div>
          {restoreError ? <><p role="alert" className="mb-4 text-red-800">{restoreError}</p><button type="button" className="rounded-lg bg-pororo-active px-4 py-2 text-white" onClick={() => { setRestoreError(""); setAuthRetry((value) => value + 1); }}>Thử lại kết nối</button></>
            : <><span className="mx-auto block h-10 w-10 animate-spin rounded-full border-4 border-[#087F90]/25 border-t-[#087F90]" aria-hidden="true" /><p className="mt-4 font-bold">Đang xác thực phiên đăng nhập...</p></>}
        </div>
      </main>
    );
  }

  if (!token || !user) {
    return (
      <LoginScreen
        email={email}
        password={password}
        loading={loading}
        message={message}
        onEmailChange={setEmail}
        onPasswordChange={setPassword}
        onSubmit={login}
      />
    );
  }

  if (user.role === "admin" && user.status === "active") {
    return (
      <>
      {authNotice && <p role="alert" className="fixed bottom-4 left-4 right-4 z-50 rounded-lg border border-pororo-border bg-white p-4 text-red-800">{authNotice}</p>}
      <AdminDashboard
        token={token}
        user={user}
        onLogout={logout}
      />
      </>
    );
  }

  if (user.role === "consultant" && user.status === "active") {
    return <>{authNotice && <p role="alert" className="fixed bottom-4 left-4 right-4 z-50 rounded-lg border border-pororo-border bg-white p-4 text-red-800">{authNotice}</p>}<ConsultantDashboard token={token} user={user} onLogout={logout} /></>;
  }

  if ((user.role === "teacher" || user.role === "student") && user.status === "active") {
    return <>{authNotice && <p role="alert" className="fixed bottom-4 left-4 right-4 z-50 rounded-lg border border-pororo-border bg-white p-4 text-red-800">{authNotice}</p>}<PortalDashboard token={token} user={user} onLogout={logout} /></>;
  }

  return (
    <main className="mx-auto w-full max-w-4xl space-y-6 p-6 text-[#173E51] sm:p-8">
      <section className="rounded-2xl border border-[#D6EAED] bg-white p-6">
        <p className="font-semibold text-[#087F90]">Đã đăng nhập</p>
        <h1 className="mt-2 text-2xl font-extrabold text-[#064B60]">{user.full_name}</h1>
        <p className="mt-1">{user.email} · {user.role}</p>
        <div className="mt-5 flex gap-3">
          <button type="button" onClick={getProfile} disabled={loading} className="rounded-lg bg-[#087F90] px-4 py-2 font-semibold text-white disabled:opacity-50">Cập nhật thông tin</button>
          <button type="button" onClick={logout} className="rounded-lg bg-[#24485B] px-4 py-2 font-semibold text-white">Đăng xuất</button>
        </div>
        {message && <p role="status" className="mt-4 rounded-lg bg-[#EAF8FA] p-3">{message}</p>}
      </section>
    </main>
  );
}
