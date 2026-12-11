"use client";

import Image from "next/image";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import BrandLogo from "@/components/shared/brand-logo";

type LoginScreenProps = {
  email: string;
  password: string;
  loading: boolean;
  message: string;
  onEmailChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

type RegisterForm = {
  full_name: string;
  email: string;
  password: string;
  phone: string;
  role: "student" | "teacher" | "consultant";
};

const inputClass =
  "h-14 w-full rounded-[10px] !border !border-[#CCD9E4] bg-white px-4 !text-[#24485B] outline-none transition placeholder:text-[#6B8290] focus:!border-[#087F90] focus:ring-2 focus:ring-[#087F90]/15 sm:h-[58px]";

function FieldLabel({ icon, children, htmlFor }: { icon: ReactNode; children: ReactNode; htmlFor: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-2.5 flex items-center gap-2.5 text-[16px] font-bold text-[#073F55] sm:text-[17px]">
      {icon}
      {children}
    </label>
  );
}

function MailIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-5 w-5 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3 7 9 6 9-6" />
    </svg>
  );
}

function LockIcon() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-5 w-5 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="5" y="10" width="14" height="11" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </svg>
  );
}

function EyeIcon({ hidden }: { hidden: boolean }) {
  return hidden ? (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 3 21 21" />
      <path d="M10.6 10.7a2 2 0 0 0 2.7 2.7" />
      <path d="M9.9 4.2A10.8 10.8 0 0 1 12 4c5 0 8.7 4.3 9.5 6.1a4 4 0 0 1 0 3.8 13 13 0 0 1-2.1 3" />
      <path d="M6.2 6.3A13.7 13.7 0 0 0 2.5 10a4 4 0 0 0 0 4C3.3 15.7 7 20 12 20a10.8 10.8 0 0 0 3-.4" />
    </svg>
  ) : (
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6 stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2.5 10.1a4 4 0 0 0 0 3.8C3.3 15.7 7 20 12 20s8.7-4.3 9.5-6.1a4 4 0 0 0 0-3.8C20.7 8.3 17 4 12 4S3.3 8.3 2.5 10.1Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function AuthLayout({ children, resetKey }: { children: ReactNode; resetKey: string }) {
  const formPanelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (formPanelRef.current) formPanelRef.current.scrollTop = 0;
    window.scrollTo(0, 0);
  }, [resetKey]);

  return (
    <main className="min-h-svh w-full overflow-x-hidden bg-white lg:flex lg:h-svh lg:overflow-hidden">
      <section className="relative hidden overflow-hidden bg-[#D9F1F4] lg:block lg:h-svh lg:w-[56%] lg:shrink-0" aria-label="Minh họa học tập Pororo English">
        <Image
          src="/images/login-illustration1.png"
          alt="Không gian học tiếng Anh với sách, máy tính và dụng cụ học tập"
          fill
          priority
          sizes="(min-width: 1024px) 56vw, 0px"
          className="object-cover object-top"
        />
      </section>
      <section ref={formPanelRef} className="flex min-h-svh w-full flex-col overflow-x-hidden bg-white px-6 sm:px-10 lg:h-svh lg:min-h-0 lg:w-[44%] lg:overflow-y-auto lg:px-12 xl:px-14 2xl:px-20">
        <div className="my-auto w-full max-w-[500px] self-center py-8 sm:py-10">{children}</div>
      </section>
    </main>
  );
}

function BrandHeader({ title, description }: { title: string; description: string }) {
  return (
    <header className="mb-8 text-center sm:mb-9">
      <BrandLogo className="mx-auto mb-8 w-[260px] sm:mb-9 sm:w-[315px]" />
      <h1 className="text-[clamp(2rem,3.2vw,2.75rem)] font-extrabold leading-tight tracking-[-0.035em] text-[#064B60]">{title}</h1>
      <p className="mt-3 text-[16px] text-[#24485B] sm:text-[18px]">{description}</p>
    </header>
  );
}

