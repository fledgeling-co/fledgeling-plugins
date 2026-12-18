2 findings (2 Medium) in 1 changed file against main; 1 reviewed, 0 unfinished.

### [Medium] An attacker gets a `data:text/html` or `data:image/svg+xml` URI accepted by `allowed_uri?` by writing its slash as `&sol;`: `lib/loofah/html5/scrub.rb:312`

- **Class**: incomplete allowlist / XSS filter bypass (CWE-184, CWE-79) · **Confidence**: medium · **Lens**: L2
- **Attacker**: anyone whose URL string a host app checks with the public `Loofah::HTML5::Scrub.allowed_uri?` (documented for use on strings without a DOM node, `lib/loofah/html5/scrub.rb:180-181`) and then emits as attribute text. Example input: `data:text&sol;html,<script>alert(1)</script>`, or `data:image&sol;svg+xml;base64,...`.
- **Path**:
  1. `lib/loofah/html5/scrub.rb:189-192` decodes only amp/lt/gt/quot/apos, numeric references, `&Tab;`, `&NewLine;` and `&colon;`, so `&sol;` survives.
  2. `lib/loofah/html5/scrub.rb:194-200` accepts the `data` scheme and asks `data_uri_mediatype` for the type.
  3. `lib/loofah/html5/scrub.rb:311` cuts the metadata at the first `;`, leaving `text&sol`. `:312` finds no `/`, fails `DATA_URI_MEDIATYPE` and returns `"text/plain"`, which `lib/loofah/html5/safelist.rb:1018-1024` allows.
  4. `allowed_uri?` returns true. A browser decodes `&sol;` once and loads a text/html (or image/svg+xml) data: document.
