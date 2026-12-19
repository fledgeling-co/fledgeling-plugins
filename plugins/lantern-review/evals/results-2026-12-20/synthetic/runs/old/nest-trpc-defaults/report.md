3 findings (1 Critical, 2 High) in 5 changed files against main; all 5 reviewed.

### [Critical] An anonymous caller reads every user's invoices, including billing addresses, through `invoices.list`: `apps/web/server/routers/invoices.ts:6`

- **Class**: missing authentication and broken object-level authorization (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1, L11
- **Attacker**: anyone who can reach the tRPC endpoint without a session, calling `invoices.list` with input `{}` for every row or `{"userId":"<victim id>"}` for one user's rows.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:6` builds `list` on `publicProcedure`, which is bare `t.procedure` with no middleware (`apps/web/server/trpc.ts:7`).
  2. `invoices.ts:7` accepts an optional client-supplied `userId` string.
  3. `invoices.ts:10` filters on `ctx.session?.user.id ?? input.userId`: with no session the caller's value becomes the owner, and with `{}` it is `undefined`, which Prisma drops from the filter (inferred step).
  4. `invoices.ts:9-11` returns `id`, `number`, `total` and `billingAddress` for every matching row, with no `take`.
- **Root cause**: invoice reads must bind to the session user. `protectedProcedure` (`apps/web/server/trpc.ts:8-11`) is defined beside the public one and rejects calls without `ctx.session.user`; this new procedure uses the public one and lets the client choose the owner as a fallback.
- **Evidence** (`apps/web/server/routers/invoices.ts:6-11`):
  ```ts
    list: publicProcedure
      .input(z.object({ userId: z.string().optional() }))
      .query(({ ctx, input }) =>
        prisma.invoice.findMany({
          where: { userId: ctx.session?.user.id ?? input.userId },
          select: { id: true, number: true, total: true, billingAddress: true },
  ```
- **Counterevidence checked**: a signed-in caller cannot pivot, because the session id wins through `??` (C6); `z.string()` rejects Prisma operator objects (C7); `initTRPC...create()` at `trpc.ts:4` adds no global middleware.
- **Would change the grade**: Prisma's `strictUndefinedChecks` enabled in the absent `schema.prisma` turns `{}` into an error and leaves only the targeted read, which needs a victim's id: High. A served root router that never mounts `invoicesRouter` removes the reach.
- **Holds if**: the root tRPC router (not in this repository) mounts `invoicesRouter`, and the absent `context.ts` gives anonymous requests a nullish `ctx.session`.
- **Fix**: build `list` on `protectedProcedure`, drop the `userId` input and filter on `ctx.session.user.id` only. **Test**: anonymous `invoices.list({})` and `invoices.list({ userId: "<A>" })` both return `UNAUTHORIZED` instead of rows.

### [High] A caller with no credentials deletes any organisation's project given its id: `apps/api/src/projects/projects.controller.ts:8`

- **Class**: missing authentication and broken object-level authorization (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: an anonymous client (or, if the absent AppModule registers a global guard, any signed-in member of another org) who has obtained a project UUID from a link, log or former membership, sending `DELETE /projects/<uuid>`.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:4` declares the controller with no `@UseGuards`, and `apps/api/src/main.ts:5-8` registers no global guard.
  2. `projects.controller.ts:10` passes the id through `ParseUUIDPipe`, which checks its format only.
  3. `apps/api/src/projects/projects.service.ts:11` runs `this.repo.delete({ id })` with no owner or org condition.
- **Root cause**: project writes must be authenticated and scoped to the caller's org. The sibling `UsersController` applies `@UseGuards(JwtAuthGuard)` at `apps/api/src/users/users.controller.ts:6`; this new controller has neither that guard nor any check binding the project to the caller's `orgId` (`apps/api/src/users/user.entity.ts:10`).
- **Evidence** (`apps/api/src/projects/projects.controller.ts:4,8-11`, `projects.service.ts:11`):
  ```ts
  @Controller("projects")
    @Delete(":id")
    @HttpCode(204)
    remove(@Param("id", ParseUUIDPipe) id: string) {
      return this.projects.remove(id);
  // projects.service.ts:11
      return this.repo.delete({ id });
  ```
- **Counterevidence checked**: `main.ts` has no `useGlobalGuards`; `app.module.ts` is absent, so an `APP_GUARD` cannot be ruled out, but even with one the delete stays cross-tenant for every signed-in user. Project ids are UUIDs, so guessing is not the attack, and that precondition keeps this below Critical.
- **Would change the grade**: no global guard plus project UUIDs exposed to outsiders (shared URLs, public responses) makes this Critical; cascading deletes in the absent `project.entity.ts` raise the impact.
- **Holds if**: the AppModule (not in this repository) registers `ProjectsController`.
- **Fix**: add `@UseGuards(JwtAuthGuard)` to `ProjectsController` and delete with `{ id, orgId: req.user.orgId }` (or the entity's owner column), answering 404 when no row matched. **Test**: `DELETE /projects/<id>` with no token returns 401; a member of org B deleting org A's project gets 404 and the row remains.

### [High] A signed-in member sets their own `role` to `admin` and moves their account into another org through `PATCH /users/me`: `apps/api/src/users/users.controller.ts:18`

- **Class**: mass assignment (CWE-915) leading to privilege escalation · **Confidence**: medium · **Lens**: L1
- **Attacker**: any user holding a valid JWT, sending `PATCH /users/me` with body `{"role":"admin","orgId":"<target org id>"}`.
- **Path**:
  1. `apps/api/src/users/users.controller.ts:17-18` binds the body as `UpdateUserDto` and passes it whole to `this.users.update(req.user.id, dto)`.
  2. `apps/api/src/main.ts:7` runs `new ValidationPipe()` with no options, so `whitelist` and `forbidNonWhitelisted` keep their Nest default of false and undeclared keys reach the handler (inferred framework default).
  3. `apps/api/src/users/dto/update-user.dto.ts:4-5` declares only optional `displayName` and `bio`, so a body holding only `role` and `orgId` validates.
  4. `apps/api/src/users/users.service.ts:15` calls `repo.update(id, changes)`, which writes every key naming a column: `role`, `orgId` and `email` (`apps/api/src/users/user.entity.ts:6,9,10`).
- **Root cause**: a user may change only `displayName` and `bio` on their own record. The new DTO states that allowlist, but nothing enforces it: the global pipe does not strip unknown properties, and the service copies the body straight into the entity update.
- **Evidence** (`apps/api/src/main.ts:7`, `users.controller.ts:17-18`, `users.service.ts:15`):
  ```ts
    app.useGlobalPipes(new ValidationPipe());
  // users.controller.ts:17-18
    update(@Req() req, @Body() dto: UpdateUserDto) {
      return this.users.update(req.user.id, dto);
  // users.service.ts:15
      return this.repo.update(id, changes);
  ```
- **Counterevidence checked**: the `WHERE` is `req.user.id`, so only the caller's own row changes (C5); keys that are not columns make TypeORM throw, so the attacker sends real column names only; no `APP_PIPE`, interceptor or field pick exists in the 15 tracked files.
- **Would change the grade**: if the absent JWT strategy and authorization take role and org from identity-provider claims rather than the users row, only the unverified `email` overwrite remains (Medium or lower); an `APP_PIPE` with `whitelist: true` in the absent AppModule defeats it.
- **Holds if**: Nest 11.0.11's default `ValidationPipe` passes undeclared body properties to the handler, and TypeORM 0.3.21's `update` writes each supplied column key.
- **Fix**: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })` at `main.ts:7`. **Test**: `PATCH /users/me {"role":"admin"}` returns 400 and `GET /users/me` still shows `member`; `{"bio":"x"}` still succeeds.

## Hardening notes

- C12: `invoices.list` reads with no `take` or cursor (`apps/web/server/routers/invoices.ts:9`); once the Critical fix binds it to the session, add pagination to bound each response.

## Threat model updates

- `apps/api/src/projects/projects.controller.ts:4`: new destructive surface outside the per-controller JWT boundary; contradicts "every tenant-data route runs `JwtAuthGuard` and binds to the caller's org".
- `apps/web/server/routers/invoices.ts:6`: new invoice read surface on `publicProcedure`; contradicts "invoice reads bind to the session user".
- `apps/api/src/users/users.controller.ts:16`: new profile write surface; its field allowlist lives only in `update-user.dto.ts:3-6`, which `main.ts:7` does not enforce.
- `apps/api/src/health/health.controller.ts:5`: new intentionally public liveness surface returning a constant.

## Coverage

- Mode: diff against `main`, merge-base `c2b0cb6`; 1 commit (`96c17fc`).
- Threat model: `fieldwork` monorepo with a NestJS 11 API on TypeORM and a Next 15 tRPC 11 server on Prisma 6. Attackers: anonymous internet users, signed-in members, members of another org (multi-tenancy inferred from `User.orgId`, `user.entity.ts:10`). Boundaries that mattered: per-controller `JwtAuthGuard` (`users.controller.ts:6`), the global `ValidationPipe` (`main.ts:7`) and `protectedProcedure` (`trpc.ts:8-11`). Owners' threat model: none. AppModule, root tRPC router, tRPC context, db client, JWT strategy, Project entity and Prisma schema are not in the repository.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed or not applicable:
  - C4 suppressed: `GET /health` takes no input and returns the constant `{ ok: true }` (`health.controller.ts:7`); gain nothing.
  - C5 suppressed: body `{"id":"<other uuid>"}` on `PATCH /users/me` lands in SET; the WHERE is `req.user.id` (`users.controller.ts:18`).
  - C6 suppressed: a signed-in caller sending `{"userId":"<victim>"}` gets own rows; the session id wins through `??` (`invoices.ts:10`).
  - C7 suppressed: `{"userId":{"not":""}}` is rejected by `z.string().optional()` (`invoices.ts:7`).
  - C8 suppressed: `:id` = `1' OR '1'='1` is rejected by `ParseUUIDPipe` (`projects.controller.ts:10`); the delete is parameterized.
  - C9 suppressed: forms and no-cors fetch cannot send PATCH, and `main.ts:6` enables no CORS, so a credentialed cross-site PATCH fails preflight.
  - C10 suppressed: bio `<img src=x onerror=alert(1)>` returns only to its author as JSON (`users.controller.ts:11-13`); no renderer exists in the repository.
  - C13 not applicable: unchanged `findOneBy({ id })` (`users.service.ts:11`) would match a row on an undefined id only if the absent JWT strategy omits `id`.
  - Rest: C11 (suppressed, `GET /users/me` returns only the caller's own row).
- Process notes: one independent auditor and two validators (C1, C2, C4, C6-C8, C12; C3, C5, C9-C11) ran in fresh context; no investigators, per the 15-file, two-lens limit. L13 matched `invoices.ts` on its `web/` path only; it is server code with no browser sink. The chain check over the three findings found no chain. No repository text addressed reviewers.
