import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { api, Logo, Password, useAction, type Config } from "./ui";
const pages: Record<string, string> = {
	login: "Welcome back",
	register: "Create your account",
	"forgot-password": "Forgot your password?",
	"verify-reset-code": "Check your inbox",
	"reset-password": "Choose a new password",
	"admin-login": "Administrator sign in",
	"admin-register": "Register administrator",
};
export function Auth({ page, config }: { page: string; config: Config }) {
	const changed = useLocation().state?.changed;
	const go = useNavigate(),
		a = useAction();
	const [email, remember] = useState(""),
		[message, say] = useState("");
	if (!config.registration_open && page.endsWith("register"))
		return (
			<main>
				<p role="alert">Registration is closed.</p>
				<Link to="/login">Sign in</Link>
			</main>
		);
	const admin = page.startsWith("admin"),
		signup = page.endsWith("register"),
		login = page.endsWith("login"),
		reset = page === "reset-password",
		verify = page === "verify-reset-code",
		prefix = admin ? "admin-" : "";
	return (
		<div className="auth">
			<aside>
				<Logo />
				<div>
					<img src="/app/assets/recovery.svg" alt="" />
					<h1>Helping people reconnect with what matters.</h1>
					<p>
						Report a missing item, share a find, and arrange a safe return with
						people in your community.
					</p>
				</div>
				<small>{config.community}</small>
			</aside>
			<main>
				<div>
					<Logo />
					<h1>{pages[page]}</h1>
					<p>
						{login
							? "Sign in to Lost&Found."
							: verify
								? "Enter the six-digit code sent to your campus address."
								: reset
									? "Your reset permission expires in five minutes."
									: admin
										? "A private setup key is required."
										: `Use your @${config.domain} email address.`}
					</p>
					{changed && <p role="status">Password updated. Sign in again.</p>}
					{message && <p role="status">{message}</p>}
					<form
						key={page}
						onSubmit={(e) => {
							e.preventDefault();
							const body = Object.fromEntries(new FormData(e.currentTarget));
							a.run(async () => {
								say("");
								if ((signup || reset) && String(body.password).length < 12)
									throw Error("Use at least 12 characters.");
								const r = await api<{ message: string }>(page, "POST", body);
								remember(String(body.email || ""));
								if (login) go(admin ? "/admin" : "/", { replace: true });
								else if (signup || reset) {
									say(r.message);
									go(`/${prefix}login`);
								} else go(verify ? "/reset-password" : "/verify-reset-code");
							});
						}}
					>
						{signup && !admin && (
							<label>
								Full name
								<input required name="name" maxLength={120} />
							</label>
						)}
						{admin ? (
							<label>
								Username
								<input required name="username" maxLength={64} />
							</label>
						) : (
							<label>
								Campus email
								<input
									name="email"
									type="email"
									autoComplete="email"
									required
									defaultValue={email}
								/>
							</label>
						)}
						{verify && (
							<label>
								Recovery code
								<input
									required
									name="code"
									inputMode="numeric"
									pattern="[0-9]{6}"
								/>
							</label>
						)}
						{(login || signup || reset) && <Password />}
						{(signup || reset) && <small>Use 12–256 characters.</small>}
						{admin && signup && <Password setup />}
						{page === "login" && (
							<Link to="/forgot-password">Forgot password?</Link>
						)}
						{a.feedback}
						<button type="submit" disabled={a.busy}>
							{login
								? "Sign in"
								: signup
									? "Create account"
									: reset
										? "Reset password"
										: verify
											? "Verify code"
											: "Request code"}{" "}
							<ArrowRight />
						</button>
					</form>
					<p>
						{login && !config.registration_open
							? "Registration is closed."
							: login
								? "New here? "
								: ""}
						{(!login || config.registration_open) && (
							<Link to={`/${prefix}${login ? "register" : "login"}`}>
								{login ? "Create an account" : "Back to sign in"}
							</Link>
						)}
					</p>
					{login && (
						<Link className="row muted" to={admin ? "/login" : "/admin-login"}>
							<ShieldCheck />
							{admin ? "Student" : "Administrator"} sign in
						</Link>
					)}
				</div>
			</main>
		</div>
	);
}
export const publicPages = Object.keys(pages);
