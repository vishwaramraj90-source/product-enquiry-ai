import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import ForgotPasswordPage from "./ForgotPasswordPage";
import ResetPasswordPage from "./ResetPasswordPage";
import ComparePage from "./ComparePage";
import AssistantPage from "./AssistantPage";
import PriceAlertsPage from "./user/PriceAlertsPage";
import ProductFormPage from "./admin/ProductFormPage";
import CategoriesManagementPage from "./admin/CategoriesManagementPage";
import PlatformsPage from "./admin/PlatformsPage";
import { api } from "../lib/api";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    isUserAuthenticated: true,
    user: { name: "Test Shopper", email: "shopper@example.com" },
    userLogout: vi.fn(),
  }),
}));

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.response?.data?.error || err.message || fallback),
  formatPrice: vi.fn((v) => `₹${v}`),
  getImageUrl: vi.fn((u) => u || ""),
}));

describe("Phase 3 UI/UX Upgrades", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("ForgotPasswordPage validates email and calls /auth/forgot-password", async () => {
    const user = userEvent.setup();
    api.post.mockResolvedValue({
      data: { message: "If an account with that email exists, a password reset link has been sent." },
    });

    render(
      <MemoryRouter initialEntries={["/forgot-password"]}>
        <ForgotPasswordPage />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: "Send Reset Link" }));
    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Email address"), "shopper@example.com");
    await user.click(screen.getByRole("button", { name: "Send Reset Link" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/auth/forgot-password", {
        email: "shopper@example.com",
      });
    });
    expect(
      await screen.findByText(/If an account with that email exists/i)
    ).toBeInTheDocument();
  });

  it("ResetPasswordPage validates matching passwords and calls /auth/reset-password", async () => {
    const user = userEvent.setup();
    api.post.mockResolvedValue({
      data: { message: "Password has been reset successfully. You can now log in." },
    });

    render(
      <MemoryRouter initialEntries={["/reset-password?token=valid-token-12345678"]}>
        <ResetPasswordPage />
      </MemoryRouter>
    );

    await user.type(screen.getByLabelText("New password"), "newpassword123");
    await user.type(screen.getByLabelText("Confirm new password"), "mismatch123");
    await user.click(screen.getByRole("button", { name: "Reset Password" }));
    expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();

    await user.clear(screen.getByLabelText("Confirm new password"));
    await user.type(screen.getByLabelText("Confirm new password"), "newpassword123");
    await user.click(screen.getByRole("button", { name: "Reset Password" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/auth/reset-password", {
        token: "valid-token-12345678",
        new_password: "newpassword123",
      });
    });
    expect(await screen.findByText(/Password has been reset successfully/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Sign In" })).toHaveAttribute("href", "/login");
  });

  it("ComparePage supports Differences Only toggle, mobile cards, and savings vs highest offer", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === "/products") return Promise.resolve({ data: { products: [] } });
      if (url === "/compare") {
        return Promise.resolve({
          data: {
            items: [
              {
                id: "p1",
                name: "Alpha Buds",
                brand: "BrandA",
                model_number: "A1",
                category: "Electronics",
                lowest_total_price: 1200,
                cheapest_verified_offer: {
                  merchant_slug: "flipkart",
                  merchant_name: "Flipkart",
                  variant_key: "Standard",
                  total_price: 1200,
                  is_demo: false,
                  source_label: "Official API",
                },
                best_verified_deal: {
                  merchant_slug: "flipkart",
                  merchant_name: "Flipkart",
                  variant_key: "Standard",
                  total_price: 1200,
                  is_demo: false,
                  source_label: "Official API",
                },
                offers: [
                  { merchant_slug: "flipkart", merchant_name: "Flipkart", variant_key: "Standard", price: 1200, delivery_charge: 0, total_price: 1200, availability: "In stock", is_demo: false, source_label: "Official API" },
                  { merchant_slug: "amazon", merchant_name: "Amazon", variant_key: "Standard", price: 1500, delivery_charge: 0, total_price: 1500, availability: "In stock", is_demo: false, source_label: "Official API" },
                ],
                marketplace_coverage: [
                  { merchant_slug: "meesho", merchant_name: "Meesho", status: "no_exact_match", status_label: "No exact match found.", search_url: "https://www.meesho.com/search?q=Alpha+Buds", search_label: "Search on Meesho" },
                ],
                specs: { Color: "Black", Battery: "20h" },
              },
              {
                id: "p2",
                name: "Beta Buds",
                brand: "BrandB",
                model_number: "B1",
                category: "Electronics",
                lowest_total_price: 1800,
                best_verified_deal: {
                  merchant_slug: "amazon",
                  merchant_name: "Amazon",
                  total_price: 1800,
                  is_demo: false,
                  source_label: "Official API",
                },
                offers: [
                  { merchant_slug: "amazon", merchant_name: "Amazon", variant_key: "Standard", price: 1800, delivery_charge: 0, total_price: 1800, availability: "In stock", is_demo: false, source_label: "Official API" },
                ],
                specs: { Color: "Black", Battery: "35h" },
              },
            ],
            spec_keys: ["Color", "Battery"],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });
    api.post.mockResolvedValue({ data: { summary: "Alpha Buds is lowest.", cheapest_product_id: "p1" } });

    render(
      <MemoryRouter initialEntries={["/compare?ids=p1,p2"]}>
        <ComparePage />
      </MemoryRouter>
    );

    expect(await screen.findByLabelText("Mobile comparison cards")).toBeInTheDocument();
    expect(screen.getAllByText(/Save ₹300/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Color").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Battery").length).toBeGreaterThanOrEqual(1);

    await user.click(screen.getByLabelText("Differences Only"));
    expect(screen.queryByText("Color")).not.toBeInTheDocument();
    expect(screen.getAllByText("Battery").length).toBeGreaterThanOrEqual(1);
  });

  it("PriceAlertsPage supports editing product/variant/target and recalculating via PATCH", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === "/alerts") {
        return Promise.resolve({
          data: {
            alerts: [
              {
                alert_id: "a1",
                product_id: "p1",
                product_name: "Earbuds A",
                variant_key: "Black",
                current_price: 1200,
                current_merchant: "Flipkart",
                current_price_is_demo: true,
                current_price_label: "Demo Estimate",
                target_price: 1300,
                price_difference: -100,
                target_reached: true,
                status: "triggered",
              },
            ],
          },
        });
      }
      if (url === "/products") {
        return Promise.resolve({
          data: {
            products: [
              { id: "p1", name: "Earbuds A", price: 1500, lowest_total_price: 1200 },
              { id: "p2", name: "Headset B", price: 3000, lowest_total_price: 2800 },
            ],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });
    api.patch.mockResolvedValue({
      data: {
        alert: {
          alert_id: "a1",
          product_id: "p2",
          product_name: "Headset B",
          variant_key: "Silver",
          current_price: 2800,
          current_merchant: "Amazon",
          current_price_is_demo: false,
          current_price_label: "Official API",
          target_price: 2500,
          price_difference: 300,
          target_reached: false,
          status: "active",
        },
      },
    });

    render(
      <MemoryRouter initialEntries={["/alerts"]}>
        <PriceAlertsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Earbuds A")).toBeInTheDocument();
    expect(screen.getByText("Target reached!")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Edit" }));
    const selects = screen.getAllByRole("combobox");
    await user.selectOptions(selects[1], "p2");
    await user.click(screen.getByRole("button", { name: /Save & Recalculate/i }));

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith(
        "/alerts/a1",
        expect.objectContaining({ product_id: "p2" })
      );
    });
    expect(await screen.findByText("Headset B")).toBeInTheDocument();
    expect(screen.getByText(/above target/i)).toBeInTheDocument();
  });

  it("AssistantPage displays marketplace logos, Demo Estimate badge, and Compare Prices action", async () => {
    const user = userEvent.setup();
    api.post.mockResolvedValue({
      data: {
        reply: "Here is the best headphone match.",
        mode: "fallback",
        products: [
          {
            id: "p-h1",
            name: "Studio Headphones",
            price: 1999,
            lowest_total_price: 1899,
            best_merchant: "Amazon",
            best_merchant_slug: "amazon",
            best_deal_is_demo: true,
            best_deal_label: "Demo Estimate",
            image_url: "",
          },
        ],
      },
    });

    render(
      <MemoryRouter initialEntries={["/assistant"]}>
        <AssistantPage />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: "Best headphones under ₹2000" }));
    expect(await screen.findByText("Studio Headphones")).toBeInTheDocument();
    expect(screen.getByAltText("Amazon logo")).toBeInTheDocument();
    expect(screen.getByText("Demo Estimate")).toBeInTheDocument();
    expect(screen.getByText("Offline AI Fallback")).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Compare Prices" }).some((a) => a.getAttribute("href") === "/compare?ids=p-h1")).toBe(true);
  });

  it("ProductFormPage loads dynamic categories and submits structured specs JSON", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({
      data: {
        categories: [
          { name: "Electronics", slug: "electronics", product_count: 1, is_default: true },
          { name: "Smart Home", slug: "smart-home", product_count: 0, is_default: false },
        ],
      },
    });
    api.post.mockResolvedValue({ data: { product: { id: "new-1" } } });

    render(
      <MemoryRouter initialEntries={["/admin/products/add"]}>
        <Routes>
          <Route path="/admin/products/add" element={<ProductFormPage />} />
          <Route path="/admin/products" element={<div>Products List</div>} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByRole("option", { name: "Smart Home" })).toBeInTheDocument();

    await user.type(screen.getByLabelText("Product name"), "Smart Hub");
    await user.selectOptions(screen.getByLabelText("Category"), "Smart Home");
    await user.type(screen.getByLabelText("Price (₹)"), "2999");
    await user.type(screen.getByLabelText("Stock quantity"), "5");
    await user.type(
      screen.getByLabelText(/Or image URL/i),
      "https://example.com/hub.png"
    );

    await user.click(screen.getByRole("button", { name: "+ Add Spec" }));
    await user.type(screen.getByLabelText("Specification name"), "Connectivity");
    await user.type(screen.getByLabelText("Specification value"), "Wi-Fi 6");

    await user.click(screen.getByRole("button", { name: "Add product" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/admin/products", expect.any(FormData));
    });
    const sentForm = api.post.mock.calls[0][1];
    expect(sentForm.get("category")).toBe("Smart Home");
    expect(sentForm.get("specs")).toBe(JSON.stringify({ Connectivity: "Wi-Fi 6" }));
  });

  it("CategoriesManagementPage adds a custom category attached to selected platforms", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({
      data: {
        categories: [{ name: "Electronics", slug: "electronics", product_count: 3, is_default: true }],
      },
    });
    api.post.mockResolvedValue({
      data: { category: { name: "Gaming Gear", slug: "gaming-gear", platforms: ["amazon", "flipkart"] } },
    });

    render(
      <MemoryRouter initialEntries={["/admin/categories"]}>
        <CategoriesManagementPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Electronics")).toBeInTheDocument();
    await user.type(screen.getByLabelText("New Custom Category"), "Gaming Gear");
    await user.click(screen.getByRole("button", { name: "+ Add Category" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/admin/categories", {
        name: "Gaming Gear",
        platforms: ["amazon", "flipkart"],
      });
    });
    expect(await screen.findByText(/Category "Gaming Gear" added/i)).toBeInTheDocument();
  });

  it("PlatformsPage displays Demo Estimate status and edits platform categories", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === "/admin/platforms") {
        return Promise.resolve({
          data: {
            platforms: [
              {
                slug: "amazon",
                name: "Amazon",
                is_enabled: true,
                mode: "demo_adapter",
                source_label: "Demo Estimate",
                offer_count: 4,
                cache_ttl_seconds: 300,
                categories: ["Electronics"],
                categories_customized: false,
                missing_credentials: ["AMAZON_PAAPI_KEY"],
              },
            ],
          },
        });
      }
      if (url === "/admin/categories") {
        return Promise.resolve({
          data: {
            categories: [
              { name: "Electronics" },
              { name: "Smart Home" },
            ],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });
    api.patch.mockResolvedValue({
      data: {
        message: "Amazon settings updated.",
        platforms: [
          {
            slug: "amazon",
            name: "Amazon",
            is_enabled: true,
            mode: "demo_adapter",
            source_label: "Demo Estimate",
            offer_count: 4,
            categories: ["Electronics", "Smart Home"],
            categories_customized: true,
            missing_credentials: ["AMAZON_PAAPI_KEY"],
          },
        ],
      },
    });

    render(
      <MemoryRouter initialEntries={["/admin/platforms"]}>
        <PlatformsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Demo Estimate")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Edit Categories" }));
    await user.click(screen.getByRole("button", { name: "+ Smart Home" }));
    await user.click(screen.getByRole("button", { name: "Save Categories" }));

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith("/admin/platforms/amazon", {
        categories: ["Electronics", "Smart Home"],
      });
    });
    expect(await screen.findByText("Updated categories for Amazon.")).toBeInTheDocument();
  });
});
