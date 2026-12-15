import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
	Contact,
	SlidersHorizontal,
	ShieldCheck,
	TriangleAlert,
	Trash2,
	Check,
	Eye,
	EyeOff,
} from "lucide-react";
import { api, useAction, type Profile } from "./ui";
function Secret({ name, title }: { name: string; title: string }) {
	const [visible, set] = useState(false);
	const current = name === "current_password";
	return (
		<div>
			<label htmlFor={name}>{title}</label>
			<div className="password">
				<input
					id={name}
					required
					name={name}
					type={visible ? "text" : "password"}
					autoComplete={current ? "current-password" : "new-password"}
					minLength={current ? 1 : 12}
					maxLength={256}
				/>
				<button
					className="plain"
					type="button"
					aria-label={`${visible ? "Hide" : "Show"} ${title.toLowerCase()}`}
					onClick={() => set(!visible)}
				>
					{visible ? <EyeOff /> : <Eye />}
				</button>
			</div>
		</div>
	);
}
function Security() {
	const a = useAction(),
		go = useNavigate();
	return (
		<section>
			<h2>
				<ShieldCheck />
				Account security
			</h2>
			<p>Changing your password signs you out on every device.</p>
			<details>
				<summary>Change password</summary>
				<form
					onSubmit={(e) => {
						e.preventDefault();
						const form = e.currentTarget,
							values = Object.fromEntries(new FormData(form));
						a.run(async () => {
							if (values.new_password !== values.confirmation)
								throw Error("New passwords must match.");
							await api("profile/password", "POST", values);
							form.reset();
							go("/login", { replace: true, state: { changed: true } });
						});
					}}
				>
					<Secret name="current_password" title="Current password" />
					<div className="profileFields">
						<Secret name="new_password" title="New password" />
						<Secret name="confirmation" title="Confirm new password" />
					</div>
					<small>Choose a different password with 12–256 characters.</small>
					{a.feedback}
					<button type="submit" disabled={a.busy}>
						Update password
					</button>
				</form>
			</details>
		</section>
	);
}
export function ProfileForm({
	user,
	community,
	reload,
}: {
	user: Profile;
	community: string;
	reload: () => void;
}) {
	const a = useAction(),
		remove = useAction(),
		go = useNavigate();
	const [nickname, setName] = useState(user.nickname || ""),
		[pronouns, setPronouns] = useState(user.pronouns || "");
	const dirty =
		nickname.trim() !== (user.nickname || "") ||
		pronouns.trim() !== (user.pronouns || "");
	const parts = user.name.trim().split(/\s+/);
	const initials = [parts[0], ...(parts.length > 1 ? parts.slice(-1) : [])]
		.map((word) => Array.from(word)[0])
		.join("")
		.toUpperCase();
	return (
		<div className="profile">
			<div>
				<h1>My profile</h1>
				<p>Manage your personal information and account preferences.</p>
			</div>
			<div className="identity row">
				<strong aria-hidden="true">{initials}</strong>
				<div>
					<h2>{user.name}</h2>
					<p>{community}</p>
				</div>
				<span className="badge">{user.account_type}</span>
			</div>
			<section>
				<h2>
					<Contact />
					Account information
				</h2>
				<dl className="profileFields">
					<div>
						<dt>Full name</dt>
						<dd>{user.name}</dd>
					</div>
					<div>
						<dt>Campus email</dt>
						<dd>{user.email}</dd>
					</div>
					<div>
						<dt>Account type</dt>
						<dd>{user.account_type}</dd>
					</div>
					{user.member_since && (
						<div>
							<dt>Member since</dt>
							<dd>
								{new Date(`${user.member_since}T00:00:00Z`).toLocaleDateString(
									"en-US",
									{ dateStyle: "long", timeZone: "UTC" },
								)}
							</dd>
						</div>
					)}
				</dl>
			</section>
			<section>
				<h2>
					<SlidersHorizontal />
					Personal preferences
				</h2>
				<form
					onSubmit={(e) => {
						e.preventDefault();
						if (!dirty) return;
						a.run(async () => {
							const updated = await api<Pick<Profile, "nickname" | "pronouns">>(
								"profile",
								"PATCH",
								{ nickname, pronouns },
							);
							setName(updated.nickname || "");
							setPronouns(updated.pronouns || "");
							reload();
						}, "Profile saved.");
					}}
				>
					<div className="profileFields">
						<label>
							Nickname
							<input
								name="nickname"
								value={nickname}
								disabled={a.busy}
								placeholder="How should we greet you?"
								onChange={(e) => setName(e.target.value)}
								maxLength={255}
							/>
						</label>
						<label>
							Pronouns (optional)
							<input
								name="pronouns"
								value={pronouns}
								disabled={a.busy}
								placeholder="For example, they/them"
								maxLength={100}
								onChange={(e) => setPronouns(e.target.value)}
							/>
						</label>
					</div>
					{a.feedback}
					<button type="submit" disabled={!dirty || a.busy}>
						<Check />
						Save Changes
					</button>
				</form>
			</section>
			<Security />
			<section className="risk">
				<h2>
					<TriangleAlert />
					Danger zone
				</h2>
				<p>
					Deleting your account permanently removes your profile, listings,
					messages and claim requests. This cannot be undone.
				</p>
				<button
					type="button"
					disabled={remove.busy}
					onClick={() =>
						confirm(
							"Permanently delete your account and all associated data? This cannot be undone.",
						) &&
						remove.run(async () => {
							await api("profile", "DELETE");
							go("/login", { replace: true });
						})
					}
				>
					<Trash2 />
					Delete Account
				</button>
				{remove.feedback}
			</section>
		</div>
	);
}
