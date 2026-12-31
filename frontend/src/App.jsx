import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import UserProtectedRoute from "./components/UserProtectedRoute";
import AdminLayout from "./components/AdminLayout";

import Home from "./pages/Home";
import SearchPage from "./pages/SearchPage";
import PlatformShopPage from "./pages/PlatformShopPage";
import CategoriesPage from "./pages/CategoriesPage";
import ComparePage from "./pages/ComparePage";
import ProductDetailPage from "./pages/ProductDetailPage";
import TrendingDealsPage from "./pages/TrendingDealsPage";
import BestDealsPage from "./pages/BestDealsPage";
import AssistantPage from "./pages/AssistantPage";
import PriceHistoryPage from "./pages/PriceHistoryPage";
import AboutPage from "./pages/AboutPage";
import ContactPage from "./pages/ContactPage";
import UserLoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";

import UserDashboardPage from "./pages/user/UserDashboardPage";
import WishlistPage from "./pages/user/WishlistPage";
import PriceAlertsPage from "./pages/user/PriceAlertsPage";
import RecentlyViewedPage from "./pages/user/RecentlyViewedPage";
import ProfilePage from "./pages/user/ProfilePage";
import NotificationCentrePage from "./pages/user/NotificationCentrePage";

import LoginPage from "./pages/admin/LoginPage";
import DashboardPage from "./pages/admin/DashboardPage";
import ProductsPage from "./pages/admin/ProductsPage";
import ProductFormPage from "./pages/admin/ProductFormPage";
import CategoriesManagementPage from "./pages/admin/CategoriesManagementPage";
import EnquiriesPage from "./pages/admin/EnquiriesPage";
import NotificationsPage from "./pages/admin/NotificationsPage";
import PriceManagementPage from "./pages/admin/PriceManagementPage";
import UsersPage from "./pages/admin/UsersPage";
import PlatformsPage from "./pages/admin/PlatformsPage";
import AnalyticsPage from "./pages/admin/AnalyticsPage";
import IntegrationsPage from "./pages/admin/IntegrationsPage";
import SettingsPage from "./pages/admin/SettingsPage";

function AppContent() {
  return (
    <Routes>
      {/* Public Routes */}
      <Route path="/" element={<Home />} />
      <Route path="/platforms" element={<Navigate to="/platforms/all" replace />} />
      <Route path="/platforms/:platformSlug" element={<PlatformShopPage />} />
      <Route path="/platform/:platformSlug" element={<PlatformShopPage />} />
      <Route path="/search" element={<SearchPage />} />
      <Route path="/categories" element={<CategoriesPage />} />
      <Route path="/compare" element={<ComparePage />} />
      <Route path="/products/:id" element={<ProductDetailPage />} />
      <Route path="/trending" element={<TrendingDealsPage />} />
      <Route path="/deals" element={<BestDealsPage />} />
      <Route path="/assistant" element={<AssistantPage />} />
      <Route path="/price-history" element={<PriceHistoryPage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/contact" element={<ContactPage />} />
      <Route path="/login" element={<UserLoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* User Protected Routes */}
      <Route
        path="/dashboard"
        element={<UserProtectedRoute><UserDashboardPage /></UserProtectedRoute>}
      />
      <Route
        path="/wishlist"
        element={<UserProtectedRoute><WishlistPage /></UserProtectedRoute>}
      />
      <Route
        path="/alerts"
        element={<UserProtectedRoute><PriceAlertsPage /></UserProtectedRoute>}
      />
      <Route
        path="/recently-viewed"
        element={<UserProtectedRoute><RecentlyViewedPage /></UserProtectedRoute>}
      />
      <Route
        path="/profile"
        element={<UserProtectedRoute><ProfilePage /></UserProtectedRoute>}
      />
      <Route
        path="/notifications"
        element={<UserProtectedRoute><NotificationCentrePage /></UserProtectedRoute>}
      />

      {/* Admin Routes */}
      <Route path="/admin/login" element={<LoginPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AdminLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
        <Route path="/admin/dashboard" element={<DashboardPage />} />
        <Route path="/admin/products" element={<ProductsPage />} />
        <Route path="/admin/products/add" element={<ProductFormPage />} />
        <Route path="/admin/products/edit/:id" element={<ProductFormPage />} />
        <Route path="/admin/categories" element={<CategoriesManagementPage />} />
        <Route path="/admin/prices" element={<PriceManagementPage />} />
        <Route path="/admin/platforms" element={<PlatformsPage />} />
        <Route path="/admin/users" element={<UsersPage />} />
        <Route path="/admin/enquiries" element={<EnquiriesPage />} />
        <Route path="/admin/notifications" element={<NotificationsPage />} />
        <Route path="/admin/analytics" element={<AnalyticsPage />} />
        <Route path="/admin/integrations" element={<IntegrationsPage />} />
        <Route path="/admin/settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  );
}