export default function LoginScreen({
  email,
  password,
  loading,
  message,
  onEmailChange,
  onPasswordChange,
  onSubmit,
}: LoginScreenProps) {
  const [showPassword, setShowPassword] = useState(false);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [registerLoading, setRegisterLoading] = useState(false);
  const [registerMessage, setRegisterMessage] = useState("");
  const [registerForm, setRegisterForm] = useState<RegisterForm>({
    full_name: "",
    email: "",
    password: "",
    phone: "",
    role: "student",
  });

  async function register(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRegisterLoading(true);
    setRegisterMessage("");
    try {
      const response = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...registerForm, phone: registerForm.phone || null }),
      });
      const data = await response.json().catch(() => null);
      if (!response.ok) {
        const detail = data?.detail;
        const detailText = Array.isArray(detail)
          ? detail.map((item: { msg?: string }) => item.msg).filter(Boolean).join("; ")
          : detail;
        throw new Error(detailText || "Không thể đăng ký tài khoản.");
      }
      onEmailChange(registerForm.email);
      onPasswordChange("");
      setRegisterForm({ full_name: "", email: "", password: "", phone: "", role: "student" });
      setMode("login");
      setRegisterMessage(
        data.status === "active"
          ? "Đăng ký thành công. Bạn có thể đăng nhập ngay."
          : "Đăng ký thành công. Tài khoản đang chờ Admin phê duyệt."
      );
    } catch (error) {
      setRegisterMessage(error instanceof Error ? error.message : "Lỗi kết nối.");
    } finally {
      setRegisterLoading(false);
    }
  }

  if (mode === "register") {
    return (
      <AuthLayout resetKey={mode}>
        <BrandHeader title="Tạo tài khoản" description="Đăng ký để bắt đầu học cùng Pororo English" />
        <form onSubmit={register} className="space-y-4">
          <div>
            <label htmlFor="register-name" className="mb-2 block font-bold text-[#073F55]">Họ và tên</label>
            <input id="register-name" autoComplete="name" required minLength={2} maxLength={150} value={registerForm.full_name} onChange={(event) => setRegisterForm({ ...registerForm, full_name: event.target.value })} className={inputClass} placeholder="Nhập họ và tên" />
          </div>
          <div>
            <label htmlFor="register-email" className="mb-2 block font-bold text-[#073F55]">Email</label>
            <input id="register-email" type="email" autoComplete="email" required value={registerForm.email} onChange={(event) => setRegisterForm({ ...registerForm, email: event.target.value })} className={inputClass} placeholder="Nhập email của bạn" />
          </div>
          <div>
            <label htmlFor="register-password" className="mb-2 block font-bold text-[#073F55]">Mật khẩu</label>
            <input id="register-password" type="password" autoComplete="new-password" required minLength={8} maxLength={128} value={registerForm.password} onChange={(event) => setRegisterForm({ ...registerForm, password: event.target.value })} className={inputClass} placeholder="Tối thiểu 8 ký tự" />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="register-phone" className="mb-2 block font-bold text-[#073F55]">Số điện thoại</label>
              <input id="register-phone" type="tel" autoComplete="tel" maxLength={20} value={registerForm.phone} onChange={(event) => setRegisterForm({ ...registerForm, phone: event.target.value })} className={inputClass} placeholder="Không bắt buộc" />
            </div>
            <div>
              <label htmlFor="register-role" className="mb-2 block font-bold text-[#073F55]">Vai trò</label>
              <select id="register-role" value={registerForm.role} onChange={(event) => setRegisterForm({ ...registerForm, role: event.target.value as RegisterForm["role"] })} className={inputClass}>
                <option value="student">Học viên</option>
                <option value="teacher">Giáo viên</option>
                <option value="consultant">Tư vấn viên</option>
              </select>
            </div>
          </div>
          {registerMessage && <p role="alert" className="rounded-lg bg-[#FFF6D8] px-4 py-3 text-sm text-[#704C00]">{registerMessage}</p>}
          <button type="submit" disabled={registerLoading} className="flex h-[58px] w-full items-center justify-center rounded-[10px] bg-gradient-to-r from-[#087F90] to-[#075A70] text-[17px] font-bold text-white transition hover:brightness-105 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#087F90] disabled:cursor-wait disabled:opacity-60">
            {registerLoading ? "Đang đăng ký..." : "Đăng ký"}
          </button>
          <p className="text-center text-[#24485B]">
            Đã có tài khoản?{" "}
            <button type="button" onClick={() => { setMode("login"); setRegisterMessage(""); }} className="font-bold text-[#087F90] underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#087F90]">Đăng nhập</button>
          </p>
        </form>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout resetKey={mode}>
      <BrandHeader title="Chào mừng trở lại" description="Đăng nhập vào tài khoản của bạn" />
      <form onSubmit={onSubmit} className="space-y-6" aria-busy={loading}>
        <div>
          <FieldLabel htmlFor="login-email" icon={<MailIcon />}>Email</FieldLabel>
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            inputMode="email"
            required
            value={email}
            onChange={(event) => onEmailChange(event.target.value)}
            className={inputClass}
            placeholder="Nhập email của bạn"
          />
        </div>
        <div>
          <FieldLabel htmlFor="login-password" icon={<LockIcon />}>Mật khẩu</FieldLabel>
          <div className="relative">
            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              required
              value={password}
              onChange={(event) => onPasswordChange(event.target.value)}
              className={`${inputClass} pr-14`}
              placeholder="Nhập mật khẩu"
            />
            <button
              type="button"
              onClick={() => setShowPassword((value) => !value)}
              aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
              aria-pressed={showPassword}
              className="absolute inset-y-0 right-0 flex w-14 items-center justify-center text-[#5F7889] transition hover:text-[#087F90] focus-visible:outline-2 focus-visible:outline-offset-[-4px] focus-visible:outline-[#087F90]"
            >
              <EyeIcon hidden={!showPassword} />
            </button>
          </div>
        </div>
        <div className="flex items-center justify-between gap-4 text-[14px] text-[#24485B] sm:text-[15px]">
          <label className="flex cursor-not-allowed items-center gap-2.5 opacity-60" title="Chức năng ghi nhớ đăng nhập chưa được hỗ trợ">
            <input type="checkbox" disabled aria-describedby="remember-help" className="h-5 w-5 rounded border-[#6B8290] accent-[#087F90]" />
            Ghi nhớ đăng nhập
          </label>
          <span id="remember-help" className="sr-only">Chức năng chưa được hỗ trợ</span>
          <button type="button" disabled title="Chức năng quên mật khẩu chưa được hỗ trợ" className="cursor-not-allowed font-bold text-[#087F90] opacity-60">Quên mật khẩu?</button>
        </div>
        {(message || registerMessage) && (
          <p role="alert" className="rounded-lg border border-[#F2D37A] bg-[#FFF8DF] px-4 py-3 text-sm text-[#684A00]">
            {message || registerMessage}
          </p>
        )}
        <button
          type="submit"
          disabled={loading}
          className="flex h-[60px] w-full items-center justify-center gap-5 rounded-[10px] bg-gradient-to-r from-[#087F90] to-[#075A70] text-[18px] font-extrabold text-white transition hover:brightness-105 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#087F90] disabled:cursor-wait disabled:opacity-60"
        >
          <span>{loading ? "Đang đăng nhập..." : "Đăng nhập"}</span>
          {!loading && (
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6 stroke-current" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 12h14M14 7l5 5-5 5" />
            </svg>
          )}
        </button>
        <p className="pt-1 text-center text-[15px] text-[#24485B] sm:text-[16px]">
          Chưa có tài khoản?{" "}
          <button type="button" onClick={() => { setMode("register"); setRegisterMessage(""); }} className="font-bold text-[#087F90] underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#087F90]">Đăng ký ngay</button>
        </p>
      </form>
    </AuthLayout>
  );
}