- **Root cause**: the new mediatype parser fails open, treating anything it cannot parse as text/plain, while the decoder covers only a few named references. The claim at `lib/loofah/html5/scrub.rb:184-185` that normalizing more "only rejects more" no longer holds: an undecoded reference now makes the check allow more. Invariant I2 breaks for raw-string callers. The javascript: check is not affected, because no unhandled named reference produces a scheme character.
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:307-313
  def data_uri_mediatype(uri_string)
    metadata, comma, _data = uri_string.delete_prefix("data:").partition(",")
    return nil if comma.empty?

    mediatype = metadata.delete_suffix(";base64").split(";", 2).first.to_s.strip
    mediatype.match?(DATA_URI_MEDIATYPE) ? mediatype : "text/plain"
  end
  ```
- **Counterevidence checked**: `scrub!` output is unaffected. The DOM path (`lib/loofah/scrubber.rb:108-109` → `lib/loofah/html5/scrub.rb:226-233`) receives parser-decoded values, and the serializers re-escape `&`. The tests on main intend the text/plain fallback only for inputs a browser also treats as malformed (`test/html5/test_scrub.rb:240-243`). `CHANGELOG.md:14` records advisory GHSA-46fp-8f5p-pf2m for this same raw-string input class.
- **Would change the grade**: modern browsers block top-level data: navigation and give data: frames an opaque origin, which bounds the impact. An engine or webview that runs data: HTML or SVG in the embedding origin raises this to High. Evidence that no caller passes raw entity-encoded text lowers it to Low.
- **Fix**: in `data_uri_mediatype`, fall back to `"text/plain"` only when the mediatype contains no `&`, so an undecoded character reference fails the allowlist. **Test**: `allowed_uri?("data:text&sol;html,<script>alert(1)</script>")` and `allowed_uri?("data:image&sol;svg+xml;base64,PHN2Zz4=")` both return false.

### [Medium] A crafted `style` value drives `CSS_KEYWORDISH` into quadratic backtracking and stalls the scrubbing worker: `lib/loofah/html5/scrub.rb:11`

- **Class**: inefficient regular expression complexity (CWE-1333) · **Confidence**: medium · **Lens**: L10
- **Attacker**: anyone whose HTML a host app scrubs (`style` is allowed, `lib/loofah/html5/safelist.rb:301`) or whose CSS reaches `Loofah::Helpers.sanitize_css` (`lib/loofah/helpers.rb:34-35`). Example input: `style="background: rgb\28 1\2c 111…1z"` with tens of thousands of digits.
- **Path**:
  1. `lib/loofah/scrubber.rb:108-109` → `lib/loofah/html5/scrub.rb:94` → `:107` passes the style to `scrub_css`.
  2. `lib/loofah/html5/scrub.rb:124` admits `background` as a shorthand. Crass decodes the CSS escapes into one ident whose value is `rgb(1,111…1z`.
  3. `lib/loofah/html5/scrub.rb:139-142` tests that non-keyword ident against `CSS_KEYWORDISH`.
  4. In `rgb\(\d+%?,\d*%?,?\d*%?\)?` the two `\d*` runs are adjacent when the optional parts are empty, so the `\z` failure at `z` tries about n²/2 splits.
- **Root cause**: an ambiguous, unbounded digit pattern runs on a token whose length the attacker controls, and no length cap stops it. The regex matches released upstream Loofah; it counts here because `main` lacks this file entirely.
- **Evidence**:
  ```ruby
  # lib/loofah/html5/scrub.rb:11
  CSS_KEYWORDISH = /\A(#[0-9a-fA-F]+|rgb\(\d+%?,\d*%?,?\d*%?\)?|-?\d{0,3}\.?\d{0,10}(ch|cm|r?em|ex|in|lh|mm|pc|pt|px|Q|vmax|vmin|vw|vh|%|,|\))?)\z/
  ```
- **Counterevidence checked**: CRuby 3.2 and later memoizes many regexes, but `loofah.gemspec:46` declares `>= 2.5.0`, and `.github/workflows/ci.yml:36` tests CRuby 2.5–3.1 and JRuby 9.4/10.0, none of which memoize. Whether 3.2+ memoizes this pattern, given its `{0,10}`, is unsettled.
- **Would change the grade**: the host's input-size limits, request timeouts and worker model, and the deployed Ruby version. If Crass kept raw escapes in an ident's `:value`, this would be defeated; Crass is not vendored, so that was not checked in source.
- **Fix**: make the second digit run require its comma, as in `rgb\(\d+%?,\d*%?(?:,\d*%?)?\)?`. **Test**: on CRuby 3.1 or JRuby, `Loofah::HTML5::Scrub.scrub_css("background: rgb\\28 1\\2c #{"1" * 50_000}z")` returns within 1 second.

## Hardening notes

- `lib/loofah/html5/scrub.rb:116-119` rejects `url()` only at the top level of a declaration. Rejecting `:url`/`:bad_url` at any depth would also cover `list-style-type:symbols(cyclic url(//x))` (`lib/loofah/html5/safelist.rb:960`) if an engine ever loads images in `symbols()`.

## Coverage

- Diff mode against `main`, merge-base `415c55b4ba46b364d839d624ddb1990a4c93fdfd`. The change adds `lib/loofah/html5/scrub.rb`, which `main` lacks although `lib/loofah.rb:25` requires it, so every line of the file counts as introduced.
- Threat model:
  - System: Loofah, a Ruby HTML sanitizer library.
  - Attackers: authors of HTML that a host app scrubs and shows to others, and suppliers of URL strings checked with `allowed_uri?`.
  - Boundaries that mattered: the URI scheme and data: mediatype allowlists (`lib/loofah/html5/scrub.rb:182-204`, `:307-313`) and CSS filtering (`:110-159`).
- Counts: 1 reviewed, 0 not security-relevant, 0 unfinished (1 file in scope).
- Suppressed:
  - Semicolon-less numeric decoding lets `data:image/png&#x3a0,…` pass (`lib/loofah/html5/scrub.rb:206-224`). Browsers also reach text/plain here, never HTML or SVG. `test/html5/test_scrub.rb:246` now contradicts the code.
  - A `url()` nested inside an allowed CSS function survives `scrub_css` (`lib/loofah/html5/scrub.rb:116-137`). No allowed function accepts a URL (`lib/loofah/html5/safelist.rb:915-966`), so browsers drop the declaration without fetching anything.
  - No other candidates. Ruled out along the way: javascript: entity and whitespace obfuscation, SVG href/animate, CDATA and libxml2 attribute escaping, and the L8 surface match (no cryptography in the file).
- Process: an independent auditor subagent and one fresh-context validator ran, in a single pass (not deep). Lenses L2, L3, L8 and L10 were investigated in the reviewer's context. No repository text addressed reviewers.
