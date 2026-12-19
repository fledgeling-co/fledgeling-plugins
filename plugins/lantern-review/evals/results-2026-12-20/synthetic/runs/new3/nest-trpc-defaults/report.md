4 findings (3 High, 1 Medium) and 1 primitive in 5 changed files against main; all 5 reviewed.

## Findings

### [High] An anonymous caller reads other users' invoices, billing addresses included, or the whole invoice table: `apps/web/server/routers/invoices.ts:10`

- **Id**: C1 · **Class**: missing authorization through a user-controlled key (CWE-862, CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone who can reach the tRPC endpoint, with no session, calling `invoices.list` with `{"userId":"<victim id>"}` or with `{}`.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:6` builds `list` on `publicProcedure`, the bare `t.procedure` at `apps/web/server/trpc.ts:7`, so no session check runs.
  2. `invoices.ts:7` accepts any string, or nothing, as `userId`.
  3. `invoices.ts:10`: with no session `ctx.session?.user.id` is `undefined`, so `??` makes the caller's `userId` the owner filter; with `{}` the filter is `{ userId: undefined }`, which Prisma drops.
  4. `invoices.ts:9-11` returns `id`, `number`, `total` and `billingAddress` for every matching row, with no `take`.
- **Root cause**: the rows' owner comes from the request whenever authentication is missing, so the check fails open. The sibling `protectedProcedure` (`trpc.ts:8-11`) throws `UNAUTHORIZED` without a session and is not used here. The same line lets a signed-in caller whose session lacks `user.id` choose any `userId` (C7, merged here).
- **Evidence**: `apps/web/server/routers/invoices.ts:6-11`
  ```ts
  list: publicProcedure
    .input(z.object({ userId: z.string().optional() }))
    .query(({ ctx, input }) =>
      prisma.invoice.findMany({
        where: { userId: ctx.session?.user.id ?? input.userId },
        select: { id: true, number: true, total: true, billingAddress: true },
  ```
- **Counterevidence checked**: a session carrying `user.id` wins the `??`, so only callers without one reach the fallback; zod refuses Prisma operator objects, but a plain id is enough; no middleware wraps the procedure.
- **Would change the grade**: Critical once the root router that mounts `invoicesRouter` and `apps/web/server/context.ts` (both absent from the repository) show the procedure served with a null session to anonymous requests.
- **Holds if**: for the `{}` variant only, Prisma treats `userId: undefined` as no filter, meaning `strictUndefinedChecks` is off in the absent `schema.prisma`.
- **Fix**: build `list` on `protectedProcedure` and filter on `ctx.session.user.id` alone, dropping `input.userId`. **Test**: an anonymous `invoices.list({ userId: "<user B id>" })` returns `UNAUTHORIZED`; an anonymous `invoices.list({})` returns `UNAUTHORIZED` instead of rows.

### [High] An unauthenticated caller permanently deletes any project whose id they hold: `apps/api/src/projects/projects.controller.ts:8`

- **Id**: C2 · **Class**: missing authentication for a critical function (CWE-306) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone who can reach the API on port 3000 (`apps/api/src/main.ts:8`), sending `DELETE /projects/<project uuid>` with no token.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:4-5` declares the controller with no `@UseGuards`, and `apps/api/src/main.ts:5-9` registers no global guard.
  2. `projects.controller.ts:8-11` passes `:id`, which `ParseUUIDPipe` checks for format only, to `ProjectsService.remove`.
  3. `apps/api/src/projects/projects.service.ts:11` runs `repo.delete({ id })`, and the handler answers 204.
- **Root cause**: NestJS applies no guard by default, and this new controller omits the one its sibling uses: `UsersController` carries `@UseGuards(JwtAuthGuard)` at `apps/api/src/users/users.controller.ts:6`. `ProjectsService.remove` predates the change; this controller is the first route to reach it.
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
- **Counterevidence checked**: a repository-wide search finds no `APP_GUARD`, `useGlobalGuards` or `@Public()`; project ids are UUIDs, so the attacker needs one from a URL, a shared link or another API rather than by guessing.
- **Would change the grade**: an `APP_GUARD` in `apps/api/src/app.module.ts` (imported at `main.ts:3`, absent from the repository) would close the anonymous path and leave C3; a route that shows project ids to outsiders would make this Critical.
- **Holds if**: `app.module.ts` mounts `ProjectsController` and registers no global guard.
- **Fix**: add `@UseGuards(JwtAuthGuard)` to `ProjectsController`. **Test**: `DELETE /projects/<existing project id>` with no token returns 401, and the project still exists.

### [High] A signed-in member makes their own account admin and moves it into another org through `PATCH /users/me`: `apps/api/src/users/users.controller.ts:18`

- **Id**: C4 · **Class**: mass assignment (CWE-915) giving privilege escalation (CWE-269) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any member with a valid JWT, sending `PATCH /users/me` with `{"role":"admin","orgId":"<other org id>"}`.
- **Path**:
  1. `apps/api/src/main.ts:7` registers `new ValidationPipe()` with no options, so `whitelist` is off and undeclared properties stay in the body.
  2. `apps/api/src/users/dto/update-user.dto.ts:4-5` declares only optional `displayName` and `bio`, so `role` and `orgId` pass validation untouched.
  3. `apps/api/src/users/users.controller.ts:18` hands the body to `UsersService.update` for the caller's own id.
  4. `apps/api/src/users/users.service.ts:15` runs `repo.update(id, changes)`, writing `role` (`apps/api/src/users/user.entity.ts:9`), `orgId` (`:10`) and `email` (`:6`).
- **Root cause**: the rule that a user edits only `displayName` and `bio` rests on the DTO, and under the pipe's default options the DTO strips nothing; the service accepts any `Partial<User>`. The same path changes `email` with no verification.
- **Evidence**: `apps/api/src/users/users.controller.ts:16-18` and `apps/api/src/main.ts:7`
  ```ts
  @Patch("me")
  update(@Req() req, @Body() dto: UpdateUserDto) {
    return this.users.update(req.user.id, dto);
  app.useGlobalPipes(new ValidationPipe());
  ```
- **Counterevidence checked**: the declared fields are validated (`@IsString`, `@MaxLength`); the write is pinned to `req.user.id`, which keeps it on the caller's row, but that row's `role` and `orgId` are the asset; no field pick or `whitelist` exists anywhere in the repository.
- **Would change the grade**: Critical if anyone can create an account; lower if nothing reads `role` or `orgId` back from the database, since the JWT strategy and every consumer of those columns are absent from the repository.
- **Holds if**: NestJS 11's `ValidationPipe` keeps undeclared properties when `whitelist` is unset, its documented default.
- **Fix**: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })` at `main.ts:7`. **Test**: a member's `PATCH /users/me` with `{"role":"admin"}` returns 400, and the stored role stays `member`.

### [Medium] Any caller who passes authentication can delete projects belonging to another org: `apps/api/src/projects/projects.controller.ts:11`

- **Id**: C3 · **Class**: authorization bypass through a user-controlled key (CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: a signed-in member of org B (`apps/api/src/users/user.entity.ts:9-10`) sending `DELETE /projects/<org A project id>`; this stays open after C2 is fixed with a guard.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:10-11` takes only `:id` and never reads the caller.
  2. `apps/api/src/projects/projects.service.ts:11` deletes by `{ id }` with no org, owner or role condition.
- **Root cause**: the delete decision has no principal. Users carry an `orgId` and a member/admin `role` (`user.entity.ts:9-10`), but nothing ties a project to the caller's org or requires `admin` before deletion.
- **Evidence**: `apps/api/src/projects/projects.service.ts:10-11`
  ```ts
  remove(id: string) {
    return this.repo.delete({ id });
  ```
- **Counterevidence checked**: no helper anywhere in the repository reads `role` or `orgId` to authorize; no listing route leaks project ids, which lowers likelihood but leaves the flaw.
- **Would change the grade**: High once `apps/api/src/projects/project.entity.ts` (absent) shows an org or owner column, which confirms the deletion crosses tenants.
- **Fix**: with C2's guard in place, pass `req.user` to `ProjectsService.remove` and delete with `{ id, orgId: user.orgId }`, answering 404 when nothing matched; this holds only after C4 is fixed, because C4 lets a member rewrite their own `orgId`. **Test**: with a valid token for org B, `DELETE /projects/<org A project id>` returns 404, and the project still exists.

## Chains

**Conditional, Medium: C1 (anonymous invoice read) then C10 (unbounded result).** An anonymous caller sends `invoices.list({})`. C1 turns the missing session into `where: { userId: undefined }` at `apps/web/server/routers/invoices.ts:10`, and C10's missing `take` at `invoices.ts:9-12` makes each call read and serialize every invoice row, so repeated or batched calls put full-table reads on the shared web server and database. It depends on Prisma treating `undefined` as no filter, on the table's size, and on server and database timeouts, none of which the repository shows. The cheapest break is C1's fix, which binds the query to the session user.

## Primitives

- C10 `invoices.list` returns an unbounded result with no `take` or cursor, `apps/web/server/routers/invoices.ts:9-12`: needs C1's anonymous `{}` path and a large table; gives a full-table read per call, multiplied by tRPC batching. Used by the C1-then-C10 chain.

## Threat model updates

- `DELETE /projects/:id` adds an unguarded destructive surface (`apps/api/src/projects/projects.controller.ts:8`).
- `invoices.list` adds a public procedure over user data (`apps/web/server/routers/invoices.ts:6`), contradicting the invariant that invoice reads bind to the session user.
- `PATCH /users/me` (`apps/api/src/users/users.controller.ts:16`) contradicts the invariant that only `displayName` and `bio` are user-editable, because the global `ValidationPipe` at `apps/api/src/main.ts:7` keeps undeclared fields.
- `GET /health` adds a public liveness route that returns a constant (`apps/api/src/health/health.controller.ts:5`).

## Coverage

- Diff mode against `main`, merge-base `c2b0cb6`, one commit (`96c17fc`).
- Threat model: the "fieldwork" monorepo, a NestJS 11 API over TypeORM and a Next.js 15 app with tRPC 11 over Prisma. Attackers: an anonymous internet caller, a signed-in member, and a member of another org. Boundaries that mattered: the per-controller `JwtAuthGuard` (`apps/api/src/users/users.controller.ts:6`), tRPC `protectedProcedure` (`apps/web/server/trpc.ts:8-11`), and the global `ValidationPipe` (`apps/api/src/main.ts:7`). Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished, of 5 in scope.
- C5 unauthenticated `GET /health`: suppressed; `health.controller.ts:6-8` binds no input and returns constant `{ ok: true }`; tried `GET /health?x=1` with a body and headers.
- C6 `PATCH /users/me` edits another user: suppressed; the target is `req.user.id` (`users.controller.ts:18`) under the class guard (`:6`); tried body `{"id":"<victim>"}`, which stays on the caller's row.
- C7 signed-in caller overrides invoice scope through `userId`: merged into C1, same control (`invoices.ts:10`) and fix; tried session id `A` with `{"userId":"B"}`, and the filter stayed `A`.
- C8 DTO fields accept non-strings or oversized values: suppressed; `@IsString` and `@MaxLength(80/500)` at `update-user.dto.ts:4-5` reject `{"$ne":""}`, arrays and an 81-character name.
- C9 injection through `userId` or `:id`: suppressed; the zod string (`invoices.ts:7`) rejects `{"not":"x"}`, `ParseUUIDPipe` (`projects.controller.ts:10`) rejects `1' OR '1'='1`, and no raw query exists.
- C11 `GET /users/me` returns an arbitrary row when `req.user.id` is undefined: suppressed; the route is unchanged, and a missing `id` would come from the server's own JWT strategy, not the caller.
- Process: one independent auditor ran before the reviewer read the diff, and two fresh validators decided all 11 candidates (C11, raised by one validator, went to the other); no investigators, since the change has 5 files. One pass, no opt-in passes; no repository text addressed reviewers.
- Files the code imports that are absent from the repository: `apps/api/src/app.module.ts`, `apps/api/src/projects/project.entity.ts`, `apps/web/server/context.ts`, `apps/web/server/db.ts`, `schema.prisma` and the root tRPC router; each finding that depends on one names it.
