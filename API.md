# Campus API

Use same-origin session cookies. All paths below include the /api prefix. Send JSON objects unless noted. GET /api/csrf returns csrf_token, community, short_name, registration_open and domain. Send the token as X-CSRFToken on **every** POST, PATCH and DELETE, including login. Keep cookies and fetch a fresh token after login, logout, reset or a session change. Never put credentials or codes in URLs.

Responses are JSON. Successful requests return HTTP 200 with {"success":true} plus the fields below, except claim creation (201). A typical error is {"success":false,"status":401,"error":"Invalid credentials.","message":"Invalid credentials."}. Handle 400 for invalid input or expired CSRF, 401 for missing or revoked sessions or bad credentials, 403 for insufficient permissions, 404 for missing resources, 405 for unsupported methods, 409 for state conflicts, 413 for oversized uploads, 429 for throttling and 500 for server errors. Never retry writes blindly.

## Public session endpoints

| Method and path | Body | Result |
|---|---|---|
| GET /api/csrf | None | Token and community settings |
| POST /api/register | name, email, password | Generic eligibility message |
| POST /api/login | email, password | Student session and redirect |
| POST /api/admin-register | username, password, setup_key | Eligibility message if setup authorized |
| POST /api/admin-login | username, password | Admin session and redirect |
| POST /api/forgot-password | email | Generic message, delivery suppressed locally |
| POST /api/verify-reset-code | email, code as six digits in a string | Single-use grant in this session for five minutes |
| POST /api/reset-password | email, password | Consumes grant, revokes sessions, returns message |
| POST /api/logout | None | Clears session |

Production closes student and administrator registration (403), including the legacy forms. GET /healthz is a public readiness probe outside /api and returns ready with HTTP 200 at schema revision 002 or 503 when behind.

Use a campus email, a name up to 120 characters and a new password of 12–256 characters. Administrator usernames allow letters, digits, underscores, periods and hyphens (3–64 characters). Registration does not establish a session.

## Student endpoints

Paged collections accept page (1–100000) and per_page (1–50, default 20) and return items, page, per_page, total and pages.

| Method and path | Input | Result |
|---|---|---|
| GET /api/profile | None | id, name, email, nickname, pronouns, account_type and nullable member_since (YYYY-MM-DD) |
| PATCH /api/profile | nickname and/or pronouns, empty string to clear | nickname, pronouns |
| POST /api/profile/password | current_password, new_password, confirmation | Success, sign in again on every device |
| DELETE /api/profile | None | Removes own account and related data, clears session |
| GET /api/listings | Filters below | Paged listings |
| GET /api/listings/{id} | None | listing |
| POST /api/listings | Listing fields below | id, listing |
| PATCH /api/listings/{id} | Changed fields only, owner | id, listing |
| DELETE /api/listings/{id} | Owner only | Removes listing, keeps participant messages |
| GET /api/listings/feed | since_id | new_posts and active_ids for dashboard polling |
| POST /api/listings/claim/{id} | Owner, no body | Marks claimed and closes pending requests |
| POST /api/listings/unclaim/{id} | Owner, no body | Reopens and closes an existing approval |
| POST /api/listings/{id}/claims | Non-owner, no body | New pending claim |
| GET /api/claims | None | Paged claims requested by you or for your listings |
| PATCH /api/claims/{id} | Listing owner sends state approved or rejected | Updated claim |
| GET /api/conversations | None | items with post_id, post_name, other_user_id, other_user_name, last_message, timestamp |
| GET /api/messages/{post_id} | Query other_user_id | items with id, text, sender_id, receiver_id, is_mine, timestamp |
| POST /api/messages/{post_id} | receiver_id, text up to 2000 characters | Success |
| POST /api/report | post_id, reason | Confirmation message |
| POST /api/feedback | rating 1–5, optional comment up to 2000 characters | Success |

Password changes require a student session and CSRF. Supply a different new password of 12–256 characters and matching confirmation. Invalid input returns 400, incorrect current password returns 403 and the sixth attempt in a ten-minute account window returns 429. Successful changes invalidate sessions and recovery grants.

A non-owner can start a conversation with the owner. Replies require an existing thread. Use post_id 0 for retained conversations after removal. Report another student's post for False Claim, Inappropriate Content or Personal Information.

### Listing example

Send JSON or multipart form data. This example shows required fields and optional color.

    {"title":"Notebook","listing_type":"lost","description":"Grid paper with a blue cover","category":"Books","location":"Buley Library","date_found":"2025-01-01","color":"Blue"}

Use title (or item_name) up to 120 characters, description 1–1000 characters, lost or found, optional color up to 40 characters and a nonfuture YYYY-MM-DD date for either type. Categories are Accessories, Apparel, Books, Electronics and Other. Locations are defined in validation.LOCATIONS. Multipart image accepts a still JPEG or PNG up to 5 MiB and 12 megapixels. Use the authenticated /images/{name} route for stored photos.

A listing returns id, user_id, item_name, description, listing_type, category, location, color, date_found, image_url and status. Legacy listings without evidence return unspecified. Only explicit owner classification changes that value.

    GET /api/listings?q=blue&listing_type=lost&status=active&category=Books&location=Buley%20Library&color=Blue&sort=newest&page=1&per_page=20

Filters combine. q performs a literal substring search across title, description, category, location and color. Filter by lost, found or unspecified and active or claimed. Sort by newest (default), oldest or title. IDs break ties.

A claim contains id, post_id, requester_id, created_at and state. One pending request per requester and listing is permitted. Approval marks the post claimed and closes competing requests. Decisions on resolved requests return 409.

## Administrator session required

| Method and path | Body | Result |
|---|---|---|
| GET /api/admin/stats | None | total_users, banned_users, total_posts, claimed_posts, total_reports, total_feedback |
| GET /api/admin/users | None | Paged account id, name, is_banned |
| PATCH /api/admin/users/{id} | is_banned as boolean | is_banned, revokes sessions on ban |
| GET /api/admin/listings | None | Paged listings |
| PATCH /api/admin/listings/{id} | status active or claimed | status |
| DELETE /api/admin/listings/{id} | None | Success |

The admin user ID refers to Account. Listing user_id and claim requester_id refer to User profiles. Reports and feedback remain viewable on the existing administrator page.

Legacy POST aliases remain available with the same permissions and CSRF requirements. /api/profile/update and /api/profile/delete-account use the profile operations above. /api/listings/update/{id} edits an owned listing. /api/admin/delete-post/{id}, /api/admin/toggle-ban/{id} and /api/admin/toggle-claimed/{id} return success. Prefer explicit PATCH states for new clients.

## Frontend additions

Student GET /api/listings?mine=1 scopes results to the current profile. GET /api/claims accepts direction=incoming or outgoing and includes title, listing_type and requester display name for participants.

Administrator GET /api/admin/users supports name search with q. Stats include the current administrator username. GET /api/admin/reports returns paged id, post_id, title, reason, status and date. GET /api/admin/feedback returns paged id, rating, comment and date. Both require administrator sessions and omit email addresses.
