import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
	Package,
	MapPin,
	Calendar,
	Search,
	Upload,
	PackageCheck,
	SearchCheck,
} from "lucide-react";
import {
	Badge,
	Empty,
	Load,
	Metrics,
	Pager,
	api,
	useData,
	useAction,
	type Listing,
	type Profile,
	type Page,
} from "./ui";
const readableDate = (day: string | null) =>
	day
		? new Date(`${day}T00:00:00Z`).toLocaleDateString("en-US", {
				month: "short",
				day: "numeric",
				year: "numeric",
				timeZone: "UTC",
			})
		: "Date unavailable";
const categories = ["Accessories", "Apparel", "Books", "Electronics", "Other"];
const locations = [
	"Buley Library",
	"Engleman Hall",
	"Jennings Hall",
	"Morrill Hall",
	"Student Center",
	"Farnham Hall",
	"Outside / Grounds",
	"Other",
	"A Resident Hall",
	"Outside/Grounds",
];
function Select({
	name,
	options,
	value,
	required = false,
}: {
	name: string;
	options: string[];
	value?: string | null;
	required?: boolean;
}) {
	return (
		<label>
			{name}
			<select required={required} name={name} defaultValue={value || ""}>
				<option value="">{required ? "Choose…" : "Any"}</option>
				{options.map((v) => (
					<option key={v}>{v}</option>
				))}
			</select>
		</label>
	);
}
function Photo({ item }: { item: Listing }) {
	return (
		<div className="photo">
			{item.image_url ? (
				<img alt={item.item_name} src={`/${item.image_url}`} />
			) : (
				<Package size={62} strokeWidth={1.3} />
			)}
			<Badge value={item.listing_type} />
		</div>
	);
}
function Summary({ user }: { user: Profile }) {
	const lost = useData<Page<Listing>>(
			"listings?listing_type=lost&status=active&per_page=1",
		),
		found = useData<Page<Listing>>(
			"listings?listing_type=found&status=active&per_page=1",
		),
		mine = useData<Page<Listing>>("listings?mine=1&per_page=1");
	return (
		<>
			<section className="hero">
				<div>
					Welcome, {user.nickname || user.name.split(" ")[0]}
					<h1>Lost something? Let's find it.</h1>
					<div className="row">
						<Link className="btn" to="/report?type=lost">
							Report lost
						</Link>
						<Link className="btn light" to="/report?type=found">
							Report found
						</Link>
					</div>
				</div>
				<img src="/app/assets/recovery.svg" alt="" />
			</section>
			{lost.data && found.data && mine.data ? (
				<Metrics
					values={{
						"Active lost": lost.data.total,
						"Active found": found.data.total,
						"My listings": mine.data.total,
					}}
				/>
			) : (
				<Load error={lost.error || found.error || mine.error} />
			)}
		</>
	);
}
export function Browse({ page, user }: { page: string; user: Profile }) {
	const [q, set] = useSearchParams(),
		home = !page,
		mine = page === "mine",
		params = new URLSearchParams(q);
	params.delete("mine");
	if (mine) params.set("mine", "1");
	params.set("per_page", home ? "6" : "12");
	const { data, error } = useData<Page<Listing>>(`listings?${params}`);
	function filter(values: Record<string, string>) {
		const next = new URLSearchParams(q);
		next.delete("page");
		for (const [k, v] of Object.entries(values)) {
			if (v) next.set(k, v);
			else next.delete(k);
		}
		set(next);
	}
	return (
		<>
			{home && <Summary user={user} />}
			<div className="row spread">
				<h1>
					{home ? "Recent listings" : mine ? "My listings" : "Browse items"}
				</h1>
				{home ? (
					<Link to="/browse">Browse all →</Link>
				) : (
					<Link to="/report">+ Report an item</Link>
				)}
			</div>
			<form
				className="filters"
				key={q.toString()}
				onSubmit={(e) => {
					e.preventDefault();
					filter(
						Object.fromEntries(new FormData(e.currentTarget)) as Record<
							string,
							string
						>,
					);
				}}
			>
				<div className="row">
					<input
						name="q"
						type="search"
						aria-label="Search items"
						placeholder="Search items…"
						defaultValue={q.get("q") || ""}
						maxLength={120}
					/>
					<button type="submit">
						<Search />
						Search
					</button>
				</div>
				{!home && (
					<div className="fields">
						<Select
							name="category"
							options={categories}
							value={q.get("category")}
						/>
						<Select
							name="location"
							options={locations}
							value={q.get("location")}
						/>
						<label>
							Color
							<input
								name="color"
								maxLength={40}
								defaultValue={q.get("color") || ""}
							/>
						</label>
						<Select
							name="status"
							options={["active", "claimed"]}
							value={q.get("status")}
						/>
						<label>
							Sort
							<select name="sort" defaultValue={q.get("sort") || "newest"}>
								<option>newest</option>
								<option>oldest</option>
								<option>title</option>
							</select>
						</label>
						<button type="submit">Apply filters</button>
					</div>
				)}
				<div className="row wrap">
					{["", "lost", "found"].map((v) => (
						<button
							key={v}
							type="button"
							className="pill"
							aria-pressed={(q.get("listing_type") || "") === v}
							onClick={(e) => {
								const form = e.currentTarget.form;
								if (form)
									filter({
										...(Object.fromEntries(new FormData(form)) as Record<
											string,
											string
										>),
										listing_type: v,
									});
							}}
						>
							{v || "All"}
						</button>
					))}
					<button type="button" className="plain" onClick={() => set({})}>
						Clear filters
					</button>
				</div>
			</form>
			{!data ? (
				<Load error={error} />
			) : !data.items.length ? (
				<Empty>
					No items here yet. Try changing the filters or report an item.
				</Empty>
			) : (
				<>
					<div className="grid">
						{data.items.map((p) => (
							<Link className="card" key={p.id} to={`/item/${p.id}`}>
								<Photo item={p} />
								<article>
									<small>
										{p.category} · {p.status}
									</small>
									<h3>{p.item_name}</h3>
									<small>
										<MapPin />
										{p.location}
									</small>
									<small>
										<Calendar />
										{readableDate(p.date_found)}
									</small>
								</article>
							</Link>
						))}
					</div>
					<Pager {...data} />
				</>
			)}
		</>
	);
}
export function Editor({ item }: { item?: Listing }) {
	const [q] = useSearchParams(),
		go = useNavigate(),
		a = useAction();
	const [kind, choose] = useState(item?.listing_type || q.get("type") || ""),
		[desc, describe] = useState(item?.description || ""),
		[file, pick] = useState<File>(),
		[preview, show] = useState("");
	useEffect(() => {
		if (file) {
			const url = URL.createObjectURL(file);
			show(url);
			return () => URL.revokeObjectURL(url);
		}
		show("");
	}, [file]);
	const invalid =
		file &&
		(file.size > 5242880 || !["image/jpeg", "image/png"].includes(file.type));
	return (
		<>
			<h1>{item ? "Edit listing" : "Report an item"}</h1>
			<div className="choices">
				{["lost", "found"].map((v) => (
					<button
						key={v}
						type="button"
						className={v}
						aria-pressed={kind === v}
						onClick={() => choose(v)}
					>
						{v === "lost" ? <SearchCheck /> : <PackageCheck />}I {v} something
					</button>
				))}
			</div>
			{["lost", "found"].includes(kind) && (
				<form
					className="panel"
					onSubmit={(e) => {
						e.preventDefault();
						const body = new FormData(e.currentTarget);
						body.set("listing_type", kind);
						if (file) body.set("image", file);
						a.run(async () => {
							const r = await api<{ id: number }>(
								item ? `listings/${item.id}` : "listings",
								item ? "PATCH" : "POST",
								body,
							);
							go(`/item/${r.id}`, { state: "Listing saved." });
						});
					}}
				>
					<label>
						Item title
						<input
							name="title"
							required
							maxLength={120}
							defaultValue={item?.item_name}
						/>
					</label>
					<div className="fields">
						<Select
							name="category"
							options={categories}
							value={item?.category}
							required
						/>
						<label>
							Date {kind}
							<input
								name="date_found"
								type="date"
								required
								max={new Date().toISOString().slice(0, 10)}
								defaultValue={item?.date_found}
							/>
						</label>
						<Select
							name="location"
							options={locations}
							value={item?.location}
							required
						/>
						<label>
							Color (optional)
							<input
								name="color"
								maxLength={40}
								defaultValue={item?.color || ""}
							/>
						</label>
					</div>
					<label>
						Description
						<textarea
							name="description"
							required
							maxLength={1000}
							value={desc}
							onChange={(e) => describe(e.target.value)}
						/>
						<small>
							{desc.length}/1000 · Keep identifying details private.
						</small>
					</label>
					<label
						className="drop"
						onDragOver={(e) => e.preventDefault()}
						onDrop={(e) => {
							e.preventDefault();
							pick(e.dataTransfer.files[0]);
						}}
					>
						<Upload /> Drop or choose one photo · JPEG or PNG, 5 MiB, 12 MP
						maximum
						<input
							type="file"
							accept="image/png,image/jpeg"
							onChange={(e) => pick(e.target.files?.[0])}
						/>
						{preview && <img src={preview} alt="Upload preview" />}
					</label>
					{invalid && <p role="alert">Choose a smaller JPEG or PNG.</p>}
					{a.feedback}
					<div className="row">
						<button type="submit" disabled={a.busy || invalid}>
							Save listing
						</button>
						<Link to={item ? `/item/${item.id}` : "/"}>Cancel</Link>
					</div>
				</form>
			)}
		</>
	);
}
export function Detail({
	id,
	user,
	edit,
	saved,
}: {
	id: string;
	user: Profile;
	edit: boolean;
	saved: string;
}) {
	const { data, error, reload } = useData<{ listing: Listing }>(
			`listings/${id}`,
		),
		go = useNavigate(),
		a = useAction();
	if (!data) return <Load error={error} />;
	const p = data.listing,
		own = user.id === p.user_id,
		active = p.status === "active";
	if (edit)
		return own ? (
			<Editor item={p} />
		) : (
			<p role="alert">Only the owner can edit.</p>
		);
	return (
		<>
			{saved && <p role="status">{saved}</p>}
			<div className="detail panel">
				<Photo item={p} />
				<div>
					<Badge value={p.status} />
					<h1>{p.item_name}</h1>
					<small>
						{p.category} · {p.color || "Color unspecified"}
					</small>
					<p>
						{p.location} · {readableDate(p.date_found)}
					</p>
					<p className="copy">{p.description}</p>
					<div className="stack">
						{own ? (
							<>
								<Link className="btn" to={`/edit/${id}`}>
									Edit listing
								</Link>
								<button
									type="button"
									className="light"
									onClick={() =>
										confirm("Change listing status?") &&
										a.run(async () => {
											await api(
												`listings/${active ? "claim" : "unclaim"}/${id}`,
												"POST",
											);
											reload();
										})
									}
								>
									{active ? "Mark claimed" : "Reopen"}
								</button>
								<button
									type="button"
									className="danger"
									onClick={() =>
										confirm("Delete this listing and its claims?") &&
										a.run(async () => {
											await api(`listings/${id}`, "DELETE");
											go("/mine");
										})
									}
								>
									Delete listing
								</button>
							</>
						) : (
							<>
								<Link
									className="btn"
									to={
										"/messages?post=" +
										id +
										"&peer=" +
										p.user_id +
										"&title=" +
										encodeURIComponent(p.item_name)
									}
								>
									Contact poster
								</Link>
								{active && (
									<button
										type="button"
										className="light"
										disabled={a.busy}
										onClick={() =>
											confirm("Send this request for the poster to review?") &&
											a.run(async () => {
												await api(`listings/${id}/claims`, "POST");
											}, "Request sent.")
										}
									>
										{p.listing_type === "lost"
											? "I found this item"
											: p.listing_type === "found"
												? "Request my item"
												: "Request a return"}
									</button>
								)}
								<details>
									<summary>Report listing</summary>
									<form
										onSubmit={(e) => {
											e.preventDefault();
											const reason = new FormData(e.currentTarget).get(
												"reason",
											);
											a.run(async () => {
												await api("report", "POST", { post_id: p.id, reason });
											}, "Report submitted.");
										}}
									>
										<Select
											name="reason"
											options={[
												"False Claim",
												"Inappropriate Content",
												"Personal Information",
											]}
											required
										/>
										<button type="submit">Submit report</button>
									</form>
								</details>
							</>
						)}
					</div>
					{a.feedback}
				</div>
			</div>
		</>
	);
}
