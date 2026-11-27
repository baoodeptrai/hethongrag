import { useState } from "react";
import { authenticate } from "../services/accountService";

export default function AccountGate({ onAuthenticated }) {
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await authenticate(email, password, register);
      onAuthenticated(result);
    } catch (err) {
      setError(err.message || "Không thể đăng nhập.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="account-page">
      <form className="account-card" onSubmit={submit}>
        <div className="brand-icon">U</div>
        <p className="account-kicker">UNIASSIST · KHÔNG GIAN HỌC TẬP</p>
        <h1>{register ? "Tạo tài khoản sinh viên" : "Đăng nhập"}</h1>
        <p className="account-subtitle">Tài khoản riêng để lưu hồ sơ và việc học của bạn.</p>
        <label>Email<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>Mật khẩu<input type="password" autoComplete={register ? "new-password" : "current-password"} minLength={8} maxLength={128} value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
        {error && <p className="account-error" role="alert">{error}</p>}
        <button className="primary-button account-submit" disabled={busy}>{busy ? "Đang xử lý…" : register ? "Tạo tài khoản" : "Đăng nhập"}</button>
        <button className="account-toggle" type="button" onClick={() => { setRegister(!register); setError(""); }}>
          {register ? "Đã có tài khoản? Đăng nhập" : "Chưa có tài khoản? Đăng ký"}
        </button>
      </form>
    </main>
  );
}
