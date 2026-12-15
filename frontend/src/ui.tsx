import { useEffect, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { PackageSearch, Eye, EyeOff, SearchX } from "lucide-react";
export type Profile = {
	id: number;
	name: string;
	email: string;
	nickname: string | null;
	member_since: string | null;
	account_type: string;
	pronouns: string | null;
};
export type Stats = {
	username: string;
	total_users: number;
	total_posts: number;
	claimed_posts: number;
	total_reports: number;
	total_feedback: number;
};
export type Listing = {
	id: number;
	user_id: number;
	item_name: string;
	listing_type: string;
	image_url: string | null;
	description: string;
	category: string;
	location: string;
	color: string;
	date_found: string;
	status: string;
};
export type Page<T> = {
	items: T[];
	pages: number;
	page: number;
	total: number;
};
export type Config = {
	csrf_token: string;
	domain: string;
	registration_open: boolean;
	short_name: string;
	community: string;
};
export async function api<T = unknown>(
	path: string,
	method = "GET",
	data?: object,
	signal?: AbortSignal,
): Promise<T> {
	const headers = new Headers();
	if (method !== "GET") {
		const config = await api<Config>("csrf");
		headers.set("X-CSRFToken", config.csrf_token);
		if (!(data instanceof FormData))
			headers.set("Content-Type", "application/json");
	}
	const res = await fetch(`/api/${path}`, {
		method,
		signal,
		headers,
		body: data instanceof FormData ? data : JSON.stringify(data),
	});
	const json = await res.json();
	if (!res.ok) {
		if (res.status === 401 && !path.endsWith("login"))
			location.hash = location.hash.startsWith("#/admin")
				? "#/admin-login"
				: "#/login";
		throw Error(
			res.status === 409 && path !== "profile"
				? "This request conflicts with an existing decision or pending request. Refresh and try again."
				: json.error || "Please try again.",
		);
	}
	return json;
}
export function useData<T>(path: string, interval = 0) {
	const [revision, refresh] = useState(0);
	const [result, set] = useState<{ key: string; data?: T; error?: string }>({
		key: "",
	});
	useEffect(() => {
		if (!path) return;
		const controller = new AbortController();
		let timer: number;
		async function read() {
			try {
				const data = await api<T>(path, "GET", undefined, controller.signal);
				if (!controller.signal.aborted) set({ key: path, data });
			} catch (e) {
				if (!controller.signal.aborted) set({ key: path, error: String(e) });
			}
			if (interval && !controller.signal.aborted)
				timer = window.setTimeout(read, interval);
		}
		if (revision >= 0) read();
		return () => {
			controller.abort();
			clearTimeout(timer);
		};
	}, [path, interval, revision]);
	return {
		...(result.key === path ? result : {}),
		reload: () => refresh((n) => n + 1),
	};
}
export function useAction() {
	const [busy, set] = useState(false),
		[error, fail] = useState(""),
		[notice, notify] = useState("");
	async function run(fn: () => Promise<void>, msg = "") {
		if (busy) return;
		set(true);
		fail("");
		notify("");
		try {
			await fn();
			notify(msg);
		} catch (e) {
			fail(String(e));
		} finally {
			set(false);
		}
	}
	return {
		busy,
		run,
		feedback: (
			<>
				{error && <p role="alert">{error}</p>}
				{(busy || notice) && <p role="status">{busy ? "Working…" : notice}</p>}
			</>
		),
	};
}
export function Load({ error }: { error?: string }) {
	return error ? <p role="alert">{error}</p> : <p role="status">Loading…</p>;
}
export function Empty({ children }: { children: ReactNode }) {
	return (
		<section className="empty">
			<SearchX size={36} />
			<p>{children}</p>
		</section>
	);
}
export function Logo() {
	return (
		<strong className="brand">
			<PackageSearch size={34} /> Lost&amp;Found
		</strong>
	);
}
export function Password({ setup = false }: { setup?: boolean }) {
	const [shown, toggle] = useState(false);
	return (
		<div>
			<label htmlFor={setup ? "setup_key" : "password"}>
				{setup ? "Administrator setup key" : "Password"}
			</label>
			<div className="password">
				<input
					id={setup ? "setup_key" : "password"}
					name={setup ? "setup_key" : "password"}
					type={shown ? "text" : "password"}
					required
					maxLength={setup ? 512 : 256}
				/>
				<button
					className="plain"
					type="button"
					aria-label={
						(shown ? "Hide " : "Show ") + (setup ? "key" : "password")
					}
					onClick={() => toggle(!shown)}
				>
					{shown ? <EyeOff /> : <Eye />}
				</button>
			</div>
		</div>
	);
}
export function Pager({ page, pages }: { page: number; pages: number }) {
	const [params] = useSearchParams();
	function url(n: number) {
		const q = new URLSearchParams(params);
		q.set("page", String(n));
		return `?${q}`;
	}
	return pages > 1 ? (
		<div className="row pager">
			{page > 1 && <Link to={url(page - 1)}>Previous</Link>} Page {page} of{" "}
			{pages} {page < pages && <Link to={url(page + 1)}>Next</Link>}
		</div>
	) : null;
}
export function Metrics({ values }: { values: Record<string, number> }) {
	return (
		<div className="metrics">
			{Object.entries(values).map(([name, count]) => (
				<section key={name}>
					<small>{name}</small>
					<strong>{count}</strong>
				</section>
			))}
		</div>
	);
}
export function Badge({ value }: { value: string }) {
	return <span className={`badge ${value}`}>{value}</span>;
}
