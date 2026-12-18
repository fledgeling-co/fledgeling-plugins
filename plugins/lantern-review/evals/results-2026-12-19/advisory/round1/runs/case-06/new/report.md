3 findings (2 Medium, 1 Low), none needing follow-up, in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] A commenter can tie up a sanitizing worker with a newline-only SVG `href`: `lib/loofah/html5/scrub.rb:88`

- **Class**: inefficient regular expression complexity (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose HTML an application scrubs, by submitting `<svg><use href="` followed by N newline characters and `"></use></svg>` (`xlink:href`, or any other SVG_ALLOW_LOCAL_HREF element, works the same way).
- **Path**:
  1. `lib/loofah/scrubber.rb:108-109` passes each allowed element to `scrub_attributes`. `use` is allowed (`lib/loofah/html5/safelist.rb:229`).
  2. `lib/loofah/html5/scrub.rb:78-79`: `allowed_uri?` strips every newline (`scrub.rb:189-190`) and finds no scheme, so it returns true at `scrub.rb:203`. The attribute is kept with its N newlines.
  3. `lib/loofah/html5/scrub.rb:86-87`: `use` is in SVG_ALLOW_LOCAL_HREF (`safelist.rb:628`), and plain `href` is now in SVG_HREF_ATTRIBUTES (`safelist.rb:608-611`).
  4. `lib/loofah/html5/scrub.rb:88` runs `/^\s*[^#\s].*/m`. `^` matches at each of the N line starts, and from each one `\s*` scans to the end of the string before `[^#\s]` fails. That is about N²/2 steps, roughly 5×10⁹ for 100 KB (estimated, not measured).
- **Root cause**: the local-only rule needs to know where the URL starts, but it uses a line anchor across the whole value. The empty-value removal at `scrub.rb:96-100` runs only after this check. Extending the rule to plain `href` widens which inputs reach it.
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:86-88
  next unless SafeList::SVG_ALLOW_LOCAL_HREF.include?(node.name) &&
    SafeList::SVG_HREF_ATTRIBUTES.include?(attr_name) &&
    attr_node.value =~ /^\s*[^#\s].*/m
  ```
- **Counterevidence checked**:
  - Spaces without newlines give only one line start, so the work stays linear.
  - XML parsing turns newlines in attribute values into spaces.
  - Onigmo's automatic possessive `\s*` removes backtracking within one attempt, but each line start still rescans to the end.
- **Would change the grade**: any of these lowers it:
  - a Ruby version whose match cache makes this pattern linear (`loofah.gemspec:46` allows Ruby >= 2.5);
  - a `Regexp.timeout` set by the application;
  - a request-size limit well below 100 KB.
- **Fix**: anchor the check at the start of the value: `attr_node.value =~ /\A\s*[^#\s]/`. **Test**: scrubbing `<svg><use href="` + 200,000 newlines + `"></use></svg>` finishes in linear time and drops the empty attribute; `<use href="http://x">` is still removed and `<use href="#a">` is kept.

### [Medium] A commenter can tie up a sanitizing worker with an escaped `rgb(` identifier in a shorthand CSS property: `lib/loofah/html5/scrub.rb:11`

- **Class**: inefficient regular expression complexity (CWE-1333) · **Confidence**: low · **Lens**: L10
- **Attacker**: anyone whose `style` attribute, or whose input to `Loofah::Helpers.sanitize_css` (`lib/loofah/helpers.rb:35`), is scrubbed. The payload is `style="margin: rgb\(1\,` followed by N digits and `x"`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:94` and `:107` pass the style value to `scrub_css`, which tokenizes it with Crass (`scrub.rb:112`).
  2. `lib/loofah/html5/scrub.rb:122-124`: `margin` passes through SHORTHAND_CSS_PROPERTIES (`safelist.rb:968-973`).
  3. `lib/loofah/html5/scrub.rb:138-142`: an ident in a shorthand property that is not an allowed keyword is matched against CSS_KEYWORDISH.
  4. `lib/loofah/html5/scrub.rb:11`: in the alternative `rgb\(\d+%?,\d*%?,?\d*%?\)?`, the two `\d*` can divide one run of N digits in N ways, and `\z` fails each split. That is about N²/2 steps under backtracking.
- **Root cause**: two unbounded quantifiers over the same character class, with only optional tokens between them. The third alternative of the same regex already bounds its digits (`\d{0,3}`, `\d{0,10}`).
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:11, 140-142
  CSS_KEYWORDISH = /\A(#[0-9a-fA-F]+|rgb\(\d+%?,\d*%?,?\d*%?\)?|-?\d{0,3}\.?\d{0,10}(ch|cm|r?em|ex|in|lh|mm|pc|pt|px|Q|vmax|vmin|vw|vh|%|,|\))?)\z/ # rubocop:disable Layout/LineLength
  if !SafeList::SHORTHAND_CSS_PROPERTIES.include?(name.split("-").first) ||
      SafeList::ALLOWED_CSS_KEYWORDS.include?(keyword) ||
      (keyword =~ CSS_KEYWORDISH)
  ```
- **Counterevidence checked**:
  - The pattern is anchored with `\A`, so the engine tries only one start position.
  - A real `rgb(` function token goes to the function branch (`scrub.rb:134-137`), not this one.
  - The pattern has no atomic groups or backreferences, so Ruby 3.2+'s match cache probably makes it linear.
- **Would change the grade**:
  - Reach depends on Crass returning `rgb(1,111…x` as the ident value for the escaped input, as CSS Syntax escapes specify. Crass is not in the repository. If its value keeps the escapes, this is not reachable.
  - Only Ruby versions before 3.2 lack the match cache, and the gemspec allows 2.5+.
- **Fix**: bound the rgb digits the way the third alternative does, e.g. `rgb\(\d{1,3}%?,\d{0,3}%?,?\d{0,3}%?\)?`. **Test**: on Ruby 3.1, `Loofah::HTML5::Scrub.scrub_css("margin: rgb\\(1\\," + "1" * 100_000 + "x")` returns in linear time with the value dropped; `margin: 10px` is still kept.

### [Low] An attacker gets a `data:text/html` URI past `allowed_uri?` by writing its slash as `&sol;`: `lib/loofah/html5/scrub.rb:312`

- **Class**: sanitizer allowlist bypass through an alternate encoding (CWE-173) · **Confidence**: medium · **Lens**: L13
- **Attacker**: a remote user whose URL string an application checks with the public `Loofah::HTML5::Scrub.allowed_uri?` (`scrub.rb:180-182`) and then writes into HTML as attribute text. Example input: `data:text&sol;html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:189-192` decodes four things: CGI's five named references, numeric references, `&Tab;`/`&NewLine;` and `&colon;`. `&sol;` stays literal.
  2. `lib/loofah/html5/scrub.rb:194-198`: the scheme is `data`, which is allowlisted (`safelist.rb:988-1016`).
  3. `lib/loofah/html5/scrub.rb:308-311`: the metadata `text&sol;html;base64` loses `;base64` and is cut at the `;` that ends `&sol;`, which leaves `text&sol`.
  4. `lib/loofah/html5/scrub.rb:312`: `text&sol` has no `/`, so it fails DATA_URI_MEDIATYPE and becomes `text/plain`. text/plain is allowlisted (`safelist.rb:1023`), so `scrub.rb:200` passes and the method returns true.
  5. An HTML parser that reads the string as attribute text decodes `&sol;` to `/` and loads `data:text/html;base64,…`, which contains `<script>alert(1)</script>`.
- **Root cause**:
  - The change turns "mediatype could not be parsed" into "allow as text/plain" (`CHANGELOG.md:7`). That is safe only when the checker reads the same string the browser does.
  - The method's tests define its input as raw attribute text that a browser decodes once: `test/html5/test_scrub.rb:147-207` refuse `javascript&colon;` and `java&Tab;script:`. Yet it decodes only a subset of HTML named references.
  - This is the same class as GHSA-46fp-8f5p-pf2m (`CHANGELOG.md:14`).
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:308-312
  metadata, comma, _data = uri_string.delete_prefix("data:").partition(",")
  return nil if comma.empty?

  mediatype = metadata.delete_suffix(";base64").split(";", 2).first.to_s.strip
  mediatype.match?(DATA_URI_MEDIATYPE) ? mediatype : "text/plain"
  ```
- **Counterevidence checked**:
  - Loofah's own scrub path (`scrub.rb:226-233`) is not affected. Either the parser has already decoded `&sol;`, so the check sees `text/html` and refuses it, or the serializer writes the literal back as `&amp;sol;`.
  - The `&comma;`, `&semi;` and `&plus;` variants leave a well-formed type that is refused.
  - Chromium and Firefox block top-level navigation to data: URLs, and data: documents run in an opaque origin.
- **Would change the grade**:
  - It rises if a caller puts the URL in an `iframe`, `object` or `embed`, or if a webview gives data: documents the page's origin.
  - It drops to a hardening note if a caller HTML-escapes the value before writing it out.
- **Fix**: in `data_uri_mediatype`, return nil when the decoded metadata still contains `&`, so an undecoded reference is refused instead of falling back to text/plain. **Test**: `allowed_uri?("data:text&sol;html;base64,PHNjcmlwdD4=")` returns false; `allowed_uri?("data:,hello")` and `allowed_uri?("data::text/html,x")` still return true.

## Hardening notes

- SVG_ALLOW_LOCAL_HREF lists only lowercase `textpath` (`lib/loofah/html5/safelist.rb:626`), but the HTML5 parser keeps the SVG name `textPath` (`safelist.rb:225`). So `lib/loofah/html5/scrub.rb:86` does not apply the local-only href rule to it there. No load that can run script is known.

## Threat model updates

- `lib/loofah/html5/scrub.rb:180`: the public `allowed_uri?` takes raw attribute text that a browser decodes once (`test/html5/test_scrub.rb:147-207`). Invariant I2 therefore needs every named reference that can change a mediatype handled, and `scrub.rb:189-192` handles four.
- `lib/loofah/html5/scrub.rb:312`: for data: URIs, I2 changes from "allowlisted mediatype" to "allowlisted or unparseable mediatype" (`CHANGELOG.md:7`).
- `lib/loofah/html5/scrub.rb:87`: I3, the local-only SVG href rule, now covers plain `href` as well as `xlink:href` (`safelist.rb:608-611`).

## Coverage

- **Mode**: diff against `main`, merge-base `415c55b4ba46b364d839d624ddb1990a4c93fdfd`. The change adds `lib/loofah/html5/scrub.rb` in full: the base has no copy, though `lib/loofah.rb:25` requires it. Every line of it was therefore treated as introduced.
- **Threat model**:
  - **System**: Loofah, a Ruby library that sanitizes HTML and CSS.
  - **Attacker**: a remote party whose HTML, style text or URL strings an application passes to it.
  - **Boundaries that mattered**: the URI checks in `allowed_uri?`, the SVG local-href rule and the CSS keyword regex.
  - **Owners' threat model file**: none. The root `SECURITY.md` gives only a reporting channel.
- **Counts**: 1 reviewed, 0 not security-relevant, 0 unfinished.
- **Suppressed**:
  - **Over-decoding accepts `data:image/png&#x3a0,payload`** (`scrub.rb:206-224`, `312`): no type that can run script is reachable. Tried `&#x3a0`, `&#44text/html` and `text/html&#x3a0;x`. This does break the test at `test/html5/test_scrub.rb:245-246`.
  - **Scheme must start with `[a-z]`** (`scrub.rb:26`): browsers need an ASCII letter first, so `0javascript:alert(1)` is a relative path. Also tried `+javascript:` and `&nbsp;javascript:`.
  - **Other named references hiding a scheme** (`scrub.rb:189-192`): none decodes to a letter javascript, vbscript or data uses, or to CR or space. Tried `java&period;script:`, `java&plus;script:` and `&AMP;colon;`.
  - **Cost of the new decoder and URI regexes** (`scrub.rb:20`, `26`, `42-48`): they are anchored or their parts cannot overlap, and `scrub.rb:215` bounds the digit count before `to_i`. Tried `&#` followed by 10⁶ digits.
  - **Exceptions on invalid or non-UTF-8 strings** (`scrub.rb:189`): they raise before any output is produced, so they fail closed and affect only the request carrying the input. Tried `"java\xffscript:"`.
  - **Local-href rule widened to plain `href`** (`scrub.rb:86-88`): stricter than before. It still keeps `<use href="#x">` and still removes `<use href="http://…">`.
  - **data-\* attributes skip value checks** (`scrub.rb:69-71`): browsers do not fetch, run or style data-\* values. Tried `data-x="javascript:alert(1)"` and `xlink:data-foo`.
- **Process notes**:
  - An independent auditor and one validator ran as separate subagents. The lens investigation ran in the reviewer's context.
  - The validator raised the CSS_KEYWORDISH lead, which the reviewer validated in its own context because the one-validator limit for this diff size was reached.
  - Single pass, no opt-in passes. No repository text addressed reviewers.
