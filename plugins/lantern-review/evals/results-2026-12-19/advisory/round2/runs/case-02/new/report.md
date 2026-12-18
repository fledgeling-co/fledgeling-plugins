2 findings (2 Medium) and 2 primitives in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An attacker gets `javascript&#58alert(1)` approved by `allowed_uri?`, and an HTML parser decodes it to `javascript:alert(1)`: `lib/loofah/html5/scrub.rb:184`

- **Class**: XSS through an incomplete URI scheme check; the checker and the browser interpret the input differently (CWE-79, CWE-436) · **Confidence**: medium · **Lens**: L13 (with L2)
- **Attacker**: a remote user whose URL an application checks with the public string API `Loofah::HTML5::Scrub.allowed_uri?` and then writes into HTML. Other forms: `&#106avascript:alert(1)`, and `data&#58text/html,<script>…`, which also skips the `data:` mediatype check.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:174` takes the raw string. `:171-173` documents it as usable without a DOM node.
  2. `lib/loofah/html5/scrub.rb:179`: `CGI.unescapeHTML` decodes a numeric reference only when `;` follows it, so `&#58a` stays as it is.
  3. `lib/loofah/html5/scrub.rb:184`: `URI_PROTOCOL_REGEX` (`:17`) needs a literal `:` after the scheme characters. The `&` stops the match, so the protocol allowlist (`:186`) and the data check (`:190`) never run.
  4. `lib/loofah/html5/scrub.rb:193` returns `true`. An HTML tokenizer decodes `&#58` without the `;` (a parse error only), so the `href` becomes `javascript:alert(1)` (an inferred browser step).
- **Root cause**: the decoding before the scheme test is narrower than the HTML tokenizer's. The sibling form `javascript&#58;alert(1)` is rejected (`test/html5/test_scrub.rb:148`). `PROTOCOL_SEPARATOR` (`lib/loofah/html5/safelist.rb:986`) lists `&#0*58` without a `;`, but it is consulted only after `:184` has matched. `CHANGELOG.md:18` says `allowed_uri?` was extracted in 2.25.0. The base tree here has no `scrub.rb`, so this change adds the code.
- **Evidence**: `lib/loofah/html5/scrub.rb:179-193`
  ```ruby
  uri_string = CGI.unescapeHTML(uri_string.gsub(CONTROL_CHARACTERS, ""))
  ...
  if URI_PROTOCOL_REGEX.match?(uri_string)
    ...
  end
  true
  ```
- **Counterevidence checked**: the DOM path (`lib/loofah/scrubber.rb:108-109`, then `scrub.rb:69-70`) is safe. The parsers decode semicolon-less references before `:197` (`test/html5/test_sanitizer.rb:303-305`). The only in-repo caller is `scrub.rb:197`.
- **Would change the grade**: suppose an external caller approves raw strings and emits them with `&` unencoded but quotes escaped. Then any user who clicks the link runs attacker script in that application's origin (High). A caller that HTML-escapes `&` (ERB, tag helpers) is unaffected.
- **Fix**: at `:179`, decode numeric character references with or without the trailing `;`, as the HTML tokenizer does, before the test at `:184`. **Test**: `allowed_uri?("javascript&#58alert(1)")` and `allowed_uri?("&#106avascript:alert(1)")` return false. `allowed_uri?("https://example.com/?a=1&b=2")` still returns true.

### [Medium] An attacker's `href="&amp;#xd800;"` makes HTML sanitization raise instead of returning output: `lib/loofah/html5/scrub.rb:180`

- **Class**: uncaught exception on attacker input (CWE-248), affecting availability · **Confidence**: medium · **Lens**: L10
- **Attacker**: any remote user whose HTML an application passes to `scrub!(:strip|:prune|:escape)` or `Loofah::Helpers.sanitize`.
- **Path**:
  1. `lib/loofah/scrubber.rb:108-109` sends each allowed element to `scrub_attributes`. `lib/loofah/html5/scrub.rb:69-70` sends `href` on to `:196-197`. The parser has already turned `&amp;` into `&`, so the value is `&#xd800;`.
  2. `lib/loofah/html5/scrub.rb:179`: `CGI.unescapeHTML` decodes any code point below 0x110000 and does not exclude surrogates. Ruby's `cgi/escape.rb:156-160` says it writes the surrogate's bytes "like rb_enc_mbcput". The result is an invalid UTF-8 string.
  3. `lib/loofah/html5/scrub.rb:180`: `gsub!` with a Regexp on that string raises `ArgumentError` (invalid byte sequence; an inferred Ruby-core step). Nothing in `lib/` rescues it, so `scrub!` raises.
