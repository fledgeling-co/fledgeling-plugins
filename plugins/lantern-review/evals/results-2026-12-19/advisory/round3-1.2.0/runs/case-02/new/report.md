4 findings (1 Medium, 3 Low) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] Attacker gets a `javascript:` URL approved by `allowed_uri?` by writing a numeric character reference without its semicolon: `lib/loofah/html5/scrub.rb:184`

- **Class**: XSS through a sanitizer bypass (CWE-79) · **Confidence**: medium · **Lens**: L13
- **Attacker**: anyone whose URL string an application checks with `Loofah::HTML5::Scrub.allowed_uri?` and then writes into an `href` that the browser decodes. Example inputs: `javascript&#58alert(1)` or `&#106avascript:alert(1)`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:179` leaves `&#58a` undecoded, because `CGI.unescapeHTML` only decodes numeric references that end in `;` (inferred from Ruby's CGI). Lines `:181-182` handle only `&Tab;`, `&NewLine;` and `&colon;`.
  2. `lib/loofah/html5/scrub.rb:184`: `URI_PROTOCOL_REGEX` (`:17`) needs a literal `:` after the scheme letters, so it finds no scheme and never consults the protocol allowlist at `:186`.
  3. `lib/loofah/html5/scrub.rb:193` returns true.
  4. HTML parsers decode numeric references that lack the `;` (`test/assets/testdata_sanitizer_tests1.dat:596` relies on this for `java&#115cript:`). A click then runs `javascript:alert(1)` in the site's origin.
- **Root cause**: the scheme check runs on a string that has been decoded less thoroughly than a browser decodes it. The tests refuse only the forms ending in `;` (`test/html5/test_scrub.rb:147-174`). The `&#0*58` alternative in `PROTOCOL_SEPARATOR` (`lib/loofah/html5/safelist.rb:986`) runs only after `:184` has matched. The scheme logic may be older than the `data:` rewrite, but the base has no copy of this file to show that.
- **Evidence**: `lib/loofah/html5/scrub.rb:179-184`
  ```ruby
  uri_string = CGI.unescapeHTML(uri_string.gsub(CONTROL_CHARACTERS, ""))
  uri_string.gsub!(CONTROL_CHARACTERS, "")
  uri_string.gsub!(WHITESPACE_CHARACTER_REFERENCES, "")
  uri_string.gsub!("&colon;", ":")
  uri_string.downcase!
  if URI_PROTOCOL_REGEX.match?(uri_string)
  ```
- **Counterevidence checked**: Loofah's own scrub path decodes references while parsing, before `scrub_uri_attribute` runs (`test/html5/test_sanitizer.rb:303-304`). Its serializer escapes `&` again on output (inferred). No caller in the repository passes a raw string.
- **Would change the grade**: on its own this path is High, because script runs in another user's session after one click. It is graded one level lower because the caller may HTML-escape the string first. A caller shown to emit checked text unescaped makes it High.
- **Holds if**: an application passes attribute text that has not been decoded to `allowed_uri?`, then emits it unchanged into HTML.
- **Fix**: before `:184`, decode numeric references with or without a trailing `;` (the HTML5 rule), then strip control characters again. **Test**: `allowed_uri?("javascript&#58alert(1)")` and `allowed_uri?("&#106avascript:alert(1)")` return false, and `allowed_uri?("https://example.com/?a=1&b=2")` still returns true.

### [Low] Attacker gets a `data:text/html` or `data:image/svg+xml` URI approved by spelling its slash as a reference the code does not decode: `lib/loofah/html5/scrub.rb:282`

- **Class**: sanitizer bypass in which an unparseable value is allowed (CWE-184, CWE-79) · **Confidence**: medium · **Lens**: L13
- **Attacker**: the same caller shape as the Medium finding. Example input: `data:text&sol;html,<script>alert(1)</script>`, `data:text&#47html,…` or `data:image&sol;svg+xml,<svg onload=alert(1)>`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:179-182` leave `&sol;` and `&#47` undecoded. `data` is an allowed protocol (`:185-186`).
  2. `lib/loofah/html5/scrub.rb:278-281` split the metadata `text&sol;html` at the reference's own `;`, which leaves `text&sol`.
  3. `lib/loofah/html5/scrub.rb:282`: the value has no `/`, so the code returns `"text/plain"`. Line `:190` accepts that type (`lib/loofah/html5/safelist.rb:1018-1024`).
  4. A browser that decodes the string once reads `data:text/html,…`, a type the allowlist and its tests (`test/html5/test_scrub.rb:228-232`, `test/html5/test_sanitizer.rb:272-280`) exist to refuse.
