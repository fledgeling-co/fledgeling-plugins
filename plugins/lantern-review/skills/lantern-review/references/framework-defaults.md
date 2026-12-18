# Framework and server defaults

A default of a framework or server is a control the code never writes down, so a reviewer who
reads only the code misses it. When a file in scope matches a section's `Files:` pattern (an
extended regular expression tested against its repository-relative path) and, where one is given,
its `Content:` pattern, read that section and check each default the configuration does not
override. Read the version in the lockfile or manifest first: defaults change between versions,
and a bullet that names a version range applies only inside it. A finding cites the configuration
line, or the configuration file where the setting is absent, names the default, and states that
the default is the inferred step in its path. Lenses L3 and L5 cover traversal, SSRF, access
rules and CORS in general; a default that only omits a hardening header goes in the hardening notes.

## Django
Files: (^|/)settings(_[^/]+|/[^/]+)?\.py$
Content: INSTALLED_APPS|ALLOWED_HOSTS|ROOT_URLCONF|DEBUG[[:space:]]*=|django\.

- `DEBUG`: the global default is False, but `startproject` writes `DEBUG = True`. Left on in the settings module production loads (trace `DJANGO_SETTINGS_MODULE` in the WSGI or ASGI file, Dockerfile or Procfile), error pages show local variables, SQL, URL patterns and every setting whose name does not match Django's redaction pattern (`API|KEY|PASS|SECRET|SIGNATURE|TOKEN`).
- `ALLOWED_HOSTS = ['*']` turns off Host validation, so `request.get_host()` returns the attacker's Host, and without `django.contrib.sites` the password-reset form builds its link on that host and sends the victim's token there. An empty list with `DEBUG` on allows only `.localhost`, `127.0.0.1` and `[::1]`.
- CSRF: the global default `MIDDLEWARE` is empty, so CSRF protection exists only while `django.middleware.csrf.CsrfViewMiddleware` is listed. Each `@csrf_exempt` view and each `CSRF_TRUSTED_ORIGINS` entry weakens it, and from Django 4.0 an entry such as `https://*.example.com` trusts any subdomain, including one where an attacker can host a page.
- Cookies: `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` default to False, so the session cookie crosses plain HTTP to a network attacker; `SESSION_COOKIE_SAMESITE` is `'Lax'` from Django 2.1. Before Django 5.0, `PickleSerializer` as `SESSION_SERIALIZER` with the `signed_cookies` engine turns a leaked `SECRET_KEY` into code execution.
- Proxy headers: `SECURE_PROXY_SSL_HEADER` and `USE_X_FORWARDED_HOST` are off by default; turning them on trusts `X-Forwarded-Proto` and `X-Forwarded-Host` that a client sends directly unless the proxy overwrites them, so `request.is_secure()` and absolute URLs follow the client. `SECURE_SSL_REDIRECT` and `SECURE_HSTS_SECONDS` are off by default, and their absence alone is a hardening note.
- Templates: `'autoescape': False` in the `OPTIONS` of a `TEMPLATES` backend turns off HTML escaping for each template it renders. Django's Jinja2 backend escapes by default, unlike plain Jinja2.
- Request limits: `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB), `DATA_UPLOAD_MAX_NUMBER_FIELDS` (1,000) and, from 4.1.7, 4.0.10 and 3.2.18, `DATA_UPLOAD_MAX_NUMBER_FILES` (100) bound one request; setting one to `None` lets a single request exhaust a shared worker's memory.

## Flask
Files: \.py$
Content: Flask\(|\.config\[|\.config\.from_|\.config\.update\(|WTF_CSRF_

- Debug: `app.run(debug=True)`, `FLASK_DEBUG=1` or `flask run --debug` starts the Werkzeug debugger, whose console runs Python for whoever reaches an error page. Its PIN (Werkzeug 0.11+) is derived from host values (username, app module path, MAC address, machine id) that a file-read bug recovers. `app.run` binds `127.0.0.1` unless `host` is set.
- CSRF: Flask has none. A form or cookie-authenticated endpoint that changes state needs Flask-WTF's `CSRFProtect` or its own token check; `WTF_CSRF_ENABLED = False`, `WTF_CSRF_CHECK_DEFAULT = False` and each `@csrf.exempt` view remove it.
- Session: the default session is a signed cookie whose JSON the client can read, so it holds no secret, and a committed `SECRET_KEY` lets anyone forge it, including Flask-Login's `_user_id`. `SESSION_COOKIE_SECURE` is False and `SESSION_COOKIE_SAMESITE` is None (attribute absent, so the browser's own rule applies) by default.
- Limits and hosts: `MAX_CONTENT_LENGTH` is unlimited by default. Flask 3.1 added `MAX_FORM_MEMORY_SIZE` (500,000 bytes), `MAX_FORM_PARTS` (1,000) and `TRUSTED_HOSTS`, which is unset by default; before 3.1 there is no host check, so `url_for(..., _external=True)` in an emailed link uses whatever Host the client sent.
- Templates: autoescaping is on only for `render_template_string` and for templates ending `.html`, `.htm`, `.xml`, `.xhtml`, and from Flask 2.2.3 `.svg`. A template named `.j2`, `.jinja` or `.txt` renders request data unescaped.
- Proxy: `ProxyFix(app.wsgi_app)` defaults to `x_for=1, x_proto=1`. A count higher than the number of real proxies, or `x_host` and `x_prefix` with no proxy that overwrites them, takes the client address, scheme and host from headers the client sends.

## FastAPI and Starlette
Files: \.py$
Content: FastAPI\(|Starlette\(|add_middleware\(|uvicorn\.run\(

- Debug: `FastAPI(debug=True)` or `Starlette(debug=True)` makes `ServerErrorMiddleware` return the traceback with source lines to the client; the default is False.
- Docs: FastAPI serves `/docs`, `/redoc` and `/openapi.json` unless `docs_url`, `redoc_url` or `openapi_url` is None, and the schema lists each route not marked `include_in_schema=False`. Report it only when it reveals an unauthenticated route the threat model treats as hidden; otherwise it is a hardening note.
- CORS: `CORSMiddleware` defaults to no origins and no credentials. With `allow_origins=["*"]` and `allow_credentials=True`, Starlette echoes the caller's `Origin` instead of `*`, so any site reads authenticated responses. `allow_origin_regex` is full-matched, and an unescaped `.` in it matches any character.
- Hosts: neither framework checks `Host` unless `TrustedHostMiddleware` is added, and that middleware's default `allowed_hosts` is `["*"]`; `request.url_for` then builds links on the client's Host.
- Proxy: uvicorn applies `X-Forwarded-For` and `X-Forwarded-Proto` (`--proxy-headers`, on by default) only from `--forwarded-allow-ips`, which defaults to `127.0.0.1`. A value of `*` in the start command or `FORWARDED_ALLOW_IPS` (read the Dockerfile, Procfile or compose file) lets any client set `request.client.host`, which defeats IP allowlists and per-IP rate limits.
- Sessions and CSRF: `SessionMiddleware` keeps the session in a signed cookie the client can read, with `https_only=False` and `same_site="lax"` by default, and a committed `secret_key` lets anyone forge it. Neither framework has CSRF protection, so a cookie-authenticated route that changes state needs its own token or `Origin` check.

## Superset
Files: (^|/)superset_config\.py$

- `SECRET_KEY`: releases up to 2.0.1 shipped a fixed default key, and a key left at that value or copied from documentation lets anyone forge an admin session cookie (CVE-2023-27524); 2.1.0 and later refuse to start with the default. `GUEST_TOKEN_JWT_SECRET` defaults to `test-guest-secret-change-me` and signs embedded-dashboard guest tokens.
- CSRF: `WTF_CSRF_ENABLED` is on by default, and each view in `WTF_CSRF_EXEMPT_LIST` has no CSRF check.
- Visitors and sign-up: `AUTH_ROLE_PUBLIC` or `PUBLIC_ROLE_LIKE` grants permissions to visitors who are not signed in, and `AUTH_USER_REGISTRATION = True` lets anyone create an account with `AUTH_USER_REGISTRATION_ROLE`.
- Query features: `ENABLE_TEMPLATE_PROCESSING` runs Jinja inside SQL Lab queries. `PREVENT_UNSAFE_DB_CONNECTIONS` is on by default and blocks SQLite and other local-file databases; turning it off lets a user who can add a database read files on the server.
- Proxy and debug: `ENABLE_PROXY_FIX` trusts the `X-Forwarded-*` headers a client sends, `DEBUG` or `FLASK_DEBUG` on exposes the Werkzeug debugger, and `TALISMAN_ENABLED = False` removes the CSP and security headers.

## Rails
Files: (^|/)(config/(application\.rb|environments/[^/]+\.rb|initializers/[^/]+\.rb)|app/controllers/application_controller\.rb)$

- CSRF: with `load_defaults` 5.2 or later, `ActionController::Base` raises on a bad token by default; older defaults rely on `protect_from_forgery` in `ApplicationController`. `skip_forgery_protection`, `skip_before_action :verify_authenticity_token` and `with: :null_session` weaken it, `ActionController::API` has none, and no strategy checks GET, so a `get` or `match ... via: :all` route that changes state is open to a cross-site link.
- Hosts: `config.hosts` (Rails 6.0+) checks Host only in development by default; production accepts any Host, so `*_url` helpers and redirects built from them point at the attacker's domain unless `default_url_options` fixes the host.
- Errors: `config.consider_all_requests_local = true` in `production.rb` returns full error pages with the backtrace, request parameters and session to any visitor.
- TLS: without `config.force_ssl = true` in production, session cookies lack `Secure` and there is no HSTS or HTTPS redirect. Check that `production.rb` sets it.
- Cookie serializer: when `cookies_serializer` is unset and `load_defaults` is below 7.0, Rails uses `:marshal`. With `:marshal`, `:hybrid` or a value ending `_allow_marshal`, anyone who knows `secret_key_base` (from a committed `config/master.key`, `config/credentials/*.key` or `secrets.yml`) sends a signed cookie that runs code.
- Active Storage: the default routes under `/rails/active_storage/` serve a blob to whoever holds its URL, with no authentication, and `config.active_storage.urls_expire_in` is nil by default, so a URL that leaks through a log, referrer or shared page stays valid. Private files need `config.active_storage.draw_routes = false` and an authenticated controller.

## Laravel
Files: (^|/)(config/(app|session|cors|sanctum)\.php|bootstrap/app\.php|app/Http/Kernel\.php|app/Http/Middleware/(VerifyCsrfToken|TrustProxies)\.php|app/Providers/(Telescope|Horizon)ServiceProvider\.php|\.env(\.[^/]+)?)$
Content: APP_(KEY|DEBUG|ENV)|Illuminate|Laravel|sanctum

- Debug: `APP_DEBUG=true`, the value in `.env.example`, renders the debug page with the stack, request data and server variables, and with `facade/ignition` below 2.5.2 it gives remote code execution (CVE-2021-3129). `config/app.php` falls back to false only when the variable is absent.
- `APP_KEY` encrypts and signs cookies and signed URLs. A committed key lets anyone decrypt and forge them, and through 5.5.40 and 5.6.29 the decrypted cookie is unserialized, so a forged cookie runs code (CVE-2018-15133).
- CSRF: `VerifyCsrfToken` runs only in the `web` middleware group, so routes in `routes/api.php` get none, and each URI in its `$except` list (from Laravel 11, `validateCsrfTokens(except: [...])` in `bootstrap/app.php`) is unchecked, with `*` matching any suffix. Sanctum's stateful mode puts session cookies on API routes for `SANCTUM_STATEFUL_DOMAINS`, which brings the CSRF requirement with them.
- Session cookie: `config/session.php` reads `secure` from `SESSION_SECURE_COOKIE`, which is unset by default, so the cookie crosses plain HTTP; `same_site` is `lax` and `http_only` is true.
- Proxies: `TrustProxies` trusts no proxy by default. `$proxies = '*'` or `trustProxies(at: '*')` takes the client IP, scheme and host from `X-Forwarded-*` headers any client can send.
- Dashboards: Telescope and Horizon are open to anyone while `APP_ENV` is `local`; elsewhere the `viewTelescope` or `viewHorizon` gate in the service provider decides. Check that a deployed `.env` does not set `APP_ENV=local` and that the gate does not return true unconditionally.

## Spring Boot and Spring Security
Files: (^|/)(application|bootstrap)(-[^/]+)?\.(properties|ya?ml)$|\.(java|kt)$
Content: HttpSecurity|SecurityFilterChain|WebSecurityConfigurerAdapter|^(management|spring|server)[.:]

- Actuator exposure: Boot 2.5 and later expose only `health` over HTTP (2.0 to 2.4 also `info`). `management.endpoints.web.exposure.include` with `*`, `env`, `configprops`, `heapdump`, `threaddump`, `loggers`, `jolokia` or `gateway` gives secrets from memory, log-level control or, on Spring Cloud Gateway before 3.1.1 and 3.0.7, code execution (CVE-2022-22947). From Boot 3.0, `env` and `configprops` show values only when `show-values` is changed from `never`.
- Actuator access: with Spring Security on the classpath and no `SecurityFilterChain` of the application's own, Boot secures each actuator endpoint except `health`. Once the application declares a chain, that rule backs off, so the application's matchers cover `/actuator/**` or `management.server.port` is unreachable from outside.
- CSRF: Spring Security checks CSRF on POST, PUT, PATCH and DELETE by default. `csrf().disable()`, `csrf(AbstractHttpConfigurer::disable)` and `ignoringRequestMatchers(...)` remove it, which is safe for a stateless bearer-token API and a finding where a session cookie authenticates the request.
- Matchers: the first matching rule wins, so a `permitAll()` on a broad pattern above a narrower `authenticated()` decides. Before Spring Framework 6.0 (Boot 3.0), Spring MVC matched a trailing slash by default, so `antMatchers("/admin")` misses `/admin/` while the controller still serves it; `mvcMatchers` and Spring Security 6's `requestMatchers` match the way MVC does.
- Consoles: `spring.h2.console.enabled=true` exposes `/h2-console`, which runs SQL and, through `CREATE ALIAS`, Java. `spring-boot-devtools` turns it on and is switched off only when the app runs from a packaged jar; `web-allow-others=true` opens it beyond localhost, and `spring.devtools.remote.secret` enables remote devtools.
- Errors and proxies: `server.error.include-stacktrace` and `include-message` default to `never` from Boot 2.3, and `always` returns internals to the client. `server.forward-headers-strategy=framework` trusts `X-Forwarded-*` from any client.

## ASP.NET Core
Files: (^|/)(appsettings(\.[^/]+)?\.json|Program\.cs|Startup\.cs|web\.config)$

- Environment: `ASPNETCORE_ENVIRONMENT` defaults to `Production`. When a deployed configuration sets `Development`, minimal hosting (.NET 6+) adds the developer exception page, which shows the stack, source lines, headers and cookies. `launchSettings.json` applies only to local runs, so read the Dockerfile, `web.config` and deployment variables.
- Hosts: the template's `"AllowedHosts": "*"` accepts any Host, and Identity's scaffolded pages build confirmation and reset links from `Request.Host` and `Request.Scheme`, so a reset request carrying the attacker's Host mails the victim's token to the attacker's domain.
- Forwarded headers: `UseForwardedHeaders` trusts only loopback proxies and one hop by default. `KnownNetworks.Clear()` with `KnownProxies.Clear()`, or `ASPNETCORE_FORWARDEDHEADERS_ENABLED=true`, which applies no proxy restriction, takes the client IP and scheme from headers any client can send.
- Antiforgery: Razor Pages validate tokens on POST by default. MVC controllers validate only with `[ValidateAntiForgeryToken]` or the global `AutoValidateAntiforgeryTokenAttribute` filter, `[ApiController]` endpoints do not, and minimal APIs (.NET 8+) validate only form-bound parameters once antiforgery middleware runs. A cookie-authenticated endpoint outside these is open to CSRF, and `[IgnoreAntiforgeryToken]` removes the check.
- Cookies: cookie authentication defaults to `SecurePolicy = SameAsRequest`, `HttpOnly = true` and `SameSite = Lax`. Behind a TLS-terminating proxy without forwarded headers the app sees HTTP and issues the auth cookie without `Secure`.
- CORS: the framework rejects `AllowAnyOrigin()` with `AllowCredentials()`, so code that wants both writes `SetIsOriginAllowed(_ => true)`, which with credentials lets any site read authenticated responses.

## Express
Files: \.(js|mjs|cjs|ts|mts|cts)$
Content: express\(\)|require\(.express.\)|from .express.|express-session

- Proxy: `trust proxy` is false by default. `app.set('trust proxy', true)` takes `req.ip`, `req.protocol` and `req.hostname` from the leftmost `X-Forwarded-*` values the client sends, which defeats IP allowlists and per-IP rate limits; a hop count or the proxy's address trusts only the real proxy.
- Errors: the built-in error handler sends the stack trace when `app.get('env')` is not `production`, and `env` is `development` when `NODE_ENV` is unset, so check that the production start command sets it.
- Parsing: Express 4 parses query strings with `qs` (`query parser` is `extended`) and `express.urlencoded` defaults to `extended: true`, so `?role[$ne]=x` arrives as an object and reaches a MongoDB filter as an operator; Express 5 defaults both to the simple parser. `express.json` caps bodies at 100kb unless `limit` raises it.
- Sessions (`express-session`): `cookie.secure` is false and `sameSite` is unset by default, and the default `MemoryStore` leaks memory and holds sessions in one process. Check that `secret` is not a literal in the repository.
- CSRF: Express has none, and the `csurf` package is deprecated. A cookie-authenticated route that changes state needs a token, an `Origin` check or `SameSite` cookies.

## Next.js
Files: \.(js|jsx|mjs|cjs|ts|tsx|mts)$
Content: NextConfig|nextConfig|from ["']next/|["']use server["']|remotePatterns

- Middleware: `middleware.ts` (renamed `proxy.ts` in Next.js 16) runs only on paths its `config.matcher` matches. The common matcher `/((?!api|_next/static|_next/image).*)` also skips any path that starts with `api`, such as `/api-admin`, and a route outside the matcher gets no middleware check. Before 15.2.3, 14.2.25, 13.5.9 and 12.3.5, a request carrying `x-middleware-subrequest` skipped middleware entirely (CVE-2025-29927), so on those versions middleware authorizes nothing.
- Server actions: each function exported from a `'use server'` file, and each inline action, is a POST endpoint any client can call with any arguments, whether or not a page renders its form, so the action authenticates, authorizes and validates its arguments itself. From Next.js 14 an action whose `Origin` differs from the host is rejected, and `experimental.serverActions.allowedOrigins` widens that check.
- Images: `/_next/image` fetches any remote URL that `images.remotePatterns` (or the deprecated `images.domains`) allows. `hostname: '**'` makes the server fetch from any host the client names, which costs optimizer CPU and reaches internal hosts that serve images. `dangerouslyAllowSVG: true` serves remote SVG from the app's origin, where it runs script unless `contentSecurityPolicy` and `contentDispositionType: 'attachment'` are set.
- Headers: Next.js sets no CSP, HSTS or `X-Frame-Options`. `headers()` in `next.config` applies only to the `source` patterns it lists, and with `output: 'export'` the `headers`, `redirects` and `rewrites` keys do nothing, so the host has to set them. A missing header alone is a hardening note.
- Client exposure: variables prefixed `NEXT_PUBLIC_` and each key of the `env` object in `next.config` are inlined into client bundles at build time, so a secret placed there is public.

## Nuxt
Files: (^|/)(nuxt|app)\.config\.[cm]?[jt]s$|(^|/)server/(api|routes|middleware|plugins)/.+\.[cm]?[jt]s$
Content: defineNuxtConfig|defineAppConfig|defineEventHandler|eventHandler

- Runtime config: keys under `runtimeConfig` stay on the server, but keys under `runtimeConfig.public`, values set through `NUXT_PUBLIC_*` variables, and the whole of `app.config.ts` are serialized into the page payload, so a secret there is public.
- Server routes: each handler in `server/api/` and `server/routes/` is a public endpoint with no authentication by default, and `server/middleware/` runs on every request with no matcher. A route prerendered through `routeRules` (`prerender: true`) or `nitro.prerender` renders once at build time with no user, and hosts serve the result without running server middleware, so it cannot depend on request-time authentication.
- Shared state: a `ref` or store declared at module scope in a composable, plugin or server file is created once per server process and shared by every request, so one user's data can render for another; `useState` is per request.
- Route rules: `cors: true` in `routeRules` sends `Access-Control-Allow-Origin: *` for the matched paths, and `headers` there apply only to those paths.

## Vite
Files: \.([cm]?[jt]s|[jt]sx|vue|svelte|astro)$
Content: import\.meta\.env|from .vite.|vite/client

- Dev server exposure: `server.host` defaults to `localhost`. `true`, `0.0.0.0` or `--host` puts the dev server on the network, where it serves source files, `/@fs/` paths that `server.fs.allow` permits outside the root, and whatever a `server.fs.deny` bypass reaches (Vite published at least four such advisories in 2025). A dev server or `vite preview` in a deployment path is a finding.
- Cross-origin reads: before 6.0.9, 5.4.12 and 4.5.6, `server.cors` defaulted to `Access-Control-Allow-Origin: *` with no Host or WebSocket origin check, so any website the developer visited could read source from a localhost dev server (CVE-2025-24010). On fixed versions, `server.allowedHosts: true` or `server.cors: true` brings that exposure back.
- Mode flags: `import.meta.env.DEV` is the negation of `PROD`, and `PROD` is true only when `NODE_ENV` was `production` at build time. `vite build` sets `production` unless `NODE_ENV` is already set, so a CI, shell or image value of `development`, or `NODE_ENV=development` in a `.env.[mode]` file, ships a build where `DEV` is true; trace what each `DEV` branch registers or exposes in the shipped bundle. `--mode` loads `.env.[mode]` and sets `MODE` without changing `NODE_ENV`, so checks on `MODE` and on `DEV` can disagree.
- Client variables: variables carrying the `envPrefix` (default `VITE_`) are inlined into client code as strings, and `define` inlines whatever it is given, so `define: { 'process.env': process.env }` publishes the build machine's environment.

## nginx
Files: (^|/)(nginx[^/]*\.conf|[^/]+\.nginx|conf\.d/[^/]+\.conf|sites-(enabled|available)/[^/]+|nginx/.+)$
Content: (location|proxy_pass|server_name|alias|listen)[[:space:]]

- `alias`: in a prefix `location` without a trailing slash (`location /static { alias /srv/static/; }`), `/static../app/.env` maps to `/srv/app/.env`, so the client reads files in the parent directory. The same off-by-slash shape in front of `proxy_pass http://up/v1/` lets the client climb the upstream path.
- Normalization: nginx matches `location` blocks against the normalized URI (percent-decoded, `.` and `..` resolved, and repeated slashes merged while `merge_slashes` is on, the default), but `proxy_pass` without a URI part forwards the raw request URI. A guard such as `location = /admin { deny all; }` misses `/admin;x` and `/admin/`, which Tomcat or Spring route to the same handler, and with `merge_slashes off`, `//admin` misses `location /admin` and reaches the upstream.
- Variables in `proxy_pass`: nginx resolves the host at request time through `resolver`, so a host built from `$host`, `$http_*`, `$arg_*` or a regex capture lets the client choose the upstream (SSRF), and a decoded capture or `$uri` in the URI part carries `%0d%0a` into the upstream request (request splitting). A fixed upstream with `$request_uri` avoids both.
- Response headers: `$uri` and `$document_uri` are decoded, so in `return 302 https://$host$uri;` or an `add_header` value a `%0d%0a` adds response headers; `$request_uri` keeps the raw form. An `add_header` at a lower level drops each `add_header` inherited from `server` or `http`, and without `always` none of them apply to 4xx and 5xx responses.
- Host: a request whose `Host` matches no `server_name` goes to the `default_server`, or to the first `server` block for that address, and `proxy_set_header Host $host` or `$http_host` passes the client's value on. Without a catch-all block that returns 444, the application receives arbitrary Host values and builds links on them. `set_real_ip_from 0.0.0.0/0` with `real_ip_header X-Forwarded-For` makes `$remote_addr` the client's choice.
- Access: `allow` and `deny` apply in order with the first match winning and are not inherited into a `location` that declares its own, and `autoindex on` lists directories.

## Apache httpd
Files: (^|/)(\.htaccess|httpd[^/]*\.conf|apache2?\.conf|(conf|conf\.d|conf-(enabled|available)|sites-(enabled|available)|extra)/[^/]+\.conf)$
Content: <(Directory|VirtualHost|Location|Files)|RewriteRule|ProxyPass|AllowOverride|Options[[:space:]]|Require[[:space:]]

- Overrides: `AllowOverride` defaults to `None` from 2.3.9 (`All` before). `AllowOverride All` on a directory users upload into lets an uploaded `.htaccess` map `.png` to the PHP handler and run code.
- Handlers: `AddHandler` and `AddType` match an extension anywhere in the file name, so `AddHandler application/x-httpd-php .php` runs `avatar.php.jpg`; `<FilesMatch "\.php$">` with `SetHandler` matches only the last extension.
- Options: the default is `FollowSymlinks` from 2.3.11 (`All` before), which serves a symlink inside the document root that points outside it, and Debian's `apache2.conf` adds `Indexes` for `/var/www`, which lists any directory without an index file.
- Access: `<Location>` matches the URL, and the httpd documentation advises against it for filesystem content because other URL forms reach the same file. On 2.4.49 and 2.4.50, a `<Directory />` that is not `Require all denied` lets `/.%2e/` traverse out of the document root and, with mod_cgi, run commands (CVE-2021-41773, CVE-2021-42013).
- Proxy: `ProxyRequests On` makes an open forward proxy. `RewriteRule` with `[P]` or `ProxyPassMatch` that places request data into the backend URL lets the client pick the backend or path, and on 2.4.0 to 2.4.55 that shape also allows request smuggling (CVE-2023-25690).

## Caddy
Files: (^|/)(Caddyfile[^/]*|[^/]+\.[Cc]addyfile|caddy[^/]*\.(json|ya?ml))$

- Path matchers are exact unless they end in `*`, so `basic_auth /admin` guards `/admin` alone and leaves `/admin/users` open. Matching is case-insensitive on the unescaped, cleaned path while `reverse_proxy` forwards the original, so an upstream that treats `%2F` or case differently can reach a path the matcher did not guard.
- Order: outside a `route` block the Caddyfile sorts directives by a fixed order rather than file order, and sibling `handle` blocks are mutually exclusive, most specific path first. Check that `basic_auth`, `forward_auth` or a denying `respond` sits in the same `handle` that proxies each protected path.
- Client address: from Caddy 2.5, `reverse_proxy` ignores incoming `X-Forwarded-*` unless the peer is in `trusted_proxies`, so `trusted_proxies static 0.0.0.0/0`, or `private_ranges` where clients share the private network, lets the client set its own address.
- Admin API: it listens on `localhost:2019` with no authentication by default. `admin 0.0.0.0:2019` exposes reconfiguration to the network, and an SSRF that can send a POST from the same host reaches it on loopback; `admin off` removes it.
- Files: `file_server` serves dotfiles such as `.env` and `.git/` unless `hide` lists them (only the active Caddyfile is hidden by default), and `browse` lists directories.

## Envoy
Files: (^|/)[^/]*envoy[^/]*\.(ya?ml|json)$
Content: static_resources|filter_chains|http_connection_manager|envoy\.

- Path normalization: `normalize_path` and `merge_slashes` are false by default and `path_with_escaped_slashes_action` keeps `%2F` unchanged, so a route or RBAC rule on `/admin` misses `/./admin`, `//admin` and `/admin%2F`, which an upstream may normalize back to the guarded path.
- External authorization: `ext_authz` with `failure_mode_allow: true` passes requests when the authorization service errors or times out, so an attacker who can slow that service gets in, and a route's `typed_per_filter_config` can disable the filter for that route. HTTP filters run in listed order, with the router last.
- Client address: with `use_remote_address` false (the default) and `xff_num_trusted_hops` 0, Envoy takes the client address from the last `X-Forwarded-For` entry, which a client at the edge writes itself, so an RBAC `remote_ip` principal or an upstream IP check trusts the client. Envoy's edge guidance sets `use_remote_address: true`, and RBAC `direct_remote_ip` reads the socket peer.
- Admin: an `admin` listener on a non-loopback address gives `/config_dump`, `/runtime_modify`, `/logging` and `/quitquitquit` to whoever reaches it.
- Underscores: `headers_with_underscores_action` defaults to `ALLOW`, so a client can send `x_user` past a filter that strips `x-user`, and an upstream that maps `_` to `-` (CGI-style frameworks) reads it as the trusted header.

## Kubernetes ingress-nginx
Files: \.(ya?ml|json)$
Content: nginx\.ingress\.kubernetes\.io|ingress-nginx|ingressClassName:[[:space:]]*nginx

- Snippets: the `configuration-snippet`, `server-snippet` and `auth-snippet` annotations insert raw nginx configuration, so anyone who can create an Ingress in any namespace can read the controller's service-account token, which reads Secrets cluster-wide (CVE-2021-25742). The ConfigMap's `allow-snippet-annotations` defaults to false from controller 1.9.0 (true before) and `annotations-risk-level` to `High`; `"true"` or `Critical` restores the exposure.
- Admission webhook: controllers before 1.11.5 and 1.12.1 let anything on the pod network that reaches the admission webhook run code in the controller (CVE-2025-1974). Kubernetes ended maintenance of the project in March 2026, so a vulnerability found after that has no fixed release.
- Shared hosts: annotations apply per Ingress object, but ingress-nginx merges each Ingress for one host into one `server` block, so a second Ingress for `/admin` on that host without the `auth-url` or `auth-type` annotations serves it without authentication. `use-regex: "true"` on one Ingress turns each path of that host into a case-insensitive regular expression.
- Client address: `use-forwarded-headers` and `enable-real-ip` default to false. Set to true with `proxy-real-ip-cidr` left at its default `0.0.0.0/0`, the client's own `X-Forwarded-For` decides `whitelist-source-range` (`allowlist-source-range`) and the address passed upstream.

## Cloudflare Workers and wrangler
Files: (^|/)wrangler(\.[^/]+)?\.(toml|jsonc?)$

- Hostnames: each route, custom domain, `workers.dev` URL and Preview URL runs the same code. `workers_dev` is on when no routes are set, and `workers_dev = false` leaves Preview URLs on until `preview_urls = false`, so Access, WAF rules or headers configured on the custom domain do not cover the other hostnames.
- Secrets: values in `vars` are plain text in the repository and the dashboard. Secrets belong in `wrangler secret put`, and `.dev.vars` and `.env` stay out of version control.
- Environments: `[env.*]` blocks do not inherit bindings or `vars`, so each lists its own; check that a preview or staging environment names different database, KV, R2 and queue ids from production.
- Static assets: with `assets` configured, a request that matches a file is served without running the Worker unless `run_worker_first` covers that path, so authentication in the Worker does not protect the files.
- Runtime flags: compatibility dates and flags change runtime behavior. Without `global_fetch_strictly_public`, a `fetch()` from the Worker to a hostname on its own zone goes straight to the origin and skips the zone's other Workers, Access and WAF.
- Service bindings: any Worker in the account can bind a named `entrypoint` and call its public methods, so those methods treat identity passed by the caller as a claim to verify.

## Cloudflare Pages static files
Files: (^|/)(_headers|_redirects|_routes\.json)$

- Scope: Netlify reads `_headers` and `_redirects` too, under different rules, so apply this section when the project deploys to Cloudflare (a wrangler file or a `pages.dev` reference). These files do not apply to responses from Pages Functions, Worker code or `_worker.js`; that code sets its own headers.
- `_headers`: rules that match a path merge, `! Name` removes a header, and a rule with an absolute URL matches only that host, so a CSP, HSTS or frame rule has to cover each path and hostname it protects.
- `_redirects`: the first match wins, and a destination that starts with `:splat` or a placeholder sends the user to any host the request names (open redirect).
- `_routes.json`: `exclude` wins over `include`, and an excluded path is served as a static asset with no Function or `_middleware` authentication. Preview and branch URLs on `pages.dev` are public unless Access covers them.

## cloudflared
Files: (^|/)(cloudflared[^/]*|cloudflared/[^/]+|config)\.ya?ml$
Content: ingress:|credentials-file:|tunnel:

- Ingress: rules match first to last and the last is the catch-all. A catch-all that points at a service instead of `http_status:404` serves it for every hostname routed to the tunnel.
- Paths: `path` is an unanchored regular expression, so without `^` and `$` it matches anywhere in the path, and the origin receives the full path.
- TLS: `noTLSVerify: true` accepts any origin certificate, and a top-level `originRequest` applies to every rule.
- Access: `originRequest.access` with `required: true`, `teamName` and `audTag` makes cloudflared verify the Access token. Without it the origin is protected only while an Access application covers each hostname.
- Services: `tcp://`, `ssh://`, `rdp://`, `unix:` and private-network routes reach internal hosts, and the credentials file or tunnel token runs the tunnel for whoever holds it.

## Vercel
Files: (^|/)vercel\.json$

- Deployment protection is a project setting, not part of `vercel.json`. Standard Protection covers preview and generated deployment URLs but not production domains, `None` leaves previews public, and a Protection Bypass for Automation secret (`VERCEL_AUTOMATION_BYPASS_SECRET`) skips it for whoever holds it. Record the setting as a fact the source cannot show, and check whether preview builds receive production environment variables.
- `rewrites` to an external `destination` make Vercel a proxy, and a destination built from request data (a path segment, query value or `has` capture) lets the client steer the proxied request.
- `crons`: Vercel calls each cron path with a GET, and so can anyone else. When `CRON_SECRET` is set, Vercel sends it as a bearer token in `Authorization`, and the handler compares it before doing work.

## Firebase hosting and functions
Files: (^|/)firebase\.json$|(^|/)functions/.+\.(js|ts)$
Content: hosting|firebase-functions|onRequest|onCall

- HTTP functions: an `onRequest` function deploys as publicly invocable, so the handler verifies the caller's ID token itself. An `onCall` handler also runs for unauthenticated callers, with `request.auth` undefined, and App Check is enforced only with `enforceAppCheck: true`.
- CDN cache: a function or Cloud Run response with `Cache-Control: public` or `s-maxage` is cached and served to later visitors. Hosting strips each cookie except `__session` and keys the cache on the URL and `__session`, so a response that depends on an `Authorization` header or other request data and sets a public cache reaches other users.
- Published files: the generated `ignore` list (`firebase.json`, `**/.*`, `**/node_modules/**`) keeps dotfiles out of the deploy. A custom `ignore` without `**/.*`, or a `public` directory set to the project root, publishes `.env` and source files.
- Preview channels: `hosting:channel:deploy` and the GitHub pull-request action publish public `web.app` URLs that use the project's production Firestore, Auth and functions, so a preview of an unreviewed branch runs against production data.

## Supabase
Files: (^|/)supabase/(config\.toml|migrations/[^/]+\.sql|functions/.+\.ts)$

- Tables from SQL: `create table` in a migration leaves row-level security off (the dashboard's table editor turns it on; SQL does not), and the default privileges in the `public` schema grant `anon` and `authenticated` access. A table the migration never runs `enable row level security` on is readable and writable through the Data API with the public anon key.
- Views: a view runs with its owner's rights and bypasses its tables' row-level security unless it is created `with (security_invoker = true)` (Postgres 15+), so a view in an exposed schema publishes rows the table policies hide.
- Edge functions: `verify_jwt` defaults to true in `config.toml`, but it accepts any JWT the project signed, including the legacy `anon` key, so it admits any visitor and the function reads the user from the token to authorize. `verify_jwt = false` removes even that check. A client created with the service-role key bypasses row-level security, so its queries carry their own owner and tenant conditions.
- Identity claims: `user_metadata` (`raw_user_meta_data`) is writable by the user through `auth.updateUser`, so a policy or function that reads a role from `auth.jwt() -> 'user_metadata'` lets users grant themselves that role; `app_metadata` is server-only. With `enable_anonymous_sign_ins` on, anonymous users get the `authenticated` role, so a policy `to authenticated` admits them unless it checks the `is_anonymous` claim.
