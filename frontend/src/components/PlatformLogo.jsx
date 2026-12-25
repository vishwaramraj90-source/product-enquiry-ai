import { Link } from "react-router-dom";
import amazonIcon from "../assets/platforms/amazon-icon.svg";
import amazonWordmark from "../assets/platforms/amazon-wordmark.svg";
import flipkartLogo from "../assets/platforms/flipkart.svg";
import meeshoLogo from "../assets/platforms/meesho.png";
import myntraLogo from "../assets/platforms/myntra.png";

export const PLATFORM_BRANDS = {
  amazon: {
    name: "Amazon",
    slug: "amazon",
    officialUrl: "https://www.amazon.in/",
    tagline: "Fast delivery & electronics",
    iconSrc: amazonIcon,
    fullSrc: amazonWordmark,
    hasWordmark: true,
    accentGradient: "from-amber-400 via-orange-400 to-amber-500",
    hoverBorder: "hover:border-amber-300",
    badgeTint: "bg-amber-50 text-amber-800 ring-amber-200/80",
    cardLogoClass: "h-6 w-auto max-w-[116px]",
    iconBoxClass: "w-6 h-5",
  },
  flipkart: {
    name: "Flipkart",
    slug: "flipkart",
    officialUrl: "https://www.flipkart.com/",
    tagline: "Verified best-value tech",
    iconSrc: flipkartLogo,
    fullSrc: flipkartLogo,
    hasWordmark: true,
    accentGradient: "from-blue-500 via-indigo-500 to-amber-400",
    hoverBorder: "hover:border-blue-300",
    badgeTint: "bg-blue-50 text-blue-800 ring-blue-200/80",
    cardLogoClass: "h-9 w-auto max-w-[136px]",
    iconBoxClass: "w-14 h-5",
  },
  meesho: {
    name: "Meesho",
    slug: "meesho",
    officialUrl: "https://www.meesho.com/",
    tagline: "Everyday fashion & home",
    iconSrc: meeshoLogo,
    fullSrc: meeshoLogo,
    hasWordmark: false,
    accentGradient: "from-fuchsia-500 via-pink-500 to-rose-500",
    hoverBorder: "hover:border-pink-300",
    badgeTint: "bg-fuchsia-50 text-fuchsia-800 ring-fuchsia-200/80",
    cardLogoClass: "h-9 w-9 rounded-lg",
    iconBoxClass: "w-5 h-5 rounded",
  },
  myntra: {
    name: "Myntra",
    slug: "myntra",
    officialUrl: "https://www.myntra.com/",
    tagline: "Curated lifestyle & apparel",
    iconSrc: myntraLogo,
    fullSrc: myntraLogo,
    hasWordmark: false,
    accentGradient: "from-pink-500 via-rose-500 to-orange-400",
    hoverBorder: "hover:border-rose-300",
    badgeTint: "bg-rose-50 text-rose-800 ring-rose-200/80",
    cardLogoClass: "h-8 w-auto",
    iconBoxClass: "w-6 h-5",
  },
};

export const PLATFORM_LIST = [
  PLATFORM_BRANDS.amazon,
  PLATFORM_BRANDS.flipkart,
  PLATFORM_BRANDS.meesho,
  PLATFORM_BRANDS.myntra,
];

/**
 * Build the verified official external URL for a marketplace.
 * When a search query is provided, returns that marketplace's official search results URL;
 * otherwise returns the marketplace's official homepage.
 */
export function buildMarketplaceUrl(slug, searchQuery = "") {
  const brand = PLATFORM_BRANDS[String(slug || "").toLowerCase()];
  if (!brand) return "#";

  const trimmed = String(searchQuery || "").trim();
  if (!trimmed) {
    return brand.officialUrl;
  }

  const encoded = encodeURIComponent(trimmed);
  switch (brand.slug) {
    case "amazon":
      return `https://www.amazon.in/s?k=${encoded}`;
    case "flipkart":
      return `https://www.flipkart.com/search?q=${encoded}`;
    case "meesho":
      return `https://www.meesho.com/search?q=${encoded}`;
    case "myntra": {
      const slugPath = trimmed
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "-")
        .replace(/^-+|-+$/g, "");
      return slugPath
        ? `https://www.myntra.com/${slugPath}?rawQuery=${encoded}`
        : brand.officialUrl;
    }
    default:
      return brand.officialUrl;
  }
}

/**
 * Resolve platform branding metadata from either a slug or display name.
 */
export function resolvePlatform(slug, name) {
  const candidates = [slug, name]
    .filter(Boolean)
    .map((v) => String(v).trim().toLowerCase());

  for (const key of candidates) {
    if (PLATFORM_BRANDS[key]) return PLATFORM_BRANDS[key];
    const match = Object.values(PLATFORM_BRANDS).find((b) =>
      key.includes(b.slug)
    );
    if (match) return match;
  }
  return null;
}

const SIZE_MAP = {
  xs: {
    pill: "px-1.5 py-0.5 rounded-md",
    imgHeight: "h-4",
    flipkartWidth: "w-12",
    squareSize: "w-5 h-5",
    text: "text-xs",
  },
  sm: {
    pill: "px-2 py-1 rounded-lg",
    imgHeight: "h-4",
    flipkartWidth: "w-14",
    squareSize: "w-5 h-5",
    text: "text-sm",
  },
  md: {
    pill: "px-2.5 py-1.5 rounded-xl",
    imgHeight: "h-5",
    flipkartWidth: "w-16",
    squareSize: "w-6 h-6",
    text: "text-sm",
  },
};

