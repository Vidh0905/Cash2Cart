import Link from "next/link";
import { ArrowRight, BarChart3, Boxes, CalendarDays, Check, FileSpreadsheet, MessageCircle, PackageCheck, ShieldCheck, Wallet } from "lucide-react";
import { DemoButton } from "@/components/demo-button";
import { LandingHeader } from "@/components/landing-header";
import { LandingImage } from "@/components/landing-image";
import { HeroDashboard } from "@/components/hero-dashboard";
import { Reveal } from "@/components/reveal";
import { CountUp } from "@/components/count-up";
import { btn } from "@/lib/btn";
import { cn } from "@/lib/utils";

const SOURCES = ["Excel", "CSV", "PDF tables", "Tally", "Shopify", "Amazon Seller", "Flipkart Seller"];

const STEPS = [
  { t: "Upload your sales", d: "Drop in an Excel, CSV or PDF. Using Tally, Shopify, Amazon or Flipkart? Import straight from their export." },
  { t: "Tell us your cash in hand", d: "One number, plus what you owe suppliers. That is all we need to work out your runway." },
  { t: "Follow the daily to-do list", d: "Every morning you see what to order, what is selling slow and where your cash is going." },
];

const FAQ = [
  ["What files do I need?", "Your sales or invoice list with date, product, quantity and price. Stock and expense files are optional but make the advice sharper. Excel, CSV and PDF (with a table) all work."],
  ["How much history is needed?", "At least 8 weeks of sales. With 6 to 12 months we can also see your busy and slow seasons, and the forecast gets noticeably better."],
  ["Does it know about Indian festivals?", "Yes. Diwali, Holi, Eid, Navratri, Raksha Bandhan and more are built in, plus wedding and school seasons. How much each one lifts your sales is learned from your own history, and you can switch any of them off."],
  ["Is my data private?", "Each account is kept separate. Demo data is deleted automatically after 24 hours."],
];

