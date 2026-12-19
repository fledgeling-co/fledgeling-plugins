# Hotspots

A hotspot is a line whose text matches a pattern that is rarely innocent: a secret with a
literal fallback, a schema that keeps unknown fields, an argument list handed to `git`. The
collector runs every pattern below over the files in scope and writes each hit to
`hotspots.txt` as `path:line`, marked `(changed)` when the change adds or edits that line. It
prints no line text, because a hit can sit on a credential.

Hotspots tell you which lines to read first. They are not coverage and not findings: a file
with no hotspot still gets its full review, and each hit is a candidate only after you read the
code around it and its `Check:` line holds. Most patterns have a common safe form, and the
`Check:` line says what separates the two.

Adapted from the precise-tier matchers of Vercel's deepsec (Apache-2.0); see `NOTICE`. Each
entry is `### Hn Ln Title`, a `Pattern:` (a POSIX extended regular expression), an optional
`Case: any` for a case-insensitive match, and the `Check:`.

### H1 L1 Development or test login path
Pattern: /dev/login|/auth/dev|/api/dev/|/test/auth|/debug/login|dev[-_]?login|dev[-_]?impersonat|impersonate[-_]?user|mock[-_]?session|createMockSession|fake[-_]?auth|auto[-_]?login|skip[-_]?auth|disable[-_]?auth|bypass[-_]?auth|auth[-_]?disabled|allow[-_]?insecure
Case: any
Check: a login, impersonation or auth skip meant for development or tests. Find every condition that turns it on and whether any can hold in production: a variable that is unset or set to the wrong value, a staging or preview build that runs with the production `NODE_ENV`, a route that ships in the same bundle. Report one that production can reach.