/**
 * Reusable inline/badge brand logo component for Amazon, Flipkart, Meesho, and Myntra.
 * Maintains authentic aspect ratios via object-contain without distorting brand marks.
 */
export function PlatformLogo({
  slug,
  name,
  size = "sm",
  showName = true,
  className = "",
  nameClassName = "",
}) {
  const brand = resolvePlatform(slug, name);
  const displayName = name || brand?.name || "Store";
  const sz = SIZE_MAP[size] || SIZE_MAP.sm;

  if (!brand) {
    return (
      <span className={`inline-flex items-center gap-2 ${className}`}>
        <span
          className={`inline-flex items-center justify-center bg-slate-100 font-bold text-slate-700 ring-1 ring-slate-200 ${sz.pill} ${sz.text}`}
          aria-hidden="true"
        >
          {displayName[0]}
        </span>
        {showName && (
          <span className={`font-semibold text-slate-900 ${sz.text} ${nameClassName}`}>
            {displayName}
          </span>
        )}
      </span>
    );
  }

  const isFlipkart = brand.slug === "flipkart";

  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <span
        className={`inline-flex shrink-0 items-center justify-center border border-slate-200/90 bg-white shadow-sm ${sz.pill}`}
      >
        <img
          src={brand.iconSrc}
          alt={`${displayName} logo`}
          loading="lazy"
          className={`object-contain ${
            isFlipkart ? `${sz.imgHeight} ${sz.flipkartWidth}` : `${sz.squareSize}`
          } ${brand.slug === "meesho" ? "rounded-[3px]" : ""}`}
        />
      </span>
      {showName && (
        <span className={`font-semibold text-slate-900 ${sz.text} ${nameClassName}`}>
          {displayName}
        </span>
      )}
    </span>
  );
}

/**
 * Premium horizontal marketplace showcase section used on the homepage.
 * Links open the official external marketplace directly (or live search results if a query is entered).
 */
export function PlatformShowcase({ searchQuery = "" }) {
  const trimmedQuery = String(searchQuery || "").trim();

  return (
    <section
      aria-label="Official shopping marketplaces"
      className="relative z-10 mx-auto -mt-7 max-w-7xl px-5"
    >
      <div className="rounded-3xl border border-slate-200/90 bg-white/95 p-4 shadow-soft backdrop-blur sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 px-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-slate-600">
              {trimmedQuery
                ? `Search "${trimmedQuery}" on Official Marketplaces`
                : "Shop Official Marketplaces"}
            </p>
            <span className="rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand">
              {trimmedQuery ? "Opens live store search ↗" : "Opens official store ↗"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to={trimmedQuery ? `/compare` : "/compare"}
              className="inline-flex items-center gap-1.5 rounded-full border border-violet-200 bg-violet-50 px-3 py-1 text-xs font-bold text-brand transition hover:bg-brand hover:text-white"
            >
              PricePilot Compare →
            </Link>
            <Link
              to="/platforms/all"
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-semibold text-slate-700 transition hover:border-brand hover:text-brand"
            >
              All Platforms
            </Link>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {PLATFORM_LIST.map((plat) => {
            const targetUrl = buildMarketplaceUrl(plat.slug, trimmedQuery);
            const ariaLabel = trimmedQuery
              ? `Search ${trimmedQuery} on ${plat.name}`
              : `Visit ${plat.name} official website`;

            return (
              <a
                key={plat.slug}
                href={targetUrl}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={ariaLabel}
                className={`group relative flex cursor-pointer flex-col justify-between overflow-hidden rounded-2xl border border-slate-200/90 bg-gradient-to-b from-white to-slate-50/80 p-5 shadow-sm transition-all duration-200 hover:-translate-y-1 hover:shadow-lg ${plat.hoverBorder}`}
              >
                <span
                  className={`absolute inset-x-0 top-0 h-1.5 bg-gradient-to-r opacity-90 transition-opacity group-hover:opacity-100 ${plat.accentGradient}`}
                  aria-hidden="true"
                />

                <div className="flex items-center justify-between gap-3">
                  <div className="flex h-14 min-w-0 flex-1 items-center gap-3 rounded-xl bg-white px-3 py-2 shadow-sm ring-1 ring-slate-100">
                    <img
                      src={plat.fullSrc}
                      alt={`${plat.name} logo`}
                      className={`shrink-0 object-contain transition-transform duration-200 group-hover:scale-105 ${plat.cardLogoClass}`}
                    />
                    {!plat.hasWordmark && (
                      <span className="truncate text-lg font-extrabold tracking-tight text-slate-900">
                        {plat.name}
                      </span>
                    )}
                  </div>

                  <span
                    aria-hidden="true"
                    className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-600 transition-all duration-200 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:bg-brand group-hover:text-white"
                  >
                    ↗
                  </span>
                </div>

                <div className="mt-4 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-extrabold text-slate-900 group-hover:text-brand">
                      {plat.name}
                    </p>
                    <p className="truncate text-xs text-slate-500">
                      {trimmedQuery ? `Search "${trimmedQuery}"` : plat.tagline}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold ring-1 ${plat.badgeTint}`}
                  >
                    {trimmedQuery ? "Search ↗" : "Official ↗"}
                  </span>
                </div>
              </a>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export default PlatformLogo;