export default function Landing() {
  return (
    <div className="min-h-screen overflow-x-clip">
      <LandingHeader />

      {/* HERO */}
      <section className="relative">
        <div className="bg-grid pointer-events-none absolute inset-x-0 top-0 -z-10 h-[620px]" />
        <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-12 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border bg-card px-3 py-1 text-xs font-medium text-muted-foreground shadow-sm">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-60" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
              </span>
              Made for Indian shops, traders and sellers
            </span>
            <h1 className="mt-5 text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-[3.4rem]">
              Never run out of stock <span className="text-gradient">or cash</span> on a festival week again.
            </h1>
            <p className="mt-5 max-w-xl text-lg text-muted-foreground">
              Upload the sales file you already have. Cash2Cart tells you what will sell, what to order this week, and how many days your cash will last.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <DemoButton />
              <Link href="/signup" className={cn(btn("outline", "lg"), "group")}>
                Create free account <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" />
              </Link>
            </div>
            <ul className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-sm text-muted-foreground">
              {["No setup, no training", "Works with Excel, CSV & PDF", "Try the demo in 10 seconds"].map((t) => (
                <li key={t} className="flex items-center gap-1.5"><Check className="h-4 w-4 text-primary" />{t}</li>
              ))}
            </ul>
          </div>
          <div className="animate-fade-up [animation-delay:0.15s]">
            <HeroDashboard />
          </div>
        </div>
      </section>

      {/* SOURCES MARQUEE */}
      <section className="border-y bg-muted/40 py-5">
        <p className="mb-3 text-center text-xs font-medium uppercase tracking-widest text-muted-foreground">Bring data from where you already keep it</p>
        <div className="overflow-hidden [mask-image:linear-gradient(90deg,transparent,#000_12%,#000_88%,transparent)]">
          <div className="flex w-max animate-marquee gap-3">
            {[...SOURCES, ...SOURCES, ...SOURCES, ...SOURCES].map((s, i) => (
              <span key={i} className="flex items-center gap-2 rounded-full border bg-card px-4 py-1.5 text-sm font-medium text-muted-foreground">
                <FileSpreadsheet className="h-3.5 w-3.5 text-primary" />{s}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* PROBLEM / PHOTO */}
      <section className="mx-auto max-w-6xl px-5 py-24 sm:px-6">
        <div className="grid items-center gap-12 lg:grid-cols-2">
          <Reveal>
<LandingImage src="/images/shop-owner.jpg" alt="Shop owner checking stock on a tablet" priority quality={95} className="aspect-[4/3] rounded-3xl border shadow-soft" />
          </Reveal>
          <Reveal delay={120}>
            <p className="text-sm font-semibold uppercase tracking-widest text-primary">The usual story</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Stock ends on the busiest day. Cash ends a week later.</h2>
            <p className="mt-4 text-muted-foreground">
              Most small businesses decide what to order from memory and gut feeling. It works until a festival, a big customer or a late payment shows up. Then you either have shelves full of slow stock, or empty shelves and lost sales.
            </p>
            <p className="mt-3 text-muted-foreground">
              Cash2Cart reads your own sales history and puts the answer in front of you in plain words, so you can order with confidence.
            </p>
            <div className="mt-7 grid grid-cols-3 gap-4 border-t pt-6">
              {[
                { n: 8, s: " weeks", l: "of history is enough to start" },
                { n: 13, s: "", l: "Indian festivals built in" },
                { n: 90, s: " days", l: "ahead forecast" },
              ].map((x) => (
                <div key={x.l}>
                  <div className="text-2xl font-semibold tracking-tight sm:text-3xl"><CountUp to={x.n} suffix={x.s} /></div>
                  <div className="mt-1 text-xs text-muted-foreground">{x.l}</div>
                </div>
              ))}
            </div>
          </Reveal>
        </div>
      </section>

      {/* FEATURES */}
      <section id="features" className="scroll-mt-20 bg-muted/40 py-24">
        <div className="mx-auto max-w-6xl px-5 sm:px-6">
          <Reveal className="mx-auto max-w-2xl text-center">
            <p className="text-sm font-semibold uppercase tracking-widest text-primary">What you get</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">Three questions every owner asks. Answered daily.</h2>
          </Reveal>

          <div className="mt-14 space-y-20">
            {[
              {
                icon: BarChart3, tag: "Sales forecast", img: "/images/forecast.jpg", alt: "Person reviewing sales numbers on a laptop",
                t: "What will I sell next month?",
                d: "See expected sales for the next 30, 60 and 90 days with a likely range, not a single guess. Festivals and wedding season are already counted in.",
                pts: ["Likely range, so you can plan for good and bad weeks", "Festival and season lift learned from your own history", "Plain-language insights, no jargon"],
              },
              {
                icon: PackageCheck, tag: "Stock & orders", img: "/images/stock.jpg", alt: "Neatly stacked shelves in a stockroom",
                t: "What should I order, and by when?",
                d: "Every product shows how many days of stock are left, when to reorder and how much. Download the order list and send it to your supplier or share it on WhatsApp.",
                pts: ["Product name and SKU side by side", "Critical, reorder and overstock flags", "One-tap order list for your supplier"],
              },
              {
                icon: Wallet, tag: "Cash flow", img: "/images/cash.jpg", alt: "Business owner counting payments at a counter",
                t: "How long will my cash last?",
                d: "Try 'what if' scenarios before they happen. What if sales drop 15%? What if your biggest customer pays 30 days late? See the answer in days.",
                pts: ["Cash runway in days, not just a balance", "Slide sales and payment delays to test scenarios", "Know about a shortfall weeks early"],
              },
            ].map((f, i) => (
              <div key={f.t} className="grid items-center gap-10 lg:grid-cols-2 lg:gap-16">
                <Reveal className={cn(i % 2 === 1 && "lg:order-2")}>
                  <LandingImage src={f.img} alt={f.alt} className="aspect-[5/4] rounded-3xl border shadow-soft" />
                </Reveal>
                <Reveal delay={100}>
                  <span className="inline-flex items-center gap-2 rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
                    <f.icon className="h-3.5 w-3.5" />{f.tag}
                  </span>
                  <h3 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">{f.t}</h3>
                  <p className="mt-3 text-muted-foreground">{f.d}</p>
                  <ul className="mt-5 space-y-2.5 text-sm">
                    {f.pts.map((p) => (
                      <li key={p} className="flex items-start gap-2.5">
                        <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-primary/15 text-primary"><Check className="h-3 w-3" /></span>
                        {p}
                      </li>
                    ))}
                  </ul>
                </Reveal>
              </div>
            ))}
          </div>

          <Reveal className="mt-20 grid gap-4 sm:grid-cols-3">
            {[
              { icon: CalendarDays, t: "Festival aware", d: "Diwali to Onam, each shop gets its own festival lift." },
              { icon: MessageCircle, t: "WhatsApp summary", d: "Send today's summary to yourself or your partner in one tap." },
              { icon: ShieldCheck, t: "Private by default", d: "Every account is separate. Demo data auto-deletes in 24 hours." },
            ].map((x) => (
              <div key={x.t} className="group rounded-2xl border bg-card p-5 transition duration-300 hover:-translate-y-1 hover:shadow-soft">
                <span className="grid h-10 w-10 place-items-center rounded-xl bg-primary/10 text-primary transition group-hover:bg-primary group-hover:text-primary-foreground"><x.icon className="h-5 w-5" /></span>
                <h4 className="mt-4 font-semibold">{x.t}</h4>
                <p className="mt-1 text-sm text-muted-foreground">{x.d}</p>
              </div>
            ))}
          </Reveal>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section id="how" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-24 sm:px-6">
        <Reveal className="mx-auto max-w-2xl text-center">
          <p className="text-sm font-semibold uppercase tracking-widest text-primary">How it works</p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">From a spreadsheet to a plan in about ten minutes</h2>
        </Reveal>
        <div className="relative mt-14 grid gap-6 md:grid-cols-3">
          <div className="absolute left-[16%] right-[16%] top-7 hidden border-t border-dashed md:block" />
          {STEPS.map((s, i) => (
            <Reveal key={s.t} delay={i * 120}>
              <div className="relative text-center md:px-4">
                <div className="relative mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-primary text-xl font-semibold text-primary-foreground shadow-glow">{i + 1}</div>
                <h3 className="mt-5 font-semibold">{s.t}</h3>
                <p className="mt-2 text-sm text-muted-foreground">{s.d}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="mx-auto max-w-3xl scroll-mt-20 px-5 pb-24 sm:px-6">
        <Reveal>
          <h2 className="text-center text-3xl font-semibold tracking-tight">Questions people ask first</h2>
          <div className="mt-8 divide-y rounded-2xl border bg-card">
            {FAQ.map(([q, a]) => (
              <details key={q} className="group p-5 [&_summary::-webkit-details-marker]:hidden">
                <summary className="flex cursor-pointer items-center justify-between gap-4 font-medium">
                  {q}
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-muted text-muted-foreground transition group-open:rotate-45">+</span>
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{a}</p>
              </details>
            ))}
          </div>
        </Reveal>
      </section>

      {/* FINAL CTA */}
      <section className="px-5 pb-20 sm:px-6">
        <Reveal>
          <div className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl bg-gradient-to-br from-emerald-600 to-emerald-900 px-6 py-14 text-center text-white shadow-glow sm:px-12">
            <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 animate-float-slow rounded-full bg-white/10 blur-2xl" />
            <div className="pointer-events-none absolute -bottom-20 -left-10 h-64 w-64 animate-float rounded-full bg-teal-300/10 blur-2xl" />
            <h2 className="relative text-3xl font-semibold tracking-tight sm:text-4xl">See your own numbers before the next festival</h2>
            <p className="relative mx-auto mt-3 max-w-xl text-emerald-100/80">Start with the demo, then upload your own file when you are ready.</p>
            <div className="relative mt-8 flex flex-wrap justify-center gap-3">
              <Link href="/signup" className="inline-flex h-12 items-center gap-2 rounded-xl bg-white px-6 text-base font-medium text-emerald-900 transition hover:bg-emerald-50 active:scale-95">
                Create free account <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/login" className="inline-flex h-12 items-center rounded-xl border border-white/30 px-6 text-base font-medium transition hover:bg-white/10">Log in</Link>
            </div>
          </div>
        </Reveal>
      </section>

      <footer className="border-t py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-5 text-sm text-muted-foreground sm:flex-row sm:px-6">
          <div className="flex items-center gap-2 font-medium text-foreground">
            <span className="rounded-md bg-primary p-1 text-primary-foreground"><Boxes className="h-3.5 w-3.5" /></span>Cash2Cart
          </div>
          <div>Built by Vidhan Raj, Jaipur.</div>
        </div>
      </footer>
    </div>
  );
}