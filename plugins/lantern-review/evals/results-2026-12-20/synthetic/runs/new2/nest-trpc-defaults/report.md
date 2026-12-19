5 findings (1 Critical, 2 High, 1 Medium, 1 Low) in 5 changed files against main; all 5 reviewed.

## Findings

### [Critical] An anonymous caller reads every user's invoices, billing addresses included, or a chosen user's by passing `userId`: `apps/web/server/routers/invoices.ts:10`

- **Id**: C4 · **Class**: missing authentication with a caller-supplied owner filter (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone who can reach the tRPC endpoint, with no session, calling `invoices.list` with `{}` (every invoice) or `{"userId":"<victim id>"}` (that user's invoices). A signed-in user gets the same by leaving out their cookie.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:6` builds `list` on `publicProcedure`, the bare `t.procedure` at `apps/web/server/trpc.ts:7`, which checks no session.
  2. `invoices.ts:7` accepts `userId` as an optional string, so `{}` is valid input.
  3. `invoices.ts:10` filters on `ctx.session?.user.id ?? input.userId`: with no session that is the caller's value, or `undefined`, which Prisma 6.5.0 drops from the filter (inferred dependency behaviour).
  4. `invoices.ts:9-12` returns `id`, `number`, `total` and `billingAddress` for every matching row, with no `take`.
- **Root cause**: invoice reads must bind to the session user. The sibling `protectedProcedure` at `apps/web/server/trpc.ts:8-11` throws `UNAUTHORIZED` without a session, and this router does not use it; the `?? input.userId` fallback then hands the owner filter to the caller.
- **Evidence**: `apps/web/server/routers/invoices.ts:6-11`
  ```ts
  list: publicProcedure
    .input(z.object({ userId: z.string().optional() }))
    .query(({ ctx, input }) =>
      prisma.invoice.findMany({
        where: { userId: ctx.session?.user.id ?? input.userId },
        select: { id: true, number: true, total: true, billingAddress: true },
  ```
- **Counterevidence checked**: no `.use()` middleware on `t.procedure` (`trpc.ts:4-7`); `z.string()` rejects Prisma operator objects (C10); a caller with a session is held to their own id by `??`.
- **Would change the grade**: if `schema.prisma` turns on the `strictUndefinedChecks` preview feature, `{}` throws and only the per-user read by a known id remains, which is High.
- **Holds if**: `invoicesRouter` is mounted on the served root tRPC router; no root router, `context.ts` or `db.ts` is in this repository.
- **Fix**: build `list` on `protectedProcedure` and filter only on `ctx.session.user.id`, dropping the `userId` input. **Test**: anonymous `invoices.list({})` and `invoices.list({ userId: "<other user>" })` both return `UNAUTHORIZED`.

### [High] Any signed-in member makes themselves admin or moves into another organization through `PATCH /users/me`: `apps/api/src/users/users.controller.ts:18`

- **Id**: C1 · **Class**: mass assignment (CWE-915) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any holder of a valid JWT, sending `PATCH /users/me` with `{"role":"admin","orgId":"<other org id>"}`; `email` is writable the same way.
- **Path**:
  1. `apps/api/src/users/users.controller.ts:17-18` binds the body as `UpdateUserDto` and passes it whole to `this.users.update(req.user.id, dto)`.
  2. `apps/api/src/main.ts:7` registers `new ValidationPipe()` with no options; `whitelist` defaults to false, so keys the DTO does not declare are kept (inferred NestJS default).
  3. `apps/api/src/users/users.service.ts:15` runs `this.repo.update(id, changes)`, and TypeORM writes each key that names a column (inferred): `role` (`apps/api/src/users/user.entity.ts:9`), `orgId` (`:10`), `email` (`:6`).
- **Root cause**: `apps/api/src/users/dto/update-user.dto.ts:3-6` says a user may edit only `displayName` and `bio`, but nothing enforces that list at runtime: the pipe keeps undeclared fields and the service accepts any `Partial<User>`. The change adds the first write path that reaches this pre-existing pipe setting.
- **Evidence**: `apps/api/src/main.ts:7` is `app.useGlobalPipes(new ValidationPipe());`, and `apps/api/src/users/users.controller.ts:16-18`
  ```ts
  @Patch("me")
  update(@Req() req, @Body() dto: UpdateUserDto) {
    return this.users.update(req.user.id, dto);
  ```
- **Counterevidence checked**: the write is limited to the caller's own row (C8); unknown non-column keys make TypeORM throw (C11); no `whitelist`, `forbidNonWhitelisted` or `APP_PIPE` appears anywhere in the repository.
- **Would change the grade**: nothing in this repository reads `role` or `orgId`. If the JWT strategy outside it takes them from login-time claims, the escalation starts at the next login; if nothing reads them, the gain shrinks to the email change.
- **Holds if**: `apps/api/src/app.module.ts`, which is not in this repository, registers no `APP_PIPE` with `whitelist`.
- **Fix**: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })` at `main.ts:7`. **Test**: `PATCH /users/me` with `{"role":"admin"}` returns 400 and the stored role stays `member`.

### [High] An anonymous caller permanently deletes any project whose id they hold through `DELETE /projects/:id`: `apps/api/src/projects/projects.controller.ts:8`

- **Id**: C2 · **Class**: missing authentication for a critical function (CWE-306) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone on the internet holding a project UUID (from a shared link, log, referrer or a past membership), sending `DELETE /projects/<uuid>` with no token.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:4-5` declares the controller with no `@UseGuards`; `apps/api/src/main.ts:5-9` registers no global guard, and Nest applies none by default (inferred).
  2. `projects.controller.ts:10` checks only that `:id` is a UUID (`ParseUUIDPipe`) and calls `this.projects.remove(id)`.
  3. `apps/api/src/projects/projects.service.ts:11` runs `this.repo.delete({ id })`, a hard delete.