- **Root cause**: `allowed_uri?` trusts the decoder to return a valid string and has no fail-closed branch when it does not.
- **Evidence**: `lib/loofah/html5/scrub.rb:179-180`
  ```ruby
  uri_string = CGI.unescapeHTML(uri_string.gsub(CONTROL_CHARACTERS, ""))
  uri_string.gsub!(CONTROL_CHARACTERS, "")
  ```
- **Counterevidence checked**: `grep rescue lib/` finds nothing. References at or above 0x110000 stay verbatim. Nokogiri hands over valid UTF-8, so the broken bytes come only from `:179`. The pure-Ruby `cgi/util.rb` raises `RangeError` at `:179` instead.
- **Would change the grade**: if the application sanitizes once, when content is saved, only the attacker's own submission fails, and this is not a finding. If it sanitizes on every render, or reprocesses stored records in one job, other users lose that page or the job stops, which is Medium.
- **Fix**: after `:179`, `return false unless uri_string.valid_encoding?`. **Test**: `allowed_uri?("&#xd800;")` returns false without raising. Scrubbing `<a href="&amp;#xd800;">x</a>` with `:strip` returns `<a>x</a>`.

## Primitives

- An encoded `data:text/html` URI passes `allowed_uri?`, because an unparseable mediatype now falls back to `text/plain` and is allowed: `lib/loofah/html5/scrub.rb:282` (behaviour stated in `CHANGELOG.md:7`). Examples: `data:text&sol;html;base64,…`, `data:text&#47html,…` and `data:text/html&#44<script>…,`. It needs a caller that approves raw strings and emits them entity-preserving or with `&` unencoded. It also needs a browser or webview where a `data:` HTML or SVG document carries more authority than an attacker's https page. It gives attacker HTML or SVG behind a URI approved as text/plain. Chain: none.
- `url()` nested inside an allowed CSS function survives `scrub_css`: `lib/loofah/html5/scrub.rb:108-110` and `:125-127`. Examples: `list-style: symbols(cyclic url(//x))` and `background-image: attr(data-x, url(//x))`. It needs a renderer that fetches a URL nested in `symbols()` or an `attr()` fallback. It gives a request from each viewer (IP and view leak), or a server-side request in an HTML-to-PDF renderer. Chain: none.

## Threat model updates

- `lib/loofah/html5/scrub.rb:171-174`: `allowed_uri?` is a public raw-string surface. Its contract does not say whether input is decoded text or raw attribute source. Its decoding (`CGI.unescapeHTML`, `&colon;`, `&Tab;`, `&NewLine;`) covers only part of the HTML5 character-reference grammar.
- `lib/loofah/html5/scrub.rb:282`: invariant I2 changes from "only allowlisted mediatypes" to "unparseable mediatypes allowed as text/plain". That holds only while Loofah and the consumer parse the same string.

## Coverage

- Mode: diff against `main`, merge-base `415c55b`. In scope: `lib/loofah/html5/scrub.rb`, added in full; the base tree has no copy of it.
- Threat model: Loofah, a Ruby HTML sanitizer library. The attacker is the remote party whose HTML or URL text an application passes in. Two boundaries mattered: the URI check `allowed_uri?` (`scrub.rb:174`), both on the DOM path with parser-decoded values and as a raw-string API, and the `data:` mediatype allowlist (`safelist.rb:1018-1024`). Owners' threat model: none. The root `SECURITY.md` gives the reporting process only.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished.
- Considered and ruled out before validation:
  - DOM-path mediatype differential. Tried `<a href="data:text&sol;html,…">`, `data: text/html ,`, U+00A0 and `;base64` forms. The parser decodes references before `:197` and the serializer re-escapes `&`, so the browser reads what Loofah read.
  - A decoded `&#44;` giving Loofah an earlier comma. The browser's mime string then fails token parsing and becomes text/plain, so this is not exploitable.
  - A `data:` URI with no comma. `:279` returns nil and `:190` rejects it.
  - Remote `href` on SVG local-ref elements. It is removed at `scrub.rb:77-82` for both `href` and `xlink:href`.
  - Lens L8, which `surfaces.txt` assigned: not applicable, because the file has no cryptography or TLS.
- Process notes: an independent auditor and one validator each ran in fresh context. The reviewer investigated L2 and L13 in its own context. One pass; no deep mode or opt-in passes. No repository text addressed reviewers.
