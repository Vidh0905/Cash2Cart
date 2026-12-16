import { NextResponse, type NextRequest } from "next/server";

export function middleware(req: NextRequest) {
  // Naye browser session mein koi seedha /dashboard kholne ki koshish kare
  // (bookmark, history, autocomplete) to pehle landing page par bhejo.
  if (!req.cookies.get("c2c_entry")) {
    return NextResponse.redirect(new URL("/", req.url));
  }
  // Landing dekh liya, par login nahi hai to login page.
  if (!req.cookies.get("c2c_token")) {
    return NextResponse.redirect(new URL("/login", req.url));
  }
  return NextResponse.next();
}

export const config = { matcher: ["/dashboard/:path*"] };