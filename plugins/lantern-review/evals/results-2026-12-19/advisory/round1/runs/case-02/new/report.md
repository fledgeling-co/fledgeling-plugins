1 finding (1 Medium) and 1 primitive in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An attacker gets a `javascript:` URI approved by `allowed_uri?` by writing a numeric character reference without its semicolon: `lib/loofah/html5/scrub.rb:179`

- **Class**: URI scheme filter bypass through a decoding mismatch, leading to XSS (CWE-436, CWE-79) · **Confidence**: medium · **Lens**: L13
- **Attacker**: an anonymous user whose link or attribute text a host app checks with the public `Loofah::HTML5::Scrub.allowed_uri?` and then writes into an `href` or `src` unescaped, for example `java&#9script:alert(1)`, `&#106avascript:alert(1)`, `javascript&#58alert(1)` or `data&#58text/html,<script>…`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:174` receives the string.
  2. `lib/loofah/html5/scrub.rb:179` runs `CGI.unescapeHTML`, which decodes `&#NN` and `&#xHH` only when a `;` closes them; lines 181-182 add only `&Tab;`, `&NewLine;` and `&colon;`.
  3. `lib/loofah/html5/scrub.rb:184` tests `URI_PROTOCOL_REGEX` (line 17), which needs a literal `:` after the scheme characters; the leftover `&` fails it, so the `ALLOWED_PROTOCOLS` check at line 186 never runs.
  4. `lib/loofah/html5/scrub.rb:193` returns `true`. A browser decodes a numeric reference without `;` in an attribute value (a parse error, still decoded), the URL parser drops the tab, and the link runs `javascript:alert(1)` on the host's origin when another user clicks it.
- **Root cause**: an unrecognised scheme fails open as a relative URL, and the decoder is narrower than the browser's, so threat-model invariant I2 breaks. The function's tests require entity-encoded input to be judged the way a browser decodes it (`test/html5/test_scrub.rb:147-174`), and `CHANGELOG.md:14` records GHSA-46fp-8f5p-pf2m for the named-whitespace form of this class; the semicolon-less numeric form is the gap left. `PROTOCOL_SEPARATOR` (`lib/loofah/html5/safelist.rb:986`) already matches `&#58` without `;`, but is consulted only after line 184 matches. The base has no earlier `scrub.rb`, so this is new code in this change.
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:179-184, 193
  uri_string = CGI.unescapeHTML(uri_string.gsub(CONTROL_CHARACTERS, ""))
  uri_string.gsub!(CONTROL_CHARACTERS, "")
  uri_string.gsub!(WHITESPACE_CHARACTER_REFERENCES, "")
  uri_string.gsub!("&colon;", ":")
  uri_string.downcase!
  if URI_PROTOCOL_REGEX.match?(uri_string)   # /\A[a-z][a-z0-9+\-.]*:/ (line 17)
  true                                       # line 193, reached when the regex fails
  ```
- **Counterevidence checked**: Loofah's own scrubbers pass parser-decoded values (`lib/loofah/html5/scrub.rb:197`; `test/html5/test_sanitizer.rb:303-304` shows `data:&#58text/html` arriving as `data::text/html`), so `:strip`, `:prune` and `:escape` are unaffected; no caller in the repository passes raw text; a host that HTML-escapes the approved string turns every input into a harmless relative URL.
- **Would change the grade**: a shipped caller that checks raw attribute text and writes it unescaped makes this High, or Critical where the sink needs no click, such as a frame `src`.
- **Fix**: before line 184, decode numeric character references whether or not a `;` closes them, as the HTML tokenizer does, then strip control characters again. **Test**: `allowed_uri?` returns false for `java&#9script:alert(1)`, `&#106avascript:alert(1)` and `javascript&#58alert(1)`, and still returns true for `https://example.com/?a=1&b=2`.

## Primitives

- `data-*` attributes keep any value on any allowed element: `lib/loofah/html5/scrub.rb:60`. Needs host-page JavaScript that turns `data-*` values into requests or markup (Rails UJS `data-method`, older Bootstrap `data-template`); would give a one-click state-changing request as the victim, or script on the host's origin. No chain uses it.

## Threat model updates

- `lib/loofah/html5/scrub.rb:174`: public `allowed_uri?` is a DOM-free entry point; its tests treat raw, entity-encoded attribute text as input, a contract the DOM path (`lib/loofah/html5/scrub.rb:197`) never exercises.
- `lib/loofah/html5/scrub.rb:282`: invariant I3 changes: an omitted or malformed `data:` mediatype is now allowed as `text/plain` (`CHANGELOG.md:7`), which matches browsers only when Loofah's decoded view equals the browser's.

## Coverage

- Diff mode against `main`, merge-base `415c55b`.
- Threat model: Loofah, a Ruby HTML sanitizer library. Attacker: a remote author of HTML, URI or CSS text a host app passes in and renders to other users. Boundaries that mattered: the DOM scrub path (`lib/loofah/scrubber.rb:108-109`) and the DOM-free `allowed_uri?` (`lib/loofah/html5/scrub.rb:174`). Owners' threat model file: none.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (`lib/loofah/html5/scrub.rb`, added).
- Suppressed or ruled out:
  - `data:` mediatype fallback approves `data:text&sol;html,…` as `text/plain` (`lib/loofah/html5/scrub.rb:282`): suppressed, no gain over an approved https page; `data:` documents get an opaque origin. Tried `data:text&#47html,<script>…`.
  - SVG `<textPath>` keeps an external `href` under the HTML5 and XML parsers (`lib/loofah/html5/scrub.rb:77`; `safelist.rb:626` lists only `textpath`): suppressed, `allowed_uri?` still applies; no gain over `<img src>`.
  - Obfuscated `javascript:` on the DOM path (`lib/loofah/html5/scrub.rb:179-186`): ruled out; Loofah strips a superset of what the URL parser strips. Tried `jav&#x09;ascript:`, `\njavascript:`, `java&Tab;script:`.
  - `text/html` or `image/svg+xml` `data:` URIs on the DOM path (`lib/loofah/html5/scrub.rb:277-282`): ruled out; a literal mediatype survives decoding and is refused. Tried `data: text/html ,x`, `;base64`, no comma.
  - External or `data:` `href` on SVG `<use>` (`lib/loofah/html5/scrub.rb:77-81`): ruled out; `use` is in `SVG_ALLOW_LOCAL_HREF` and `href` in `SVG_HREF_ATTRIBUTES` (`lib/loofah/html5/safelist.rb:608-629`).
  - CSS `url()`, `expression()` or quote breakout in `scrub_css` (`lib/loofah/html5/scrub.rb:101-150`): ruled out; `url` and `bad_url` drop the property, functions are allowlisted, serialization escapes the attribute.
  - `<style>` or CDATA text breakout (`lib/loofah/html5/scrub.rb:231-269`): ruled out; `escape_tags` escapes `<`, `>` and `&` on both encoding branches.
- Process: an independent auditor subagent ran first; lens work ran in the reviewer's context (the collector's L8 match was a path pattern, with no cryptography in the file; the sanitizer checks are L13); one validator subagent with fresh context decided all four candidates. Single pass, no opt-in passes. No repository text addressed reviewers.
