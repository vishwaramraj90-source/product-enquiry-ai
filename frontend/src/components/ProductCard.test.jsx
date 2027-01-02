import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import ProductCard from "./ProductCard";
import { formatUpdatedAt, getTimestampLabel, isTimestampStale } from "../lib/offerMeta";

vi.mock("../lib/api", () => ({
  formatPrice: vi.fn((value) => `\u20B9${value}`),
  getImageUrl: vi.fn((url) => url || ""),
}));

function renderCard(product, props = {}) {
  return render(
    <MemoryRouter>
      <ProductCard product={product} {...props} />
    </MemoryRouter>
  );
}

describe("ProductCard pricing labels & timestamps", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("labels demo estimate offers as 'Lowest estimate on' with 'Demo Estimate' and flags outdated saved timestamp", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2027-01-02T05:30:00Z"));

    renderCard({
      id: "mouse-1",
      name: "Wireless Mouse",
      brand: "Logitech",
      category: "Electronics",
      price: 899,
      mrp: 1299,
      lowest_total_price: 872.03,
      best_merchant: "Flipkart",
      best_merchant_slug: "flipkart",
      best_deal_is_demo: true,
      best_deal_label: "Demo Estimate",
      best_deal_url: "https://www.flipkart.com/search?q=Wireless+Mouse",
      best_deal_is_search_url: true,
      best_deal_last_updated: "2026-12-25T05:00:00Z",
      image_url: "",
    });

    expect(screen.getByText("Lowest estimate on Flipkart")).toBeInTheDocument();
    expect(screen.queryByText("Best offer on Flipkart")).not.toBeInTheDocument();
    expect(screen.getByText("Demo Estimate")).toBeInTheDocument();
    expect(screen.queryByText(/OFF$/i)).not.toBeInTheDocument();

    // Stale 25 Dec 2026 timestamp includes year and clearly warns it is an outdated estimate
    const ts = screen.getByText(/Estimate saved 25 Dec 2026.*\(outdated\)/i);
    expect(ts).toBeInTheDocument();
    expect(screen.queryByText(/^Updated /i)).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Search on Flipkart/i })).toHaveAttribute(
      "href",
      "https://www.flipkart.com/search?q=Wireless+Mouse"
    );
  });

  it("keeps 'Estimate saved' without '(outdated)' for fresh demo estimates", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2027-01-02T05:30:00Z"));

    renderCard({
      id: "mouse-2",
      name: "Wireless Mouse Fresh",
      category: "Electronics",
      price: 899,
      lowest_total_price: 872.03,
      best_merchant: "Amazon",
      best_merchant_slug: "amazon",
      best_deal_is_demo: true,
      best_deal_last_updated: "2027-01-02T04:00:00Z",
      image_url: "",
    });

    expect(screen.getByText("Lowest estimate on Amazon")).toBeInTheDocument();
    expect(screen.getByText("Demo Estimate")).toBeInTheDocument();
    expect(screen.getByText(/^Estimate saved 2 Jan/i)).toBeInTheDocument();
    expect(screen.queryByText(/\(outdated\)/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Updated /i)).not.toBeInTheDocument();
  });

  it("shows 'Best offer on' and 'Updated' for fresh verified live offers, and flags stale verified timestamps", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2027-01-02T05:30:00Z"));

    const { unmount } = renderCard({
      id: "verified-fresh",
      name: "Sony WH-1000XM5",
      category: "Electronics",
      price: 24999,
      mrp: 29990,
      lowest_total_price: 23999,
      best_merchant: "Amazon",
      best_merchant_slug: "amazon",
      best_deal_is_demo: false,
      best_deal_label: "Official API",
      best_deal_match_label: "Exact Match",
      best_deal_last_updated: "2027-01-02T04:30:00Z",
      image_url: "",
    });

    expect(screen.getByText("Best offer on Amazon")).toBeInTheDocument();
    expect(screen.getByText("Official API")).toBeInTheDocument();
    expect(screen.getByText("Match: Exact Match")).toBeInTheDocument();
    expect(screen.getByText(/^Updated 2 Jan/i)).toBeInTheDocument();
    unmount();

    renderCard({
      id: "verified-stale",
      name: "Sony WH-1000XM4",
      category: "Electronics",
      price: 19999,
      lowest_total_price: 18999,
      best_merchant: "Flipkart",
      best_merchant_slug: "flipkart",
      best_deal_is_demo: false,
      best_deal_label: "Official API",
      best_deal_last_updated: "2026-12-25T05:00:00Z",
      image_url: "",
    });

    expect(screen.getByText(/Last checked 25 Dec 2026.*\(stale\)/i)).toBeInTheDocument();
    expect(screen.queryByText(/^Updated /i)).not.toBeInTheDocument();
  });

  it("never invents a timestamp when last_updated is missing or price is unavailable", () => {
    expect(getTimestampLabel(null, { isDemo: true })).toBe("");
    expect(getTimestampLabel("2026-12-25T05:00:00Z", { isUnavailable: true })).toBe("");
    expect(isTimestampStale("not-a-date")).toBe(false);

    renderCard({
      id: "no-ts",
      name: "No Timestamp Item",
      category: "Electronics",
      price: 499,
      lowest_total_price: 499,
      best_merchant: "Meesho",
      best_merchant_slug: "meesho",
      best_deal_is_demo: true,
      best_deal_last_updated: null,
      image_url: "",
    });

    expect(screen.getByText("Lowest estimate on Meesho")).toBeInTheDocument();
    expect(screen.getByText("Demo Estimate")).toBeInTheDocument();
    expect(screen.queryByText(/Updated|Estimate saved|Last checked/i)).not.toBeInTheDocument();
  });

  it("treats future timestamps as invalid and returns no timestamp label", () => {
    vi.useFakeTimers();
    const nowMs = new Date("2027-01-02T05:30:00Z").getTime();
    vi.setSystemTime(nowMs);
    const futureIso = "2027-01-05T10:00:00Z";

    expect(formatUpdatedAt(futureIso, nowMs)).toBe("");
    expect(isTimestampStale(futureIso, 24, nowMs)).toBe(false);
    expect(getTimestampLabel(futureIso, { isDemo: false, now: nowMs })).toBe("");
    expect(getTimestampLabel(futureIso, { isDemo: true, now: nowMs })).toBe("");

    renderCard({
      id: "future-ts",
      name: "Future Timestamp Item",
      category: "Electronics",
      price: 1200,
      lowest_total_price: 1150,
      best_merchant: "Amazon",
      best_merchant_slug: "amazon",
      best_deal_is_demo: false,
      best_deal_label: "Official API",
      best_deal_last_updated: futureIso,
      image_url: "",
    });

    expect(screen.queryByText(/Updated|Estimate saved|Last checked|5 Jan/i)).not.toBeInTheDocument();
  });

  it("formats prices with the exact UTF-8 rupee symbol (U+20B9)", () => {
    renderCard({
      id: "rupee-check",
      name: "Rupee Encoding Check",
      category: "Electronics",
      price: 899,
      lowest_total_price: 872.03,
      best_merchant: "Flipkart",
      best_merchant_slug: "flipkart",
      best_deal_is_demo: true,
      image_url: "",
    });

    expect(screen.getByText("\u20B9872.03")).toBeInTheDocument();
  });
});
