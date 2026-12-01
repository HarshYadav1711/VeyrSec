import { NextRequest, NextResponse } from "next/server";

/**
 * Strict, nonce-based Content Security Policy (Next 16 `proxy`, formerly middleware). A fresh nonce per request is why
 * every route is rendered dynamically (see `connection()` in app/layout.tsx). Scripts: only 'self' + nonce (+ strict-dynamic
 * for the chunks Next loads). Styles keep 'unsafe-inline' because React emits style="" attributes (progress widths);
 * that cannot execute script. Behind a TLS-terminating proxy that does not add HSTS itself (Nginx config, Render), production pages send it here.
 */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const dev = process.env.NODE_ENV === "development";
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce);
  headers.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", csp);
  if (process.env.VEYRSEC_ENVIRONMENT === "production") response.headers.set("Strict-Transport-Security", "max-age=31536000");
  return response;
}

// Pages only: /api is proxied to FastAPI (which sets its own CSP); static assets and prefetches need no nonce.
export const config = {
  matcher: [{ source: "/((?!api|_next/static|_next/image|favicon.ico).*)", missing: [{ type: "header", key: "next-router-prefetch" }, { type: "header", key: "purpose", value: "prefetch" }] }],
};