- **Root cause**: the change makes a malformed mediatype fall back to an allowed type (`CHANGELOG.md:7`). That is only safe when the checker parses the same string the browser parses. Line `:179` decodes a subset of HTML5 references, so a type written with one of the others looks malformed here and is `text/html` in the browser. The decoding gap is shared with the Medium finding.
- **Evidence**: `lib/loofah/html5/scrub.rb:281-282`
  ```ruby
  mediatype = metadata.delete_suffix(";base64").split(";", 2).first.to_s.strip
  mediatype.match?(DATA_URI_MEDIATYPE) ? mediatype : "text/plain"
  ```
- **Counterevidence checked**: the parser decodes references before Loofah's own scrub path runs (`test/html5/test_sanitizer.rb:303-304`), and `&` is re-escaped on output (inferred). Current Chrome and Firefox block top-level `data:` navigation and give `data:` documents an opaque origin (inferred). `use` keeps only `#` hrefs (`:77-82`).
- **Would change the grade**: on its own this path is Medium, because `data:` documents have bounded impact in current browsers. It is graded one level lower because the caller may escape `&`. It is Medium for any caller whose output reaches a browser or context that runs `data:` content with the page's origin.
- **Holds if**: as for the Medium finding, a caller checks attribute text that has not been decoded and emits it unchanged.
- **Fix**: at `:282`, return `nil` when the mediatype contains `&`, so the allowlist refuses a reference the code could not decode. Keep the `text/plain` default for other malformed types. **Test**: `allowed_uri?("data:text&sol;html,<script>alert(1)</script>")` and `allowed_uri?("data:text&#47html,x")` return false, and `allowed_uri?("data::text/html,x")` still returns true.

### [Low] Attacker ties up a Ruby 3.1-or-older or JRuby worker with a long run of newlines in an SVG local href: `lib/loofah/html5/scrub.rb:79`

