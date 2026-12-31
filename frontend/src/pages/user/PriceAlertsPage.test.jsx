import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import PriceAlertsPage from "./PriceAlertsPage";
import { api } from "../../lib/api";

vi.mock("../../auth/AuthContext", () => ({
  useAuth: () => ({
    isUserAuthenticated: true,
    user: { name: "Test Shopper", email: "shopper@example.com" },
    userLogout: vi.fn(),
  }),
}));

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.response?.data?.error || err.message || fallback),
  formatPrice: vi.fn((v) => `₹${v}`),
  getImageUrl: vi.fn((u) => u || ""),
}));

describe("PriceAlertsPage duplicate protection & fetch hygiene", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockImplementation((url) => {
      if (url === "/alerts") {
        return Promise.resolve({
          data: {
            alerts: [
              {
                alert_id: "existing-1",
                product_id: "p1",
                product_name: "Wireless Mouse",
                variant_key: "Standard",
                current_price: 872.03,
                current_price_is_demo: true,
                current_price_label: "Demo Estimate",
                target_price: 800,
                price_difference: 72.03,
                target_reached: false,
                status: "active",
              },
            ],
          },
        });
      }
      if (url === "/products") {
        return Promise.resolve({
          data: {
            products: [
              { id: "p1", name: "Wireless Mouse", price: 899, lowest_total_price: 872.03 },
              { id: "p2", name: "Gaming Keyboard", price: 1999, lowest_total_price: 1899 },
            ],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });
  });

  it("loads alerts and products only once and does not refetch when switching selected product", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/alerts"]}>
        <PriceAlertsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Wireless Mouse")).toBeInTheDocument();
    expect(api.get.mock.calls.filter(([u]) => u === "/alerts")).toHaveLength(1);
    expect(api.get.mock.calls.filter(([u]) => u === "/products")).toHaveLength(1);

    const productSelect = screen.getByRole("combobox");
    await user.selectOptions(productSelect, "p2");

    await waitFor(() => {
      expect(api.get.mock.calls.filter(([u]) => u === "/alerts")).toHaveLength(1);
      expect(api.get.mock.calls.filter(([u]) => u === "/products")).toHaveLength(1);
    });
  });

  it("shows clear feedback when backend rejects a duplicate alert with 409", async () => {
    const user = userEvent.setup();
    api.post.mockRejectedValueOnce({
      response: {
        status: 409,
        data: {
          error: "An active price alert already exists for this product, variant, and target price.",
          duplicate: true,
        },
      },
    });

    render(
      <MemoryRouter initialEntries={["/alerts"]}>
        <PriceAlertsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Wireless Mouse")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Create Price Alert" }));

    expect(
      await screen.findByText(
        "An active price alert already exists for this product, variant, and target price."
      )
    ).toBeInTheDocument();
  });

  it("blocks double submission while a create request is in flight", async () => {
    const user = userEvent.setup();
    let resolvePost;
    api.post.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolvePost = resolve;
        })
    );

    render(
      <MemoryRouter initialEntries={["/alerts"]}>
        <PriceAlertsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Wireless Mouse")).toBeInTheDocument();
    const submitBtn = screen.getByRole("button", { name: "Create Price Alert" });
    await user.click(submitBtn);
    await user.click(screen.getByRole("button", { name: "Creating..." }));

    expect(api.post).toHaveBeenCalledTimes(1);

    resolvePost({
      data: {
        alert: {
          alert_id: "new-2",
          product_id: "p1",
          product_name: "Wireless Mouse",
          variant_key: "Standard",
          current_price: 872.03,
          target_price: 700,
          status: "active",
        },
      },
    });

    expect(await screen.findByText("Price alert created.")).toBeInTheDocument();
  });
});