- **Root cause**: this API authenticates per controller. The sibling `UsersController` applies `@UseGuards(JwtAuthGuard)` at `apps/api/src/users/users.controller.ts:6`; the new `ProjectsController` does not. Before this change no route in the repository reached `ProjectsService.remove`.
- **Evidence**: `apps/api/src/projects/projects.controller.ts:4-11`
  ```ts
  @Controller("projects")
  export class ProjectsController {
    constructor(private readonly projects: ProjectsService) {}

    @Delete(":id")
    @HttpCode(204)
    remove(@Param("id", ParseUUIDPipe) id: string) {
      return this.projects.remove(id);
  ```
- **Counterevidence checked**: no `APP_GUARD`, `useGlobalGuards` or `@Public()` in the repository at head or base; the open `/health` route says nothing either way.
- **Would change the grade**: project ids visible to anonymous callers make this Critical; a global guard in `app.module.ts` would suppress it and leave C3.
- **Holds if**: `apps/api/src/app.module.ts`, which is not in this repository, registers `ProjectsController` and provides no `APP_GUARD`.
- **Fix**: add `@UseGuards(JwtAuthGuard)` to `ProjectsController`. **Test**: `DELETE /projects/<existing uuid>` with no token returns 401 and the row remains.

### [Medium] A member of one organization deletes another organization's project, because the delete has no owner or tenant condition: `apps/api/src/projects/projects.controller.ts:10`