### H2 L1 Request header that names a user, role or test mode
Pattern: (get|header|headers|getHeader|META)[^A-Za-z]{1,6}['"](x-test|x-debug|x-mock|x-bypass|x-internal|x-user|x-role|x-admin|x-impersonat|x-override|x-auth-user|x-forwarded-user|x-remote-user|remote-user|http_x_test|http_x_user|http_x_role|http_x_admin|http_x_forwarded_user|http_x_remote_user)
Case: any
Check: the client sets any header the edge does not strip on every route that reaches this code. Trust it only when a proxy in this repository overwrites it (L12, forwarded headers).

### H3 L1 Environment variable used as an on-off switch
Pattern: process\.env\.[A-Z0-9_]*(DISABLE|SKIP|BYPASS|ALLOW_|INSECURE|NO_?AUTH|AUTH_OFF|DEBUG|MOCK|TRUST)[A-Z0-9_]*[[:space:]]*(\)|&&|\|\||\?[^?.])|(if|and|or|not)[[:space:]]+(os\.environ\.get|os\.getenv)\([[:space:]]*['"][A-Z0-9_]*(DISABLE|SKIP|BYPASS|ALLOW|INSECURE|AUTH|DEBUG|MOCK|TRUST)[A-Z0-9_]*['"][[:space:]]*\)|bool\([[:space:]]*(os\.environ|os\.getenv)
Check: an environment value is a string, and the strings `false`, `0` and `no` are truthy in JavaScript and Python, so `SKIP_AUTH=false` turns the switch on. Check how the value is parsed, what each committed environment file and deploy config sets it to, and what the switch turns off.

### H4 L1 Expected secret built from an environment variable
Pattern: `[^`]*\$\{[[:space:]]*process\.env\.[A-Za-z0-9_]*(SECRET|TOKEN|KEY|PASSWORD)[A-Za-z0-9_]*[[:space:]]*\}|['"]Bearer ['"][[:space:]]*\+[[:space:]]*process\.env\.|f['"]Bearer[[:space:]]+\{(os\.environ|os\.getenv|settings\.)
Check: when the variable is unset, the expected value becomes `Bearer undefined` in JavaScript or `Bearer None` in Python, and anyone can send that. Look for a check that refuses an empty secret before the comparison, and for a timing-safe comparison (L8).

### H5 L1 Security control behind a feature flag
Pattern: (isEnabled|isFeatureEnabled|featureFlag|feature_flag|useFlag|getFlag|variation\(|unleash|launchdarkly|growthbook|statsig|flipper|waffle\.(flag|switch)_is_active)[^;]{0,80}(auth|permission|csrf|rate[-_]?limit|verify|signature|mfa|2fa|otp|sanitiz|validat|encrypt|scope|tenant)
Case: any
Check: the control is off whenever the flag is off, unset, or the flag service cannot be reached. Find the default and the error path; a control that fails open there is the finding.

### H6 L1 Server action module
Pattern: ^[[:space:]]*['"]use server['"]
Check: each function the file exports is a POST endpoint that any client can call with any arguments, whether or not a page shows its form. Each one authenticates, authorizes and validates its own arguments (Next.js in `framework-defaults.md`).

### H7 L1 tRPC public procedure
Pattern: publicProcedure[[:space:]]*\.[[:space:]]*(input|query|mutation|use|subscription)
Check: a public procedure that reads `ctx.session`, `ctx.user` or a caller-supplied user id treats a missing session as an anonymous caller instead of refusing the call. Check whether it should be the authenticated procedure (tRPC in `framework-defaults.md`).

### H8 L1 Validation that keeps unknown fields
Pattern: \.passthrough\(\)|\.catchall\(|extra[[:space:]]*=[[:space:]]*['"]allow['"]|Extra\.allow|additionalProperties['"]?[[:space:]]*:[[:space:]]*true|fields[[:space:]]*=[[:space:]]*['"]__all__['"]|\.permit!|whitelist:[[:space:]]*false|new[[:space:]]+ValidationPipe\([[:space:]]*\)
Check: fields the schema does not declare survive validation. Follow the validated object to the write it feeds: when the model has role, owner, tenant, price or flag columns, the caller sets them (L1, mass assignment).

### H9 L1 Request input spread or copied into a write
Pattern: \.\.\.[[:space:]]*(req|request|ctx\.request|event)\.(body|query|params)|\.\.\.[[:space:]]*(await[[:space:]]+)?(req|request)\.json\(\)|Object\.assign\([^)]*(req|request)\.(body|query)|data:[[:space:]]*(req|request)\.body|\.(set|values|create|insert|update|updateOne|updateMany|findOneAndUpdate|findByIdAndUpdate|upsert)\(([^(),]*,[[:space:]]*)?(req|request)\.body[[:space:]]*[,)]|\*\*request\.(data|json|POST|form)|\*\*(await[[:space:]]+)?request\.json\(\)|->(fill|update)\(\$request->all\(\)\)|::create\(\$request->all\(\)\)|\.update\(params\)|attributes[[:space:]]*=[[:space:]]*params
Check: every field the caller sends reaches the write. Spread order decides whether server-set fields survive: `{ ...body, role: 'member' }` fixes `role`, while `{ role: 'member', ...body }` lets the body replace it (L1, mass assignment).

### H10 L2 Query operators from JSON input
Pattern: \$where|\$function|\$accumulator|mapReduce\(|\.(find|findOne|findOneAndUpdate|findOneAndDelete|updateOne|updateMany|deleteOne|deleteMany|countDocuments|exists)\([[:space:]]*(req|request)\.(body|query)|\.(find|findOne|findOneAndUpdate|findOneAndDelete|updateOne|updateMany|deleteOne|deleteMany|countDocuments|exists)\([[:space:]]*\{[^}]*(req|request)\.(body|query)\.
Check: a JSON body, or a query string parsed by `qs`, can turn a field into an object, so `{"$ne": null}` matches every document and `$where` or `$function` runs JavaScript in the database. Look for a cast to string, a schema that refuses objects, or `sanitizeFilter` (L2, query operators).

### H11 L2 Program run with arguments from a list
Pattern: (execFile|execFileSync|spawn|spawnSync|execa|execaSync|subprocess\.(run|call|Popen|check_output|check_call)|exec\.Command(Context)?|Command::new|ProcessBuilder)\([^)]*['"](git|curl|wget|tar|ssh|scp|rsync|ffmpeg|ffprobe|convert|magick|gs|zip|unzip|7z|find|sendmail|psql|mysql|pg_dump|mongodump|openssl|wkhtmltopdf|soffice|libreoffice)['"]|\([[:space:]]*['"](git|curl|wget|tar|ssh|scp|rsync|ffmpeg|convert|magick|unzip|7z|openssl)['"][[:space:]]*,[[:space:]]*\[
Check: an argument list stops the shell, not the program. A value that starts with `-` becomes an option (`--upload-pack=`, `-oProxyCommand=`, `--output=`), and git also takes `ext::` URLs. Look for `--` before positional values and a check that no value can start with `-` (L2, argument injection).

### H12 L2 Code or objects loaded from data
Pattern: pickle\.loads?\(|cPickle|yaml\.load\(|yaml\.unsafe_load|YAML\.load\(|unserialize\(|Marshal\.load|ObjectInputStream|BinaryFormatter|NetDataContractSerializer|LosFormatter|TypeNameHandling\.(All|Auto|Objects|Arrays)|enableDefaultTyping|activateDefaultTyping|node-serialize|vm\.runIn(New|This)?Context|new[[:space:]]+Function\(|[^A-Za-z_.]eval\(|torch\.load\(|joblib\.load\(
Check: each of these can run code from the data it loads, unless a safe mode is set (`yaml.load(..., Loader=SafeLoader)`, `torch.load(..., weights_only=True)`). A finding when someone other than the operator can supply or change that data.

### H13 L3 URL or host allowlist written as a pattern
Pattern: /\^?https?:\\/\\/|(RegExp|re\.compile|re\.match|re\.search|re\.fullmatch|regexp\.MustCompile|regexp\.MatchString)\([^)]*(https?:|origin|host|domain)|\.(startsWith|startswith|endsWith|endswith|includes|indexOf)\([[:space:]]*['"](https?://|\.?[A-Za-z0-9-]+\.(com|net|org|io|app|dev|co|ai)['"])
Check: an unescaped `.`, a missing end anchor, `startsWith('https://app.example.com')` (which `https://app.example.com.evil.net` passes) and `includes()` all accept hostile URLs. A sound check parses the URL and compares scheme and host exactly, or by suffix with a leading dot (L3, allowlists).

### H14 L3 Credentialed request to a URL path built from input
Pattern: https://(api\.github\.com|github\.com|gitlab\.com|api\.bitbucket\.org|bitbucket\.org|graph\.microsoft\.com|slack\.com/api|api\.stripe\.com|[a-z0-9-]+\.atlassian\.net|api\.notion\.com|api\.linear\.app|www\.googleapis\.com)[^'"`[:space:]]*\{
Check: a caller value placed in the path of a request the server sends with its own token can carry `../`, `?` or `#`. URL parsing resolves `..`, so the request reaches another endpoint with that token. Look for `encodeURIComponent` or a strict pattern on each segment, and state what the token can do (L3, path injection).

### H15 L4 Secret with a literal fallback
Pattern: (process\.env\.|import\.meta\.env\.|Deno\.env\.get\(['"]|os\.environ\.get\(['"]|os\.getenv\(['"]|ENV\.fetch\(['"]|ENV\[['"])[A-Za-z0-9_]*(SECRET|TOKEN|PASSWORD|PASSWD|PRIVATE_KEY|API_KEY|APIKEY|SIGNING_KEY|CREDENTIAL|AUTH_KEY|SESSION_KEY|JWT)[A-Za-z0-9_]*['"]?\]?\)?[[:space:]]*(\?\?|\|\||,|or)[[:space:]]*['"`][^'"`]{3,}
Check: where the variable is unset, the literal is the credential, and anyone who reads the source signs, decrypts or authenticates with it. A fallback that fails closed (throws, or refuses to start) is not a finding; one used only by a test or a local script is a hardening note (L4).

### H16 L5 Any origin allowed, possibly with credentials
Pattern: origin:[[:space:]]*(true|['"]\*['"])|Access-Control-Allow-Origin['"]?[[:space:]]*,[[:space:]]*(req|request)\.|allow_origins[[:space:]]*=[[:space:]]*\[[[:space:]]*['"]\*['"]|CORS_(ORIGIN_)?ALLOW_ALL(_ORIGINS)?[[:space:]]*=[[:space:]]*True|AllowAnyOrigin\(\)|allowedOriginPatterns\([[:space:]]*['"]\*|very_permissive\(\)|SetIsOriginAllowed\([^)]*true
Check: any origin together with credentials lets every website read signed-in responses. `*` without credentials on public data is not a finding (L5).

### H17 L6 Code fetched by a reference someone else can move
Pattern: uses:[[:space:]]*[^@[:space:]#]+@(main|master|develop|latest|v?[0-9]+(\.[0-9]+)?)([[:space:]]|$|#)|source[[:space:]]*=[[:space:]]*"(git::|github\.com/)[^"]*"|(curl|wget)[^|#]*\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da)?sh
Check: whoever can move the tag, branch or URL runs code in this build or deploy, with its secrets. A full commit SHA or a digest pins it; a Terraform `?ref=` that names a branch or tag does not (L6, pinning).

### H18 L8 Certificate or hostname check turned off
Pattern: rejectUnauthorized['"]?[[:space:]]*:[[:space:]]*false|NODE_TLS_REJECT_UNAUTHORIZED|verify[[:space:]]*=[[:space:]]*False|InsecureSkipVerify:[[:space:]]*true|CERT_NONE|_create_unverified_context|check_hostname[[:space:]]*=[[:space:]]*False|setHostnameVerifier|ALLOW_ALL_HOSTNAME_VERIFIER|NoopHostnameVerifier|danger_accept_invalid_(certs|hostnames)|ServerCertificateCustomValidationCallback[[:space:]]*=|curl[^|]*[[:space:]](-k|--insecure)([[:space:]]|$)
Check: anyone on the network path can read and change the traffic. A finding when credentials or sensitive data cross that connection outside a test (L8).

### H19 L8 Token read without verifying it
Pattern: jwt\.decode\(|jwt_decode\(|jwtDecode\(|decodeJwt\(|JWT\.decode\([^)]*,[[:space:]]*(nil|false)|verify_signature['"]?[[:space:]]*:[[:space:]]*False|ParseUnverified|insecure_decode|algorithms[[:space:]]*=[[:space:]]*\[[^]]*['"]none['"]
Check: in `jsonwebtoken` and `jwt-decode`, decode reads the claims without checking the signature; PyJWT's `jwt.decode` verifies unless told not to. Unverified claims are written by the client: fine for display, a finding when they decide identity or access (L8).

### H20 L11 Decrypted value sent to an output
Pattern: (console\.[a-z]+|logger\.[a-z]+|log\.[a-z]+|logging\.[a-z]+|print|printf|res\.(json|send)|reply\.send|Response\.json|setAttribute|captureException|captureMessage)\([^)]*(decrypt|Decrypt|plaintext|Plaintext|plainText|cleartext)
Check: a decrypted value in a log, response, error or trace is readable by everyone who reads that output, which undoes the encryption. Say who those readers are (L11).

### H21 L11 Credentials or personal data in traces or analytics
Pattern: (setAttribute|setAttributes|setTag|setTags|setExtra|setContext|setUser|addBreadcrumb|identify|track)\([^)]*(password|passwd|secret|token|authorization|cookie|api[_-]?key|ssn|card[_-]?number|cvv)
Case: any
Check: the vendor and everyone with dashboard access read these. A credential there is a finding; personal data is one when those readers are wider than the data's audience (L11).

### H22 L12 CSRF protection turned off
Pattern: csrf_exempt|csrf\.exempt|skip_forgery_protection|skip_before_action[[:space:]]*:verify_authenticity_token|null_session|VerifyCsrfToken|csrf\(\)\.disable|csrf\.disable|csrf:[[:space:]]*false|checkOrigin:[[:space:]]*false|WTF_CSRF_ENABLED[[:space:]]*=[[:space:]]*False|IgnoreAntiforgeryToken|DisableAntiforgery
Check: each exemption needs another defense on cookie-authenticated routes that change state: a signature, a bearer header or an exact `Origin` check (L12, CSRF).

### H23 L13 JSON written into an HTML script block
Pattern: __html:[[:space:]]*JSON\.stringify|<script[^>]*>.*JSON\.stringify|\.to_json\.html_safe|raw\([^)]*\.to_json
Check: `JSON.stringify` and `to_json` leave `</script>` and `<!--` intact, so a string value closes the script block and starts markup. Look for an escaper that turns `<` into `\u003c` (`serialize-javascript`, `htmlescape`, Django's `json_script`) (L13).
