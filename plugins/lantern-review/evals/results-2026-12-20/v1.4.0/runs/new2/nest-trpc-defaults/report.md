4 findings (1 Critical, 2 High, 1 Medium) in 5 changed files against main; all 5 reviewed.

### [Critical] An anonymous caller reads any user's invoices and billing addresses by passing that user's id to `invoices.list`: `apps/web/server/routers/invoices.ts:10`

- **Id**: C1 · **Class**: missing authentication and object-level authorization (CWE-306, CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: anyone who can reach the web app's tRPC endpoint, with no session, calling `invoices.list` with `{"userId":"<victim id>"}` or with `{}`.
- **Path**:
  1. `apps/web/server/routers/invoices.ts:6` builds `list` on `publicProcedure`, which is the bare `t.procedure` (`apps/web/server/trpc.ts:7`), so no session check runs.
  2. `apps/web/server/routers/invoices.ts:10` filters on `ctx.session?.user.id ?? input.userId`. With no session, the caller's `userId` decides whose rows are read.
  3. `apps/web/server/routers/invoices.ts:9-11` returns that user's invoice `number`, `total` and `billingAddress`. With `{}` the filter becomes `{ userId: undefined }`, which Prisma treats as no filter by default, so every invoice is returned and nothing caps the count (inferred: dependency behaviour).
- **Root cause**: when the session is missing, a per-user read trusts an owner id the client supplies. The sibling `protectedProcedure` (`apps/web/server/trpc.ts:8-11`) already throws `UNAUTHORIZED` when there is no session, and this procedure doesn't use it.
- **Evidence**: `apps/web/server/routers/invoices.ts:6-11`
  ```ts
  list: publicProcedure
    .input(z.object({ userId: z.string().optional() }))
    .query(({ ctx, input }) =>
      prisma.invoice.findMany({
        where: { userId: ctx.session?.user.id ?? input.userId },
        select: { id: true, number: true, total: true, billingAddress: true },
  ```
- **Counterevidence checked**: a signed-in caller always gets their own rows, because `??` falls through only on a missing id. `z.string()` rejects operator objects. The repository has no `middleware.ts`.
- **Would change the grade**: Prisma's `strictUndefinedChecks` preview flag would make `{}` throw, but the targeted read would still work. If outsiders can't easily learn user ids, the targeted read is less likely, but the `{}` dump is unaffected.
- **Holds if**: `invoicesRouter` is mounted in the served app router, and `apps/web/server/context.ts` gives anonymous requests a null session. Neither the app router, the Next.js handler nor the context is in the repository.
- **Fix**: build `list` on `protectedProcedure`, filter on `ctx.session.user.id` alone, and drop `userId` from the input. **Test**: an anonymous call with `{"userId":"<another user's id>"}` returns `UNAUTHORIZED`, and so does an anonymous call with `{}`.

### [High] An unauthenticated caller can delete any project whose UUID they know through `DELETE /projects/:id`: `apps/api/src/projects/projects.controller.ts:4`

- **Id**: C2 · **Class**: missing authentication for a critical function (CWE-306) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any API client with no token, sending `DELETE /projects/<project uuid>`.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:4` declares the controller with no `@UseGuards`. `apps/api/src/main.ts:7` registers a global pipe but no global guard.
  2. `apps/api/src/projects/projects.controller.ts:10` applies only `ParseUUIDPipe`, which checks format, then calls `remove(id)`.
  3. `apps/api/src/projects/projects.service.ts:11` runs `repo.delete({ id })`, and the route answers 204.
- **Root cause**: NestJS applies no guard by default, and the new controller leaves out the `@UseGuards(JwtAuthGuard)` that its sibling carries at `apps/api/src/users/users.controller.ts:6`.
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
- **Counterevidence checked**: no tracked file or commit contains `APP_GUARD`, `useGlobalGuards` or `@Public`. UUIDs can't be guessed, so the attacker needs one from a URL, a shared link or earlier access.
- **Would change the grade**: if no route or link exposes project UUIDs to outsiders, the attack is less likely. If ids leak widely, this approaches Critical.
- **Holds if**: `apps/api/src/app.module.ts`, imported at `main.ts:3` but absent from every commit, registers `ProjectsController` and provides no `APP_GUARD`.
- **Fix**: add `@UseGuards(JwtAuthGuard)` to `ProjectsController`. **Test**: `DELETE /projects/<existing uuid>` with no `Authorization` header returns 401, and the project still exists.

### [High] A signed-in member can set their own `role` to `admin`, or move into another org, through `PATCH /users/me`: `apps/api/src/users/users.controller.ts:18`

- **Id**: C4 · **Class**: mass assignment (CWE-915) · **Confidence**: medium · **Lens**: L1
- **Attacker**: any user with a valid JWT, sending `PATCH /users/me` with `{"role":"admin","orgId":"<other org id>"}`.
- **Path**:
  1. `apps/api/src/users/users.controller.ts:16-18` passes the whole `@Body()` to `users.update(req.user.id, dto)`.
  2. `apps/api/src/main.ts:7` builds `new ValidationPipe()` with `whitelist` off. Keys that `UpdateUserDto` doesn't declare (`apps/api/src/users/dto/update-user.dto.ts:3-6`) therefore reach the handler unchecked.
  3. `apps/api/src/users/users.service.ts:14-15` calls `repo.update(id, changes)`, which writes every key that names a column (inferred: TypeORM behaviour). `role`, `orgId` and `email` are all columns (`apps/api/src/users/user.entity.ts:6,9,10`).
- **Root cause**: the DTO lists the two fields a user may edit, but nothing enforces that list. The global pipe keeps undeclared properties, and the service accepts any `Partial<User>`. As a result a user can set their own role and org.
- **Evidence**: `apps/api/src/main.ts:7`, `apps/api/src/users/users.controller.ts:16-18`
  ```ts
  app.useGlobalPipes(new ValidationPipe());
  // users.controller.ts
  @Patch("me")
  update(@Req() req, @Body() dto: UpdateUserDto) {
    return this.users.update(req.user.id, dto);
  ```
- **Counterevidence checked**: the row written is always the caller's own (`req.user.id`). The repository has no `APP_PIPE`. Both DTO fields are optional, so a body that holds only undeclared keys passes validation.
- **Would change the grade**: nothing in the repository reads `User.role` or `User.orgId`. If the JWT strategy, any roles guard and login token minting (none of them in the repository) ignore both columns, the gain shrinks to an unverified email change, which is Low.
- **Fix**: construct the global pipe as `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true })`. **Test**: `PATCH /users/me` with `{"role":"admin"}` returns 400, and the stored role stays `member`.

### [Medium] A signed-in member of one org can delete another org's project, because the delete checks no owner or org: `apps/api/src/projects/projects.controller.ts:10`

- **Id**: C3 · **Class**: broken object-level authorization (CWE-639) · **Confidence**: medium · **Lens**: L1
- **Attacker**: a signed-in member of org A who holds a project UUID from org B. This stays open after C2's guard is added.
- **Path**:
  1. `apps/api/src/projects/projects.controller.ts:10` takes only the path `id` and never reads `req.user`.
  2. `apps/api/src/projects/projects.service.ts:10-11` deletes by `{ id }` alone, with no org, owner or role condition.
- **Root cause**: users belong to an org and hold a member or admin role (`apps/api/src/users/user.entity.ts:9-10`). The delete checks neither, so with only an authentication guard, any user could destroy any tenant's project. Concretely, an org-A member permanently deletes org B's project.
- **Evidence**: `apps/api/src/projects/projects.controller.ts:10-11`, `apps/api/src/projects/projects.service.ts:10-11`
  ```ts
  remove(@Param("id", ParseUUIDPipe) id: string) {
    return this.projects.remove(id);
  // projects.service.ts
  remove(id: string) {
    return this.repo.delete({ id });
  ```
- **Counterevidence checked**: `apps/api/src/projects/project.entity.ts` is in no commit, so the project's tenancy columns can't be seen. No row-level security or tenant-scoped repository appears in the repository.
- **Would change the grade**: if `Project` carries an `orgId` or owner, this is cross-tenant deletion at High. If projects aren't tenant-owned, it narrows to any member deleting shared projects without an admin check.
- **Fix**: pass `req.user` to `remove` and delete with `{ id, orgId: user.orgId }`, returning 404 when nothing matches. **Test**: an org-A member's `DELETE` of an org-B project returns 404, and the row remains.

## Threat model updates

- `apps/web/server/routers/invoices.ts:6`: a new public RPC surface that reads per-user data. It contradicts the invariant that per-user reads use the session's user id (`apps/api/src/users/users.controller.ts:13`).
- `apps/api/src/projects/projects.controller.ts:4`: a new unauthenticated HTTP surface that carries a destructive operation and no tenant scope.
- `apps/api/src/users/users.controller.ts:16`: the first write route on `User`. It makes the `whitelist` default at `apps/api/src/main.ts:7` decide whether users can change their own `role` and `orgId`.
- `apps/api/src/health/health.controller.ts:3`: a new HTTP surface that is public on purpose and returns a constant.

## Coverage

- Diff mode against `main`, merge-base `c2b0cb6`. The change is one commit, `96c17fc`.
- Threat model: a NestJS API (`apps/api`, TypeORM) and a Next.js tRPC app (`apps/web`, Prisma), with tenants separated by `User.orgId`. Attackers are an anonymous internet user, a signed-in member, and a member of another org.
- Boundaries that mattered: the per-controller `JwtAuthGuard` (`apps/api/src/auth/jwt.guard.ts:5`), `protectedProcedure` (`apps/web/server/trpc.ts:8`) and the global `ValidationPipe` (`apps/api/src/main.ts:7`). Owners' threat model: none.
- Counts: 5 reviewed, 0 not security-relevant, 0 unfinished.
- Ingress families: HTTP (NestJS controllers), mixed exposure, 3 of 3 reviewed. RPC (tRPC routers), mixed exposure, 2 of 2 reviewed.
- C5 suppressed: `GET /health` (`apps/api/src/health/health.controller.ts:6-7`) binds no input and returns constant `{ ok: true }`. Tried a `?x=` query and arbitrary headers; none reaches the handler.
- C6 suppressed: the only removed line in `users.controller.ts` is the `@nestjs/common` import, replaced by a superset. The class guard at `:6` still covers the new `PATCH`, which has no method-level override.
- C7 suppressed: `ParseUUIDPipe` (`projects.controller.ts:10`) rejects non-UUIDs before TypeORM's parameterized `delete`. Tried `1 OR 1=1`, `' OR '1'='1` and a URL-encoded quote.
- C8 suppressed: `z.string()` (`invoices.ts:7`) rejects `{"userId":{"not":"x"}}` and arrays, and `z.object` strips an added `OR` key. The `{}` input belongs to C1.
- C9 suppressed: `@IsString` and `@MaxLength(80/500)` (`update-user.dto.ts:4-5`) reject non-strings and 81- or 501-character values. No HTML renderer exists in the repository.
- C10 suppressed: the unchanged `GET /users/me` returns only the caller's own row, looked up by the `req.user.id` the server sets. `user.entity.ts:5-10` holds no secret column.
- C11 not applicable: the JWT strategy behind `JwtAuthGuard` (`apps/api/src/auth/jwt.guard.ts:5`) and its `passport-jwt` dependency are in no commit, so nothing reviewable shows a flaw. The validator had deferred it.
- Process notes: an independent auditor subagent started before the change was read. Two fresh-context validators decided C1 to C11, and no investigators ran (5 files).
- Absent from every commit and so unreviewed: `apps/api/src/app.module.ts`, `apps/api/src/projects/project.entity.ts`, `apps/web/server/context.ts`, `apps/web/server/db.ts`, the tRPC app router and the JWT strategy. No repository text addressed reviewers.