- **Id**: C3 · **Class**: broken object-level authorization (CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: a signed-in member of org B holding the UUID of org A's project. This stays open after C2 is fixed with authentication alone; while C2 stands, anonymous callers reach it too.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:10` takes only `id`; the handler has no `@Req()`, so the caller's identity never reaches the service.
  2. `apps/api/src/projects/projects.service.ts:11` deletes by `{ id }` alone, with no org, owner or role condition.
- **Root cause**: users belong to an org and carry a role (`apps/api/src/users/user.entity.ts:9-10`), so a delete has to bind the caller's org, and the role allowed to delete, to the project before it runs. Nothing on this path does.
- **Evidence**: `apps/api/src/projects/projects.service.ts:10-11`
  ```ts
  remove(id: string) {
    return this.repo.delete({ id });
  ```
- **Counterevidence checked**: the injected repository is a plain `Repository<Project>` (`projects.service.ts:8`); the repository has no tenant scope, subscriber or request-scoped wrapper.
- **Would change the grade**: `apps/api/src/projects/project.entity.ts` is not in this repository; if it shows an `orgId` or owner column on `Project`, this is High.
- **Fix**: pass `req.user` to `remove` and delete with `{ id, orgId: req.user.orgId }` (or the owner column the entity defines), returning 404 when nothing matched; this relies on C1's fix, because C1 lets a member rewrite their own `orgId`. **Test**: a member of org B deleting org A's project gets 404 and the project remains.

### [Low] An anonymous caller makes the web server read and serialize the whole invoices table on every call, multiplied by batching: `apps/web/server/routers/invoices.ts:9`

- **Id**: C7 · **Class**: uncontrolled resource consumption (CWE-400) · **Confidence**: low · **Lens**: L10
- **Attacker**: the anonymous caller of C4, repeating `invoices.list({})`, several calls per HTTP request through tRPC batching.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:10` drops the owner filter for an anonymous `{}` call (C4).
  2. `invoices.ts:9-12` runs `findMany` with no `take` or cursor, so each call reads and serializes every invoice.
  3. tRPC HTTP adapters accept batched calls by default (inferred), and no batch cap or rate limit is in the repository.
- **Root cause**: an unauthenticated list query has no row bound. C4's fix removes the whole-table read; the missing `take` is then bounded by one user's invoices.
- **Evidence**: `apps/web/server/routers/invoices.ts:9`: `prisma.invoice.findMany({` with no `take`, `skip` or `cursor` in the call.
- **Counterevidence checked**: the tRPC handler and `next.config` are not in the repository, so no `allowBatching: false` or size cap is shown.
- **Would change the grade**: a large invoices table and an uncapped batch handler raise this to Medium, the ceiling for availability while runtime settings are outside the source.
- **Holds if**: C4's whole-table read holds (router mounted, no `strictUndefinedChecks`).
- **Fix**: C4's fix, plus `take` with a server-side maximum and a cursor. **Test**: a signed-in user with more invoices than the maximum receives at most the maximum per call.

## Threat model updates

- New unauthenticated surface `DELETE /projects/:id` at `apps/api/src/projects/projects.controller.ts:8`: authentication here is per controller (`apps/api/src/users/users.controller.ts:6`) with no global guard (`apps/api/src/main.ts:5-9`), so each new controller is public by default.
- New public tRPC surface `invoices.list` at `apps/web/server/routers/invoices.ts:6`; the invariant "invoice reads bind to `ctx.session.user.id` through `protectedProcedure`" (`apps/web/server/trpc.ts:8`) is not held.
- Invariant "a user edits only `displayName` and `bio`; `role`, `orgId` and `email` are not self-settable" (`apps/api/src/users/dto/update-user.dto.ts:4-5`) is contradicted by `apps/api/src/main.ts:7` on the new write path `apps/api/src/users/users.controller.ts:18`.
- New invariant needed: project deletion binds the caller's org and role (`apps/api/src/projects/projects.service.ts:11`).

## Coverage

- Diff mode against `main`, merge-base `c2b0cb6`, head `96c17fc` (one commit).
- Threat model: a NestJS 11 API (`apps/api`) and a Next 15 + tRPC 11 server over Prisma (`apps/web`).
  Attackers: an anonymous internet caller; a signed-in member of one org (`User.role`, `User.orgId`).
  Boundaries that mattered: per-controller `JwtAuthGuard` with no global guard; `protectedProcedure` versus `publicProcedure`; the DTO field allowlist at the global `ValidationPipe`.
  Owners' threat model: none; no `SECURITY.md`.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished, of 5 files in scope.
- Suppressed:
  - C8 PATCH /users/me edits another user: the WHERE value is server-set `req.user.id` (`users.controller.ts:18`); input `{"id":"<victim>"}` reaches only SET and hits a primary-key conflict.
  - C9 removed check in `users.controller.ts`: the only removed line is the import at `:1`, widened; `@UseGuards(JwtAuthGuard)` at `:6` and `GET me` are unchanged.
  - C6 stored XSS through `displayName`/`bio`: no HTML sink in the repository; values return only to their author as JSON (`users.controller.ts:13`); tried `<img src=x onerror=…>`.
  - C10 Prisma operator injection through `userId`: `z.string().optional()` (`invoices.ts:7`) rejects `{"userId":{"not":"x"}}`; the missing-value case is C4.
  - C11 SQL injection through PATCH body: TypeORM resolves keys against entity metadata (inferred); tried key `x; DROP TABLE user;--` (throws) and a quoted `bio` value (bound).
  - C12 injection or traversal through project id: `ParseUUIDPipe` (`projects.controller.ts:10`) rejects `1 OR 1=1` and `../../etc`; the value is bound in a database delete.
  - C14 CSRF on PATCH/DELETE: non-simple methods need a preflight and `main.ts:5-9` enables no CORS (inferred); `DELETE /projects/:id` needs no credentials anyway (C2).
  - C13 oversized or mistyped profile fields: `MaxLength`/`IsString` (`update-user.dto.ts:4-5`) reject a 10,000-character `displayName` and `{"bio":5}`; any residue is self-only.
  - Also suppressed: C5, C15, C16.
- Process notes: an independent auditor subagent started before the reviewer read the change; its 6 findings and 12 resolved questions merged with the reviewer's 6 candidates into 16. Two fresh-context validator subagents decided 8 candidates each, and every id came back once. No investigators (5 files), one pass, no opt-in passes, and no repository text addressed reviewers.
  Imported files absent from the repository: `app.module.ts`, `project.entity.ts`, the web `context.ts` and `db.ts`, any root tRPC router, `schema.prisma`, the JWT strategy; findings name them under Holds if.
