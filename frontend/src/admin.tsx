import { useSearchParams } from "react-router-dom";
import {
	api,
	Badge,
	Empty,
	Load,
	Pager,
	Metrics,
	useAction,
	useData,
	type Stats,
	type Page,
} from "./ui";
type Row = {
	id: number;
	name: string;
	is_banned: boolean;
	item_name: string;
	status: string;
	reason: string;
	title: string;
	rating: number;
	comment: string;
	date: string;
	description: string;
	location: string;
	image_url: string;
};
export function Admin({
	page,
	stats,
	refresh,
}: {
	page: string;
	stats: Stats;
	refresh: () => void;
}) {
	const [q, set] = useSearchParams(),
		a = useAction(),
		users = page === "users",
		posts = page === "listings",
		overview = page === "admin";
	const { data, error, reload } = useData<Page<Row>>(
		`admin/${overview ? "listings?per_page=5" : `${page}?${q}`}`,
	);
	function change(r: Row, remove = false) {
		const label = remove
			? "Delete listing"
			: users
				? r.is_banned
					? "Unban"
					: "Ban"
				: r.status === "active"
					? "Mark claimed"
					: "Reopen";
		return (
			<button
				type="button"
				disabled={a.busy}
				className={remove ? "danger" : "light"}
				onClick={() =>
					confirm(`${label} #${r.id}?`) &&
					a.run(async () => {
						await api(
							`admin/${page}/${r.id}`,
							remove ? "DELETE" : "PATCH",
							remove
								? undefined
								: users
									? { is_banned: !r.is_banned }
									: { status: r.status === "active" ? "claimed" : "active" },
						);
						reload();
						refresh();
					}, "Updated.")
				}
			>
				{label}
			</button>
		);
	}
	return (
		<>
			<h1>{overview ? "Administration" : page}</h1>
			{overview && (
				<>
					<Metrics
						values={{
							Users: stats.total_users,
							"Active listings": stats.total_posts - stats.claimed_posts,
							"Claimed listings": stats.claimed_posts,
							Reports: stats.total_reports,
						}}
					/>
					<h2>Latest listings</h2>
				</>
			)}
			{users && (
				<form
					className="row"
					onSubmit={(e) => {
						e.preventDefault();
						set({ q: String(new FormData(e.currentTarget).get("q")) });
					}}
				>
					<input
						type="search"
						aria-label="Search users"
						name="q"
						placeholder="Search by name"
						defaultValue={q.get("q") || ""}
					/>
					<button type="submit">Search</button>
				</form>
			)}
			{a.feedback}
			{!data ? (
				<Load error={error} />
			) : !data.items.length ? (
				<Empty>No records to display.</Empty>
			) : (
				<>
					<section className="table">
						<table>
							<thead>
								<tr>
									<th>ID</th>
									<th>
										{users
											? "Account"
											: page === "feedback"
												? "Comment"
												: "Listing"}
									</th>
									<th>{page === "feedback" ? "Rating" : "Status"}</th>
									{(users || posts) && <th>Manage</th>}
								</tr>
							</thead>
							<tbody>
								{data.items.map((r) => (
									<tr key={r.id}>
										<td>#{r.id}</td>
										<td>
											{users ? (
												r.name
											) : page === "reports" ? (
												<>
													{r.title}
													<p>{r.reason}</p>
												</>
											) : page === "feedback" ? (
												r.comment || "No comment"
											) : (
												<details>
													<summary>{r.item_name}</summary>
													{r.description} · {r.location}
													{r.image_url && (
														<img alt={r.item_name} src={`/${r.image_url}`} />
													)}
												</details>
											)}
											{r.date && (
												<small>{new Date(r.date).toLocaleDateString()}</small>
											)}
										</td>
										<td>
											{r.rating ? (
												`${r.rating}/5`
											) : (
												<Badge
													value={
														users
															? r.is_banned
																? "banned"
																: "active"
															: r.status
													}
												/>
											)}
										</td>
										{(users || posts) && (
											<td>
												<div className="row wrap">
													{change(r)}
													{posts && change(r, true)}
												</div>
											</td>
										)}
									</tr>
								))}
							</tbody>
						</table>
					</section>
					{!overview && <Pager {...data} />}
				</>
			)}
		</>
	);
}
