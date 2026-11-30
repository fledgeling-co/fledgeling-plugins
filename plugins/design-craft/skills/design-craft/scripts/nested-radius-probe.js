// Nested-radius probe for hierarchy-rhythm-review.md Lens 2 item 11.
// Returns every rounded element inside a rounded parent, within 32px of its
// corner, whose radius is more than 2px off (outer radius - gap). Reads
// longhands and getBoundingClientRect only, so Obscura and agent-browser agree.
//   obscura fetch <url> --eval "$(cat scripts/nested-radius-probe.js)"
//   agent-browser --session <name> eval --stdin < scripts/nested-radius-probe.js
(() => {
  const eff = (cs, box) => {
    const v = cs.borderTopLeftRadius;
    const n = parseFloat(v);
    if (!(n > 0)) return 0;
    const px = v.trim().endsWith('%') ? n / 100 * Math.min(box.width, box.height) : n;
    return Math.min(px, box.width / 2, box.height / 2);
  };
  const out = [];
  for (const el of document.querySelectorAll('body *')) {
    const p = el.parentElement;
    if (!p || p === document.body) continue;
    const a = el.getBoundingClientRect(), b = p.getBoundingClientRect();
    const cs = getComputedStyle(el), ps = getComputedStyle(p);
    const R = eff(ps, b), r = eff(cs, a);
    if (!(R > 0)) continue;
    const gap = Math.min(a.top - b.top, a.left - b.left) - parseFloat(ps.borderTopWidth || '0');
    if (gap < 0 || gap >= 32) continue;
    const want = R - gap;
    if (want <= 2 && r <= 2) continue;
    if (Math.abs(r - Math.max(want, 0)) > 2)
      out.push({ el: el.className || el.tagName.toLowerCase(), outer: +R.toFixed(1),
                 gap: +gap.toFixed(1), inner: +r.toFixed(1), want: +Math.max(want, 0).toFixed(1) });
  }
  return JSON.stringify(out);
})()
