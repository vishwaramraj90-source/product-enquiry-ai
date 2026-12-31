import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import SearchPage from "./SearchPage";
import ComparePage from "./ComparePage";
import ProductDetailPage from "./ProductDetailPage";
import PlatformShopPage from "./PlatformShopPage";
import { api } from "../lib/api";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    isUserAuthenticated: false,
    user: null,
    userLogout: vi.fn(),
  }),
}));

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.message || fallback),
  formatPrice: vi.fn((v) => `₹${v}`),
  getImageUrl: vi.fn((u) => u || ""),
}));

describe("PricePilot AI Search & Compare Pages", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders SearchPage with filtered products", async () => {
    api.get.mockResolvedValue({
      data: {
        products: [
          {
            id: "p1",
            name: "Wireless Mouse",
            brand: "Logi",
            category: "Electronics",
            price: 899,
            lowest_total_price: 849,
            best_merchant: "Flipkart",
            image_url: "",
          },
        ],
        total: 1,
        total_pages: 1,
        facets: { brands: ["Logi"], categories: ["Electronics"] },
      },
    });

    render(
      <MemoryRouter initialEntries={["/search?q=Mouse"]}>
        <SearchPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Wireless Mouse")).toBeInTheDocument();
    expect(screen.getByText("Best offer on Flipkart")).toBeInTheDocument();
    expect(screen.getAllByAltText("Flipkart logo").length).toBeGreaterThanOrEqual(2);
  });

  it("renders ComparePage with side-by-side merchant offers, BEST DEAL highlight, and offer sorting", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === "/products") {
        return Promise.resolve({ data: { products: [] } });
      }
      if (url === "/compare") {
        return Promise.resolve({
          data: {
            items: [
              {
                id: "p1",
                name: "Boat Rockerz",
                brand: "boAt",
                model_number: "R450",
                category: "Electronics",
                mrp: 2000,
                lowest_total_price: 1299,
                verified_savings: 200,
                best_verified_deal: {
                  merchant_slug: "flipkart",
                  merchant_name: "Flipkart",
                  total_price: 1299,
                  is_demo: true,
                },
                offers: [
                  {
                    merchant_slug: "flipkart",
                    merchant_name: "Flipkart",
                    variant_key: "Standard",
                    price: 1299,
                    delivery_charge: 0,
                    total_price: 1299,
                    availability: "In stock",
                    product_url: "https://www.flipkart.com/search?q=Boat+Rockerz",
                    is_demo: true,
                  },
                  {
                    merchant_slug: "amazon",
                    merchant_name: "Amazon",
                    variant_key: "Standard",
                    price: 1450,
                    delivery_charge: 40,
                    total_price: 1490,
                    availability: "In stock",
                    product_url: "https://www.amazon.in/s?k=Boat+Rockerz",
                    is_demo: true,
                  },
                ],
                specs: { Battery: "20h" },
              },
            ],
            spec_keys: ["Battery"],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    render(
      <MemoryRouter initialEntries={["/compare?ids=p1"]}>
        <ComparePage />
      </MemoryRouter>
    );

    const table = await screen.findByRole("table");
    const t = within(table);
    expect(t.getByText("Boat Rockerz")).toBeInTheDocument();
    expect(t.getByText("Battery")).toBeInTheDocument();
    expect(t.getByText("20h")).toBeInTheDocument();
    expect(t.getByText("BEST DEAL")).toBeInTheDocument();
    expect(t.getAllByText("Demo Estimate").length).toBeGreaterThanOrEqual(2);
    expect(t.getAllByAltText("Flipkart logo").length).toBeGreaterThanOrEqual(2);
    expect(t.getByAltText("Amazon logo")).toBeInTheDocument();

    // Verify sorting switches order cleanly from ascending to descending
    const sortSelect = screen.getByLabelText("Sort Offers:");
    expect(sortSelect).toHaveValue("asc");
    await user.selectOptions(sortSelect, "desc");
    expect(sortSelect).toHaveValue("desc");
    const searchLinks = t.getAllByRole("link", { name: /Search on /i });
    expect(searchLinks[0]).toHaveAttribute("href", "https://www.amazon.in/s?k=Boat+Rockerz");
    expect(searchLinks[1]).toHaveAttribute("href", "https://www.flipkart.com/search?q=Boat+Rockerz");
  });

  it("renders ProductDetailPage offer table with platform logos", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/products/p1") {
        return Promise.resolve({
          data: {
            product: { id: "p1", name: "Boat Rockerz", category: "Audio", price: 1299, image_url: "", specs: {} },
          },
        });
      }
      if (url === "/products/p1/compare") {
        return Promise.resolve({
          data: {
            best_verified_deal: { merchant_slug: "amazon", merchant_name: "Amazon", total_price: 1299 },
            offers: [
              { merchant_slug: "amazon", merchant_name: "Amazon", variant_key: "Standard", price: 1299, delivery_charge: 0, total_price: 1299, availability: "In Stock", is_demo: true },
              { merchant_slug: "meesho", merchant_name: "Meesho", variant_key: "Standard", price: 1349, delivery_charge: 0, total_price: 1349, availability: "In Stock", is_demo: true },
              { merchant_slug: "myntra", merchant_name: "Myntra", variant_key: "Standard", price: 1399, delivery_charge: 0, total_price: 1399, availability: "In Stock", is_demo: true },
            ],
          },
        });
      }
      if (url === "/ai/trends/p1") {
        return Promise.resolve({ data: { history: { points: [] }, analysis: {} } });
      }
      return Promise.resolve({ data: {} });
    });
    api.post.mockResolvedValue({ data: {} });

    render(
      <MemoryRouter initialEntries={["/products/p1"]}>
        <Routes>
          <Route path="/products/:id" element={<ProductDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText("Compare Platform Offers")).toBeInTheDocument();
    const offerTable = within(screen.getByRole("table"));
    expect(offerTable.getAllByAltText("Amazon logo").length).toBeGreaterThanOrEqual(1);
    expect(offerTable.getByAltText("Meesho logo")).toBeInTheDocument();
    expect(offerTable.getByAltText("Myntra logo")).toBeInTheDocument();
  });

  it("renders PlatformShopPage with platform-specific categories, View Deal URL, and platform switching", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url, cfg) => {
      if (url === "/categories") {
        const plat = cfg?.params?.platform || "all";
        if (plat === "amazon") {
          return Promise.resolve({
            data: {
              categories: [
                { name: "Electronics", slug: "electronics", product_count: 2 },
                { name: "Books", slug: "books", product_count: 1 },
              ],
            },
          });
        }
        return Promise.resolve({
          data: {
            categories: [{ name: "Fashion", slug: "fashion", product_count: 3 }],
          },
        });
      }
      if (url === "/platforms") {
        return Promise.resolve({
          data: {
            platforms: [{ slug: "amazon", name: "Amazon", mode: "demo_adapter", offer_count: 2 }],
          },
        });
      }
      if (url === "/products") {
        return Promise.resolve({
          data: {
            products: [
              {
                id: "p-amz-1",
                name: "Echo Dot Smart Speaker",
                brand: "Amazon",
                category: "Electronics",
                price: 3999,
                mrp: 5499,
                rating: 4.6,
                image_url: "https://example.com/echo.png",
                platform_offer: {
                  merchant_slug: "amazon",
                  merchant_name: "Amazon",
                  price: 3999,
                  delivery_charge: 0,
                  total_price: 3999,
                  availability: "In stock",
                  product_url: "https://www.amazon.in/s?k=Echo+Dot",
                  is_demo: true,
                },
              },
            ],
            total: 1,
            total_pages: 1,
            facets: { brands: ["Amazon"], categories: ["Electronics", "Books"] },
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    render(
      <MemoryRouter initialEntries={["/platforms/amazon"]}>
        <Routes>
          <Route path="/platforms/:platformSlug" element={<PlatformShopPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText("Amazon Deals & Catalog")).toBeInTheDocument();
    expect(screen.getByText("Available Amazon Categories")).toBeInTheDocument();
    expect(screen.getByText("Echo Dot Smart Speaker")).toBeInTheDocument();
    expect(screen.getByText("★ 4.6")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Search on Amazon/i })).toHaveAttribute(
      "href",
      "https://www.amazon.in/s?k=Echo+Dot"
    );
    expect(screen.getByRole("button", { name: "+ Add to Compare" })).toBeInTheDocument();

    // Select a platform-specific category
    await user.click(screen.getByRole("button", { name: /Electronics/i }));
    await waitFor(() => {
      expect(api.get).toHaveBeenCalledWith(
        "/products",
        expect.objectContaining({
          params: expect.objectContaining({ platform: "amazon", category: "Electronics" }),
        })
      );
    });

    // Switch to All Platforms
    await user.click(screen.getByRole("button", { name: /All Platforms/i }));
    expect(await screen.findByText("All Platforms — Verified Product Comparison")).toBeInTheDocument();
  });
});
