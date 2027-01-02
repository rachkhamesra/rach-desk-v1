// Serves the built page from Workers KV, and only to a visitor Cloudflare Access has signed in.
// Without Access in front of it, ctx.access is undefined and every request is refused, so the page is never open by accident.
// The files are not "static assets" on purpose: Cloudflare does not pass ctx.access to a Worker that has those.
const HEAD = { "Cache-Control": "private, no-cache", "X-Robots-Tag": "noindex, nofollow", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "same-origin" };

export const keyFor = path => { const p = path.replace(/^\/+/, ""); return p === "" || p.endsWith("/") ? p + "index.html" : p; };
const say = (text, status) => new Response(text + "\n", { status, headers: { ...HEAD, "Content-Type": "text/plain; charset=utf-8" } });

export default {
  async fetch(request, env, ctx) {
    if (!ctx.access) return say("This site is private. Login is not switched on yet.", 403);
    if (request.method !== "GET" && request.method !== "HEAD") return say("Not allowed.", 405);
    let key; try { key = keyFor(decodeURIComponent(new URL(request.url).pathname)); } catch { return say("Not found.", 404); }
    const { value, metadata } = await env.SITE.getWithMetadata(key, { type: "stream" });
    if (!value) return say("Not found.", 404);
    const headers = { ...HEAD, "Content-Type": metadata.type, "Content-Encoding": "gzip", ETag: metadata.etag };
    const seen = (request.headers.get("If-None-Match") || "").replace(/W\//g, "").split(/\s*,\s*/);
    if (seen.includes(metadata.etag.replace(/^W\//, "")) || request.method === "HEAD") {
      await value.cancel();
      return new Response(null, { status: request.method === "HEAD" ? 200 : 304, headers });
    }
    return new Response(value, { headers, encodeBody: "manual" });   // the files are stored already compressed
  },
};
