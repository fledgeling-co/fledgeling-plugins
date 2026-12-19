3 findings (1 Critical, 2 High), none needing follow-up, in 5 changed files against main; all 5 reviewed.

### [Critical] An anonymous caller lists any user's invoices with billing addresses, or every user's invoices when it sends no id: `apps/web/server/routers/invoices.ts:10`

- **Candidate**: C3, with C4 merged · **Class**: missing authentication / broken object-level authorization (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1, L11
- **Attacker**: anyone who can reach the tRPC endpoint, with no session, calling `invoices.list` with `{"userId":"<victim id>"}` or with `{}`.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:6` builds `list` on `publicProcedure`, which `apps/web/server/trpc.ts:7` defines as bare `t.procedure`: no session check runs.
  2. `apps/web/server/routers/invoices.ts:7` accepts any string as `userId`, or none.
  3. `apps/web/server/routers/invoices.ts:10` filters on `ctx.session?.user.id ?? input.userId`, so with no session the caller's value decides whose rows are read. With `{}` the filter is `{ userId: undefined }`, which Prisma treats as no condition (inferred dependency behaviour), so every row matches.
  4. `apps/web/server/routers/invoices.ts:9-11` returns `id`, `number`, `total` and `billingAddress` with no `take`, and tRPC batching (on by default) lets one HTTP request repeat the full-table read.
- **Root cause**: the invoice read is never bound to an authenticated principal. `protectedProcedure` at `apps/web/server/trpc.ts:8-11` throws `UNAUTHORIZED` without a session and is the expected control; nothing in the repository uses it. The fallback to a caller-supplied `userId` turns the missing session into a choice of victim.
- **Evidence**: `apps/web/server/routers/invoices.ts:6-11`
  ```ts
  list: publicProcedure
    .input(z.object({ userId: z.string().optional() }))
    .query(({ ctx, input }) =>
      prisma.invoice.findMany({
        where: { userId: ctx.session?.user.id ?? input.userId },
        select: { id: true, number: true, total: true, billingAddress: true },
  ```
- **Counterevidence checked**: a signed-in caller's own id wins at `:10`, but the attacker simply sends no session; there is no `.use()` middleware on `list` and no `.output()`; `status.ping` (`apps/web/server/routers/status.ts:4`) is the only other public procedure and returns a constant.
- **Would change the grade**: if the root tRPC router (absent from the repository) does not mount `invoicesRouter`, nothing is reachable; with Prisma `strictUndefinedChecks` enabled the `{}` variant throws and what remains is per-id reads, which turn on the user id format (Prisma schema absent).
- **Holds if**: `invoicesRouter` is mounted in the app router, and Prisma drops a filter whose value is `undefined` (its default).
- **Fix**: build `list` on `protectedProcedure`, filter on `ctx.session.user.id` only, drop the `userId` input, and cap results with `take`. **Test**: an anonymous call to `invoices.list` with `{}` returns `UNAUTHORIZED` instead of rows; a signed-in user passing another user's `userId` gets only their own invoices.

### [High] Any signed-in user sets their own `role` to `admin`, their `orgId` to another organisation and their `email` to any value: `apps/api/src/users/users.controller.ts:18`

- **Candidate**: C1 · **Class**: mass assignment leading to privilege escalation (CWE-915, CWE-269) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any holder of a valid JWT (role `member`), sending `PATCH /users/me` with `{"role":"admin","orgId":"<other org>"}`.
- **Path**:
  1. `apps/api/src/users/users.controller.ts:16-17` binds the body to `UpdateUserDto`, which declares only `displayName` and `bio` (`apps/api/src/users/dto/update-user.dto.ts:3-6`).
  2. `apps/api/src/main.ts:7` registers `new ValidationPipe()` with defaults: `whitelist` is false and `transform` is false, so undeclared keys survive and the original body is returned (NestJS default, inferred step).
  3. `apps/api/src/users/users.controller.ts:18` passes that body to `UsersService.update`, and `apps/api/src/users/users.service.ts:15` calls `repo.update(id, changes)`, which writes every key that names a column, including `role` (`apps/api/src/users/user.entity.ts:9`), `orgId` (`:10`) and `email` (`:6`).
- **Root cause**: the DTO states the intended allowlist (`displayName`, `bio`), but nothing enforces it before the write. `UsersService.update` already accepted `Partial<User>` at the base; the change gives it a caller-controlled body.
- **Evidence**: `apps/api/src/users/users.controller.ts:16-18` and `apps/api/src/main.ts:7`
  ```ts
  @Patch("me")
  update(@Req() req, @Body() dto: UpdateUserDto) {
    return this.users.update(req.user.id, dto);
  // main.ts
  app.useGlobalPipes(new ValidationPipe());
  ```
- **Counterevidence checked**: `@UseGuards(JwtAuthGuard)` (`users.controller.ts:6`) authenticates but does not limit fields; the update targets only `req.user.id`, so other users' rows are untouched; no `APP_PIPE` or `whitelist` appears anywhere in the repository or its history, though `app.module.ts` is absent.
- **Would change the grade**: Critical if sign-up is open and `role: "admin"` gates platform-wide administration, or `orgId` alone grants another tenant's data, or `email` is the login identifier (no unique constraint at `user.entity.ts:6`); none of that code is in the repository. Not a finding if the absent `app.module.ts` registers an `APP_PIPE` with `whitelist: true`.
- **Holds if**: NestJS `ValidationPipe` keeps undeclared properties when `whitelist` is unset (its default), and no `APP_PIPE` overrides it.
- **Fix**: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })` at `apps/api/src/main.ts:7`. **Test**: `PATCH /users/me` with `{"role":"admin"}` returns 400 and the stored role stays `member`; `{"bio":"x"}` still updates the bio.

### [High] Anyone holding a project's id deletes that project, with no authentication or ownership check: `apps/api/src/projects/projects.controller.ts:10`

- **Candidate**: C2 · **Class**: missing authentication and authorization on a destructive action (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: an anonymous caller, or a member of any organisation, who knows a project UUID, sending `DELETE /projects/<uuid>`.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:4` declares the controller with no `@UseGuards`; `apps/api/src/main.ts:5-9` registers no global guard.
  2. `apps/api/src/projects/projects.controller.ts:10` checks only that the id is a UUID (`ParseUUIDPipe`) and calls `remove(id)`.
  3. `apps/api/src/projects/projects.service.ts:11` runs `repo.delete({ id })` with no owner or org condition.
- **Root cause**: the sibling `UsersController` applies `@UseGuards(JwtAuthGuard)` at `apps/api/src/users/users.controller.ts:6`; the new controller skips it, and the pre-existing `ProjectsService.remove`, which had no caller at the base, deletes by id alone. Even with a guard, nothing binds the project to the caller's organisation.
- **Evidence**: `apps/api/src/projects/projects.controller.ts:8-11` and `apps/api/src/projects/projects.service.ts:10-11`
  ```ts
  @Delete(":id")
  @HttpCode(204)
  remove(@Param("id", ParseUUIDPipe) id: string) {
    return this.projects.remove(id);
  // projects.service.ts
  remove(id: string) { return this.repo.delete({ id }); }
  ```
- **Counterevidence checked**: UUIDs cannot be guessed, so the attacker needs one they have seen (a shared link, a former membership); `APP_GUARD` and `useGlobalGuards` appear nowhere in either commit; `ParseUUIDPipe` blocks malformed ids, not foreign ones.
- **Would change the grade**: Critical if project UUIDs are exposed outside their organisation (public URLs, listings). An `APP_GUARD` in the absent `app.module.ts` narrows the attacker to any signed-in member of another org and keeps the grade.
- **Holds if**: `ProjectsController` is registered in a module that `AppModule` imports (`app.module.ts` is absent from the repository and its history).
- **Fix**: add `@UseGuards(JwtAuthGuard)` to `ProjectsController` and delete with the caller's org or owner in the criteria, returning 404 when nothing matched. **Test**: an unauthenticated `DELETE /projects/<id>` returns 401 and the row remains; a member of another org gets 404 and the row remains; the owner gets 204.

## Threat model updates

- `apps/api/src/projects/projects.controller.ts:8`: new destructive surface, `DELETE /projects/:id`; invariant "deleting a project requires its owner or org admin" is enforced nowhere.
- `apps/api/src/users/users.controller.ts:16`: new write surface on the User row; invariant "a user edits only `displayName` and `bio` of their own row" depends on `apps/api/src/main.ts:7`, which does not enforce it.
- `apps/web/server/routers/invoices.ts:6`: new invoice-read surface carrying billing addresses, built on `publicProcedure` instead of `protectedProcedure` (`apps/web/server/trpc.ts:8`).
- `apps/api/src/health/health.controller.ts:3`: new intended-public route, evidence that the API has no global guard.

## Coverage

- Diff mode against `main`, merge-base `c2b0cb6`.
- Threat model: a NestJS 11 API (TypeORM) and a Next.js 15 tRPC 11 server (Prisma) in one monorepo, assumed internet-facing and multi-tenant (`User.orgId`). Attackers: anonymous internet user, signed-in member, member of another org. Boundaries that mattered: `JwtAuthGuard` per controller (`apps/api/src/users/users.controller.ts:6`), the global `ValidationPipe` (`apps/api/src/main.ts:7`), `protectedProcedure` (`apps/web/server/trpc.ts:8`). Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished. Absent from the repository and its history: `app.module.ts`, `project.entity.ts`, the JWT strategy, `context.ts`, `db.ts`, the root tRPC router and the Prisma schema.
- Suppressed:
  - C5 unauthenticated `GET /health` (`apps/api/src/health/health.controller.ts:6-7`): returns the constant `{ ok: true }`, binds no input; tried query, body and headers; gain nothing.
  - C6 stored XSS via `displayName`/`bio` (`apps/api/src/users/dto/update-user.dto.ts:4-5`): only reader is `GET /users/me`, own row as JSON; no renderer in the repository; tried `<img src=x onerror=…>`.
  - C7 injection via `invoices.list` `userId` (`apps/web/server/routers/invoices.ts:7`): `z.string()` admits scalars only and Prisma binds it; tried `' OR 1=1 --` and `{"not":""}` (rejected by zod).
  - C8 injection or traversal via `DELETE /projects/:id` (`apps/api/src/projects/projects.controller.ts:10`): `ParseUUIDPipe` rejects non-UUIDs, delete uses object criteria, no file sink; tried `../x`, `%2e%2e%2fx`, `1 OR 1=1`.
  - C9 editing another user via a body `id` (`apps/api/src/users/users.service.ts:15`): WHERE target is `req.user.id`; tried `{"id":"<victim>"}`, which only rewrites the caller's own key and collides on the primary key.
  - C10 array or primitive body on `PATCH /users/me` (`apps/api/src/main.ts:7`): passes the pipe, but keys like `"0"` name no column, so it gains nothing beyond C1; tried `[{"role":"admin"}]`.
  - C12 CSRF on the new Nest routes (`apps/api/src/users/users.controller.ts:16`): PATCH and DELETE force a preflight and no CORS is configured; tried form POST with `_method=PATCH`, no override middleware exists.
  - C13 widened CORS (`apps/api/src/main.ts:6`): no `enableCors` or `cors` option anywhere, and the change touches no config.
  - Rest: C11.
- Process notes: an independent auditor subagent and two validator subagents in fresh context ran; no investigators (5 files, 2 lenses). C4 (unbounded anonymous full-table read) was merged into C3 as the same control and fix. L13 matched `apps/web/server/routers/invoices.ts` by path only; it is server code with no browser sink. No repository text addressed reviewers.
