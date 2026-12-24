import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import SearchPage from "./SearchPage";
import ComparePage from "./ComparePage";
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
  });

  it("renders ComparePage with side-by-side merchant offers", async () => {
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
                lowest_total_price: 1299,
                verified_savings: 200,
                offers: [
                  { merchant_slug: "flipkart", merchant_name: "Flipkart", variant_key: "Standard", total_price: 1299, is_demo: true },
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

    expect(await screen.findByText("Boat Rockerz")).toBeInTheDocument();
    expect(screen.getByText("Battery")).toBeInTheDocument();
    expect(screen.getByText("20h")).toBeInTheDocument();
  });
});
