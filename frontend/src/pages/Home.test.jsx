
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import Home from "./Home";
import { api, errorMessage, formatPrice } from "../lib/api";

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
  },
  errorMessage: vi.fn(),
  formatPrice: vi.fn((value) => `₹${value}`),
  getImageUrl: vi.fn((url) => url || ""),
}));

vi.mock("../components/Chatbot", () => ({
  default: () => null,
}));

const products = [
  {
    id: "product-1",
    name: "Wireless Headphones",
    category: "Electronics",
    description: "Premium wireless headphones",
    price: 2499,
    image_url: "",
  },
  {
    id: "product-2",
    name: "Wireless Mouse",
    category: "Accessories",
    description: "Ergonomic wireless mouse",
    price: 899,
    image_url: "",
  },
];

function renderHome() {
  return render(
    <MemoryRouter>
      <Home />
    </MemoryRouter>
  );
}

describe("Customer Homepage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockResolvedValue({
      data: { products },
    });
  });

  it("displays products after loading", async () => {
    renderHome();

    expect(
      await screen.findByText("Wireless Headphones")
    ).toBeInTheDocument();

    expect(screen.getByText("Wireless Mouse")).toBeInTheDocument();
    expect(formatPrice).toHaveBeenCalledWith(2499);
    expect(formatPrice).toHaveBeenCalledWith(899);
  });

  it("shows an error when products cannot be loaded and retries on click", async () => {
    const user = userEvent.setup();
    api.get.mockRejectedValueOnce(new Error("Network error"));
    api.get.mockResolvedValueOnce({ data: { products } });

    errorMessage.mockReturnValue("Unable to load products.");

    renderHome();

    expect(
      await screen.findByText("Unable to load products.")
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
  });

  it("filters products using the search box", async () => {
    const user = userEvent.setup();

    renderHome();

    await screen.findByText("Wireless Headphones");

    await user.type(
      screen.getByPlaceholderText("Search products..."),
      "Mouse"
    );

    expect(screen.getByText("Wireless Mouse")).toBeInTheDocument();
    expect(screen.queryByText("Wireless Headphones")).not.toBeInTheDocument();
  });

  it("filters products by category", async () => {
    const user = userEvent.setup();

    renderHome();

    await screen.findByText("Wireless Headphones");

    await user.click(screen.getByRole("button", { name: "Electronics" }));

    expect(screen.getByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.queryByText("Wireless Mouse")).not.toBeInTheDocument();
  });

  it("submits a customer enquiry successfully", async () => {
    const user = userEvent.setup();

    api.post.mockResolvedValue({
      data: {
        message: "Your enquiry has been submitted successfully.",
      },
    });

    renderHome();

    await screen.findByText("Wireless Headphones");

    await user.click(
      screen.getAllByRole("button", { name: "Send Enquiry" })[0]
    );

    await user.type(
      screen.getByPlaceholderText("Enter your name"),
      "Test Customer"
    );

    await user.type(
      screen.getByPlaceholderText("you@example.com"),
      "customer@example.com"
    );

    await user.type(
      screen.getByPlaceholderText("Enter your phone number"),
      "9876543210"
    );

    await user.type(
      screen.getByPlaceholderText(
        "What would you like to know about this product?"
      ),
      "Please share more details."
    );

    await user.click(
      screen.getByRole("button", { name: "Submit Enquiry" })
    );

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/enquiries", {
        customer_name: "Test Customer",
        email: "customer@example.com",
        phone: "9876543210",
        message: "Please share more details.",
        product_id: "product-1",
      });
    });

    expect(
      await screen.findByText(
        "Your enquiry has been submitted successfully."
      )
    ).toBeInTheDocument();
  });

  it("opens product details modal and transitions to enquiry form", async () => {
    const user = userEvent.setup();
    renderHome();

    await screen.findByText("Wireless Headphones");
    await user.click(screen.getAllByRole("button", { name: "Details" })[0]);

    const dialog = screen.getByRole("dialog");
    expect(
      within(dialog).getByText("Premium wireless headphones")
    ).toBeInTheDocument();
    expect(
      within(dialog).getByRole("button", { name: "Close product details" })
    ).toBeInTheDocument();

    await user.click(
      within(dialog).getByRole("button", { name: "Send Enquiry" })
    );
    expect(
      screen.getByRole("button", { name: "Submit Enquiry" })
    ).toBeInTheDocument();
  });

  it("validates enquiry fields before submitting", async () => {
    const user = userEvent.setup();
    renderHome();

    await screen.findByText("Wireless Headphones");
    await user.click(
      screen.getAllByRole("button", { name: "Send Enquiry" })[0]
    );
    await user.click(screen.getByRole("button", { name: "Submit Enquiry" }));

    expect(api.post).not.toHaveBeenCalled();
    expect(
      screen.getByText("Enter your name (1–100 characters).")
    ).toBeInTheDocument();
  });
});
