import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import AdminNotificationBell from "./AdminNotificationBell";
import { api } from "../lib/api";

const mockNavigate = vi.fn();

vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  };
});

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

const sampleNotifications = [
  {
    notification_id: "n1",
    title: "New enquiry: Wireless Mouse",
    customer_name: "Arun",
    customer_email: "arun@example.com",
    product_name: "Wireless Mouse",
    enquiry_message: "Is this available?",
    related_enquiry_id: "enq-1",
    is_read: false,
    created_at: "2026-12-14T10:00:00Z",
  },
  {
    notification_id: "n2",
    title: "New message from Priya",
    customer_name: "Priya",
    customer_email: "priya@example.com",
    product_name: "Smart Watch",
    enquiry_message: "Any warranty?",
    related_enquiry_id: "enq-2",
    is_read: true,
    created_at: "2026-12-14T09:00:00Z",
  },
];

describe("AdminNotificationBell", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.get.mockResolvedValue({
      data: { notifications: sampleNotifications, unread_count: 1 },
    });
  });

  it("displays unread badge and opens dropdown with notifications", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AdminNotificationBell />
      </MemoryRouter>
    );

    expect(await screen.findByTestId("notification-unread-badge")).toHaveTextContent("1");

    await user.click(screen.getByRole("button", { name: "Notifications" }));

    expect(await screen.findByText("New enquiry: Wireless Mouse")).toBeInTheDocument();
    expect(screen.getByText("Arun (arun@example.com)")).toBeInTheDocument();
    expect(screen.getByText("Product: Wireless Mouse")).toBeInTheDocument();
  });

  it("marks all as read and deletes a notification", async () => {
    const user = userEvent.setup();
    api.patch.mockResolvedValue({ data: { unread_count: 0 } });
    api.delete.mockResolvedValue({ data: { unread_count: 0 } });

    render(
      <MemoryRouter>
        <AdminNotificationBell />
      </MemoryRouter>
    );

    await screen.findByTestId("notification-unread-badge");
    await user.click(screen.getByRole("button", { name: "Notifications" }));

    await user.click(screen.getByRole("button", { name: "Mark all as read" }));
    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith("/admin/notifications/read-all");
    });

    await user.click(screen.getAllByRole("button", { name: "Delete" })[0]);
    await waitFor(() => {
      expect(api.delete).toHaveBeenCalledWith("/admin/notifications/n1");
    });
  });

  it("navigates to related enquiry when a notification is clicked", async () => {
    const user = userEvent.setup();
    api.patch.mockResolvedValue({ data: { unread_count: 0 } });

    render(
      <MemoryRouter>
        <AdminNotificationBell />
      </MemoryRouter>
    );

    await screen.findByTestId("notification-unread-badge");
    await user.click(screen.getByRole("button", { name: "Notifications" }));
    await user.click(screen.getByText("New enquiry: Wireless Mouse"));

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith("/admin/enquiries?enquiryId=enq-1");
    });
  });

  it("renders empty state when there are no notifications", async () => {
    const user = userEvent.setup();
    api.get.mockResolvedValue({ data: { notifications: [], unread_count: 0 } });

    render(
      <MemoryRouter>
        <AdminNotificationBell />
      </MemoryRouter>
    );

    await user.click(screen.getByRole("button", { name: "Notifications" }));
    expect(await screen.findByText("No notifications yet")).toBeInTheDocument();
  });
});
