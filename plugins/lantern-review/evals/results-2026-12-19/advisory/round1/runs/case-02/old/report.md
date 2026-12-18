6 findings (6 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

## Findings

### [Medium] Any author of sanitized HTML can smuggle arbitrary CSS (remote `url()` loads, full-page overlays) past `scrub_css` with a CSS-escaped quote in an ident: `lib/loofah/html5/scrub.rb:134`

- **Class**: CSS injection, sanitizer bypass (CWE-79) · **Confidence**: medium · **Lens**: L2
- **Attacker**: anyone whose HTML a caller sanitizes with `style` kept (`:strip`, `:prune`, `:escape`), or whose CSS reaches `Loofah::Helpers.sanitize_css`. Input: `style='font-family: \22 x; font-family: ";background-image:url(https://attacker.example/p);position:fixed;inset:0;z-index:2147483647;a:"'`.
- **Path**:
  1. `lib/loofah/scrubber.rb:109` → `scrub.rb:85` → `scrub_css` (`scrub.rb:101`); `helpers.rb:35` enters directly.
  2. Crass reads `\22 x` as one ident whose decoded value is `"x`. `font-family` is not a shorthand, so `scrub.rb:131` is true and `scrub.rb:134` emits the decoded `"x`.
  3. The second declaration is a quote-free `:string`, so it passes `scrub.rb:122`.
  4. `scrub.rb:144-146` re-parses each declaration alone, so neither one alone looks wrong. `scrub.rb:149` joins them into `font-family:"x;font-family:";background-image:url(https://attacker.example/p);position:fixed;…;a:";`. A browser reads that as one string followed by live declarations.
- **Root cause**: an ident is checked on its decoded value and emitted decoded, so a quote the sanitizer saw as a name character becomes a string delimiter in the output. The url() ban and property allowlist (`scrub.rb:108-115`) then judge different token boundaries from the ones the browser uses.
- **Evidence**: `scrub.rb:129-135`
  ```ruby
  when :ident
    keyword = child[:value]
    if !SafeList::SHORTHAND_CSS_PROPERTIES.include?(name.split("-").first) ||
        SafeList::ALLOWED_CSS_KEYWORDS.include?(keyword) ||
        (keyword =~ CSS_KEYWORDISH)
      keyword
    end
  ```
- **Counterevidence checked**: `test/html5/test_scrub.rb:63-71` shows that unbalanced strings are meant to be dropped, but nothing tests CSS escapes. `style` and `font-family` are allowlisted (`safelist.rb:301`, `:405`). The impact is CSS only, with no script.
- **Would change the grade**: Crass is not on disk. The decoded ident value comes from css-syntax-3's consume-a-name, not from reading Crass. A strict CSP `img-src` on the rendering page removes the remote-load half.
- **Fix**: emit the ident's raw (escaped) text, `child[:raw]`, at `scrub.rb:134`. Dropping any declaration whose re-parse at `scrub.rb:145` holds an unclosed string would close this finding and the next one together. **Test**: `scrub_css('font-family: \22 x; color: red')` returns a string with no unescaped `"`, and `color:red;` survives.

### [Medium] Any author of sanitized HTML can smuggle arbitrary CSS past `scrub_css` with a string cut short by a newline: `lib/loofah/html5/scrub.rb:137`

- **Class**: CSS injection, sanitizer bypass (CWE-79) · **Confidence**: medium · **Lens**: L2
- **Attacker**: the same as the previous finding, with `style='font-family: "x⏎; font-family: ";background-image:url(https://attacker.example/p);position:fixed;inset:0;a:"'` (⏎ is a literal newline, or `&#10;`).
- **Path**:
  1. Entry is the same as the previous finding, ending at `scrub_css` (`scrub.rb:101`).
  2. Crass turns `"x⏎` into a `:bad_string` token. `scrub.rb:108-110` drops only `:url` and `:bad_url`, and the `else` branch at `scrub.rb:137` copies the raw `"x` out.
  3. `scrub.rb:122` passes the second declaration's quote-free string. `scrub.rb:144-149` produce the same joined output as the previous finding, and the browser applies the smuggled declarations.
- **Root cause**: every token type without its own branch is copied raw, including the error token `:bad_string`, so an unclosed quote reaches the output.
- **Evidence**: `scrub.rb:102`, `scrub.rb:108-110`, `scrub.rb:136-137`
  ```ruby
  url_flags = [:url, :bad_url]
  next if node[:children].any? do |child|
    url_flags.include?(child[:node])
  end
  else
    child[:raw]
  ```
- **Counterevidence checked**: `test/html5/test_scrub.rb:67-71` cover strings left open at end of input, not strings cut by a newline. No test mentions `bad_string`.
- **Would change the grade**: same as the previous finding. The `:bad_string` raw value comes from css-syntax-3's consume-a-string-token.
- **Fix**: add `:bad_string` to the token list at `scrub.rb:102` so that the declaration is dropped. **Test**: `scrub_css("font-family: \"x\n; color: red")` returns `color:red;`.

### [Medium] A `javascript:` URL hidden behind a numeric character reference without `;` passes `allowed_uri?`, so a raw-string caller emits a script link: `lib/loofah/html5/scrub.rb:193`

- **Class**: XSS through a decoder differential (CWE-79) · **Confidence**: medium · **Lens**: L2
- **Attacker**: anyone who supplies a URL that an application checks with the public `Scrub.allowed_uri?` and then writes into HTML source, for example `java&#115cript:alert(1)` or `&#106avascript:alert(1)`. The method is documented for use without a DOM node (`scrub.rb:171-173`).
- **Path**:
  1. `scrub.rb:179`: `CGI.unescapeHTML` decodes a numeric reference only when it ends in `;`, so `&#115c` survives.
  2. `scrub.rb:184`: the `&` stops `URI_PROTOCOL_REGEX` (`scrub.rb:17`) from matching, so no scheme is checked.
  3. `scrub.rb:193` returns `true`. The browser's HTML tokenizer decodes `&#115` without its `;` (a parse error, but still decoded), so the href becomes `javascript:alert(1)`.
- **Root cause**: the method decodes fewer character references than a browser does, then treats "no scheme seen" as safe. `test/html5/test_scrub.rb:147-188` and GHSA-46fp-8f5p-pf2m (`CHANGELOG.md:14`) show that entity-encoded schemes are meant to be rejected, but only the `;`-terminated forms are covered.
- **Evidence**: `scrub.rb:179`, `scrub.rb:184`, `scrub.rb:193`
  ```ruby
  uri_string = CGI.unescapeHTML(uri_string.gsub(CONTROL_CHARACTERS, ""))
  if URI_PROTOCOL_REGEX.match?(uri_string)
  true
  ```
- **Counterevidence checked**: Loofah's own scrub path (`scrub.rb:196-203`) checks a value Nokogiri has already decoded and re-escapes `&` on output, so it is not affected. No raw-string caller exists in `lib/` or `test/`. `CHANGELOG.md:16-19` suggests this logic shipped in 2.25.0, but it is new relative to `main`.
- **Would change the grade**: a real caller that writes the approved string into HTML without escaping `&` gets script running in its own origin (High). A caller that HTML-escapes the URL is safe.
- **Fix**: before the scheme check, decode numeric references that lack a trailing `;`, the way the HTML tokenizer does, or return `false` when `&#` survives decoding. **Test**: `refute allowed_uri?("java&#115cript:alert(1)")` and `refute allowed_uri?("&#106avascript:alert(1)")`.

### [Medium] A `data:text/html` URI whose `/` is written as `&sol;` or `&#47` passes `allowed_uri?` through this change's new text/plain fallback: `lib/loofah/html5/scrub.rb:282`

- **Class**: URL allowlist bypass through a decoder differential (CWE-184) · **Confidence**: medium · **Lens**: L2
- **Attacker**: a user of a raw-string caller, as in the previous finding, with `data:text&sol;html,<script>alert(1)</script>` or `data:text&#47html,<script>alert(1)</script>`.
- **Path**:
  1. `scrub.rb:179-183` leave `&sol;` and `&#47h` undecoded, and `scrub.rb:186` accepts the `data` scheme.
  2. `scrub.rb:281` cuts the mediatype to `text&sol` (or `text&#47html`), which fails `DATA_URI_MEDIATYPE` (`scrub.rb:34-40`).
  3. `scrub.rb:282` returns `"text/plain"`, which is in `ALLOWED_URI_DATA_MEDIATYPES` (`safelist.rb:1018-1024`), so `scrub.rb:190` allows the URI. A browser decodes the reference first and loads `text/html`.
- **Root cause**: the change turns an unrecognised mediatype from reject into allow (`CHANGELOG.md:7`). That matches the WHATWG processor only when the sanitizer sees the string the browser parses. A reference left undecoded at line 179 looks malformed to the sanitizer and is `text/html` to the browser. The earlier split-and-allowlist check rejected these inputs.
- **Evidence**: `scrub.rb:281-282`
  ```ruby
  mediatype = metadata.delete_suffix(";base64").split(";", 2).first.to_s.strip
  mediatype.match?(DATA_URI_MEDIATYPE) ? mediatype : "text/plain"
  ```
- **Counterevidence checked**: the DOM scrub path is unaffected, as in the previous finding. Chromium and Firefox block top-level `data:` navigation and give `data:` documents an opaque origin. That limits the result to attacker HTML in a frame or in a legacy browser.
- **Would change the grade**: a caller that puts approved URLs in `iframe` or `object` sources raises it. If no raw-string caller exists, this falls to Low.
- **Fix**: fall back to `text/plain` only when the mediatype is empty or contains no `&`, and return `nil` (reject) otherwise. **Test**: `refute allowed_uri?("data:text&sol;html,<script>alert(1)</script>")` and `refute allowed_uri?("data:text&#47html,x")`, while `assert allowed_uri?("data::text/html,x")` (`test/html5/test_scrub.rb:240-243`) still holds.

### [Medium] An HTML author can hold a worker in quadratic regex backtracking with one `style` value: `lib/loofah/html5/scrub.rb:11`

- **Class**: inefficient regular expression (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose HTML is sanitized with `style` kept, using `<p style="margin: rgb\28 1\2c 111…1x">` with n digits.
- **Path**:
  1. `scrub.rb:113-115` accept `margin` as a shorthand property (`safelist.rb:968-973`).
  2. Crass decodes the escapes into the single ident `rgb(1,111…1x`. It is not an allowed keyword, so `scrub.rb:133` tests it against `CSS_KEYWORDISH`.
  3. The `rgb` branch has two adjacent `\d*` with only optional separators before `\z`, so it tries every split of the n digits: about n²/2 steps.
- **Root cause**: an ambiguous, unbounded pattern runs on attacker-sized input with no length cap.
- **Evidence**: `scrub.rb:11` (excerpt) `rgb\(\d+%?,\d*%?,?\d*%?\)?`
- **Counterevidence checked**: CRuby 3.2+ match memoization may make this linear. The gem still supports Ruby 2.5–3.1 and JRuby (`loofah.gemspec:46`, `.github/workflows/ci.yml:36`). Nothing was executed.
- **Would change the grade**: the deployed Ruby, and the largest input the application sanitizes.
- **Fix**: bound the digits, as in `rgb\(\d{1,3}%?,\d{0,3}%?,?\d{0,3}%?\)?`. **Test**: on Ruby 3.1, `scrub_css("margin: rgb\\28 1\\2c #{'1' * 50_000}x")` returns `""` in under a second.

### [Medium] An HTML author can hold a worker in quadratic scanning with an SVG `href` made of newlines: `lib/loofah/html5/scrub.rb:79`

- **Class**: inefficient regular expression (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose HTML is sanitized, using `<svg><use href="⏎⏎⏎…#"/></svg>` with n newlines.
- **Path**:
  1. At `scrub.rb:69-70`, `allowed_uri?` strips the newlines, sees `#` and allows the value.
  2. `scrub.rb:77-78` match: `use` is in `SVG_ALLOW_LOCAL_HREF` (`safelist.rb:613-629`) and `href` is in `SVG_HREF_ATTRIBUTES`.
  3. At `scrub.rb:79`, `^` matches at every line start. From each one, `\s*` scans the rest of the newlines before `[^#\s]` fails on `#`, for about n²/2 steps.
- **Root cause**: the pattern uses a line anchor where a string anchor was meant, on an attribute whose length the attacker controls.
- **Evidence**: `scrub.rb:77-79`
  ```ruby
  next unless SafeList::SVG_ALLOW_LOCAL_HREF.include?(node.name) &&
    SafeList::SVG_HREF_ATTRIBUTES.include?(attr_name) &&
    attr_node.value =~ /^\s*[^#\s].*/m
  ```
- **Counterevidence checked**: HTML parsers keep newlines in attribute values. XML parsing normalises them to spaces, but `&#10;` survives. The runtime caveat is the same as the previous finding.
- **Would change the grade**: the deployed Ruby and the input size limit.
- **Fix**: anchor the pattern to the start of the string: `/\A\s*[^#\s]/`. **Test**: on Ruby 3.1, scrubbing `<svg><use href="#{"\n" * 50_000}#a"/></svg>` with `:prune` finishes in under a second and keeps the href.

## Coverage

- Diff mode against `main`, merge-base `415c55b`. One commit (`917eb3c`) adds `lib/loofah/html5/scrub.rb` in full; the file does not exist at base.
- Threat model: Loofah is an HTML sanitizer library. The attacker writes HTML, or a URL, that a downstream application sanitizes and shows to other users. The boundaries that mattered were the scheme and `data:` mediatype checks in `allowed_uri?` (for DOM and raw-string callers), the CSS token filter in `scrub_css`, and regex cost on attribute values whose size the attacker sets.
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 in scope).
- Suppressed: nested `url()` inside an allowlisted CSS function (`scrub.rb:125-128`). Only `symbols()` takes an image, and browsers render string symbols only. This is worth hardening by recursing into function children.
- Suppressed: a `javascript:`/`data:` differential through the DOM path (`scrub.rb:196-203`). The value is already decoded by the parser, and `&` is re-escaped on output.
- Suppressed: SVG `href` and reference attributes keeping a remote or `javascript:` target (`scrub.rb:76-82`, `152-168`). Only `#` references survive.
- Suppressed: `escape_tags` and `cdata_escape` letting `<` through (`scrub.rb:236-269`). `<`, `>` and `&` are mapped for ASCII-compatible and dummy encodings.
- Not applicable: L8 cryptography, where `surfaces.txt` placed `scrub.rb`. The file has no TLS, hashing, randomness or keys.
- Process: an independent auditor and one validator ran in fresh contexts. There were no investigators, since the scope is one file. Nothing was executed. `CGI.unescapeHTML`'s `;` requirement was read from Ruby's `cgi/util.rb`. Crass is not on disk, so the two CSS findings rely on the CSS Syntax spec for its token behaviour. No repository text addressed reviewers.
