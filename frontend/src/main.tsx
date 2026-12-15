import { createRoot } from "react-dom/client";
import {
	HashRouter,
	Link,
	NavLink,
	useLocation,
	useNavigate,
	Navigate,
} from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import {
	LayoutDashboard,
	Compass,
	PackagePlus,
	Boxes,
	MessagesSquare,
	Handshake,
	UserCircle,
	LifeBuoy,
	LogOut,
	Users,
	Flag,
	Star,
	Menu,
	X,
	type LucideIcon,
} from "lucide-react";
import {
	api,
	Load,
	Logo,
	useAction,
	useData,
	type Profile,
	type Stats,
	type Config,
} from "./ui";
import { Auth, publicPages } from "./auth";
import { Browse, Detail, Editor } from "./listings";
import { ProfileForm } from "./profile";
import { Messages, Claims, Help } from "./community";
import { Admin } from "./admin";
import "@fontsource-variable/inter/index.css";
import "./style.css";
type MenuItem = [string, string, LucideIcon];
const student: MenuItem[] = [
	["", "Overview", LayoutDashboard],
	["browse", "Browse items", Compass],
	["report", "Report an item", PackagePlus],
	["mine", "My listings", Boxes],
	["messages", "Messages", MessagesSquare],
	["claims", "Claim requests", Handshake],
	["profile", "My profile", UserCircle],
	["help", "Help and feedback", LifeBuoy],
];
const staff: MenuItem[] = [
	["admin", "Overview", LayoutDashboard],
	["users", "Users", Users],
	["listings", "Listings", Boxes],
	["reports", "Reports", Flag],
	["feedback", "Feedback", Star],
];
function Shell({ community, short }: { community: string; short: string }) {
	const { pathname, state } = useLocation(),
		go = useNavigate(),
		a = useAction();
	const [, base, sub] = pathname.split("/"),
		admin = base === "admin",
		page = admin ? sub || base : base;
	const [open, toggle] = useState(false);
	const trigger = useRef<HTMLButtonElement>(null);
	const menu = useRef<HTMLElement>(null);
	useEffect(() => {
		if (!open) return;
		const media = window.matchMedia("(max-width:800px)");
		const close = () => {
			toggle(false);
			trigger.current?.focus();
		};
		const handleEscape = (e: KeyboardEvent) => {
			if (e.key === "Escape") close();
		};
		menu.current?.querySelector("a")?.focus();
		document.addEventListener("keydown", handleEscape);
		media.addEventListener("change", close);
		return () => {
			document.removeEventListener("keydown", handleEscape);
			media.removeEventListener("change", close);
		};
	}, [open]);
	const { data, error, reload } = useData<Profile | Stats>(
		admin ? "admin/stats" : "profile",
		30000,
	);
	const nav = admin ? staff : student;
	if (!data)
		return (
			<>
				<Load error={error} />
				{error && <Link to={admin ? "/admin-login" : "/login"}>Sign in</Link>}
			</>
		);
	const name = "username" in data ? data.username : data.nickname || data.name;
	return (
		<div className={`shell ${admin ? "admin " : ""}${open ? "open" : ""}`}>
			<aside>
				<Logo />
				<nav ref={menu} id="navigation">
					{nav.map(([path, title, Icon]) => (
						<NavLink
							key={path}
							end
							to={`/${admin && path !== "admin" ? "admin/" : ""}${path}`}
							onClick={() => toggle(false)}
						>
							<Icon />
							{title}
						</NavLink>
					))}
				</nav>
				{a.feedback}
				<button
					className="plain"
					type="button"
					onClick={() =>
						a.run(async () => {
							await api("logout", "POST");
							go(admin ? "/admin-login" : "/login", { replace: true });
						})
					}
				>
					<LogOut />
					Sign out
				</button>
			</aside>
			<div className="workspace">
				<header>
					<button
						type="button"
						className="mobile plain"
						aria-label="Navigation"
						ref={trigger}
						aria-controls="navigation"
						aria-expanded={open}
						onClick={() => toggle(!open)}
					>
						{open ? <X /> : <Menu />}
					</button>
					<span className="longName">{community}</span>
					<span className="mobile" title={community}>
						{short}
					</span>
					<div className="row">
						<b className="avatar">{name.slice(0, 1)}</b>
						{admin ? "Admin · " : ""}
						{name}
					</div>
				</header>
				<main key={pathname} inert={open}>
					{"username" in data ? (
						staff.some(([p]) => p === page) ? (
							<Admin page={page} stats={data} refresh={reload} />
						) : (
							<Navigate to="/admin" />
						)
					) : page === "report" ? (
						<Editor />
					) : page === "item" || page === "edit" ? (
						<Detail
							id={String(Number(sub))}
							user={data}
							edit={page === "edit"}
							saved={typeof state === "string" ? state : ""}
						/>
					) : page === "claims" ? (
						<Claims />
					) : page === "messages" ? (
						<Messages />
					) : page === "profile" ? (
						<ProfileForm community={community} user={data} reload={reload} />
					) : page === "help" ? (
						<Help />
					) : (
						<Browse page={page} user={data} />
					)}
				</main>
			</div>
		</div>
	);
}
function App() {
	const { pathname } = useLocation(),
		page = pathname.slice(1);
	const { data, error } = useData<Config>("csrf");
	if (!data) return <Load error={error} />;
	return publicPages.includes(page) ? (
		<Auth page={page} config={data} />
	) : (
		<Shell short={data.short_name} community={data.community} />
	);
}
const root = document.getElementById("root");
if (root)
	createRoot(root).render(
		<HashRouter>
			<App />
		</HashRouter>,
	);
