import { useState, type FormEvent } from "react";
import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function Login() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    navigate("/dashboard");
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-card__brand">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
          </span>
          <span className="brand-name">PromiseKeeper</span>
        </div>
        <p className="login-card__eyebrow">PROMISEKEEPER AI</p>
        <h1 id="login-title">Welcome back</h1>
        <p className="login-card__description">
          Sign in to continue to your workspace.
        </p>
        <form className="login-form" onSubmit={handleSubmit}>
          <label htmlFor="email">Work email</label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            placeholder="Enter any password"
            required
          />
          <button className="primary-button" type="submit">
            Continue to demo
            <ArrowRight size={17} aria-hidden="true" />
          </button>
        </form>
        <p className="login-card__note">Demo screen only. No account or authentication is required.</p>
      </section>
    </main>
  );
}