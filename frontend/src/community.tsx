import { Link, useSearchParams, useNavigate } from "react-router-dom";
import { useState, useEffect, useRef } from "react";
import { Star, Send } from "lucide-react";
import {
	Badge,
	Load,
	Empty,
	Pager,
	useAction,
	useData,
	api,
	type Page,
	type Profile,
} from "./ui";
type RequestRow = {
	id: number;
	post_id: number;
	title: string;
	requester: string;
	state: string;
	listing_type: string;
};
export function Claims() {
	const [q] = useSearchParams(),
		incoming = q.get("direction") !== "outgoing",
		a = useAction();
	const { data, error, reload } = useData<Page<RequestRow>>(
		"claims?direction=" +
			(incoming ? "incoming" : "outgoing") +
			"&page=" +
			(q.get("page") || 1),
	);
	return (
		<>
			<h1>Claim requests</h1>
			<div className="row">
				<Link className={incoming ? "btn" : ""} to="/claims">
					Incoming
				</Link>
				<Link className={incoming ? "" : "btn"} to="?direction=outgoing">
					Outgoing
				</Link>
			</div>
			{a.feedback}
			{!data ? (
				<Load error={error} />
			) : !data.items.length ? (
				<Empty>No {incoming ? "incoming" : "outgoing"} requests yet.</Empty>
			) : (
				<>
					{data.items.map((r) => (
						<section className="row spread wrap" key={r.id}>
							<div>
								<Link to={`/item/${r.post_id}`}>{r.title}</Link>
								<p>
									{incoming ? r.requester : "You"} ·{" "}
									{r.listing_type === "lost"
										? "Offered a return"
										: "Requested a return"}
								</p>
							</div>
							<Badge value={r.state} />
							{incoming && r.state === "pending" && (
								<div className="row">
									{["approved", "rejected"].map((state) => (
										<button
											type="button"
											key={state}
											disabled={a.busy}
											className={state === "approved" ? "" : "light"}
											onClick={() =>
												confirm(
													state === "approved"
														? "Approve and close other requests?"
														: "Reject this request?",
												) &&
												a.run(async () => {
													await api(`claims/${r.id}`, "PATCH", { state });
													reload();
												})
											}
										>
											{state === "approved" ? "Approve" : "Reject"}
										</button>
									))}
								</div>
							)}
						</section>
					))}
					<Pager {...data} />
				</>
			)}
		</>
	);
}
export function ProfileForm({
	user,
	reload,
}: {
	user: Profile;
	reload: () => void;
}) {
	const a = useAction(),
		go = useNavigate();
	return (
		<>
			<h1>My profile</h1>
			<form
				className="panel"
				onSubmit={(e) => {
					e.preventDefault();
					const data = Object.fromEntries(new FormData(e.currentTarget));
					a.run(async () => {
						await api("profile", "PATCH", data);
						reload();
					}, "Profile saved.");
				}}
			>
				<h2>{user.name}</h2>
				<small>{user.email}</small>
				<label>
					Nickname
					<input
						name="nickname"
						defaultValue={user.nickname || ""}
						maxLength={255}
					/>
				</label>
				<label>
					Pronouns
					<input
						name="pronouns"
						defaultValue={user.pronouns || ""}
						maxLength={100}
					/>
				</label>
				{a.feedback}
				<button type="submit" disabled={a.busy}>
					Save profile
				</button>
				<button
					type="button"
					className="danger"
					onClick={() =>
						confirm(
							"Permanently delete your account, listings and messages?",
						) &&
						a.run(async () => {
							await api("profile", "DELETE");
							go("/login");
						})
					}
				>
					Delete account
				</button>
			</form>
		</>
	);
}
export function Help() {
	const a = useAction(),
		[stars, rate] = useState(0);
	return (
		<>
			<h1>Help and feedback</h1>
			<section>
				<h3>How do I arrange a return?</h3>
				<p>
					Contact the poster privately. Confirm identifying details before
					approving a request, then meet in a safe public place.
				</p>
			</section>
			<form
				className="panel"
				onSubmit={(e) => {
					e.preventDefault();
					const form = e.currentTarget,
						comment = new FormData(form).get("comment");
					a.run(async () => {
						await api("feedback", "POST", { rating: stars, comment });
						form.reset();
						rate(0);
					}, "Thank you for your feedback.");
				}}
			>
				<fieldset className="rating">
					<legend>Rate your experience</legend>
					{[1, 2, 3, 4, 5].map((n) => (
						<button
							type="button"
							className="plain"
							aria-pressed={n === stars}
							aria-label={`${n} stars`}
							key={n}
							onClick={() => rate(n)}
						>
							<Star fill={n <= stars ? "#d97706" : "white"} />
						</button>
					))}
				</fieldset>
				<label>
					Comment
					<textarea name="comment" maxLength={2000} />
				</label>
				{a.feedback}
				<button type="submit" disabled={!stars || a.busy}>
					Send feedback
				</button>
			</form>
		</>
	);
}
type Conversation = {
	post_id: number;
	post_name: string;
	other_user_id: number;
	other_user_name: string;
	last_message: string;
};
type Message = {
	id: number;
	text: string;
	is_mine: boolean;
	timestamp: string;
};
function Thread({
	post,
	peer,
	title,
}: {
	post: number;
	peer: number;
	title: string;
}) {
	const a = useAction(),
		path = `messages/${post}`;
	const { data, error, reload } = useData<{ items: Message[] }>(
		`${path}?other_user_id=${peer}`,
		4000,
	);
	const box = useRef<HTMLDivElement>(null),
		count = data?.items.length;
	useEffect(() => {
		if (count && box.current) box.current.scrollTop = box.current.scrollHeight;
	}, [count]);
	return (
		<div className="thread">
			<Link className="mobile" to="/messages">
				← Conversations
			</Link>
			<h3>{title}</h3>
			<div className="history" ref={box}>
				{!data ? (
					<Load error={error} />
				) : !count ? (
					<Empty>Start a conversation about this item.</Empty>
				) : (
					data.items.map((m) => (
						<div key={m.id} className={m.is_mine ? "bubble self" : "bubble"}>
							{m.text}
							<small>{new Date(m.timestamp).toLocaleString()}</small>
						</div>
					))
				)}
			</div>
			{a.feedback}
			<form
				className="row"
				onSubmit={(e) => {
					e.preventDefault();
					const form = e.currentTarget,
						text = new FormData(form).get("text");
					a.run(async () => {
						await api(path, "POST", { receiver_id: peer, text });
						form.reset();
						reload();
					});
				}}
			>
				<input
					required
					maxLength={2000}
					name="text"
					readOnly={a.busy}
					aria-label="Message"
					placeholder="Write a message"
				/>
				<button type="submit" disabled={a.busy}>
					<Send />
					Send
				</button>
			</form>
		</div>
	);
}
export function Messages() {
	const [q] = useSearchParams(),
		[term, search] = useState(""),
		post = Number(q.get("post")),
		peer = Number(q.get("peer"));
	const { data, error } = useData<{ items: Conversation[] }>(
		"conversations",
		4000,
	);
	const rows = data?.items.filter((c) =>
		`${c.other_user_name} ${c.post_name}`
			.toLowerCase()
			.includes(term.toLowerCase()),
	);
	const selected = data?.items.find(
		(c) => c.other_user_id === peer && c.post_id === post,
	);
	return (
		<>
			<h1>Messages</h1>
			<section className={`chat ${peer ? "selected" : ""}`}>
				<div className="threads">
					<input
						aria-label="Search conversations"
						placeholder="Search conversations"
						value={term}
						onChange={(e) => search(e.target.value)}
					/>
					{!rows ? (
						<Load error={error} />
					) : !rows.length ? (
						<Empty>No conversations found.</Empty>
					) : (
						rows.map((c) => (
							<Link
								className={selected === c ? "current" : ""}
								key={`${c.post_id}-${c.other_user_id}`}
								to={`?post=${c.post_id}&peer=${c.other_user_id}`}
							>
								<b>{c.other_user_name}</b>
								<small>{c.post_name}</small>
								<span>{c.last_message}</span>
							</Link>
						))
					)}
				</div>
				{peer ? (
					<Thread
						key={`${post}-${peer}`}
						post={post}
						peer={peer}
						title={
							selected
								? `${selected.other_user_name} · ${selected.post_name}`
								: q.get("title") || "Conversation"
						}
					/>
				) : (
					<Empty>Select a conversation to read your messages.</Empty>
				)}
			</section>
		</>
	);
}
