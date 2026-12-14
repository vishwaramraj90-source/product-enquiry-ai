import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CustomerNotificationBell, { CUSTOMER_TOKEN_KEY } from "./CustomerNotificationBell";
import { api } from "../lib/api";

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.message || fallback),
}));

describe("CustomerNotificationBell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it("stays hidden when customer has no notification token", () => {
    const { container } = render(<CustomerNotificationBell />);
    expect(container).toBeEmptyDOMElement();
  });

  it("loads customer notifications and sends a follow-up message", async () => {
    const user = userEvent.setup();
    localStorage.setItem(CUSTOMER_TOKEN_KEY, "cust-jwt-token");

    api.get.mockImplementation((url) => {
      if (url === "/customer/notifications") {
        return Promise.resolve({
          data: {
            notifications: [
              {
                notification_id: "cn1",
                title: "Reply from Admin: Wireless Mouse",
                message: "Yes, it is in stock!",
                is_read: false,
                created_at: "2026-12-14T10:00:00Z",
              },
            ],
            unread_count: 1,
          },
        });
      }
      return Promise.resolve({
        data: {
          enquiries: [
            {
              id: "enq-1",
              product_name: "Wireless Mouse",
              message: "Is it in stock?",
              status: "In Progress",
              replies: [],
            },
          ],
        },
      });
    });

    api.post.mockResolvedValue({
      data: {
        enquiry: {
          id: "enq-1",
          product_name: "Wireless Mouse",
          message: "Is it in stock?",
          status: "In Progress",
          replies: [{ id: "r1", sender: "customer", message: "Great, thanks!" }],
        },
      },
    });

    render(<CustomerNotificationBell />);

    const bell = await screen.findByRole("button", { name: "Customer notifications" });
    await user.click(bell);

    expect(await screen.findByText("Reply from Admin: Wireless Mouse")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /My Enquiries/i }));
    await user.type(screen.getByPlaceholderText("Send follow-up message..."), "Great, thanks!");
    await user.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/customer/enquiries/enq-1/messages",
        { message: "Great, thanks!" },
        { headers: { Authorization: "Bearer cust-jwt-token" } }
      );
    });
  });
});