- **Class**: regex backtracking (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose markup is sanitized. Example input: `<svg><use href="` followed by 100,000 `\n` and then `#a"/>`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:69-70`: `allowed_uri?` strips the newlines (`:179-180`), sees `#a` and keeps the attribute. The parser preserves the newlines (`test/html5/test_sanitizer.rb:317-325`).
  2. `lib/loofah/html5/scrub.rb:79`: `^` matches after every newline, and `\s*` rescans the rest of the run from each of those starts. That is about n²/2 steps (engine behaviour inferred).
- **Root cause**: a multiline `^` combined with an unbounded `\s*` makes the cost quadratic on Ruby before 3.2 and on JRuby. The gemspec allows Ruby 2.5 and later (`loofah.gemspec:46`), and CI tests 2.5-3.1 and JRuby (`.github/workflows/ci.yml:36`).
- **Evidence**: `lib/loofah/html5/scrub.rb:79` `attr_node.value =~ /^\s*[^#\s].*/m`
- **Counterevidence checked**: Ruby 3.2 and later memoize this pattern, which makes it linear (inferred). The repository sets no input size limit.
- **Would change the grade**: availability depends on the Ruby version and on the caller's request size limits, neither of which is in this repository. It is graded one level lower for those limits.
- **Fix**: test only the start of the value, with `/\A\s*[^#\s]/`. Browsers strip newlines from URLs, so later lines never form a scheme. **Test**: on Ruby 3.1 that input finishes within a time bound, and `<svg><use href="http://evil/x#a"/></svg>` still loses its `href`.

### [Low] Attacker ties up a Ruby 3.1-or-older or JRuby worker with an escaped `rgb(` ident in a shorthand CSS property: `lib/loofah/html5/scrub.rb:11`

- **Class**: regex backtracking (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose `style` attribute is sanitized, or whose CSS reaches `Loofah::Helpers.sanitize_css` (`lib/loofah/helpers.rb:35`). Example input: `margin: rgb\28 1\2c 111…1x`, with many digits.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:131-133`: `margin` is a shorthand property (`lib/loofah/html5/safelist.rb:968-973`), so an ident that is not on the keyword list is matched against `CSS_KEYWORDISH`. Crass unescapes the ident to `rgb(1,111…x` (inferred).
  2. `lib/loofah/html5/scrub.rb:11`: in the `rgb` branch, `\d*%?,?\d*` puts two unbounded digit runs side by side, so the engine tries about n²/2 splits before `\z` fails.
- **Root cause**: the number branch is bounded (`\d{0,3}`, `\d{0,10}`), but the `rgb` branch is not, so one long ident costs quadratic time on Ruby before 3.2 and on JRuby.
- **Evidence**: `lib/loofah/html5/scrub.rb:11` `rgb\(\d+%?,\d*%?,?\d*%?\)?`
- **Counterevidence checked**: Ruby 3.2 and later memoize this pattern (inferred). Neither the scrubber nor `sanitize_css` limits size.
- **Would change the grade**: depends on the Ruby version and on the caller's size limits, as in the previous finding.
- **Fix**: bound the `rgb` digit runs, for example `rgb\(\d{1,3}%?,\d{0,3}%?,?\d{0,3}%?\)?`. **Test**: matching `"rgb(1," + "1" * 100_000 + "x"` returns nil within a time bound on Ruby 3.1, and `rgb(255,0,0)` still matches.

## Primitives

- C8 `data-*` attributes skip every check, including URI checks (`lib/loofah/html5/scrub.rb:60-62`). This needs page JavaScript that reads a `data-*` value into HTML or a URL, and would give XSS through that code. It is intended behaviour (`CHANGELOG.md:437`). No chain uses it.

## Hardening notes

- C3 `SVG_ALLOW_LOCAL_HREF` lists only `textpath` (`lib/loofah/html5/safelist.rb:626`), so `scrub.rb:77-82` misses the HTML5 parser's `textPath`, and a remote `https:` href stays. An `<img>` already gives the attacker that, so there is no demonstrated harm. Add `textPath` to the list.
- C6 `scrub.rb:107-110` checks only top-level tokens for `url`, so `symbols(cyclic url(https://x/p.png))` passes at `:125-127`. No browser is known to fetch image symbols (inferred), so there is no demonstrated harm.

## Threat model updates

- `lib/loofah/html5/scrub.rb:282`: the change makes a malformed `data:` mediatype resolve to an allowed type (`CHANGELOG.md:7`). That holds only while the code decodes references the same way the browser does. Invariant I2 now depends on I1's decoding being complete.
- `lib/loofah/html5/scrub.rb:171-173` documents `allowed_uri?` as an API that works on strings, but its decoding contract exists only in tests (`test/html5/test_scrub.rb:147-205`). Callers cannot tell from the documentation whether to pass decoded or raw attribute text.

## Coverage

- Mode: diff against `main`, merge-base `415c55b`. One file in scope, `lib/loofah/html5/scrub.rb`, which the change adds in full (287 lines).
- Threat model:
  - System: Loofah, a Ruby HTML/CSS sanitizer library.
  - Attacker: the remote author of HTML, URL or CSS that an application passes in.
  - Boundaries that mattered: untrusted markup to browser-rendered output, through the scrubber and the public `allowed_uri?` and `sanitize_css` APIs.
  - Owners' threat model: none. `SECURITY.md` is a reporting policy only.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Suppressed: C7 `xml:base` with an `https:` value rebasing `#` refs. The input tried, `xml:base="javascript:alert(1)"`, is refused at `scrub.rb:184-186`. `href` already links remote content, so there is no gain.
- Process notes:
  - An independent auditor and one validator ran, each in fresh context. This was a single pass with no opt-in passes.
  - No code was run. The behaviour of Ruby's CGI, libxml2, Crass and browsers is inferred, which caps confidence at medium.
  - No repository text addressed reviewers.
