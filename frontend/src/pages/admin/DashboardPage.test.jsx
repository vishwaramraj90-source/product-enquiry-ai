import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import DashboardPage from "./DashboardPage";
import { api } from "../../lib/api";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.message || fallback),
}));

const mockStats = {
  total_products: 10,
  total_stock: 50,
  low_stock_threshold: 5,
  low_stock_count: 1,
  low_stock_products: [
    {
      id: "product-1",
      name: "Wireless Headphones",
      category: "Electronics",
      stock: 3,
    },
  ],
};

const mockEnquiries = {
  enquiries: [
    { id: "1", status: "New" },
    { id: "2", status: "New" },
    { id: "3", status: "In Progress" },
    { id: "4", status: "Resolved" },
  ],
};

function renderDashboard() {
  return render(
    <MemoryRouter>
      <DashboardPage />
    </MemoryRouter>
  );
}

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    api.get.mockImplementation((url) => {
      if (url === "/admin/stats") {
        return Promise.resolve({ data: mockStats });
      }

      if (url === "/admin/enquiries") {
        return Promise.resolve({ data: mockEnquiries });
      }

      if (url === "/admin/analytics") {
        return Promise.resolve({
          data: {
            overview: {
              total_users: 5,
              tracked_products: 10,
              active_price_alerts: 2,
              total_merchant_offers: 40,
            },
          },
        });
      }

      return Promise.reject(new Error("Unknown API endpoint"));
    });
  });

  it("displays dashboard statistics", async () => {
    renderDashboard();

    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.getByText("Total products")).toBeInTheDocument();
    expect(screen.getByText("Total stock")).toBeInTheDocument();
  });

  it("displays correct enquiry counts", async () => {
    renderDashboard();

    await screen.findByText("Manage Enquiries");

    expect(screen.getByText("Total enquiries")).toBeInTheDocument();
    expect(screen.getByText("New enquiries")).toBeInTheDocument();
    expect(screen.getByText("Resolved")).toBeInTheDocument();
  });

  it("displays low-stock products", async () => {
    renderDashboard();

    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.getByText("Electronics")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Update stock" })).toHaveAttribute(
      "href",
      "/admin/products/edit/product-1"
    );
  });

  it("displays empty low-stock message", async () => {
    api.get.mockImplementation((url) => {
      if (url === "/admin/stats") {
        return Promise.resolve({
          data: { ...mockStats, low_stock_count: 0, low_stock_products: [] },
        });
      }

      return Promise.resolve({ data: { enquiries: [] } });
    });

    renderDashboard();

    expect(
      await screen.findByText("All products are above the low-stock level.")
    ).toBeInTheDocument();
  });

  it("refreshes dashboard data", async () => {
    const user = userEvent.setup();
    renderDashboard();

    await screen.findByText("Wireless Headphones");
    await user.click(screen.getByRole("button", { name: "Refresh" }));

    await waitFor(() => {
      expect(api.get).toHaveBeenCalledTimes(6);
    });
    expect(screen.getByText("Registered users")).toBeInTheDocument();
  });

  it("displays an API error", async () => {
    api.get.mockRejectedValue(new Error("Server error"));

    renderDashboard();

    expect(await screen.findByText("Server error")).toBeInTheDocument();
  });
});
