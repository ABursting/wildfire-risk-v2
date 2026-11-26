/* Methods / AI pages: theme, menu, reveal-on-scroll and a table-of-contents scrollspy. */
import { $$, initChrome, reducedMotion } from "./core.js";

initChrome();
const links = $$(".toc a");
const heads = links.map((a) => document.querySelector(a.getAttribute("href")));
const blocks = $$(".prose > ol, .prose > ul, .prose > p");
if (!reducedMotion() && "IntersectionObserver" in window) {
  blocks.forEach((b) => b.classList.add("reveal"));
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { rootMargin: "0px 0px -6% 0px" });
  blocks.forEach((b) => io.observe(b));
}
function spy() {
  let k = 0;
  heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < 140) k = i; });
  links.forEach((a, i) => a.classList.toggle("on", i === k));
}
addEventListener("scroll", spy, { passive: true });
spy();
